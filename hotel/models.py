from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.conf import settings
from django.db import models


HOTEL_FALLBACK_IMAGES = [
    'https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=1400&q=85',
    'https://images.unsplash.com/photo-1551882547-ff40c63fe5fa?auto=format&fit=crop&w=1400&q=85',
    'https://images.unsplash.com/photo-1542314831-068cd1dbfeeb?auto=format&fit=crop&w=1400&q=85',
    'https://images.unsplash.com/photo-1578683010236-d716f9a3f461?auto=format&fit=crop&w=1400&q=85',
]

ROOM_TYPE_FALLBACK_IMAGES = {
    'single': 'https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=1400&q=85',
    'double': 'https://images.unsplash.com/photo-1611892440504-42a792e24d32?auto=format&fit=crop&w=1400&q=85',
    'twin': 'https://images.unsplash.com/photo-1598928636135-d146006ff4be?auto=format&fit=crop&w=1400&q=85',
    'suite': 'https://images.unsplash.com/photo-1595576508898-0ad5c879a061?auto=format&fit=crop&w=1400&q=85',
    'deluxe': 'https://images.unsplash.com/photo-1618773928121-c32242e63f39?auto=format&fit=crop&w=1400&q=85',
    'family': 'https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=1400&q=85',
}


def _imagefield_url(image_field):
    if not image_field:
        return ''
    try:
        return image_field.url
    except ValueError:
        return ''


class Hotel(models.Model):
    HOTEL_TYPES = [
        ('budget', 'Budget'),
        ('standard', 'Standard'),
        ('luxury', 'Luxury'),
        ('resort', 'Resort'),
    ]

    name = models.CharField(max_length=200)
    description = models.TextField()
    address = models.TextField()
    city = models.CharField(max_length=100)
    country = models.CharField(max_length=100)
    hotel_type = models.CharField(max_length=20, choices=HOTEL_TYPES, default='standard')
    stars = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)], default=3)
    main_image = models.ImageField(upload_to='hotels/main/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    phone = models.CharField(max_length=20)
    email = models.EmailField()
    has_wifi = models.BooleanField(default=True)
    has_parking = models.BooleanField(default=False)
    has_restaurant = models.BooleanField(default=False)
    has_pool = models.BooleanField(default=False)
    has_gym = models.BooleanField(default=False)
    has_spa = models.BooleanField(default=False)
    allows_pets = models.BooleanField(default=False)

    class Meta:
        ordering = ['-stars', 'name']

    def __str__(self):
        return self.name

    @property
    def image_url(self):
        return _imagefield_url(self.main_image) or getattr(settings, 'DEFAULT_HOTEL_IMAGE_URL', HOTEL_FALLBACK_IMAGES[0])

    @property
    def gallery_urls(self):
        urls = [_imagefield_url(image.image) for image in self.gallery.all()]
        urls = [url for url in urls if url]
        if self.image_url not in urls:
            urls.insert(0, self.image_url)
        for fallback in HOTEL_FALLBACK_IMAGES:
            if len(urls) >= 4:
                break
            if fallback not in urls:
                urls.append(fallback)
        return urls[:4]

    @property
    def average_rating(self):
        reviews = self.reviews.all()
        if not reviews.exists():
            return 0
        return round(sum(review.rating for review in reviews) / reviews.count(), 1)


class RoomType(models.Model):
    class CurrencyChoices(models.TextChoices):
        USD = 'USD', 'US Dollar'
        CDF = 'CDF', 'Congolese Franc'

    ROOM_TYPES = [
        ('single', 'Single Room'),
        ('double', 'Double Room'),
        ('twin', 'Twin Room'),
        ('suite', 'Suite'),
        ('deluxe', 'Deluxe Room'),
        ('family', 'Family Room'),
    ]

    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name='room_types')
    room_type = models.CharField(max_length=20, choices=ROOM_TYPES)
    description = models.TextField()
    price_per_night = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(
        max_length=3,
        choices=CurrencyChoices.choices,
        default=CurrencyChoices.USD,
    )
    capacity = models.IntegerField(default=2)
    available_rooms = models.IntegerField(default=1)
    has_ac = models.BooleanField(default=True)
    has_tv = models.BooleanField(default=True)
    has_minibar = models.BooleanField(default=False)
    has_safe = models.BooleanField(default=False)
    has_balcony = models.BooleanField(default=False)
    is_smoking = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.hotel.name} - {self.get_room_type_display()}"

    @property
    def is_available(self):
        return self.available_rooms > 0

    @property
    def average_rating(self):
        if not self.hotel_id:
            return 0
        return self.hotel.average_rating

    @property
    def image_url(self):
        primary = self.images.filter(is_primary=True).first() or self.images.first()
        if primary:
            url = _imagefield_url(primary.image)
            if url:
                return url
        return ROOM_TYPE_FALLBACK_IMAGES.get(self.room_type, self.hotel.image_url)


class RoomImage(models.Model):
    room_type = models.ForeignKey(RoomType, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='rooms/')
    caption = models.CharField(max_length=200, blank=True)
    is_primary = models.BooleanField(default=False)

    def __str__(self):
        return f"Image for {self.room_type}"


class HotelImage(models.Model):
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name='gallery')
    image = models.ImageField(upload_to='hotels/gallery/')
    caption = models.CharField(max_length=200, blank=True)

    def __str__(self):
        return f"Image for {self.hotel}"


class Review(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name='reviews')
    rating = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ('hotel', 'user')

    def __str__(self):
        return f"{self.rating} stars by {self.user}"
