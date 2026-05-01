from django.contrib import admin
from .models import Hotel, RoomType, RoomImage, HotelImage, Review

class RoomImageInline(admin.TabularInline):
    model = RoomImage
    extra = 1

class HotelImageInline(admin.TabularInline):
    model = HotelImage
    extra = 1

class RoomTypeInline(admin.TabularInline):
    model = RoomType
    extra = 1

@admin.register(Hotel)
class HotelAdmin(admin.ModelAdmin):
    list_display = ['name', 'city', 'country', 'stars', 'hotel_type', 'phone', 'email']
    list_editable = ['stars', 'hotel_type']
    list_filter = ['stars', 'hotel_type', 'city', 'country', 'has_wifi', 'has_pool', 'has_spa']
    search_fields = ['name', 'city', 'country', 'phone', 'email']
    inlines = [RoomTypeInline, HotelImageInline]
    date_hierarchy = 'created_at'

@admin.register(RoomType)
class RoomTypeAdmin(admin.ModelAdmin):
    list_display = ['hotel', 'room_type', 'price_per_night', 'currency', 'capacity', 'available_rooms']
    list_editable = ['price_per_night', 'available_rooms']
    list_filter = ['room_type', 'currency', 'has_ac', 'has_tv', 'has_balcony', 'hotel__city']
    search_fields = ['hotel__name', 'hotel__city', 'description']
    inlines = [RoomImageInline]

@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['hotel', 'user', 'rating', 'created_at']
    list_filter = ['rating', 'created_at']
    search_fields = ['hotel__name', 'user__username', 'comment']
