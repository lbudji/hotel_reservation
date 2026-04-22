from django.views.generic import TemplateView

from rooms.models import Room
from rooms.utils import room_table_ready


class HomeView(TemplateView):
    template_name = 'home.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if not room_table_ready():
            context.update(
                {
                    'featured_rooms': [],
                    'popular_rooms': [],
                    'room_count': 0,
                    'starting_price': None,
                    'rooms_setup_required': True,
                    'destinations': [],
                }
            )
            return context

        available_rooms = Room.objects.available()
        featured_rooms = list(available_rooms.featured()[:6]) or list(available_rooms[:6])

        context.update(
            {
                'featured_rooms': featured_rooms[:3],
                'popular_rooms': featured_rooms,
                'room_count': available_rooms.count(),
                'starting_price': available_rooms.order_by('price').values_list('price', flat=True).first(),
                'rooms_setup_required': False,
                'destinations': [
                    {
                        'title': 'Design District',
                        'copy': 'Loft-style rooms near creative studios and late-night dining.',
                    },
                    {
                        'title': 'Old Town',
                        'copy': 'Romantic stays steps from markets, galleries, and cafes.',
                    },
                    {
                        'title': 'Waterfront',
                        'copy': 'Bright family-friendly rentals with long-stay comfort.',
                    },
                ],
            }
        )
        return context
