from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.template.defaultfilters import slugify
from django.urls import reverse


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
    def short_description(self):
        words = self.description.split()
        if len(words) <= 26:
            return self.description
        return ' '.join(words[:26]) + '...'
