import uuid

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from hotel.models import RoomType
from rooms.models import Room


ACTIVE_RESERVATION_STATUSES = ('confirmed', 'checked_in')


class CurrencyChoices(models.TextChoices):
    USD = 'USD', 'US Dollar'
    CDF = 'CDF', 'Congolese Franc'
    EUR = 'EUR', 'Euro'


class PaymentMethodChoices(models.TextChoices):
    AIRTEL_MONEY = 'airtel_money', 'Airtel Money'
    ORANGE_MONEY = 'orange_money', 'Orange Money'
    MPESA = 'mpesa', 'M-Pesa'
    CARD = 'card', 'Bank Card'
    CASH = 'cash', 'Cash Payment'


class PaymentStatusChoices(models.TextChoices):
    PENDING = 'pending', 'Pending'
    COMPLETED = 'completed', 'Completed'
    FAILED = 'failed', 'Failed'
    REFUNDED = 'refunded', 'Refunded'


class ReservationQuerySet(models.QuerySet):
    def active(self):
        return self.filter(status__in=ACTIVE_RESERVATION_STATUSES)

    def overlapping(self, check_in_date, check_out_date):
        # Canonical overlap rule:
        # existing.check_in < requested.check_out and existing.check_out > requested.check_in
        return self.filter(
            Q(check_in_date__lt=check_out_date) &
            Q(check_out_date__gt=check_in_date)
        )

class Reservation(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled'),
        ('checked_in', 'Checked In'),
        ('checked_out', 'Checked Out'),
        ('no_show', 'No Show'),
    ]
    
    PAYMENT_STATUS_CHOICES = PaymentStatusChoices.choices
    
    reservation_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reservations')
    room_type = models.ForeignKey(RoomType, on_delete=models.CASCADE, related_name='reservations')
    check_in_date = models.DateField()
    check_out_date = models.DateField()
    number_of_guests = models.IntegerField(default=1)
    number_of_rooms = models.IntegerField(default=1)
    
    # Status
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default=PaymentStatusChoices.PENDING,
    )
    
    # Pricing
    room_price = models.DecimalField(max_digits=10, decimal_places=2)
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    currency = models.CharField(
        max_length=3,
        choices=CurrencyChoices.choices,
        default=CurrencyChoices.USD,
    )
    
    # Guest Information
    guest_first_name = models.CharField(max_length=100)
    guest_last_name = models.CharField(max_length=100)
    guest_email = models.EmailField()
    guest_phone = models.CharField(max_length=20)
    special_requests = models.TextField(blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    
    # Payment
    payment_method = models.CharField(max_length=30, choices=PaymentMethodChoices.choices, blank=True)
    transaction_id = models.CharField(max_length=200, blank=True, null=True)

    objects = ReservationQuerySet.as_manager()
    
    def __str__(self):
        return f"Reservation {self.reservation_id} - {self.user.username}"
    
    @property
    def number_of_nights(self):
        return (self.check_out_date - self.check_in_date).days
    
    @property
    def is_active(self):
        return self.status in ['confirmed', 'checked_in']
    
    @property
    def can_cancel(self):
        return self.status in ['pending', 'confirmed']

    def clean(self):
        # Business validation kept at model level so it is enforced from forms, admin and services.
        if self.check_in_date and self.check_out_date and self.check_out_date <= self.check_in_date:
            raise ValidationError("Check-out date must be after check-in date.")

        if self.check_in_date and self.check_in_date < timezone.localdate():
            raise ValidationError("Check-in date cannot be in the past.")
    
    class Meta:
        ordering = ['-created_at']

class Payment(models.Model):
    StatusChoices = PaymentStatusChoices
    PAYMENT_METHODS = PaymentMethodChoices.choices
    
    reservation = models.ForeignKey(Reservation, on_delete=models.CASCADE, related_name='payments')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(
        max_length=3,
        choices=CurrencyChoices.choices,
        default=CurrencyChoices.USD,
    )
    payment_method = models.CharField(max_length=30, choices=PAYMENT_METHODS)
    transaction_id = models.CharField(max_length=200, unique=True)
    transaction_reference = models.CharField(max_length=120, unique=True, db_index=True)
    payment_date = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=20,
        choices=StatusChoices.choices,
            default=PaymentStatusChoices.PENDING,
    )
    
    # Card details (in real app, this should be encrypted)
    card_last_four = models.CharField(max_length=4, blank=True)
    card_brand = models.CharField(max_length=50, blank=True)
    
    def __str__(self):
        return f"Payment {self.transaction_id} - ${self.amount}"
    
    class Meta:
        ordering = ['-payment_date']


class CheckoutIntent(models.Model):
    class StatusChoices(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        CONFIRMED = 'confirmed', 'Confirmed'
        CANCELLED = 'cancelled', 'Cancelled'

    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name='checkout_intents')
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='checkout_intents',
    )
    check_in_date = models.DateField()
    check_out_date = models.DateField()
    guests = models.PositiveIntegerField(default=1)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    service_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(
        max_length=3,
        choices=CurrencyChoices.choices,
        default=CurrencyChoices.USD,
    )
    guest_full_name = models.CharField(max_length=150)
    guest_email = models.EmailField()
    notes = models.TextField(blank=True)
    payment_method = models.CharField(max_length=30, choices=PaymentMethodChoices.choices, blank=True)
    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatusChoices.choices,
        default=PaymentStatusChoices.PENDING,
    )
    transaction_id = models.CharField(max_length=200, blank=True, null=True)
    mobile_money_phone = models.CharField(max_length=30, blank=True)
    card_last_four = models.CharField(max_length=4, blank=True)
    status = models.CharField(
        max_length=20,
        choices=StatusChoices.choices,
        default=StatusChoices.DRAFT,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.room.name} checkout for {self.guest_full_name}"
