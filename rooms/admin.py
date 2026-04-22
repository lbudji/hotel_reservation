from django.contrib import admin

from .models import Room


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'location',
        'category',
        'rating',
        'price',
        'capacity',
        'is_available',
        'is_featured',
        'created_at',
    )
    list_filter = ('category', 'is_available', 'is_featured')
    search_fields = ('name', 'description', 'bed_type', 'bathroom', 'location')
    prepopulated_fields = {'slug': ('name',)}
