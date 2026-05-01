from datetime import timedelta

from django.contrib.auth import login, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.contrib import messages
from django.db.models import Count, DecimalField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import render, redirect
from django.utils import timezone

from booking.models import Reservation
from hotel.models import Hotel
from .forms import StyledAuthenticationForm, StyledUserCreationForm
from .models import UserProfile


class StyledLoginView(LoginView):
    template_name = 'accounts/login.html'
    authentication_form = StyledAuthenticationForm
    redirect_authenticated_user = True

def register(request):
    if request.method == 'POST':
        form = StyledUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            
            # Authenticate and login
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password1')
            user = authenticate(username=username, password=password)
            login(request, user)
            
            messages.success(request, 'Registration successful!')
            return redirect('home')
    else:
        form = StyledUserCreationForm()
    
    return render(request, 'accounts/register.html', {'form': form})

@login_required
def profile(request):
    user = request.user
    UserProfile.objects.get_or_create(user=user)
    reservations = user.reservations.all().order_by('-created_at')[:5]
    
    return render(request, 'accounts/profile.html', {
        'user': user,
        'reservations': reservations,
    })


@login_required
def dashboard(request):
    user = request.user
    UserProfile.objects.get_or_create(user=user)
    today = timezone.localdate()
    reservations = (
        user.reservations.select_related('room_type', 'room_type__hotel')
        .prefetch_related('payments')
        .order_by('-created_at')
    )
    upcoming_list = reservations.filter(
        status__in=['pending', 'confirmed', 'checked_in'],
        check_out_date__gte=today,
    )
    past_list = reservations.filter(check_out_date__lt=today).exclude(status='cancelled')
    cancelled_list = reservations.filter(status='cancelled')

    booking_trend = []
    for index in range(6, -1, -1):
        day = today - timedelta(days=index)
        booking_trend.append({
            'label': day.strftime('%b %d'),
            'value': reservations.filter(created_at__date=day).count(),
        })

    total_spend = reservations.aggregate(
        total=Coalesce(
            Sum('total_price'),
            Value(0),
            output_field=DecimalField(max_digits=12, decimal_places=2),
        )
    )['total']

    top_hotels = (
        Hotel.objects.annotate(
            bookings=Count(
                'room_types__reservations',
                filter=Q(room_types__reservations__status__in=['confirmed', 'checked_in']),
            ),
        )
        .order_by('-bookings', '-stars')[:5]
    )

    return render(
        request,
        'dashboard.html',
        {
            'user': user,
            'total_bookings': reservations.count(),
            'upcoming_bookings': upcoming_list.count(),
            'upcoming_list': upcoming_list[:8],
            'past_list': past_list[:8],
            'cancelled_list': cancelled_list[:8],
            'total_spend': total_spend,
            'booking_trend': booking_trend,
            'top_hotels': top_hotels,
        },
    )

@login_required
def edit_profile(request):
    user = request.user
    profile, _ = UserProfile.objects.get_or_create(user=user)

    if request.method == 'POST':
        user.first_name = request.POST.get('first_name', '')
        user.last_name = request.POST.get('last_name', '')
        user.email = request.POST.get('email', '')
        user.save()
        
        profile.phone = request.POST.get('phone', '')
        profile.address = request.POST.get('address', '')
        profile.city = request.POST.get('city', '')
        profile.country = request.POST.get('country', '')
        profile.save()
        
        messages.success(request, 'Profile updated successfully!')
        return redirect('profile')
    
    return render(request, 'accounts/edit_profile.html')
