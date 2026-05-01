from decimal import Decimal

from django.core.management.base import BaseCommand

from hotel.models import Hotel, RoomType


HOTELS = [
    {
        'name': 'Grand Kin Plaza',
        'city': 'Kinshasa',
        'country': 'DRC',
        'address': 'Avenue des Hotels, Gombe',
        'hotel_type': 'luxury',
        'stars': 5,
        'phone': '+243 900 100 200',
        'email': 'stay@grandkin.example',
        'description': 'A polished city hotel for business travel, diplomatic stays, and premium weekend escapes.',
        'amenities': {
            'has_wifi': True,
            'has_parking': True,
            'has_restaurant': True,
            'has_pool': True,
            'has_gym': True,
            'has_spa': True,
        },
        'rooms': [
            ('deluxe', 'Deluxe business room with skyline views, premium desk setup, and rain shower.', Decimal('210.00'), 2, 8),
            ('suite', 'Executive suite with lounge area, minibar, and concierge-ready workspace.', Decimal('390.00'), 3, 4),
        ],
    },
    {
        'name': 'Lakefront Goma Resort',
        'city': 'Goma',
        'country': 'DRC',
        'address': 'Lac Kivu Boulevard',
        'hotel_type': 'resort',
        'stars': 4,
        'phone': '+243 900 300 400',
        'email': 'hello@lakefrontgoma.example',
        'description': 'Bright lakeside rooms, calm outdoor spaces, and easy access to adventure travel routes.',
        'amenities': {
            'has_wifi': True,
            'has_parking': True,
            'has_restaurant': True,
            'has_pool': True,
            'has_gym': False,
            'has_spa': True,
        },
        'rooms': [
            ('double', 'Lake-view double room with balcony, breakfast nook, and soft neutral finishes.', Decimal('160.00'), 2, 10),
            ('family', 'Family room with flexible sleeping layout and direct access to garden paths.', Decimal('240.00'), 4, 5),
        ],
    },
    {
        'name': 'Lubumbashi Business Hotel',
        'city': 'Lubumbashi',
        'country': 'DRC',
        'address': 'Route du Cuivre 18',
        'hotel_type': 'standard',
        'stars': 4,
        'phone': '+243 900 500 600',
        'email': 'reservations@lubumbashi-business.example',
        'description': 'A quiet, efficient business hotel with meeting-friendly rooms and reliable service.',
        'amenities': {
            'has_wifi': True,
            'has_parking': True,
            'has_restaurant': True,
            'has_pool': False,
            'has_gym': True,
            'has_spa': False,
        },
        'rooms': [
            ('single', 'Compact business room with ergonomic desk and fast WiFi.', Decimal('95.00'), 1, 12),
            ('twin', 'Twin room for colleagues or friends with two full beds and a bright bathroom.', Decimal('135.00'), 2, 7),
        ],
    },
]


class Command(BaseCommand):
    help = 'Seed production-style hotel and room type data that uses the image fallback system.'

    def handle(self, *args, **options):
        created_hotels = 0
        created_rooms = 0

        for spec in HOTELS:
            amenities = spec['amenities']
            hotel, created = Hotel.objects.update_or_create(
                name=spec['name'],
                defaults={
                    'description': spec['description'],
                    'address': spec['address'],
                    'city': spec['city'],
                    'country': spec['country'],
                    'hotel_type': spec['hotel_type'],
                    'stars': spec['stars'],
                    'phone': spec['phone'],
                    'email': spec['email'],
                    **amenities,
                },
            )
            if created:
                created_hotels += 1

            for room_type, description, price, capacity, available_rooms in spec['rooms']:
                _, room_created = RoomType.objects.update_or_create(
                    hotel=hotel,
                    room_type=room_type,
                    defaults={
                        'description': description,
                        'price_per_night': price,
                        'currency': 'USD',
                        'capacity': capacity,
                        'available_rooms': available_rooms,
                        'has_ac': True,
                        'has_tv': True,
                        'has_minibar': room_type in {'deluxe', 'suite'},
                        'has_safe': room_type in {'deluxe', 'suite'},
                        'has_balcony': room_type in {'suite', 'double', 'family'},
                    },
                )
                if room_created:
                    created_rooms += 1

        self.stdout.write(self.style.SUCCESS(f'Seeded hotels. Created hotels: {created_hotels}, room types: {created_rooms}.'))
