from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView, TokenVerifyView

from .views import (
    HotelViewSet,
    PaymentViewSet,
    ReservationViewSet,
    ReviewViewSet,
    RoomTypeViewSet,
    RoomViewSet,
    UserProfileViewSet,
    UserViewSet,
)


router = DefaultRouter()
router.register('hotels', HotelViewSet, basename='hotel')
router.register('rooms', RoomViewSet, basename='room')
router.register('room-types', RoomTypeViewSet, basename='room-type')
router.register('bookings', ReservationViewSet, basename='booking')
router.register('payments', PaymentViewSet, basename='payment')
router.register('reviews', ReviewViewSet, basename='review')
router.register('profiles', UserProfileViewSet, basename='profile')
router.register('users', UserViewSet, basename='user')


urlpatterns = [
    path('', include(router.urls)),
    path('auth/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('auth/token/verify/', TokenVerifyView.as_view(), name='token_verify'),
    path('auth/', include('rest_framework.urls')),
]
