import uuid
from decimal import Decimal

from django.contrib.auth.models import User
from django.db.models import IntegerField, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework import serializers

from accounts.models import UserProfile
from booking.models import (
    ACTIVE_RESERVATION_STATUSES,
    Payment,
    PaymentMethodChoices,
    PaymentStatusChoices,
    Reservation,
)
from hotel.models import Hotel, Review, RoomType
from rooms.models import Room


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = (
            'phone',
            'address',
            'city',
            'country',
            'preferred_language',
            'loyalty_points',
            'membership_level',
        )
        read_only_fields = ('loyalty_points', 'membership_level')


class UserSerializer(serializers.ModelSerializer):
    profile = UserProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = ('id', 'username', 'first_name', 'last_name', 'email', 'profile')
        read_only_fields = ('id', 'username')


class RoomTypeSerializer(serializers.ModelSerializer):
    hotel_name = serializers.CharField(source='hotel.name', read_only=True)
    image_url = serializers.CharField(read_only=True)
    average_rating = serializers.FloatField(read_only=True)

    class Meta:
        model = RoomType
        fields = (
            'id',
            'hotel',
            'hotel_name',
            'room_type',
            'description',
            'price_per_night',
            'currency',
            'capacity',
            'available_rooms',
            'has_ac',
            'has_tv',
            'has_minibar',
            'has_safe',
            'has_balcony',
            'is_smoking',
            'image_url',
            'average_rating',
        )


class HotelSerializer(serializers.ModelSerializer):
    average_rating = serializers.FloatField(read_only=True)
    image_url = serializers.CharField(read_only=True)
    gallery_urls = serializers.ListField(child=serializers.CharField(), read_only=True)
    room_types = RoomTypeSerializer(many=True, read_only=True)

    class Meta:
        model = Hotel
        fields = (
            'id',
            'name',
            'description',
            'address',
            'city',
            'country',
            'hotel_type',
            'stars',
            'phone',
            'email',
            'has_wifi',
            'has_parking',
            'has_restaurant',
            'has_pool',
            'has_gym',
            'has_spa',
            'allows_pets',
            'average_rating',
            'image_url',
            'gallery_urls',
            'room_types',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('created_at', 'updated_at')


class RoomSerializer(serializers.ModelSerializer):
    image_url = serializers.CharField(read_only=True)
    gallery_urls = serializers.ListField(child=serializers.CharField(), read_only=True)

    class Meta:
        model = Room
        fields = (
            'id',
            'name',
            'slug',
            'description',
            'short_description',
            'price',
            'location',
            'rating',
            'review_count',
            'capacity',
            'bed_type',
            'bathroom',
            'is_available',
            'category',
            'amenities',
            'is_featured',
            'image_url',
            'gallery_urls',
            'created_at',
        )
        read_only_fields = ('slug', 'short_description', 'created_at')


class ReservationSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    hotel = serializers.CharField(source='room_type.hotel.name', read_only=True)
    room_type_label = serializers.CharField(source='room_type.get_room_type_display', read_only=True)
    number_of_nights = serializers.IntegerField(read_only=True)

    class Meta:
        model = Reservation
        fields = (
            'id',
            'reservation_id',
            'user',
            'hotel',
            'room_type',
            'room_type_label',
            'check_in_date',
            'check_out_date',
            'number_of_nights',
            'number_of_guests',
            'number_of_rooms',
            'status',
            'payment_status',
            'room_price',
            'total_price',
            'tax_amount',
            'currency',
            'guest_first_name',
            'guest_last_name',
            'guest_email',
            'guest_phone',
            'special_requests',
            'payment_method',
            'transaction_id',
            'created_at',
            'updated_at',
            'confirmed_at',
            'cancelled_at',
        )
        read_only_fields = (
            'reservation_id',
            'user',
            'status',
            'payment_status',
            'room_price',
            'total_price',
            'tax_amount',
            'currency',
            'payment_method',
            'transaction_id',
            'created_at',
            'updated_at',
            'confirmed_at',
            'cancelled_at',
        )

    def validate(self, attrs):
        check_in = attrs.get('check_in_date', getattr(self.instance, 'check_in_date', None))
        check_out = attrs.get('check_out_date', getattr(self.instance, 'check_out_date', None))
        room_type = attrs.get('room_type', getattr(self.instance, 'room_type', None))
        requested_rooms = attrs.get('number_of_rooms', getattr(self.instance, 'number_of_rooms', 1))
        guests = attrs.get('number_of_guests', getattr(self.instance, 'number_of_guests', 1))

        if check_in and check_out and check_out <= check_in:
            raise serializers.ValidationError('Check-out date must be after check-in date.')
        if check_in and check_in < timezone.localdate():
            raise serializers.ValidationError('Check-in date cannot be in the past.')
        if room_type and guests and guests > room_type.capacity * requested_rooms:
            raise serializers.ValidationError('Guest count exceeds the selected room capacity.')
        if room_type and check_in and check_out:
            active = (
                Reservation.objects.filter(
                    room_type=room_type,
                    status__in=ACTIVE_RESERVATION_STATUSES,
                    check_in_date__lt=check_out,
                    check_out_date__gt=check_in,
                )
                .exclude(pk=getattr(self.instance, 'pk', None))
            )
            reserved = active.aggregate(
                total=Coalesce(Sum('number_of_rooms'), Value(0), output_field=IntegerField())
            )['total']
            if room_type.available_rooms - reserved < requested_rooms:
                raise serializers.ValidationError('Not enough rooms are available for these dates.')

        return attrs

    def create(self, validated_data):
        room_type = validated_data['room_type']
        nights = (validated_data['check_out_date'] - validated_data['check_in_date']).days
        room_count = validated_data.get('number_of_rooms', 1)
        subtotal = room_type.price_per_night * nights * room_count
        tax_amount = subtotal * Decimal('0.10')

        validated_data.update(
            {
                'user': self.context['request'].user,
                'room_price': room_type.price_per_night,
                'tax_amount': tax_amount,
                'total_price': subtotal + tax_amount,
                'currency': room_type.currency,
                'status': 'pending',
                'payment_status': PaymentStatusChoices.PENDING,
            }
        )
        reservation = Reservation(**validated_data)
        reservation.full_clean()
        reservation.save()
        return reservation


class PaymentSerializer(serializers.ModelSerializer):
    reservation_uuid = serializers.UUIDField(source='reservation.reservation_id', read_only=True)

    class Meta:
        model = Payment
        fields = (
            'id',
            'reservation',
            'reservation_uuid',
            'amount',
            'currency',
            'payment_method',
            'transaction_id',
            'transaction_reference',
            'payment_date',
            'status',
            'card_last_four',
            'card_brand',
        )
        read_only_fields = (
            'amount',
            'currency',
            'transaction_id',
            'transaction_reference',
            'payment_date',
            'card_last_four',
            'card_brand',
        )

    def validate_reservation(self, reservation):
        user = self.context['request'].user
        if not user.is_staff and reservation.user_id != user.id:
            raise serializers.ValidationError('You can only pay for your own reservations.')
        return reservation

    def create(self, validated_data):
        reservation = validated_data['reservation']
        payment_method = validated_data['payment_method']
        status = (
            PaymentStatusChoices.COMPLETED
            if payment_method == PaymentMethodChoices.CARD
            else validated_data.get('status', PaymentStatusChoices.PENDING)
        )
        reference = f"{payment_method.upper()}-{uuid.uuid4().hex[:12].upper()}"

        return Payment.objects.create(
            reservation=reservation,
            amount=reservation.total_price,
            currency=reservation.currency,
            payment_method=payment_method,
            status=status,
            transaction_id=reference,
            transaction_reference=reference,
        )


class ReviewSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    hotel_name = serializers.CharField(source='hotel.name', read_only=True)

    class Meta:
        model = Review
        fields = (
            'id',
            'user',
            'hotel',
            'hotel_name',
            'rating',
            'comment',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('user', 'created_at', 'updated_at')

    def validate(self, attrs):
        request = self.context['request']
        hotel = attrs.get('hotel', getattr(self.instance, 'hotel', None))
        if request.method == 'POST' and Review.objects.filter(hotel=hotel, user=request.user).exists():
            raise serializers.ValidationError('You have already reviewed this hotel.')
        return attrs
