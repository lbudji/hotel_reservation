from django.contrib.auth.models import User
from decimal import Decimal

from django.db.models import Count, DecimalField, Sum, Value
from django.db.models.functions import Coalesce
from django_filters import rest_framework as filters
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.models import UserProfile
from booking.models import Payment, Reservation
from hotel.models import Hotel, Review, RoomType
from rooms.models import Room

from .permissions import IsOwnerOrStaff, IsStaffOrReadOnly
from .serializers import (
    HotelSerializer,
    PaymentSerializer,
    ReservationSerializer,
    ReviewSerializer,
    RoomSerializer,
    RoomTypeSerializer,
    UserProfileSerializer,
    UserSerializer,
)


class HotelFilter(filters.FilterSet):
    min_stars = filters.NumberFilter(field_name='stars', lookup_expr='gte')
    city = filters.CharFilter(field_name='city', lookup_expr='icontains')
    country = filters.CharFilter(field_name='country', lookup_expr='icontains')

    class Meta:
        model = Hotel
        fields = {
            'hotel_type': ['exact'],
            'has_wifi': ['exact'],
            'has_parking': ['exact'],
            'has_restaurant': ['exact'],
            'has_pool': ['exact'],
            'has_gym': ['exact'],
            'has_spa': ['exact'],
            'allows_pets': ['exact'],
        }


class RoomFilter(filters.FilterSet):
    min_price = filters.NumberFilter(field_name='price', lookup_expr='gte')
    max_price = filters.NumberFilter(field_name='price', lookup_expr='lte')
    min_capacity = filters.NumberFilter(field_name='capacity', lookup_expr='gte')
    location = filters.CharFilter(field_name='location', lookup_expr='icontains')

    class Meta:
        model = Room
        fields = ('category', 'is_available', 'is_featured')


class RoomTypeFilter(filters.FilterSet):
    min_price = filters.NumberFilter(field_name='price_per_night', lookup_expr='gte')
    max_price = filters.NumberFilter(field_name='price_per_night', lookup_expr='lte')
    min_capacity = filters.NumberFilter(field_name='capacity', lookup_expr='gte')
    city = filters.CharFilter(field_name='hotel__city', lookup_expr='icontains')

    class Meta:
        model = RoomType
        fields = ('hotel', 'room_type', 'currency', 'has_ac', 'has_tv', 'has_balcony')


class ReservationFilter(filters.FilterSet):
    date_from = filters.DateFilter(field_name='check_in_date', lookup_expr='gte')
    date_to = filters.DateFilter(field_name='check_out_date', lookup_expr='lte')
    city = filters.CharFilter(field_name='room_type__hotel__city', lookup_expr='icontains')

    class Meta:
        model = Reservation
        fields = ('status', 'payment_status', 'room_type')


class HotelViewSet(viewsets.ModelViewSet):
    queryset = Hotel.objects.prefetch_related('gallery', 'room_types', 'reviews')
    serializer_class = HotelSerializer
    permission_classes = (IsStaffOrReadOnly,)
    filterset_class = HotelFilter
    search_fields = ('name', 'city', 'country', 'description', 'address')
    ordering_fields = ('stars', 'name', 'created_at')
    ordering = ('-stars', 'name')

    @action(detail=True, methods=['get'])
    def stats(self, request, pk=None):
        hotel = self.get_object()
        bookings = Reservation.objects.filter(room_type__hotel=hotel)
        revenue = Payment.objects.filter(
            reservation__room_type__hotel=hotel,
            status='completed',
        ).aggregate(
            total=Coalesce(
                Sum('amount'),
                Value(Decimal('0.00')),
                output_field=DecimalField(max_digits=12, decimal_places=2),
            )
        )['total']
        return Response(
            {
                'bookings': bookings.count(),
                'revenue': revenue,
                'average_rating': hotel.average_rating,
                'room_types': hotel.room_types.count(),
            }
        )


class RoomViewSet(viewsets.ModelViewSet):
    queryset = Room.objects.all()
    serializer_class = RoomSerializer
    permission_classes = (IsStaffOrReadOnly,)
    filterset_class = RoomFilter
    search_fields = ('name', 'location', 'description', 'amenities')
    ordering_fields = ('price', 'rating', 'created_at', 'capacity')
    ordering = ('-is_featured', '-rating', 'price')
    lookup_field = 'slug'


class RoomTypeViewSet(viewsets.ModelViewSet):
    queryset = RoomType.objects.select_related('hotel').prefetch_related('images')
    serializer_class = RoomTypeSerializer
    permission_classes = (IsStaffOrReadOnly,)
    filterset_class = RoomTypeFilter
    search_fields = ('hotel__name', 'hotel__city', 'description', 'room_type')
    ordering_fields = ('price_per_night', 'capacity', 'available_rooms')
    ordering = ('price_per_night',)


class ReservationViewSet(viewsets.ModelViewSet):
    serializer_class = ReservationSerializer
    permission_classes = (permissions.IsAuthenticated, IsOwnerOrStaff)
    filterset_class = ReservationFilter
    search_fields = (
        'reservation_id',
        'guest_first_name',
        'guest_last_name',
        'guest_email',
        'room_type__hotel__name',
        'room_type__hotel__city',
    )
    ordering_fields = ('created_at', 'check_in_date', 'total_price')
    ordering = ('-created_at',)

    def get_queryset(self):
        queryset = Reservation.objects.select_related('user', 'room_type', 'room_type__hotel').prefetch_related('payments')
        if self.request.user.is_staff:
            return queryset
        return queryset.filter(user=self.request.user)


class PaymentViewSet(viewsets.ModelViewSet):
    serializer_class = PaymentSerializer
    permission_classes = (permissions.IsAuthenticated, IsOwnerOrStaff)
    filterset_fields = ('payment_method', 'status', 'currency')
    search_fields = ('transaction_id', 'transaction_reference', 'reservation__reservation_id')
    ordering_fields = ('payment_date', 'amount')
    ordering = ('-payment_date',)

    def get_queryset(self):
        queryset = Payment.objects.select_related('reservation', 'reservation__user')
        if self.request.user.is_staff:
            return queryset
        return queryset.filter(reservation__user=self.request.user)

    def get_serializer(self, *args, **kwargs):
        serializer = super().get_serializer(*args, **kwargs)
        if not self.request.user.is_staff:
            serializer.fields['status'].read_only = True
        return serializer


class ReviewViewSet(viewsets.ModelViewSet):
    queryset = Review.objects.select_related('user', 'hotel')
    serializer_class = ReviewSerializer
    permission_classes = (permissions.IsAuthenticatedOrReadOnly,)
    filterset_fields = ('hotel', 'rating')
    search_fields = ('hotel__name', 'user__username', 'comment')
    ordering_fields = ('rating', 'created_at')
    ordering = ('-created_at',)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class UserProfileViewSet(viewsets.ModelViewSet):
    serializer_class = UserProfileSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def get_queryset(self):
        queryset = UserProfile.objects.select_related('user')
        if self.request.user.is_staff:
            return queryset
        return queryset.filter(user=self.request.user)


class UserViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = UserSerializer
    permission_classes = (permissions.IsAuthenticated,)
    search_fields = ('username', 'email', 'first_name', 'last_name')
    ordering_fields = ('date_joined', 'username')

    def get_queryset(self):
        if self.request.user.is_staff:
            return User.objects.select_related('profile').annotate(booking_count=Count('reservations'))
        return User.objects.select_related('profile').filter(pk=self.request.user.pk)
