from django.urls import path

from .views import RoomDetailView, RoomListView


urlpatterns = [
    path('search/', RoomListView.as_view(), name='room_search'),
    path('rooms/', RoomListView.as_view(), name='room_list'),
    path('rooms/<int:pk>/', RoomDetailView.as_view(), name='room_detail_by_id'),
    path('rooms/<slug:slug>/', RoomDetailView.as_view(), name='room_detail'),
]
