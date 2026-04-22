from datetime import datetime

from django.contrib import messages
from django.db.models import F, IntegerField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, redirect, render

from .forms import ReservationSearchForm, ReviewForm
from .models import Hotel, Review, Room

def home(request):
    featured_hotels = Hotel.objects.all()[:6]
    return render(request, 'hotel/home.html', {'featured_hotels': featured_hotels})

def hotel_list(request):
    form = ReservationSearchForm(request.GET or None)
    hotels = Hotel.objects.all()
    
    # Apply filters
    city = request.GET.get('city')
    if city:
        hotels = hotels.filter(city__icontains=city)
    
    # Filter by amenities
    if request.GET.get('wifi'):
        hotels = hotels.filter(has_wifi=True)
    if request.GET.get('parking'):
        hotels = hotels.filter(has_parking=True)
    if request.GET.get('pool'):
        hotels = hotels.filter(has_pool=True)
    
    # Filter by hotel type
    hotel_type = request.GET.get('hotel_type')
    if hotel_type:
        hotels = hotels.filter(hotel_type=hotel_type)
    
    # Filter by stars
    min_stars = request.GET.get('min_stars')
    if min_stars:
        hotels = hotels.filter(stars__gte=min_stars)
    
    return render(request, 'hotel/hotel_list.html', {
        'hotels': hotels,
        'form': form,
    })

def hotel_detail(request, pk):
    hotel = get_object_or_404(Hotel, pk=pk)
    room_types = hotel.room_types.all()
    reviews = hotel.reviews.all()
    
    # Check availability if dates are provided
    available_rooms = room_types
    check_in = request.GET.get('check_in')
    check_out = request.GET.get('check_out')
    rooms_requested = int(request.GET.get('rooms', 1))
    
    if check_in and check_out:
        try:
            check_in_date = datetime.strptime(check_in, '%Y-%m-%d').date()
            check_out_date = datetime.strptime(check_out, '%Y-%m-%d').date()

            if check_out_date <= check_in_date:
                messages.error(request, "La date de depart doit etre posterieure a la date d'arrivee.")
            else:
                overlap_filter = (
                    Q(reservation__status__in=['confirmed', 'checked_in']) &
                    Q(reservation__check_in_date__lt=check_out_date) &
                    Q(reservation__check_out_date__gt=check_in_date)
                )

                # Aggregate reserved quantities directly in SQL so availability stays correct for room types with stock > 1.
                available_rooms = (
                    room_types.annotate(
                        reserved_rooms=Coalesce(
                            Sum('reservation__number_of_rooms', filter=overlap_filter),
                            Value(0),
                            output_field=IntegerField(),
                        )
                    )
                    .annotate(remaining_rooms=F('available_rooms') - F('reserved_rooms'))
                    .filter(remaining_rooms__gte=rooms_requested)
                )
        except ValueError:
            messages.error(request, 'Please enter valid booking dates.')
    
    if request.method == 'POST' and request.user.is_authenticated:
        review_form = ReviewForm(request.POST)
        if review_form.is_valid():
            review = review_form.save(commit=False)
            review.hotel = hotel
            review.user = request.user
            review.save()
            messages.success(request, 'Thank you for your review!')
            return redirect('hotel_detail', pk=hotel.pk)
    else:
        review_form = ReviewForm()
    
    return render(request, 'hotel/hotel_detail.html', {
        'hotel': hotel,
        'room_types': available_rooms,
        'reviews': reviews,
        'review_form': review_form,
        'check_in': check_in,
        'check_out': check_out,
    })

def search_availability(request):
    form = ReservationSearchForm(request.GET or None)
    available_hotels = []
    
    if form.is_valid():
        check_in = form.cleaned_data['check_in']
        check_out = form.cleaned_data['check_out']
        guests = form.cleaned_data['guests']
        rooms = form.cleaned_data['rooms']
        city = form.cleaned_data['city']
        
        # Base query
        hotels = Hotel.objects.all()
        if city:
            hotels = hotels.filter(city__icontains=city)

        overlap_filter = (
            Q(reservation__status__in=['confirmed', 'checked_in']) &
            Q(reservation__check_in_date__lt=check_out) &
            Q(reservation__check_out_date__gt=check_in)
        )

        # The availability query is now computed with filtered aggregates instead of Python loops + count().
        for hotel in hotels:
            available_room_types = (
                hotel.room_types.filter(capacity__gte=guests)
                .annotate(
                    reserved_rooms=Coalesce(
                        Sum('reservation__number_of_rooms', filter=overlap_filter),
                        Value(0),
                        output_field=IntegerField(),
                    )
                )
                .annotate(remaining_rooms=F('available_rooms') - F('reserved_rooms'))
                .filter(remaining_rooms__gte=rooms)
            )

            if available_room_types:
                hotel.available_room_types = list(available_room_types)
                available_hotels.append(hotel)
    
    return render(request, 'hotel/availability_results.html', {
        'form': form,
        'available_hotels': available_hotels,
    })

def home(request):
    rooms = Room.objects.all()[:6]  # Display top 6 rooms on homepage
    return render(request, 'hotel/home.html', {'rooms': rooms})

def search_results(request):
    query = request.GET.get('location', '')
    check_in = request.GET.get('check_in')
    check_out = request.GET.get('check_out')
    guests = request.GET.get('guests')
    min_price = request.GET.get('min_price')
    max_price = request.GET.get('max_price')
    capacity = request.GET.get('capacity')
    room_type = request.GET.get('room_type')
    amenities = request.GET.getlist('amenities')
    
    rooms = Room.objects.filter(
        Q(location__icontains=query) | Q(title__icontains=query),
        available_rooms__gt=0
    )
    
    if min_price:
        rooms = rooms.filter(price_per_night__gte=min_price)
    if max_price:
        rooms = rooms.filter(price_per_night__lte=max_price)
    if capacity:
        rooms = rooms.filter(capacity__gte=capacity)
    if room_type:
        rooms = rooms.filter(room_type=room_type)
    if amenities:
        rooms = rooms.filter(amenities__name__in=amenities).distinct()
    
    # Sorting: default by price, can add more options
    sort_by = request.GET.get('sort', 'price_per_night')
    rooms = rooms.order_by(sort_by)
    
    return render(request, 'hotel/search_results.html', {'rooms': rooms, 'query': query})

def room_detail(request, room_id):
    room = get_object_or_404(Room, id=room_id)
    return render(request, 'hotel/room_detail.html', {'room': room})
