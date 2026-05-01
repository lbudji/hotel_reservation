from django.core.validators import MaxValueValidator, MinValueValidator
from django.conf import settings
from django.db import models
from django.template.defaultfilters import slugify
from django.urls import reverse


ROOM_FALLBACK_IMAGES = {
    'appartement-suite': [
        'https://images.unsplash.com/photo-1618221195710-dd6b41faaea6?auto=format&fit=crop&w=1400&q=85',
        'https://images.unsplash.com/photo-1600607687920-4e2a09cf159d?auto=format&fit=crop&w=1400&q=85',
        'https://images.unsplash.com/photo-1600566753190-17f0baa2a6c3?auto=format&fit=crop&w=1400&q=85',
    ],
    'miel-room': [
        'https://images.unsplash.com/photo-1611892440504-42a792e24d32?auto=format&fit=crop&w=1400&q=85',
        'https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=1400&q=85',
        'https://images.unsplash.com/photo-1595526114035-0d45ed16cfbf?auto=format&fit=crop&w=1400&q=85',
    ],
    'flora-suite': [
        'https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=1400&q=85',
        'https://images.unsplash.com/photo-1566665797739-1674de7a421a?auto=format&fit=crop&w=1400&q=85',
        'https://images.unsplash.com/photo-1598928636135-d146006ff4be?auto=format&fit=crop&w=1400&q=85',
    ],
    'opium-room': [
        'https://images.unsplash.com/photo-1595576508898-0ad5c879a061?auto=format&fit=crop&w=1400&q=85',
        'https://images.unsplash.com/photo-1618773928121-c32242e63f39?auto=format&fit=crop&w=1400&q=85',
        'https://images.unsplash.com/photo-1596394516093-501ba68a0ba6?auto=format&fit=crop&w=1400&q=85',
    ],
    'etoile-studio': [
        'https://images.unsplash.com/photo-1578683010236-d716f9a3f461?auto=format&fit=crop&w=1400&q=85',
        'https://images.unsplash.com/photo-1560185007-cde436f6a4d0?auto=format&fit=crop&w=1400&q=85',
        'https://images.unsplash.com/photo-1560448204-e02f11c3d0e2?auto=format&fit=crop&w=1400&q=85',
    ],
}

CATEGORY_FALLBACK_IMAGES = {
    'luxury': 'https://images.unsplash.com/photo-1618221195710-dd6b41faaea6?auto=format&fit=crop&w=1400&q=85',
    'romantic': 'https://images.unsplash.com/photo-1611892440504-42a792e24d32?auto=format&fit=crop&w=1400&q=85',
    'vintage': 'https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=1400&q=85',
    'family': 'https://images.unsplash.com/photo-1578683010236-d716f9a3f461?auto=format&fit=crop&w=1400&q=85',
}


def _usable_image_url(image_field):
    if not image_field:
        return ''
    name = getattr(image_field, 'name', '')
    if name.lower().endswith('.svg'):
        return ''
    try:
        return image_field.url
    except ValueError:
        return ''


class RoomQuerySet(models.QuerySet):
    def available(self):
        return self.filter(is_available=True)

    def featured(self):
        return self.filter(is_featured=True)


class Room(models.Model):
    class CategoryChoices(models.TextChoices):
        LUXURY = 'luxury', 'Luxury'
        ROMANTIC = 'romantic', 'Romantic'
        VINTAGE = 'vintage', 'Vintage'
        FAMILY = 'family', 'Family'

    name = models.CharField(max_length=140)
    slug = models.SlugField(unique=True, max_length=160, blank=True)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    location = models.CharField(max_length=120, default='Paris, France')
    rating = models.DecimalField(
        max_digits=2,
        decimal_places=1,
        default=4.8,
        validators=[MinValueValidator(0), MaxValueValidator(5)],
    )
    review_count = models.PositiveIntegerField(default=0)
    capacity = models.PositiveIntegerField()
    bed_type = models.CharField(max_length=120)
    bathroom = models.CharField(max_length=120)
    is_available = models.BooleanField(default=True)
    image = models.ImageField(upload_to='rooms/')
    category = models.CharField(
        max_length=20,
        choices=CategoryChoices.choices,
        default=CategoryChoices.LUXURY,
    )
    amenities = models.JSONField(default=list, blank=True)
    is_featured = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = RoomQuerySet.as_manager()

    class Meta:
        ordering = ('-is_featured', '-rating', 'price', 'name')

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1
            while Room.objects.exclude(pk=self.pk).filter(slug=slug).exists():
                counter += 1
                slug = f'{base_slug}-{counter}'
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('room_detail', kwargs={'slug': self.slug})

    @property
    def image_url(self):
        return (
            _usable_image_url(self.image)
            or ROOM_FALLBACK_IMAGES.get(self.slug, [None])[0]
            or CATEGORY_FALLBACK_IMAGES.get(self.category)
            or getattr(settings, 'DEFAULT_ROOM_IMAGE_URL', '')
        )

    @property
    def gallery_urls(self):
        urls = list(ROOM_FALLBACK_IMAGES.get(self.slug, []))
        current = _usable_image_url(self.image)
        if current and current not in urls:
            urls.insert(0, current)
        if not urls:
            urls = [self.image_url]
        return urls[:3]

    @property
    def short_description(self):
        words = self.description.split()
        if len(words) <= 26:
            return self.description
        return ' '.join(words[:26]) + '...'
