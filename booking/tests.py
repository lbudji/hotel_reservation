from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from hotel.models import Hotel, RoomType

from booking.models import PaymentStatusChoices, Reservation
from booking.pricing import calculate_booking_totals


class PricingTests(TestCase):
    def test_booking_totals_are_valid_decimalfield_values(self):
        user = User.objects.create_user(username='guest', password='pass')
        hotel = Hotel.objects.create(
            name='Test Hotel',
            description='A hotel used in pricing tests.',
            address='1 Test Street',
            city='Lubumbashi',
            country='DRC',
            hotel_type='standard',
            stars=3,
            phone='123456789',
            email='test@example.com',
        )
        room_type = RoomType.objects.create(
            hotel=hotel,
            room_type='double',
            description='A room used in pricing tests.',
            price_per_night=Decimal('83.33'),
            currency='USD',
            capacity=2,
            available_rooms=2,
        )
        check_in = timezone.localdate() + timedelta(days=1)
        check_out = check_in + timedelta(days=2)

        subtotal, tax_amount, grand_total = calculate_booking_totals(room_type, 2, 1)

        self.assertEqual(subtotal, Decimal('166.66'))
        self.assertEqual(tax_amount, Decimal('16.67'))
        self.assertEqual(grand_total, Decimal('183.33'))

        reservation = Reservation(
            user=user,
            room_type=room_type,
            check_in_date=check_in,
            check_out_date=check_out,
            number_of_guests=1,
            number_of_rooms=1,
            status='pending',
            payment_status=PaymentStatusChoices.PENDING,
            room_price=room_type.price_per_night,
            total_price=grand_total,
            tax_amount=tax_amount,
            currency=room_type.currency,
            guest_first_name='Ada',
            guest_last_name='Lovelace',
            guest_email='ada@example.com',
            guest_phone='123456789',
        )
        reservation.full_clean()
