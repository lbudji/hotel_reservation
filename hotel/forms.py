from django import forms
from django.utils import timezone

from .models import Review

class ReservationSearchForm(forms.Form):
    check_in = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))
    check_out = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))
    guests = forms.IntegerField(min_value=1, max_value=10, initial=2)
    rooms = forms.IntegerField(min_value=1, max_value=10, initial=1)
    city = forms.CharField(max_length=100, required=False)

    def clean(self):
        cleaned_data = super().clean()
        check_in = cleaned_data.get('check_in')
        check_out = cleaned_data.get('check_out')

        if not check_in or not check_out:
            return cleaned_data

        if check_out <= check_in:
            raise forms.ValidationError("Check-out date must be after check-in date.")

        if check_in < timezone.localdate():
            raise forms.ValidationError("Check-in date cannot be in the past.")

        return cleaned_data

class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ['rating', 'comment']
        widgets = {
            'rating': forms.Select(choices=[(i, i) for i in range(1, 6)]),
            'comment': forms.Textarea(attrs={'rows': 4}),
        }
