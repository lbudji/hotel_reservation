from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm


class StyledAuthenticationForm(AuthenticationForm):
  def __init__(self, *args, **kwargs):
    super().__init__(*args, **kwargs)
    self.fields['username'].widget.attrs.update(
      {
        'class': 'form-control',
        'placeholder': '',
        'autocomplete': 'username',
      }
    )
    self.fields['password'].widget.attrs.update(
      {
        'class': 'form-control',
        'placeholder': '',
        'autocomplete': 'current-password',
      }
    )


class StyledUserCreationForm(UserCreationForm):
  email = forms.EmailField(required=True)

  class Meta(UserCreationForm.Meta):
    fields = ('username', 'email', 'password1', 'password2')

  def __init__(self, *args, **kwargs):
    super().__init__(*args, **kwargs)
    for name in ['username', 'email', 'password1', 'password2']:
      self.fields[name].widget.attrs.update(
        {
          'class': 'form-control',
          'placeholder': '',
        }
      )

    self.fields['username'].widget.attrs.setdefault('autocomplete', 'username')
    self.fields['email'].widget.attrs.setdefault('autocomplete', 'email')
    self.fields['password1'].widget.attrs.setdefault('autocomplete', 'new-password')
    self.fields['password2'].widget.attrs.setdefault('autocomplete', 'new-password')
