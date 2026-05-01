from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from .models import Payment


@receiver(post_save, sender=Payment)
def confirm_reservation_on_successful_payment(sender, instance, **kwargs):
    # In the current data model, the "room reserved" state is represented by the reservation.
    reservation = instance.reservation
    updated_fields = []

    if reservation.payment_method != instance.payment_method:
        reservation.payment_method = instance.payment_method
        updated_fields.append('payment_method')

    if reservation.transaction_id != instance.transaction_reference:
        reservation.transaction_id = instance.transaction_reference
        updated_fields.append('transaction_id')

    if instance.status != Payment.StatusChoices.COMPLETED:
        if reservation.payment_status != instance.status:
            reservation.payment_status = instance.status
            updated_fields.append('payment_status')
        if updated_fields:
            reservation.save(update_fields=updated_fields + ['updated_at'])
        return

    if reservation.payment_status != 'completed':
        reservation.payment_status = 'completed'
        updated_fields.append('payment_status')

    if reservation.status != 'confirmed':
        reservation.status = 'confirmed'
        updated_fields.append('status')

    if reservation.confirmed_at is None:
        reservation.confirmed_at = timezone.now()
        updated_fields.append('confirmed_at')

    if updated_fields:
        reservation.save(update_fields=updated_fields + ['updated_at'])
