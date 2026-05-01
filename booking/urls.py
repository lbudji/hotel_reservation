from django.urls import path

from . import views


urlpatterns = [
    path('dashboard/admin/', views.admin_dashboard, name='admin_dashboard'),
    path('checkout/<slug:slug>/', views.checkout, name='checkout'),
    path('create/<int:room_type_id>/', views.create_reservation, name='create_reservation'),
    path('payment/<uuid:reservation_id>/', views.payment, name='payment'),
    path('reservations/', views.reservation_list, name='reservation_list'),
    path('reservations/<uuid:reservation_id>/', views.reservation_detail, name='reservation_detail'),
    path('reservations/<uuid:reservation_id>/cancel/', views.cancel_reservation, name='cancel_reservation'),
]
