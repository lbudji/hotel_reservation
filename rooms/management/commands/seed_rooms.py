from decimal import Decimal
from html import escape

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.template.defaultfilters import slugify

from rooms.models import Room


ROOM_SPECS = [
    {
        'name': 'Appartement Suite',
        'category': Room.CategoryChoices.LUXURY,
        'price': Decimal('320.00'),
        'location': 'Paris, France',
        'rating': Decimal('4.9'),
        'review_count': 28,
        'capacity': 2,
        'bed_type': 'Super king four-poster bed',
        'bathroom': 'Private ensuite with rainfall shower and two-person bath',
        'is_available': True,
        'is_featured': True,
        'amenities': [
            'Private sitting room',
            'Nespresso corner',
            'Mini fridge',
            'Organic linens',
            'Rainfall shower',
            'Two-person soaking bath',
        ],
        'description': (
            'Inspired by the grand upper-floor apartment from the reference property, this signature suite is designed '
            'for guests who want space, ceremony, and slow luxury. Sunlight pours across the room in the morning, the '
            'private lounge creates a true apartment feel, and the bathing room is built for unhurried evenings after '
            'a day in the city. It is a statement stay for couples seeking privacy, elegance, and a memorable sense of arrival.'
        ),
        'palette': ('#172554', '#4338ca', '#f59e0b'),
    },
    {
        'name': 'Miel Room',
        'category': Room.CategoryChoices.ROMANTIC,
        'price': Decimal('245.00'),
        'location': 'Montmartre, Paris',
        'rating': Decimal('4.8'),
        'review_count': 41,
        'capacity': 2,
        'bed_type': 'Queen canopy bed',
        'bathroom': 'Private hidden bathroom with rainfall shower',
        'is_available': True,
        'is_featured': True,
        'amenities': [
            'Park-facing lounge corner',
            'Rainfall shower',
            'Soft ambient lighting',
            'Coffee service',
            'Organic mattress',
            'Welcome treats',
        ],
        'description': (
            'Miel is our romantic hideaway, styled as a room that feels dipped in warm light from sunrise to dusk. '
            'A graceful seating nook faces the gardens, the queen canopy bed anchors the room with softness, and the '
            'hidden bathroom turns everyday rituals into part of the story. It is ideal for anniversaries, slow weekends, '
            'and couples who want comfort with a distinctly intimate mood.'
        ),
        'palette': ('#7c2d12', '#f97316', '#f9a8d4'),
    },
    {
        'name': 'Flora Suite',
        'category': Room.CategoryChoices.VINTAGE,
        'price': Decimal('390.00'),
        'location': 'Le Marais, Paris',
        'rating': Decimal('5.0'),
        'review_count': 17,
        'capacity': 4,
        'bed_type': 'Two double beds',
        'bathroom': 'Shared vintage bathroom with restored soaking tub',
        'is_available': True,
        'is_featured': True,
        'amenities': [
            'Connecting suite layout',
            'Restored heritage bathtub',
            'Vintage furniture',
            'Garden views',
            'Tea and coffee station',
            'Family-friendly setup',
        ],
        'description': (
            'Flora channels the soul of a vintage Paris apartment with floral textures, layered antiques, and a layout '
            'that works beautifully for friends or families traveling together. Two interconnected sleeping spaces create '
            'a sense of discovery, while the restored bathroom and decorative details give the suite a transportive, collected feel. '
            'It is a room with personality, nostalgia, and enough space to linger.'
        ),
        'palette': ('#14532d', '#16a34a', '#fbbf24'),
    },
    {
        'name': 'Opium Room',
        'category': Room.CategoryChoices.ROMANTIC,
        'price': Decimal('275.00'),
        'location': 'Saint-Germain, Paris',
        'rating': Decimal('4.9'),
        'review_count': 34,
        'capacity': 2,
        'bed_type': 'Premium double bed',
        'bathroom': 'Private bathroom with rainfall shower and freestanding Victorian bath',
        'is_available': True,
        'is_featured': True,
        'amenities': [
            'Freestanding bath',
            'Rainfall shower',
            'Moody ambient lighting',
            'Luxury bath ritual set',
            'Organic linens',
            'Evening turndown',
        ],
        'description': (
            'Opium is the most cinematic room in the collection: quiet, cocooning, and composed for slow romance. '
            'The sleeping area flows directly toward a luxurious bath scene, while the layered textures and jewel-toned palette '
            'give the room a soft theatricality. It suits guests who want their stay to feel immersive, sensual, and deeply restorative.'
        ),
        'palette': ('#312e81', '#7c3aed', '#fb7185'),
    },
    {
        'name': 'Etoile Studio',
        'category': Room.CategoryChoices.FAMILY,
        'price': Decimal('295.00'),
        'location': 'Canal Saint-Martin, Paris',
        'rating': Decimal('4.7'),
        'review_count': 22,
        'capacity': 4,
        'bed_type': 'Double bed plus day bed',
        'bathroom': 'Private bathroom with walk-in shower',
        'is_available': True,
        'is_featured': False,
        'amenities': [
            'Private balcony',
            'Kitchenette',
            'Tea and coffee setup',
            'Flexible sleeping layout',
            'Dining nook',
            'Balcony seating',
        ],
        'description': (
            'Etoile is a studio-style retreat designed for guests who want independence without losing the feel of a boutique hotel. '
            'The kitchenette and balcony make it easy to settle in, while the flexible bed configuration welcomes friends, small families, '
            'or longer stays. It pairs the practicality of a studio with the atmosphere of a design-led hideaway.'
        ),
        'palette': ('#0f766e', '#06b6d4', '#93c5fd'),
    },
]


def _wrap_lines(text, max_chars):
    words = text.split()
    lines = []
    current = []

    for word in words:
        candidate = ' '.join(current + [word])
        if len(candidate) <= max_chars:
            current.append(word)
            continue
        if current:
            lines.append(' '.join(current))
        current = [word]

    if current:
        lines.append(' '.join(current))
    return lines


def _build_svg(spec):
    start, middle, accent = spec['palette']
    title_lines = _wrap_lines(spec['name'], 20)
    detail_lines = _wrap_lines(spec['description'], 54)[:4]
    amenity_line = '  |  '.join(spec['amenities'][:3])

    title_markup = ''.join(
        f'<text x="96" y="{260 + (index * 68)}" fill="#f8fafc" font-size="58" font-family="Inter, Arial, sans-serif" font-weight="800">{escape(line)}</text>'
        for index, line in enumerate(title_lines)
    )
    detail_markup = ''.join(
        f'<text x="96" y="{460 + (index * 34)}" fill="rgba(248,250,252,0.78)" font-size="24" font-family="Inter, Arial, sans-serif">{escape(line)}</text>'
        for index, line in enumerate(detail_lines)
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1080" viewBox="0 0 1600 1080" fill="none">
<defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1600" y2="1080" gradientUnits="userSpaceOnUse">
        <stop stop-color="{start}"/>
        <stop offset="0.55" stop-color="{middle}"/>
        <stop offset="1" stop-color="{accent}"/>
    </linearGradient>
    <radialGradient id="glow" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(1220 250) rotate(104.2) scale(620 720)">
        <stop stop-color="white" stop-opacity="0.3"/>
        <stop offset="1" stop-color="white" stop-opacity="0"/>
    </radialGradient>
</defs>
<rect width="1600" height="1080" rx="44" fill="url(#bg)"/>
<rect x="58" y="58" width="1484" height="964" rx="34" fill="rgba(255,255,255,0.06)" stroke="rgba(255,255,255,0.18)"/>
<circle cx="1290" cy="220" r="290" fill="url(#glow)"/>
<circle cx="1350" cy="860" r="220" fill="rgba(255,255,255,0.08)"/>
<rect x="96" y="112" rx="999" ry="999" width="158" height="42" fill="rgba(255,255,255,0.12)"/>
<text x="126" y="139" fill="#f8fafc" font-size="18" font-family="Inter, Arial, sans-serif" font-weight="700" letter-spacing="2">{escape(spec['category'].upper())}</text>
{title_markup}
{detail_markup}
<rect x="96" y="720" rx="24" ry="24" width="640" height="150" fill="rgba(255,255,255,0.1)" stroke="rgba(255,255,255,0.15)"/>
<text x="128" y="775" fill="#f8fafc" font-size="28" font-family="Inter, Arial, sans-serif" font-weight="700">{escape(spec['bed_type'])}</text>
<text x="128" y="817" fill="rgba(248,250,252,0.78)" font-size="22" font-family="Inter, Arial, sans-serif">{escape(spec['bathroom'])}</text>
<text x="128" y="850" fill="rgba(248,250,252,0.62)" font-size="18" font-family="Inter, Arial, sans-serif">{escape(amenity_line)}</text>
<text x="1290" y="900" text-anchor="end" fill="#f8fafc" font-size="96" font-family="Inter, Arial, sans-serif" font-weight="800">${spec['price']}</text>
<text x="1290" y="938" text-anchor="end" fill="rgba(248,250,252,0.72)" font-size="28" font-family="Inter, Arial, sans-serif">per night</text>
</svg>"""


class Command(BaseCommand):
    help = 'Seed the hotel with design-led room inventory inspired by La Belle style accommodations.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--refresh-images',
            action='store_true',
            help='Rebuild the generated SVG key art for each room.',
        )

    def handle(self, *args, **options):
        refresh_images = options['refresh_images']
        created_count = 0
        updated_count = 0

        for spec in ROOM_SPECS:
            room, created = Room.objects.update_or_create(
                slug=slugify(spec['name']),
                defaults={
                    'name': spec['name'],
                    'description': spec['description'],
                    'price': spec['price'],
                    'location': spec['location'],
                    'rating': spec['rating'],
                    'review_count': spec['review_count'],
                    'capacity': spec['capacity'],
                    'bed_type': spec['bed_type'],
                    'bathroom': spec['bathroom'],
                    'is_available': spec['is_available'],
                    'category': spec['category'],
                    'amenities': spec['amenities'],
                    'is_featured': spec['is_featured'],
                },
            )

            if created:
                created_count += 1
            else:
                updated_count += 1

            if refresh_images or not room.image:
                filename = f"{room.slug}.svg"
                svg = _build_svg(spec)
                room.image.save(filename, ContentFile(svg.encode('utf-8')), save=False)
                room.save(update_fields=['image'])

        self.stdout.write(
            self.style.SUCCESS(
                f'Seeded rooms successfully. Created: {created_count}, updated: {updated_count}.'
            )
        )
