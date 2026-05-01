from django.db.models import Q
from django.shortcuts import render
from django.utils import timezone
from django.views.generic import DetailView, ListView

from .models import Room
from .utils import room_table_ready


class RoomListView(ListView):
    model = Room
    template_name = 'rooms/list.html'
    context_object_name = 'rooms'

    def get_queryset(self):
        if not room_table_ready():
            self.selected_category = self.request.GET.get('category', '')
            self.rooms_setup_required = True
            self.location_query = self.request.GET.get('location', '').strip()
            self.guests_query = self.request.GET.get('guests', '').strip()
            self.check_in = self.request.GET.get('check_in', '')
            self.check_out = self.request.GET.get('check_out', '')
            return Room.objects.none()

        queryset = Room.objects.available()
        self.selected_category = self.request.GET.get('category', '')
        self.location_query = self.request.GET.get('location', '').strip()
        self.guests_query = self.request.GET.get('guests', '').strip()
        self.check_in = self.request.GET.get('check_in', '')
        self.check_out = self.request.GET.get('check_out', '')
        self.rooms_setup_required = False
        if self.selected_category:
            queryset = queryset.filter(category=self.selected_category)
        if self.location_query:
            queryset = queryset.filter(location__icontains=self.location_query)
        if self.guests_query.isdigit():
            queryset = queryset.filter(capacity__gte=int(self.guests_query))
        query = self.request.GET.get('q', '').strip()
        self.search_query = query
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query)
                | Q(description__icontains=query)
                | Q(location__icontains=query)
                | Q(category__icontains=query)
            )
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                'selected_category': self.selected_category,
                'category_choices': Room.CategoryChoices.choices,
                'rooms_setup_required': getattr(self, 'rooms_setup_required', False),
                'location_query': getattr(self, 'location_query', ''),
                'guests_query': getattr(self, 'guests_query', ''),
                'check_in': getattr(self, 'check_in', ''),
                'check_out': getattr(self, 'check_out', ''),
                'search_query': getattr(self, 'search_query', ''),
            }
        )
        return context


class RoomDetailView(DetailView):
    queryset = Room.objects.available()
    template_name = 'rooms/detail.html'
    context_object_name = 'room'

    def get(self, request, *args, **kwargs):
        if not room_table_ready():
            return render(
                request,
                self.template_name,
                {
                    'room': None,
                    'similar_rooms': [],
                    'rooms_setup_required': True,
                    'check_in': request.GET.get('check_in', ''),
                    'check_out': request.GET.get('check_out', ''),
                    'guests': request.GET.get('guests', '2'),
                },
            )
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['similar_rooms'] = (
            Room.objects.available()
            .exclude(pk=self.object.pk)
            .filter(category=self.object.category)[:3]
        )
        if not context['similar_rooms']:
            context['similar_rooms'] = Room.objects.available().exclude(pk=self.object.pk)[:3]
        context['rooms_setup_required'] = False
        context['check_in'] = self.request.GET.get('check_in', '')
        context['check_out'] = self.request.GET.get('check_out', '')
        context['guests'] = self.request.GET.get('guests', str(min(self.object.capacity, 2)))
        context['nights'] = 0
        context['total_price'] = self.object.price
        try:
            check_in = timezone.datetime.strptime(context['check_in'], '%Y-%m-%d').date()
            check_out = timezone.datetime.strptime(context['check_out'], '%Y-%m-%d').date()
            if check_out > check_in:
                context['nights'] = (check_out - check_in).days
                context['total_price'] = self.object.price * context['nights']
        except (TypeError, ValueError):
            pass
        return context
