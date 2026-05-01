import uuid
from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Count, DecimalField, IntegerField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from hotel.models import Review, RoomType
from rooms.models import Room

from .forms import CheckoutForm, MOBILE_MONEY_METHODS, PaymentForm, ReservationForm
from .models import (
    ACTIVE_RESERVATION_STATUSES,
    CheckoutIntent,
    Payment,
    PaymentMethodChoices,
    PaymentStatusChoices,
    Reservation,
)


LOCAL_MOBILE_PAYMENT_PROVIDERS = {
    PaymentMethodChoices.AIRTEL_MONEY: 'Airtel Money',
    PaymentMethodChoices.ORANGE_MONEY: 'Orange Money',
    PaymentMethodChoices.MPESA: 'M-Pesa',
    PaymentMethodChoices.CASH: 'Cash',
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
        'payment_method': PaymentMethodChoices.CARD,
        'status': PaymentStatusChoices.COMPLETED,
        'transaction_id': f"CARD-{uuid.uuid4().hex[:10].upper()}",
        'transaction_reference': _build_transaction_reference(PaymentMethodChoices.CARD),
        'card_last_four': card_number[-4:] if card_number else '',
        'card_brand': 'Visa' if card_number else '',
    }


def _prepare_pending_payment(reservation, provider_code):
    # Async provider callbacks can later mark mobile money payments as completed.
    return {
        'payment_method': provider_code,
        'status': PaymentStatusChoices.PENDING,
        'transaction_id': f"{provider_code.upper()}-{uuid.uuid4().hex[:10].upper()}",
        'transaction_reference': _build_transaction_reference(provider_code),
        'card_last_four': '',
        'card_brand': '',
    }


def _prepare_cash_payment(reservation, cleaned_data):
    return {
        'payment_method': PaymentMethodChoices.CASH,
        'status': PaymentStatusChoices.PENDING,
        'transaction_id': f"CASH-{uuid.uuid4().hex[:10].upper()}",
        'transaction_reference': _build_transaction_reference(PaymentMethodChoices.CASH),
        'card_last_four': '',
        'card_brand': '',
    }


PAYMENT_PROCESSORS = {
    PaymentMethodChoices.CARD: _process_card_payment,
    PaymentMethodChoices.AIRTEL_MONEY: lambda reservation, data: _prepare_pending_payment(reservation, PaymentMethodChoices.AIRTEL_MONEY),
    PaymentMethodChoices.ORANGE_MONEY: lambda reservation, data: _prepare_pending_payment(reservation, PaymentMethodChoices.ORANGE_MONEY),
    PaymentMethodChoices.MPESA: lambda reservation, data: _prepare_pending_payment(reservation, PaymentMethodChoices.MPESA),
    PaymentMethodChoices.CASH: _prepare_cash_payment,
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
                currency=form.cleaned_data['currency'],
                guest_full_name=form.cleaned_data['guest_full_name'],
                guest_email=form.cleaned_data['guest_email'],
                notes=form.cleaned_data['notes'],
                payment_method=form.cleaned_data['payment_method'],
                payment_status=(
                    PaymentStatusChoices.COMPLETED
                    if form.cleaned_data['payment_method'] == PaymentMethodChoices.CARD
                    else PaymentStatusChoices.PENDING
                ),
                transaction_id=_build_transaction_reference(form.cleaned_data['payment_method']),
                mobile_money_phone=form.cleaned_data.get('mobile_money_phone', ''),
                card_last_four=(form.cleaned_data.get('card_number') or '')[-4:],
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
            'currency': 'USD',
            'payment_method': PaymentMethodChoices.CASH,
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
            reservation.payment_status = PaymentStatusChoices.PENDING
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

                if payment.status == PaymentStatusChoices.COMPLETED:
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
    reservations = (
        Reservation.objects.filter(user=request.user)
        .select_related('room_type', 'room_type__hotel')
        .prefetch_related('payments')
        .order_by('-created_at')
    )
    today = timezone.localdate()
    return render(request, 'booking/reservation_list.html', {
        'reservations': reservations,
        'stats': {
            'total': reservations.count(),
            'confirmed': reservations.filter(status='confirmed').count(),
            'pending': reservations.filter(status='pending').count(),
            'cancelled': reservations.filter(status='cancelled').count(),
            'upcoming': reservations.filter(
                status__in=['pending', 'confirmed'],
                check_in_date__gte=today,
            ).count(),
        },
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


@staff_member_required
def admin_dashboard(request):
    today = timezone.localdate()
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    city = request.GET.get('city', '').strip()
    status = request.GET.get('status', '').strip()
    search = request.GET.get('q', '').strip()

    reservations = Reservation.objects.select_related('user', 'room_type', 'room_type__hotel')
    if date_from:
        reservations = reservations.filter(check_in_date__gte=date_from)
    if date_to:
        reservations = reservations.filter(check_out_date__lte=date_to)
    if city:
        reservations = reservations.filter(room_type__hotel__city__icontains=city)
    if status:
        reservations = reservations.filter(status=status)
    if search:
        reservations = reservations.filter(
            Q(reservation_id__icontains=search)
            | Q(guest_first_name__icontains=search)
            | Q(guest_last_name__icontains=search)
            | Q(guest_email__icontains=search)
            | Q(room_type__hotel__name__icontains=search)
        )

    payments = Payment.objects.select_related('reservation', 'reservation__room_type__hotel')
    if city:
        payments = payments.filter(reservation__room_type__hotel__city__icontains=city)

    revenue = payments.filter(status=PaymentStatusChoices.COMPLETED).aggregate(
        total=Coalesce(
            Sum('amount'),
            Value(Decimal('0.00')),
            output_field=DecimalField(max_digits=12, decimal_places=2),
        )
    )['total']

    total_inventory = RoomType.objects.aggregate(total=Coalesce(Sum('available_rooms'), Value(0), output_field=IntegerField()))['total']
    occupancy_start = date_from or today
    occupancy_end = date_to or today
    occupancy_reservations = reservations.filter(
        status__in=ACTIVE_RESERVATION_STATUSES,
        check_in_date__lte=occupancy_end,
        check_out_date__gt=occupancy_start,
    )
    booked_rooms = occupancy_reservations.aggregate(
        total=Coalesce(Sum('number_of_rooms'), Value(0), output_field=IntegerField())
    )['total']
    available_rooms = max(total_inventory - booked_rooms, 0)
    occupancy_rate = min(round((booked_rooms / total_inventory) * 100, 1), 100) if total_inventory else 0

    revenue_series = []
    booking_series = []
    for index in range(13, -1, -1):
        day = today - timedelta(days=index)
        day_payments = payments.filter(payment_date__date=day, status=PaymentStatusChoices.COMPLETED).aggregate(
            total=Coalesce(
                Sum('amount'),
                Value(Decimal('0.00')),
                output_field=DecimalField(max_digits=12, decimal_places=2),
            )
        )['total']
        revenue_series.append({'label': day.strftime('%b %d'), 'value': float(day_payments)})
        booking_series.append({'label': day.strftime('%b %d'), 'value': reservations.filter(created_at__date=day).count()})

    top_hotels = (
        RoomType.objects.values('hotel__name', 'hotel__city')
        .annotate(
            bookings=Count('reservations'),
            revenue=Coalesce(
                Sum(
                    'reservations__payments__amount',
                    filter=Q(reservations__payments__status=PaymentStatusChoices.COMPLETED),
                ),
                Value(Decimal('0.00')),
                output_field=DecimalField(max_digits=12, decimal_places=2),
            ),
        )
        .order_by('-revenue', '-bookings')[:5]
    )

    top_rooms = (
        RoomType.objects.select_related('hotel')
        .annotate(booking_count=Count('reservations'))
        .order_by('-booking_count', 'price_per_night')[:5]
    )
    most_booked_room = top_rooms[0] if top_rooms else None
    peak_day = max(booking_series, key=lambda item: item['value']) if booking_series else None
    low_availability = RoomType.objects.select_related('hotel').filter(available_rooms__lte=2).order_by('available_rooms')[:6]

    context = {
        'filters': {
            'date_from': date_from or '',
            'date_to': date_to or '',
            'city': city,
            'status': status,
            'q': search,
        },
        'status_choices': Reservation.STATUS_CHOICES,
        'metrics': {
            'total_bookings': reservations.count() + CheckoutIntent.objects.filter(status=CheckoutIntent.StatusChoices.CONFIRMED).count(),
            'total_revenue': revenue,
            'occupancy_rate': occupancy_rate,
            'available_rooms': available_rooms,
            'booked_rooms': booked_rooms,
            'average_rating': Review.objects.aggregate(avg=Coalesce(Sum('rating'), Value(0), output_field=IntegerField()))['avg'],
            'review_count': Review.objects.count(),
        },
        'revenue_series': revenue_series,
        'booking_series': booking_series,
        'top_hotels': top_hotels,
        'latest_bookings': reservations[:10],
        'recent_users': User.objects.order_by('-date_joined')[:8],
        'top_rooms': top_rooms,
        'most_booked_room': most_booked_room,
        'peak_day': peak_day,
        'low_availability': low_availability,
    }
    if context['metrics']['review_count']:
        context['metrics']['average_rating'] = round(context['metrics']['average_rating'] / context['metrics']['review_count'], 1)
    else:
        context['metrics']['average_rating'] = 0
    return render(request, 'admin/dashboard.html', context)
