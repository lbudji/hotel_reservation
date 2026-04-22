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
    list_display = ['name', 'city', 'country', 'stars', 'hotel_type']
    list_filter = ['stars', 'hotel_type', 'city']
    search_fields = ['name', 'city', 'country']
    inlines = [RoomTypeInline, HotelImageInline]

@admin.register(RoomType)
class RoomTypeAdmin(admin.ModelAdmin):
    list_display = ['hotel', 'room_type', 'price_per_night', 'capacity', 'available_rooms']
    list_filter = ['room_type', 'has_ac', 'has_tv']
    search_fields = ['hotel__name']
    inlines = [RoomImageInline]

@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ['hotel', 'user', 'rating', 'created_at']
    list_filter = ['rating', 'created_at']
    search_fields = ['hotel__name', 'user__username']
