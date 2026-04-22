from django import forms
from .models import Reservation
from django.utils import timezone

class ReservationForm(forms.ModelForm):
    class Meta:
        model = Reservation
        fields = [
            'number_of_guests',
            'number_of_rooms',
            'guest_first_name',
            'guest_last_name',
            'guest_email',
            'guest_phone',
            'special_requests',
        ]
        widgets = {
            'special_requests': forms.Textarea(attrs={'rows': 3}),
        }
    
    def clean(self):
        cleaned_data = super().clean()
        check_in = self.instance.check_in_date
        check_out = self.instance.check_out_date
        
        if check_out <= check_in:
            raise forms.ValidationError("Check-out date must be after check-in date.")
        
        if check_in < timezone.now().date():
            raise forms.ValidationError("Check-in date cannot be in the past.")
        
        return cleaned_data

class PaymentForm(forms.Form):
    PAYMENT_METHODS = [
        ('credit_card', 'Credit Card'),
        ('debit_card', 'Debit Card'),
        ('paypal', 'PayPal'),
    ]
    
    payment_method = forms.ChoiceField(choices=PAYMENT_METHODS)
    card_number = forms.CharField(max_length=19, required=False)
    card_expiry = forms.CharField(max_length=7, required=False)
    card_cvc = forms.CharField(max_length=4, required=False)
    name_on_card = forms.CharField(max_length=100, required=False)
    
    def clean(self):
        cleaned_data = super().clean()
        payment_method = cleaned_data.get('payment_method')
        
        if payment_method in ['credit_card', 'debit_card']:
            if not cleaned_data.get('card_number'):
                raise forms.ValidationError("Card number is required for card payments.")
            if not cleaned_data.get('card_expiry'):
                raise forms.ValidationError("Card expiry is required.")
            if not cleaned_data.get('card_cvc'):
                raise forms.ValidationError("CVC is required.")
            if not cleaned_data.get('name_on_card'):
                raise forms.ValidationError("Name on card is required.")
        
        return cleaned_data


class CheckoutForm(forms.Form):
    check_in_date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))
    check_out_date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))
    guests = forms.IntegerField(min_value=1, initial=2)
    guest_full_name = forms.CharField(max_length=150)
    guest_email = forms.EmailField()
    notes = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 4}))

    def __init__(self, *args, max_guests=None, **kwargs):
        super().__init__(*args, **kwargs)
        if max_guests is not None:
            self.fields['guests'].max_value = max_guests

        widget_classes = (
            'form-control tw-rounded-2xl tw-border-0 tw-bg-slate-50 tw-px-4 tw-py-3 '
            'tw-shadow-sm focus:tw-ring-2 focus:tw-ring-indigo-400'
        )
        for name, field in self.fields.items():
            field.widget.attrs.setdefault('class', widget_classes)
        self.fields['notes'].widget.attrs['class'] = (
            'form-control tw-rounded-2xl tw-border-0 tw-bg-slate-50 tw-px-4 tw-py-3 '
            'tw-shadow-sm focus:tw-ring-2 focus:tw-ring-indigo-400'
        )

    def clean(self):
        cleaned_data = super().clean()
        check_in = cleaned_data.get('check_in_date')
        check_out = cleaned_data.get('check_out_date')

        if not check_in or not check_out:
            return cleaned_data

        if check_out <= check_in:
            raise forms.ValidationError("Check-out date must be after check-in date.")

        if check_in < timezone.localdate():
            raise forms.ValidationError("Check-in date cannot be in the past.")

        return cleaned_data
