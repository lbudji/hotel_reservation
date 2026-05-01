from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .models import CurrencyChoices, PaymentMethodChoices, Reservation


MOBILE_MONEY_METHODS = {
    PaymentMethodChoices.AIRTEL_MONEY,
    PaymentMethodChoices.ORANGE_MONEY,
    PaymentMethodChoices.MPESA,
}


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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            field.widget.attrs.setdefault('class', 'form-control')
            if name in {'number_of_guests', 'number_of_rooms'}:
                field.widget.attrs.setdefault('inputmode', 'numeric')

        self.fields['special_requests'].widget.attrs.update(
            {
                'class': 'form-control',
                'placeholder': _('Arrival notes, accessibility needs, late check-in, or anything helpful for the host.'),
            }
        )

    def clean(self):
        cleaned_data = super().clean()
        check_in = self.instance.check_in_date
        check_out = self.instance.check_out_date

        if check_out <= check_in:
            raise forms.ValidationError(_("Check-out date must be after check-in date."))

        if check_in < timezone.localdate():
            raise forms.ValidationError(_("Check-in date cannot be in the past."))

        return cleaned_data


class PaymentForm(forms.Form):
    payment_method = forms.ChoiceField(
        choices=PaymentMethodChoices.choices,
        widget=forms.RadioSelect(attrs={'class': 'payment-method-radio'}),
    )
    mobile_money_phone = forms.CharField(max_length=30, required=False)
    card_number = forms.CharField(max_length=19, required=False)
    card_expiry = forms.CharField(max_length=7, required=False)
    card_cvv = forms.CharField(max_length=4, required=False)
    name_on_card = forms.CharField(max_length=100, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['mobile_money_phone'].widget.attrs.update(
            {'class': 'form-control', 'placeholder': _('Mobile money phone number'), 'inputmode': 'tel'}
        )
        for name in ['card_number', 'card_expiry', 'card_cvv', 'name_on_card']:
            self.fields[name].widget.attrs.update({'class': 'form-control'})

        self.fields['card_number'].widget.attrs.setdefault('inputmode', 'numeric')
        self.fields['card_number'].widget.attrs.setdefault('placeholder', '4111 1111 1111 1111')
        self.fields['card_expiry'].widget.attrs.setdefault('placeholder', 'MM/YYYY')
        self.fields['card_cvv'].widget.attrs.setdefault('inputmode', 'numeric')
        self.fields['card_cvv'].widget.attrs.setdefault('placeholder', '123')
        self.fields['name_on_card'].widget.attrs.setdefault('autocomplete', 'cc-name')

    def clean(self):
        cleaned_data = super().clean()
        payment_method = cleaned_data.get('payment_method')

        if payment_method in MOBILE_MONEY_METHODS and not cleaned_data.get('mobile_money_phone'):
            self.add_error('mobile_money_phone', _("Phone number is required for mobile money payments."))

        if payment_method == PaymentMethodChoices.CARD:
            required_card_fields = ['card_number', 'card_expiry', 'card_cvv', 'name_on_card']
            for field_name in required_card_fields:
                if not cleaned_data.get(field_name):
                    self.add_error(field_name, _("This field is required for card payments."))

        return cleaned_data


class CheckoutForm(forms.Form):
    check_in_date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))
    check_out_date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))
    guests = forms.IntegerField(min_value=1, initial=2)
    guest_full_name = forms.CharField(max_length=150)
    guest_email = forms.EmailField()
    currency = forms.ChoiceField(choices=CurrencyChoices.choices, initial=CurrencyChoices.USD)
    payment_method = forms.ChoiceField(
        choices=PaymentMethodChoices.choices,
        initial=PaymentMethodChoices.CASH,
        widget=forms.RadioSelect(attrs={'class': 'payment-method-radio'}),
    )
    mobile_money_phone = forms.CharField(max_length=30, required=False)
    card_number = forms.CharField(max_length=19, required=False)
    card_expiry = forms.CharField(max_length=7, required=False)
    card_cvv = forms.CharField(max_length=4, required=False)
    name_on_card = forms.CharField(max_length=100, required=False)
    notes = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 4}))

    def __init__(self, *args, max_guests=None, **kwargs):
        super().__init__(*args, **kwargs)
        if max_guests is not None:
            self.fields['guests'].max_value = max_guests

        for name, field in self.fields.items():
            if name != 'payment_method':
                field.widget.attrs.setdefault('class', 'form-control')

        self.fields['currency'].widget.attrs['class'] = 'form-select'
        self.fields['mobile_money_phone'].widget.attrs.update(
            {'placeholder': _('Mobile money phone number'), 'inputmode': 'tel'}
        )
        self.fields['card_number'].widget.attrs.update({'inputmode': 'numeric', 'placeholder': '4111 1111 1111 1111'})
        self.fields['card_expiry'].widget.attrs.update({'placeholder': 'MM/YYYY'})
        self.fields['card_cvv'].widget.attrs.update({'inputmode': 'numeric', 'placeholder': '123'})

    def clean(self):
        cleaned_data = super().clean()
        check_in = cleaned_data.get('check_in_date')
        check_out = cleaned_data.get('check_out_date')
        payment_method = cleaned_data.get('payment_method')

        if check_in and check_out:
            if check_out <= check_in:
                raise forms.ValidationError(_("Check-out date must be after check-in date."))

            if check_in < timezone.localdate():
                raise forms.ValidationError(_("Check-in date cannot be in the past."))

        if payment_method in MOBILE_MONEY_METHODS and not cleaned_data.get('mobile_money_phone'):
            self.add_error('mobile_money_phone', _("Phone number is required for mobile money payments."))

        if payment_method == PaymentMethodChoices.CARD:
            for field_name in ['card_number', 'card_expiry', 'card_cvv', 'name_on_card']:
                if not cleaned_data.get(field_name):
                    self.add_error(field_name, _("This field is required for card payments."))

        return cleaned_data
