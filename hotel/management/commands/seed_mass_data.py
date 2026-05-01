import random
import uuid
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.hashers import make_password
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import UserProfile
from booking.models import Payment, PaymentMethodChoices, PaymentStatusChoices, Reservation
from hotel.models import Hotel, Review, RoomType


CITY_COUNTRY = [
    ('Kinshasa', 'DRC'),
    ('Lubumbashi', 'DRC'),
    ('Goma', 'DRC'),
    ('Bukavu', 'DRC'),
    ('Kisangani', 'DRC'),
    ('Matadi', 'DRC'),
    ('Kolwezi', 'DRC'),
    ('Mbuji-Mayi', 'DRC'),
    ('Kananga', 'DRC'),
    ('Kigali', 'Rwanda'),
    ('Nairobi', 'Kenya'),
    ('Dar es Salaam', 'Tanzania'),
    ('Kampala', 'Uganda'),
    ('Bujumbura', 'Burundi'),
    ('Cape Town', 'South Africa'),
    ('Marrakesh', 'Morocco'),
    ('Accra', 'Ghana'),
    ('Cairo', 'Egypt'),
    ('Lagos', 'Nigeria'),
    ('Tunis', 'Tunisia'),
    ('Paris', 'France'),
    ('Lisbon', 'Portugal'),
    ('Dubai', 'UAE'),
    ('Bangkok', 'Thailand'),
    ('London', 'United Kingdom'),
]

HOTEL_BRANDS = [
    'Grand Plaza',
    'Royal Suites',
    'Lakeview Resort',
    'Urban Nest',
    'Business Tower',
    'Palm Residence',
    'Airport Lodge',
    'Riverside Hotel',
    'Golden Stay',
    'Executive Inn',
    'Boutique Maison',
    'Central Palace',
    'Savannah Retreat',
    'Safari Oasis',
    'Coral Harbor',
    'Sunrise Palace',
    'Azure Escapes',
    'Heritage Lodge',
    'Harbor View',
    'Crystal Suites',
]

ROOM_SEQUENCE = [
    'single',
    'double',
    'twin',
    'deluxe',
    'suite',
    'family',
    'double',
    'deluxe',
    'suite',
    'family',
]

ROOM_BASE = {
    'single': (Decimal('55.00'), 1, 'Compact room with work desk, fast WiFi, and efficient comfort.'),
    'double': (Decimal('90.00'), 2, 'Bright double room with city or garden view and a modern bathroom.'),
    'twin': (Decimal('105.00'), 2, 'Twin room for colleagues or friends with dual beds and flexible seating.'),
    'deluxe': (Decimal('155.00'), 2, 'Deluxe room with premium linens, minibar, safe, and extra space.'),
    'suite': (Decimal('245.00'), 3, 'Suite with separate lounge, premium bath amenities, and concierge service.'),
    'family': (Decimal('185.00'), 4, 'Family room with flexible sleeping layout, extra storage, and comfort for all.'),
}

HOTEL_CATEGORY_CONFIG = {
    'luxury': {
        'label': 'Luxe',
        'stars': 5,
        'price_multiplier': Decimal('1.45'),
        'rating_range': (4.3, 4.9),
        'stock_range': (3, 8),
    },
    'resort': {
        'label': 'Resort',
        'stars': 5,
        'price_multiplier': Decimal('1.30'),
        'rating_range': (4.0, 4.7),
        'stock_range': (4, 10),
    },
    'standard': {
        'label': 'Business',
        'stars': 4,
        'price_multiplier': Decimal('1.10'),
        'rating_range': (3.8, 4.4),
        'stock_range': (3, 7),
    },
    'budget': {
        'label': 'Économique',
        'stars': 2,
        'price_multiplier': Decimal('0.80'),
        'rating_range': (3.2, 4.0),
        'stock_range': (2, 6),
    },
}

SEASONAL_PEAK_DATES = [
    (12, 20),
    (12, 25),
    (12, 31),
    (7, 1),
    (8, 15),
    (1, 1),
]

FEATURED_HOTEL_RATIO = 0.08
VIP_MEMBER_LEVELS = ['gold', 'platinum']

FIRST_NAMES = [
    'Amina',
    'Jean',
    'Grace',
    'Patrick',
    'Sarah',
    'Daniel',
    'Nadine',
    'Kevin',
    'Claudia',
    'Samuel',
    'Miriam',
    'David',
    'Alice',
    'Joseph',
    'Linda',
    'Eric',
]

LAST_NAMES = [
    'Kabongo',
    'Mbuyi',
    'Kabila',
    'Mutombo',
    'Mwamba',
    'Ilunga',
    'Kalala',
    'Nsenga',
    'Okito',
    'Banza',
    'Lukusa',
    'Bisimwa',
]

REVIEW_COMMENTS = [
    'Clean room, professional team, and smooth arrival experience.',
    'Excellent location for work travel with reliable service.',
    'The room felt premium and the booking process was simple.',
    'Great value, comfortable bed, and very helpful reception.',
    'Strong WiFi, quiet room, and good breakfast options.',
    'Perfect for a short business stay and easy transport access.',
    'Beautiful property with friendly staff and polished rooms.',
]

DEMO_HOTEL_PREFIX = 'SaaS Demo Hotel'
DEMO_USER_PREFIX = 'guest_demo_'


class Command(BaseCommand):
    help = 'Generate a large demo dataset for analytics: hotels, categorized rooms, users, reservations, payments, and reviews.'

    def add_arguments(self, parser):
        parser.add_argument('--hotels', type=int, default=300)
        parser.add_argument('--rooms-per-hotel', type=int, default=10)
        parser.add_argument('--users', type=int, default=600)
        parser.add_argument('--reservations', type=int, default=6000)
        parser.add_argument('--reviews', type=int, default=3000)
        parser.add_argument('--seed', type=int, default=20260501)
        parser.add_argument(
            '--reset-generated',
            action='store_true',
            help='Delete previously generated SaaS demo hotels and guest users before seeding.',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Simulate the seed process without committing any data to the database.',
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=500,
            help='Bulk insert batch size for faster large-data generation.',
        )
        parser.add_argument(
            '--overbook',
            action='store_true',
            help='Allow a small percentage of intentional overbooked reservations for edge-case testing.',
        )

    def handle(self, *args, **options):
        random.seed(options['seed'])
        today = timezone.localdate()
        batch_size = options['batch_size']
        dry_run = options['dry_run']
        overbook = options['overbook']
        self.overbook_ratio = 0.02 if overbook else 0.0

        self.stdout.write(self.style.NOTICE('Starting mass seed data generation...'))
        self.stdout.write(self.style.NOTICE(f"Parameters: hotels={options['hotels']}, rooms_per_hotel={options['rooms_per_hotel']}, users={options['users']}, reservations={options['reservations']}, reviews={options['reviews']}, dry_run={dry_run}, overbook={overbook}"))

        try:
            with transaction.atomic():
                if options['reset_generated'] and not dry_run:
                    self.stdout.write(self.style.WARNING('Resetting previously generated demo data...'))
                    Hotel.objects.filter(name__startswith=DEMO_HOTEL_PREFIX).delete()
                    User.objects.filter(username__startswith=DEMO_USER_PREFIX).delete()
                elif options['reset_generated'] and dry_run:
                    self.stdout.write(self.style.WARNING('Dry run enabled: existing data will not be deleted.'))

                users = self._create_users(options['users'], batch_size)
                hotels, room_types = self._create_hotels_and_rooms(options['hotels'], options['rooms_per_hotel'], batch_size)
                reservations = self._create_reservations(users, room_types, options['reservations'], today)
                payments = self._create_payments(reservations, batch_size)
                reviews = self._create_reviews(users, hotels, options['reviews'], batch_size)

                if dry_run:
                    raise RuntimeError('DRY_RUN_ROLLBACK')

            self.stdout.write(
                self.style.SUCCESS(
                    'Mass demo data ready: '
                    f'{len(hotels)} hotels, {len(room_types)} categorized rooms, '
                    f'{len(users)} users, {len(reservations)} reservations, '
                    f'{len(payments)} payments, {len(reviews)} reviews.'
                )
            )
        except RuntimeError as exc:
            if str(exc) == 'DRY_RUN_ROLLBACK':
                self.stdout.write(self.style.SUCCESS('Dry run complete. No data was persisted.'))
            else:
                raise

    def _create_users(self, count, batch_size):
        existing = set(User.objects.filter(username__startswith=DEMO_USER_PREFIX).values_list('username', flat=True))
        new_users = []
        password = make_password('DemoPass2026!')

        for index in range(1, count + 1):
            username = f'{DEMO_USER_PREFIX}{index:04d}'
            if username in existing:
                continue
            first_name = random.choice(FIRST_NAMES)
            last_name = random.choice(LAST_NAMES)
            new_users.append(
                User(
                    username=username,
                    first_name=first_name,
                    last_name=last_name,
                    email=f'{username}@example.com',
                    password=password,
                    date_joined=timezone.now() - timedelta(days=random.randint(0, 720)),
                )
            )

        if new_users:
            User.objects.bulk_create(new_users, batch_size=batch_size)

        users = list(User.objects.filter(username__startswith=DEMO_USER_PREFIX).order_by('username')[:count])
        profiles = []
        existing_profiles = set(UserProfile.objects.filter(user__in=users).values_list('user_id', flat=True))
        for user in users:
            if user.id in existing_profiles:
                continue
            membership_level = random.choices(
                ['standard', 'silver', 'gold', 'platinum'],
                weights=[50, 30, 15, 5],
                k=1,
            )[0]
            profiles.append(
                UserProfile(
                    user=user,
                    phone=f'+243 99 {random.randint(100, 999)} {random.randint(100, 999)}',
                    city=random.choice(CITY_COUNTRY)[0],
                    country=random.choice([country for _, country in CITY_COUNTRY]),
                    preferred_language=random.choice(['en', 'fr', 'sw']),
                    loyalty_points=random.randint(0, 5000) if membership_level in VIP_MEMBER_LEVELS else random.randint(0, 1500),
                    membership_level=membership_level,
                )
            )
        if profiles:
            UserProfile.objects.bulk_create(profiles, batch_size=batch_size)
        return users

    def _create_hotels_and_rooms(self, hotel_count, rooms_per_hotel, batch_size):
        hotels = []
        for index in range(1, hotel_count + 1):
            city, country = CITY_COUNTRY[(index - 1) % len(CITY_COUNTRY)]
            hotel_type = random.choices(['budget', 'standard', 'luxury', 'resort'], weights=[18, 35, 30, 17])[0]
            hotel_config = HOTEL_CATEGORY_CONFIG[hotel_type]
            brand = random.choice(HOTEL_BRANDS)
            hotel, _ = Hotel.objects.update_or_create(
                name=f'{DEMO_HOTEL_PREFIX} {index:04d} - {city} {brand}',
                defaults={
                    'description': (
                        f'{hotel_config["label"]} stay in {city}, offering a smart blend of comfort, location, and real guest reviews. '
                        'Perfect for leisure travel, business trips, and analytics-ready booking scenarios.'
                    ),
                    'address': f'{random.randint(1, 250)} Avenue de la Paix, {city}',
                    'city': city,
                    'country': country,
                    'hotel_type': hotel_type,
                    'stars': hotel_config['stars'],
                    'phone': f'+{random.randint(20, 99)} {random.randint(100, 999)} {random.randint(100, 999)} {random.randint(100, 999)}',
                    'email': f'demo-hotel-{index:04d}@hotelreserve.example',
                    'has_wifi': True,
                    'has_parking': random.random() > 0.25,
                    'has_restaurant': random.random() > 0.2,
                    'has_pool': hotel_type in {'luxury', 'resort'} or random.random() > 0.75,
                    'has_gym': hotel_type in {'luxury', 'standard'} or random.random() > 0.65,
                    'has_spa': hotel_type in {'luxury', 'resort'} and random.random() > 0.45,
                    'allows_pets': random.random() > 0.78,
                },
            )
            hotel.room_types.all().delete()
            hotels.append(hotel)

        room_types = []
        for hotel_index, hotel in enumerate(hotels, start=1):
            hotel_config = HOTEL_CATEGORY_CONFIG[hotel.hotel_type]
            for room_index in range(rooms_per_hotel):
                room_code = ROOM_SEQUENCE[room_index % len(ROOM_SEQUENCE)]
                base_price, capacity, description = ROOM_BASE[room_code]
                room_multiplier = Decimal(str(random.uniform(0.85, 1.25)))
                price = (base_price * hotel_config['price_multiplier'] * room_multiplier).quantize(Decimal('0.01'))
                room_types.append(
                    RoomType(
                        hotel=hotel,
                        room_type=room_code,
                        description=f'{description} Located in {hotel.city}, this room blends comfort and practicality for every traveler.',
                        price_per_night=price,
                        currency='USD',
                        capacity=capacity,
                        available_rooms=random.randint(*hotel_config['stock_range']),
                        has_ac=True,
                        has_tv=True,
                        has_minibar=room_code in {'deluxe', 'suite', 'family'} or random.random() > 0.7,
                        has_safe=room_code in {'deluxe', 'suite'} or random.random() > 0.7,
                        has_balcony=room_code in {'suite', 'family'} or random.random() > 0.4,
                        is_smoking=random.random() > 0.92,
                    )
                )

        RoomType.objects.bulk_create(room_types, batch_size=batch_size)
        return hotels, list(RoomType.objects.filter(hotel__in=hotels).select_related('hotel'))

    def _create_reservations(self, users, room_types, count, today):
        reservations = []
        usage_by_room = defaultdict(lambda: defaultdict(int))
        overbooked_room_types = set()
        if self.overbook_ratio > 0:
            sample_size = max(1, int(len(room_types) * self.overbook_ratio))
            overbooked_room_types = set(random.sample([rt.id for rt in room_types], sample_size))

        def available_for_period(room_type, check_in, check_out):
            limit = room_type.available_rooms + (1 if room_type.id in overbooked_room_types else 0)
            current = 0
            for day_offset in range((check_out - check_in).days):
                day = check_in + timedelta(days=day_offset)
                if usage_by_room[room_type.id][day] >= limit:
                    return False
            return True

        def reserve_period(room_type, check_in, check_out):
            for day_offset in range((check_out - check_in).days):
                day = check_in + timedelta(days=day_offset)
                usage_by_room[room_type.id][day] += 1

        def choose_check_in():
            base = random.randint(-240, 240)
            if random.random() < 0.35:
                peak = random.choice(SEASONAL_PEAK_DATES)
                peak_date = timezone.datetime(today.year, peak[0], peak[1]).date()
                jitter = timedelta(days=random.randint(-10, 10))
                start = peak_date + jitter
                return start
            return today + timedelta(days=base)

        attempts = 0
        while len(reservations) < count and attempts < count * 8:
            attempts += 1
            user = random.choice(users)
            room_type = random.choice(room_types)
            nights = random.choices([1, 2, 3, 4, 5, 7, 10, 14], weights=[18, 25, 20, 12, 10, 8, 5, 2])[0]
            check_in = choose_check_in()
            if check_in < today - timedelta(days=365):
                check_in = today - timedelta(days=random.randint(180, 365))
            check_out = check_in + timedelta(days=nights)
            if check_out <= check_in:
                continue
            if not available_for_period(room_type, check_in, check_out):
                continue
            status = self._status_for_dates(check_in, check_out, today)
            payment_status = self._payment_status_for_status(status)
            room_price = room_type.price_per_night
            subtotal = room_price * nights
            tax_amount = (subtotal * Decimal('0.10')).quantize(Decimal('0.01'))
            total_price = (subtotal + tax_amount).quantize(Decimal('0.01'))
            payment_method = random.choice(PaymentMethodChoices.values)

            reservations.append(
                Reservation(
                    user=user,
                    room_type=room_type,
                    check_in_date=check_in,
                    check_out_date=check_out,
                    number_of_guests=min(room_type.capacity, random.randint(1, room_type.capacity)),
                    number_of_rooms=1,
                    status=status,
                    payment_status=payment_status,
                    room_price=room_price,
                    tax_amount=tax_amount,
                    total_price=total_price,
                    currency='USD',
                    guest_first_name=user.first_name or random.choice(FIRST_NAMES),
                    guest_last_name=user.last_name or random.choice(LAST_NAMES),
                    guest_email=user.email,
                    guest_phone=f'+{random.randint(20, 99)} {random.randint(100, 999)} {random.randint(100, 999)} {random.randint(100, 999)}',
                    special_requests=random.choice(['', '', 'Late check-in requested.', 'Quiet room preferred.', 'Airport pickup requested.']),
                    payment_method=payment_method,
                    transaction_id=f'DEMO-RES-{index:07d}',
                    confirmed_at=timezone.now() - timedelta(days=random.randint(0, 180)) if status in {'confirmed', 'checked_in', 'checked_out'} else None,
                    cancelled_at=timezone.now() - timedelta(days=random.randint(0, 120)) if status == 'cancelled' else None,
                )
            )
            reserve_period(room_type, check_in, check_out)

        if len(reservations) < count:
            self.stdout.write(self.style.WARNING(f'Only created {len(reservations)} reservations after {attempts} attempts.'))

        Reservation.objects.bulk_create(reservations, batch_size=500)
        created = list(
            Reservation.objects.filter(transaction_id__startswith='DEMO-RES-')
            .select_related('user', 'room_type')
            .order_by('-id')[:len(reservations)]
        )
        created.reverse()

        for reservation in created:
            created_at = timezone.make_aware(
                timezone.datetime.combine(
                    reservation.check_in_date - timedelta(days=random.randint(1, 45)),
                    timezone.datetime.min.time(),
                )
            )
            reservation.created_at = created_at + timedelta(hours=random.randint(7, 21), minutes=random.randint(0, 59))
            reservation.updated_at = reservation.created_at + timedelta(hours=random.randint(1, 72))
        Reservation.objects.bulk_update(created, ['created_at', 'updated_at'], batch_size=500)
        return created

    def _create_payments(self, reservations, batch_size):
        payments = []
        for reservation in reservations:
            status = reservation.payment_status
            reference = f'DEMO-PAY-{uuid.uuid4().hex[:14].upper()}'
            payments.append(
                Payment(
                    reservation=reservation,
                    amount=reservation.total_price,
                    currency=reservation.currency,
                    payment_method=reservation.payment_method or random.choice(PaymentMethodChoices.values),
                    transaction_id=reference,
                    transaction_reference=reference,
                    status=status,
                    card_last_four=str(random.randint(1000, 9999)) if reservation.payment_method == PaymentMethodChoices.CARD else '',
                    card_brand='Visa' if reservation.payment_method == PaymentMethodChoices.CARD else '',
                )
            )

        Payment.objects.bulk_create(payments, batch_size=batch_size)
        created = list(Payment.objects.filter(transaction_reference__startswith='DEMO-PAY-').order_by('-id')[:len(payments)])
        created.reverse()
        for payment in created:
            payment.payment_date = payment.reservation.created_at + timedelta(hours=random.randint(1, 24))
        Payment.objects.bulk_update(created, ['payment_date'], batch_size=batch_size)
        return created

    def _create_reviews(self, users, hotels, count, batch_size):
        reviews = []
        used_pairs = set(Review.objects.filter(hotel__in=hotels).values_list('hotel_id', 'user_id'))
        completed_reservations = list(
            Reservation.objects.filter(
                room_type__hotel__in=hotels,
                status='checked_out',
            )
            .select_related('user', 'room_type__hotel')
        )
        if not completed_reservations:
            return []

        attempts = 0
        while len(reviews) < count and attempts < count * 5:
            attempts += 1
            reservation = random.choice(completed_reservations)
            pair = (reservation.room_type.hotel_id, reservation.user_id)
            if pair in used_pairs:
                continue
            used_pairs.add(pair)
            rating = random.choices([1, 2, 3, 4, 5], weights=[4, 8, 18, 40, 30])[0]
            reviews.append(
                Review(
                    user=reservation.user,
                    hotel=reservation.room_type.hotel,
                    reservation=reservation,
                    rating=rating,
                    title=f'Review from {reservation.user.first_name or reservation.user.username}',
                    comment=random.choice(REVIEW_COMMENTS),
                    created_at=reservation.check_out_date + timedelta(days=random.randint(1, 14)),
                )
            )
        if reviews:
            Review.objects.bulk_create(reviews, batch_size=batch_size)
        return reviews

    def _status_for_dates(self, check_in, check_out, today):
        if check_out < today:
            return random.choices(['checked_out', 'cancelled', 'no_show'], weights=[82, 12, 6])[0]
        if check_in <= today < check_out:
            return random.choices(['checked_in', 'confirmed', 'pending'], weights=[72, 20, 8])[0]
        return random.choices(['confirmed', 'pending', 'cancelled'], weights=[72, 20, 8])[0]

    def _payment_status_for_status(self, status):
        if status in {'confirmed', 'checked_in', 'checked_out'}:
            return random.choices(
                [PaymentStatusChoices.COMPLETED, PaymentStatusChoices.PENDING],
                weights=[88, 12],
            )[0]
        if status == 'cancelled':
            return random.choices(
                [PaymentStatusChoices.REFUNDED, PaymentStatusChoices.FAILED, PaymentStatusChoices.PENDING],
                weights=[45, 35, 20],
            )[0]
        if status == 'no_show':
            return random.choices(
                [PaymentStatusChoices.COMPLETED, PaymentStatusChoices.FAILED],
                weights=[55, 45],
            )[0]
        return PaymentStatusChoices.PENDING
