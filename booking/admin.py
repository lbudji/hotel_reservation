from django.contrib import admin
from django.utils import timezone

from .models import CheckoutIntent, Reservation, Payment


@admin.action(description='Mark selected reservations as confirmed')
def mark_confirmed(modeladmin, request, queryset):
    queryset.update(status='confirmed', confirmed_at=timezone.now())


@admin.action(description='Mark selected reservations as cancelled')
def mark_cancelled(modeladmin, request, queryset):
    queryset.update(status='cancelled', cancelled_at=timezone.now())


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = [
        'reservation_id',
        'user',
        'room_type',
        'hotel_city',
        'check_in_date',
        'check_out_date',
        'status',
        'payment_status',
        'total_price',
    ]
    list_editable = ['status', 'payment_status']
    list_filter = ['status', 'payment_status', 'check_in_date', 'room_type__hotel__city', 'room_type__hotel']
    search_fields = ['reservation_id', 'user__username', 'guest_email', 'guest_first_name', 'guest_last_name', 'room_type__hotel__name']
    readonly_fields = ['created_at', 'updated_at', 'reservation_id', 'confirmed_at', 'cancelled_at']
    date_hierarchy = 'check_in_date'
    actions = [mark_confirmed, mark_cancelled]

    @admin.display(description='City', ordering='room_type__hotel__city')
    def hotel_city(self, obj):
        return obj.room_type.hotel.city

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['transaction_reference', 'reservation', 'amount', 'currency', 'payment_method', 'status', 'payment_date']
    list_editable = ['status']
    list_filter = ['payment_method', 'status', 'currency', 'payment_date']
    search_fields = ['transaction_id', 'transaction_reference', 'reservation__reservation_id', 'reservation__guest_email']
    readonly_fields = ['payment_date']
    date_hierarchy = 'payment_date'


@admin.register(CheckoutIntent)
class CheckoutIntentAdmin(admin.ModelAdmin):
    list_display = ['room', 'guest_full_name', 'check_in_date', 'check_out_date', 'guests', 'total', 'payment_method', 'payment_status', 'status']
    list_editable = ['payment_status', 'status']
    list_filter = ['status', 'payment_status', 'payment_method', 'check_in_date']
    search_fields = ['room__name', 'guest_full_name', 'guest_email', 'transaction_id']
    date_hierarchy = 'check_in_date'
