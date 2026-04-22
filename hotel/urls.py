from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('search/', views.search_results, name='search_results'),
    path('room/<int:room_id>/', views.room_detail, name='room_detail'),
]
