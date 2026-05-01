from datetime import datetime

from django.contrib import messages
from django.db.models import F, IntegerField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, redirect, render

from .forms import ReservationSearchForm, ReviewForm
from .models import Hotel, Review
from rooms.models import Room
from rooms.utils import room_table_ready

def home(request):
    featured_hotels = Hotel.objects.all()[:6]
    if room_table_ready():
        available_rooms = Room.objects.available()
        featured_rooms = list(available_rooms.featured()[:6]) or list(available_rooms[:6])
        room_context = {
            'featured_rooms': featured_rooms[:3],
            'popular_rooms': featured_rooms,
            'room_count': available_rooms.count(),
            'starting_price': available_rooms.order_by('price').values_list('price', flat=True).first(),
            'rooms_setup_required': False,
        }
    else:
        room_context = {
            'featured_rooms': [],
            'popular_rooms': [],
            'room_count': 0,
            'starting_price': None,
            'rooms_setup_required': True,
        }

    return render(request, 'hotel/home.html', {
        'featured_hotels': featured_hotels,
        'top_hotels': Hotel.objects.order_by('-stars', 'name')[:4],
        **room_context,
    })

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
    try:
        rooms_requested = max(int(request.GET.get('rooms', 1)), 1)
    except (TypeError, ValueError):
        rooms_requested = 1
    
    if check_in and check_out:
        try:
            check_in_date = datetime.strptime(check_in, '%Y-%m-%d').date()
            check_out_date = datetime.strptime(check_out, '%Y-%m-%d').date()

            if check_out_date <= check_in_date:
                messages.error(request, "La date de depart doit etre posterieure a la date d'arrivee.")
            else:
                overlap_filter = (
                    Q(reservations__status__in=['confirmed', 'checked_in']) &
                    Q(reservations__check_in_date__lt=check_out_date) &
                    Q(reservations__check_out_date__gt=check_in_date)
                )

                # Aggregate reserved quantities directly in SQL so availability stays correct for room types with stock > 1.
                available_rooms = (
                    room_types.annotate(
                        reserved_rooms=Coalesce(
                            Sum('reservations__number_of_rooms', filter=overlap_filter),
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
            _, created = Review.objects.update_or_create(
                hotel=hotel,
                user=request.user,
                defaults={
                    'rating': review_form.cleaned_data['rating'],
                    'comment': review_form.cleaned_data['comment'],
                },
            )
            messages.success(
                request,
                'Thank you for your review!' if created else 'Your review has been updated.',
            )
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
            Q(reservations__status__in=['confirmed', 'checked_in']) &
            Q(reservations__check_in_date__lt=check_out) &
            Q(reservations__check_out_date__gt=check_in)
        )

        # The availability query is now computed with filtered aggregates instead of Python loops + count().
        for hotel in hotels:
            available_room_types = (
                hotel.room_types.filter(capacity__gte=guests)
                .annotate(
                    reserved_rooms=Coalesce(
                        Sum('reservations__number_of_rooms', filter=overlap_filter),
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
