from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator


# =========================
# AMENITIES
# =========================
class Amenity(models.Model):
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name


# =========================
# HOTEL / PROPERTY
# =========================
class Hotel(models.Model):
    HOTEL_TYPES = [
        ('hotel', 'Hotel'),
        ('apartment', 'Apartment'),
        ('villa', 'Villa'),
        ('resort', 'Resort'),
    ]

    name = models.CharField(max_length=200)
    description = models.TextField()
    address = models.TextField()
    city = models.CharField(max_length=100)
    country = models.CharField(max_length=100)

    hotel_type = models.CharField(max_length=20, choices=HOTEL_TYPES)
    stars = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)], default=3)

    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="hotels")

    amenities = models.ManyToManyField(Amenity, blank=True)

    main_image = models.ImageField(upload_to='hotels/main/', null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    @property
    def average_rating(self):
        reviews = Review.objects.filter(room__hotel=self)
        if reviews.exists():
            return round(sum(r.rating for r in reviews) / reviews.count(), 1)
        return 0


# =========================
# ROOM TYPE (CORE LOGIC)
# =========================
class RoomType(models.Model):
    ROOM_TYPES = [
        ('standard', 'Standard'),
        ('deluxe', 'Deluxe'),
        ('suite', 'Suite'),
        ('family', 'Family'),
    ]

    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name='room_types')

    name = models.CharField(max_length=100)  # Example: "Deluxe Sea View"
    room_type = models.CharField(max_length=20, choices=ROOM_TYPES)

    description = models.TextField()

    price_per_night = models.DecimalField(max_digits=10, decimal_places=2)
    capacity = models.PositiveIntegerField()

    amenities = models.ManyToManyField(Amenity, blank=True)

    available_rooms = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.hotel.name} - {self.name}"

    @property
    def is_available(self):
        return self.available_rooms > 0

    @property
    def average_rating(self):
        reviews = self.reviews.all()
        if reviews.exists():
            return round(sum(r.rating for r in reviews) / reviews.count(), 1)
        return 0


# =========================
# ROOM IMAGES
# =========================
class RoomImage(models.Model):
    room = models.ForeignKey(RoomType, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='rooms/')
    is_primary = models.BooleanField(default=False)

    def __str__(self):
        return f"Image for {self.room.name}"


# =========================
# HOTEL IMAGES
# =========================
class HotelImage(models.Model):
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='hotels/')

    def __str__(self):
        return f"Image for {self.hotel.name}"


# =========================
# REVIEWS (IMPORTANT)
# =========================
class Review(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    room = models.ForeignKey("RoomType", on_delete=models.CASCADE, related_name="reviews")

    rating = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.rating}⭐ by {self.user}"


# =========================
# BOOKINGS (CORE BUSINESS)
# =========================
class Booking(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="bookings")
    room = models.ForeignKey(RoomType, on_delete=models.CASCADE, related_name="bookings")

    check_in = models.DateField()
    check_out = models.DateField()

    guests = models.PositiveIntegerField()

    total_price = models.DecimalField(max_digits=10, decimal_places=2)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user} - {self.room.name}"

    def duration(self):
        return (self.check_out - self.check_in).days


# =========================
# FAVORITES (AIRBNB STYLE)
# =========================
class Favorite(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    room = models.ForeignKey(RoomType, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('user', 'room')

    def __str__(self):
        return f"{self.user}  {self.room}"