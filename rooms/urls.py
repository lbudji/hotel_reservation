from django.urls import path

from .views import RoomDetailView, RoomListView


urlpatterns = [
    path('rooms/', RoomListView.as_view(), name='room_list'),
    path('rooms/<slug:slug>/', RoomDetailView.as_view(), name='room_detail'),
]
