from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.core.validators import RegexValidator
from django.utils.translation import gettext_lazy as _
from .models import User, Address

phone_validator = RegexValidator(
    regex=r'^\d{10}$',
    message=_('Enter a valid 10-digit phone number (digits only).'),
)


class SignupForm(UserCreationForm):
    """Registration form with phone number."""

    first_name = forms.CharField(
        label=_('First Name'), required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('First name')})
    )
    last_name = forms.CharField(
        label=_('Last Name'), required=True,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('Last name')})
    )
    email = forms.EmailField(
        label=_('Email'), required=True,
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': _('Email address')})
    )
    phone = forms.CharField(
        label=_('Phone Number'), max_length=10, required=True,
        validators=[phone_validator],
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': _('10-digit mobile number'),
            'maxlength': '10',
            'pattern': r'\d{10}',
            'inputmode': 'numeric',
            'oninput': "this.value = this.value.replace(/\\D/g, '')",
            'title': _('Enter a valid 10-digit phone number'),
        }),
    )

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'phone')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['password1'].widget.attrs.update({
            'class': 'form-control', 'placeholder': _('Password')
        })
        self.fields['password2'].widget.attrs.update({
            'class': 'form-control', 'placeholder': _('Confirm password')
        })

    def save(self, commit=True):
        import uuid
        user = super().save(commit=False)
        # Auto-generate username from email + uuid to ensure uniqueness
        user.username = f"{user.email.split('@')[0]}_{uuid.uuid4().hex[:6]}"
        user.email = self.cleaned_data.get('email')
        if commit:
            user.save()
        return user


class LoginForm(AuthenticationForm):
    """Styled login form using Email."""
    
    username = forms.EmailField(
        label=_('Email'),
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': _('Email address')})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['password'].widget.attrs.update({
            'class': 'form-control', 'placeholder': _('Password')
        })


class ProfileForm(forms.ModelForm):
    """Edit profile details."""

    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'email', 'phone', 'preferred_language')
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'phone': forms.TextInput(attrs={'class': 'form-control'}),
            'preferred_language': forms.Select(attrs={'class': 'form-select'}),
        }


class AddressForm(forms.ModelForm):
    """Add / edit shipping address."""

    phone = forms.CharField(
        label=_('Phone'),
        max_length=10,
        validators=[phone_validator],
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': _('10-digit phone number'),
            'maxlength': '10',
            'pattern': r'\d{10}',
            'title': _('Enter a valid 10-digit phone number'),
        }),
    )

    class Meta:
        model = Address
        fields = (
            'full_name', 'phone', 'address_line_1', 'address_line_2',
            'city', 'state', 'pincode', 'is_default',
        )
        widgets = {
            'full_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('Full name')}),
            'address_line_1': forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('House no., Street')}),
            'address_line_2': forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('Landmark, Area (optional)')}),
            'city': forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('City')}),
            'state': forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('State')}),
            'pincode': forms.TextInput(attrs={'class': 'form-control', 'placeholder': _('Pincode')}),
            'is_default': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

class GuestCheckoutForm(forms.Form):
    """For guest checkout — captures shipping info without requiring account creation."""
    full_name = forms.CharField(max_length=120)
    email = forms.EmailField()
    phone = forms.CharField(max_length=10, validators=[phone_validator])
    address_line_1 = forms.CharField(max_length=255)
    address_line_2 = forms.CharField(max_length=255, required=False)
    city = forms.CharField(max_length=100)
    state = forms.CharField(max_length=100)
    pincode = forms.CharField(max_length=10)
