from django.contrib import admin
from .models import CheckoutIntent, Reservation, Payment

@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ['reservation_id', 'user', 'room_type', 'check_in_date', 'check_out_date', 'status', 'total_price']
    list_filter = ['status', 'payment_status', 'check_in_date']
    search_fields = ['reservation_id', 'user__username', 'guest_email']
    readonly_fields = ['created_at', 'updated_at']

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['transaction_id', 'reservation', 'amount', 'payment_method', 'payment_date']
    list_filter = ['payment_method', 'status']
    search_fields = ['transaction_id', 'reservation__reservation_id']


@admin.register(CheckoutIntent)
class CheckoutIntentAdmin(admin.ModelAdmin):
    list_display = ['room', 'guest_full_name', 'check_in_date', 'check_out_date', 'guests', 'total', 'status']
    list_filter = ['status', 'check_in_date']
    search_fields = ['room__name', 'guest_full_name', 'guest_email']
