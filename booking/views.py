import uuid
from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import IntegerField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from hotel.models import RoomType
from rooms.models import Room

from .forms import CheckoutForm, PaymentForm, ReservationForm
from .models import CheckoutIntent, Payment, Reservation


LOCAL_MOBILE_PAYMENT_PROVIDERS = {
    'flexpay': 'Flexpay',
    'maxicash': 'MaxiCash',
    'm_pesa': 'M-Pesa',
}


def _overlap_q(check_in_date, check_out_date):
    # Centralized overlap rule used by availability checks and payment confirmation.
    return Q(check_in_date__lt=check_out_date) & Q(check_out_date__gt=check_in_date)


def _reserved_rooms_for_period(room_type, check_in_date, check_out_date, exclude_reservation_id=None):
    reservations = (
        Reservation.objects.active()
        .overlapping(check_in_date, check_out_date)
        .filter(room_type=room_type)
    )

    if exclude_reservation_id is not None:
        reservations = reservations.exclude(pk=exclude_reservation_id)

    totals = reservations.aggregate(
        total_reserved=Coalesce(
            Sum('number_of_rooms'),
            Value(0),
            output_field=IntegerField(),
        )
    )
    return totals['total_reserved']


def _parse_booking_dates(check_in, check_out):
    check_in_date = timezone.datetime.strptime(check_in, '%Y-%m-%d').date()
    check_out_date = timezone.datetime.strptime(check_out, '%Y-%m-%d').date()

    if check_out_date <= check_in_date:
        raise ValueError("Check-out date must be after check-in date.")

    if check_in_date < timezone.localdate():
        raise ValueError("Check-in date cannot be in the past.")

    return check_in_date, check_out_date


def _calculate_booking_totals(room_type, nights, requested_rooms):
    subtotal = room_type.price_per_night * nights * requested_rooms
    tax_amount = subtotal * Decimal('0.10')
    grand_total = subtotal + tax_amount
    return subtotal, tax_amount, grand_total


def _calculate_checkout_totals(room, nights):
    subtotal = room.price * nights
    service_fee = subtotal * Decimal('0.12')
    total = subtotal + service_fee
    return subtotal, service_fee, total


def _build_transaction_reference(provider_code):
    return f"{provider_code.upper()}-{uuid.uuid4().hex[:12].upper()}"


def _process_card_payment(reservation, cleaned_data):
    card_number = cleaned_data.get('card_number', '')
    return {
        'payment_method': cleaned_data['payment_method'],
        'status': Payment.StatusChoices.SUCCESSFUL,
        'transaction_id': f"TXN-{uuid.uuid4().hex[:10].upper()}",
        'transaction_reference': _build_transaction_reference(cleaned_data['payment_method']),
        'card_last_four': card_number[-4:] if card_number else '',
        'card_brand': 'Visa' if card_number else '',
    }


def _process_paypal_payment(reservation, cleaned_data):
    return {
        'payment_method': cleaned_data['payment_method'],
        'status': Payment.StatusChoices.SUCCESSFUL,
        'transaction_id': f"PAYPAL-{uuid.uuid4().hex[:10].upper()}",
        'transaction_reference': _build_transaction_reference('paypal'),
        'card_last_four': '',
        'card_brand': '',
    }


def _prepare_mobile_money_payment(reservation, provider_code):
    # Async hooks for Flexpay / MaxiCash / M-Pesa can later replace this stub.
    return {
        'payment_method': provider_code,
        'status': Payment.StatusChoices.PENDING,
        'transaction_id': f"{provider_code.upper()}-{uuid.uuid4().hex[:10].upper()}",
        'transaction_reference': _build_transaction_reference(provider_code),
        'card_last_four': '',
        'card_brand': '',
    }


PAYMENT_PROCESSORS = {
    'credit_card': _process_card_payment,
    'debit_card': _process_card_payment,
    'paypal': _process_paypal_payment,
    'flexpay': lambda reservation, data: _prepare_mobile_money_payment(reservation, 'flexpay'),
    'maxicash': lambda reservation, data: _prepare_mobile_money_payment(reservation, 'maxicash'),
    'm_pesa': lambda reservation, data: _prepare_mobile_money_payment(reservation, 'm_pesa'),
}


def checkout(request, slug):
    room = get_object_or_404(Room.objects.available(), slug=slug)
    today = timezone.localdate()
    initial_check_in = request.GET.get('check_in') or (today + timedelta(days=7)).isoformat()
    initial_check_out = request.GET.get('check_out') or (today + timedelta(days=10)).isoformat()
    initial_guests = request.GET.get('guests') or str(min(room.capacity, 2))

    if request.method == 'POST':
        form = CheckoutForm(request.POST, max_guests=room.capacity)
        if form.is_valid():
            check_in = form.cleaned_data['check_in_date']
            check_out = form.cleaned_data['check_out_date']
            nights = (check_out - check_in).days
            subtotal, service_fee, total = _calculate_checkout_totals(room, nights)

            CheckoutIntent.objects.create(
                room=room,
                user=request.user if request.user.is_authenticated else None,
                check_in_date=check_in,
                check_out_date=check_out,
                guests=form.cleaned_data['guests'],
                subtotal=subtotal,
                service_fee=service_fee,
                total=total,
                guest_full_name=form.cleaned_data['guest_full_name'],
                guest_email=form.cleaned_data['guest_email'],
                notes=form.cleaned_data['notes'],
                status=CheckoutIntent.StatusChoices.CONFIRMED,
            )

            messages.success(
                request,
                f"{room.name} is ready for you. Your booking request has been captured and the checkout experience is now connected.",
            )
            return redirect('checkout', slug=room.slug)
    else:
        initial = {
            'check_in_date': initial_check_in,
            'check_out_date': initial_check_out,
            'guests': initial_guests,
            'guest_full_name': (
                f"{request.user.first_name} {request.user.last_name}".strip()
                if request.user.is_authenticated
                else ''
            ),
            'guest_email': request.user.email if request.user.is_authenticated else '',
        }
        form = CheckoutForm(initial=initial, max_guests=room.capacity)

    check_in_value = form['check_in_date'].value() or initial_check_in
    check_out_value = form['check_out_date'].value() or initial_check_out
    guests_value = form['guests'].value() or initial_guests

    nights = 0
    subtotal = room.price
    service_fee = Decimal('0.00')
    total = room.price

    try:
        parsed_check_in = timezone.datetime.strptime(str(check_in_value), '%Y-%m-%d').date()
        parsed_check_out = timezone.datetime.strptime(str(check_out_value), '%Y-%m-%d').date()
        if parsed_check_out > parsed_check_in:
            nights = (parsed_check_out - parsed_check_in).days
            subtotal, service_fee, total = _calculate_checkout_totals(room, nights)
    except (TypeError, ValueError):
        parsed_check_in = None
        parsed_check_out = None

    return render(
        request,
        'bookings/checkout.html',
        {
            'room': room,
            'form': form,
            'nights': nights,
            'subtotal': subtotal,
            'service_fee': service_fee,
            'total': total,
            'check_in': check_in_value,
            'check_out': check_out_value,
            'guests': guests_value,
        },
    )


@login_required
def create_reservation(request, room_type_id):
    room_type = get_object_or_404(RoomType, pk=room_type_id)

    # Dates come from the availability search flow.
    check_in = request.GET.get('check_in')
    check_out = request.GET.get('check_out')
    guests = request.GET.get('guests', 2)
    rooms = request.GET.get('rooms', 1)

    if not check_in or not check_out:
        messages.error(request, 'Please select check-in and check-out dates.')
        return redirect('hotel_detail', pk=room_type.hotel.pk)

    try:
        check_in_date, check_out_date = _parse_booking_dates(check_in, check_out)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect('hotel_detail', pk=room_type.hotel.pk)

    nights = (check_out_date - check_in_date).days
    room_price = room_type.price_per_night
    requested_rooms = int(rooms)
    total_price, tax_amount, grand_total = _calculate_booking_totals(room_type, nights, requested_rooms)

    if request.method == 'POST':
        draft_reservation = Reservation(
            room_type=room_type,
            user=request.user,
            check_in_date=check_in_date,
            check_out_date=check_out_date,
        )
        form = ReservationForm(request.POST, instance=draft_reservation)
        if form.is_valid():
            requested_rooms = form.cleaned_data['number_of_rooms']
            reserved_rooms = _reserved_rooms_for_period(room_type, check_in_date, check_out_date)
            remaining_rooms = room_type.available_rooms - reserved_rooms

            if remaining_rooms < requested_rooms:
                messages.error(request, 'La reservation a echoue : les chambres demandees ne sont plus disponibles pour ces dates.')
                return redirect('hotel_detail', pk=room_type.hotel.pk)

            total_price, tax_amount, grand_total = _calculate_booking_totals(room_type, nights, requested_rooms)
            reservation = form.save(commit=False)
            reservation.room_type = room_type
            reservation.user = request.user
            reservation.check_in_date = check_in_date
            reservation.check_out_date = check_out_date
            reservation.room_price = room_price
            reservation.total_price = grand_total
            reservation.tax_amount = tax_amount
            reservation.currency = room_type.currency
            reservation.status = 'pending'
            reservation.full_clean()
            reservation.save()

            messages.success(request, 'Reservation created successfully! Please complete payment.')
            return redirect('payment', reservation_id=reservation.reservation_id)

        messages.error(request, 'Please review the reservation form before continuing to payment.')
    else:
        initial_data = {
            'number_of_guests': guests,
            'number_of_rooms': rooms,
            'guest_first_name': request.user.first_name,
            'guest_last_name': request.user.last_name,
            'guest_email': request.user.email,
        }
        form = ReservationForm(initial=initial_data)

    return render(request, 'booking/create_reservation.html', {
        'room_type': room_type,
        'form': form,
        'check_in': check_in_date,
        'check_out': check_out_date,
        'nights': nights,
        'room_price': room_price,
        'total_price': total_price,
        'tax_amount': tax_amount,
        'grand_total': grand_total,
        'currency': room_type.currency,
    })


@login_required
def payment(request, reservation_id):
    reservation = get_object_or_404(Reservation, reservation_id=reservation_id, user=request.user)

    if reservation.status != 'pending':
        messages.warning(request, 'This reservation is no longer pending payment.')
        return redirect('reservation_detail', reservation_id=reservation_id)

    if request.method == 'POST':
        form = PaymentForm(request.POST)
        if form.is_valid():
            processor = PAYMENT_PROCESSORS.get(form.cleaned_data['payment_method'])
            if processor is None:
                messages.error(request, 'Unsupported payment method selected.')
                return redirect('payment', reservation_id=reservation_id)

            try:
                with transaction.atomic():
                    # Lock both the reservation and the room type to serialize payment confirmation.
                    reservation = (
                        Reservation.objects.select_for_update()
                        .select_related('room_type')
                        .get(pk=reservation.pk)
                    )
                    RoomType.objects.select_for_update().get(pk=reservation.room_type_id)

                    if reservation.status != 'pending':
                        messages.warning(request, 'This reservation is no longer pending payment.')
                        return redirect('reservation_detail', reservation_id=reservation_id)

                    reserved_rooms = _reserved_rooms_for_period(
                        reservation.room_type,
                        reservation.check_in_date,
                        reservation.check_out_date,
                        exclude_reservation_id=reservation.pk,
                    )
                    remaining_rooms = reservation.room_type.available_rooms - reserved_rooms

                    if remaining_rooms < reservation.number_of_rooms:
                        messages.error(
                            request,
                            'Le paiement a ete bloque : la disponibilite a change pour les dates selectionnees.',
                        )
                        return redirect('reservation_detail', reservation_id=reservation_id)

                    payment_payload = processor(reservation, form.cleaned_data)

                    payment, created = Payment.objects.get_or_create(
                        transaction_reference=payment_payload['transaction_reference'],
                        defaults={
                            'reservation': reservation,
                            'amount': reservation.total_price,
                            'currency': reservation.currency,
                            'payment_method': payment_payload['payment_method'],
                            'transaction_id': payment_payload['transaction_id'],
                            'status': payment_payload['status'],
                            'card_last_four': payment_payload['card_last_four'],
                            'card_brand': payment_payload['card_brand'],
                        },
                    )

                    if not created:
                        messages.error(request, 'Duplicate payment detected. Please contact support if you were charged.')
                        return redirect('payment', reservation_id=reservation_id)

                reservation.refresh_from_db()

                if payment.status == Payment.StatusChoices.SUCCESSFUL:
                    messages.success(request, 'Payment successful! Your reservation is now confirmed.')
                else:
                    provider_name = LOCAL_MOBILE_PAYMENT_PROVIDERS.get(payment.payment_method, payment.payment_method)
                    messages.info(
                        request,
                        f"Payment initiated with {provider_name}. Confirmation will complete once the provider validates the transaction.",
                    )
                return redirect('reservation_detail', reservation_id=reservation_id)
            except Reservation.DoesNotExist:
                messages.error(request, 'Reservation introuvable pendant le traitement du paiement.')
                return redirect('reservation_list')

        messages.error(request, 'Please correct the payment form before submitting it again.')
    else:
        form = PaymentForm()

    return render(request, 'booking/payment.html', {
        'reservation': reservation,
        'form': form,
    })


@login_required
def reservation_detail(request, reservation_id):
    reservation = get_object_or_404(Reservation, reservation_id=reservation_id, user=request.user)
    return render(request, 'booking/reservation_detail.html', {
        'reservation': reservation,
    })


@login_required
def reservation_list(request):
    reservations = Reservation.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'booking/reservation_list.html', {
        'reservations': reservations,
    })


@login_required
def cancel_reservation(request, reservation_id):
    reservation = get_object_or_404(Reservation, reservation_id=reservation_id, user=request.user)

    if not reservation.can_cancel:
        messages.error(request, 'This reservation cannot be cancelled.')
        return redirect('reservation_detail', reservation_id=reservation_id)

    if request.method == 'POST':
        reservation.status = 'cancelled'
        reservation.cancelled_at = timezone.now()
        reservation.save()

        messages.success(request, 'Reservation cancelled successfully.')
        return redirect('reservation_list')

    return render(request, 'booking/cancel_reservation.html', {
        'reservation': reservation,
    })
