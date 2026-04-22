from django.apps import AppConfig


class BookingConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'booking'

    def ready(self):
        # Import signal handlers once the app registry is ready.
        import booking.signals  # noqa: F401
