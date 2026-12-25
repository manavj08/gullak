"""
Forms replace V2's DRF serializers. Validation rules are carried over
unchanged — the only difference is where the errors are rendered.
"""
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password

User = get_user_model()

INPUT = 'form-input'


class RegisterForm(forms.ModelForm):
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': INPUT, 'autocomplete': 'new-password'}),
        help_text='At least 8 characters, not all numbers.',
    )
    confirm_password = forms.CharField(
        label='Confirm password',
        widget=forms.PasswordInput(attrs={'class': INPUT, 'autocomplete': 'new-password'}),
    )

    class Meta:
        model = User
        fields = ('username', 'email', 'phone', 'first_name')
        labels = {'first_name': 'Name', 'phone': 'Phone (optional)'}
        widgets = {
            'username': forms.TextInput(attrs={'class': INPUT, 'autocomplete': 'username'}),
            'email': forms.EmailInput(attrs={'class': INPUT, 'autocomplete': 'email'}),
            'phone': forms.TextInput(attrs={'class': INPUT, 'autocomplete': 'tel'}),
            'first_name': forms.TextInput(attrs={'class': INPUT, 'autocomplete': 'given-name'}),
        }

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def clean_phone(self):
        phone = (self.cleaned_data.get('phone') or '').strip()
        if not phone:
            return None
        if User.objects.filter(phone=phone).exists():
            raise forms.ValidationError('An account with this phone number already exists.')
        return phone

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get('password')
        confirm = cleaned.get('confirm_password')
        if password and confirm and password != confirm:
            self.add_error('confirm_password', 'The two passwords do not match.')
        if password:
            validate_password(password)
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
        return user


class LoginForm(forms.Form):
    identifier = forms.CharField(
        label='Email or phone',
        widget=forms.TextInput(attrs={'class': INPUT, 'autocomplete': 'username', 'autofocus': True}),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': INPUT, 'autocomplete': 'current-password'}),
    )


class MpinForm(forms.Form):
    mpin = forms.RegexField(
        regex=r'^\d{4,6}$',
        label='MPIN',
        error_messages={'invalid': 'The MPIN must be 4 to 6 digits.'},
        widget=forms.PasswordInput(attrs={
            'class': INPUT + ' tracking-[0.5em] text-center text-lg',
            'inputmode': 'numeric', 'autocomplete': 'off', 'autofocus': True,
        }),
    )


class SetMpinForm(MpinForm):
    confirm_mpin = forms.CharField(
        label='Confirm MPIN',
        widget=forms.PasswordInput(attrs={
            'class': INPUT + ' tracking-[0.5em] text-center text-lg',
            'inputmode': 'numeric', 'autocomplete': 'off',
        }),
    )

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('mpin') and cleaned.get('confirm_mpin') and cleaned['mpin'] != cleaned['confirm_mpin']:
            self.add_error('confirm_mpin', 'The two MPINs do not match.')
        return cleaned


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'username', 'phone', 'upi_id', 'daily_reminder_time')
        labels = {
            'first_name': 'First name',
            'last_name': 'Last name',
            'upi_id': 'UPI ID',
            'daily_reminder_time': 'Daily reminder time',
        }
        help_texts = {
            'upi_id': 'Shown to people who owe you money, so they can pay you. Never verified by Gullak.',
        }
        widgets = {
            'first_name': forms.TextInput(attrs={'class': INPUT}),
            'last_name': forms.TextInput(attrs={'class': INPUT}),
            'username': forms.TextInput(attrs={'class': INPUT}),
            'phone': forms.TextInput(attrs={'class': INPUT}),
            'upi_id': forms.TextInput(attrs={'class': INPUT, 'placeholder': 'name@bank'}),
            'daily_reminder_time': forms.TimeInput(attrs={'class': INPUT, 'type': 'time'}),
        }

    def clean_upi_id(self):
        upi_id = (self.cleaned_data.get('upi_id') or '').strip()
        if not upi_id:
            return None
        from splits.services.upi import UPI_ID_RE
        if not UPI_ID_RE.match(upi_id):
            raise forms.ValidationError('Enter a valid UPI ID, for example name@bank.')
        return upi_id


class ChangePasswordForm(forms.Form):
    old_password = forms.CharField(
        label='Current password',
        widget=forms.PasswordInput(attrs={'class': INPUT, 'autocomplete': 'current-password'}),
    )
    new_password = forms.CharField(
        label='New password',
        widget=forms.PasswordInput(attrs={'class': INPUT, 'autocomplete': 'new-password'}),
    )
    confirm_password = forms.CharField(
        label='Confirm new password',
        widget=forms.PasswordInput(attrs={'class': INPUT, 'autocomplete': 'new-password'}),
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_old_password(self):
        old = self.cleaned_data['old_password']
        if not self.user.check_password(old):
            raise forms.ValidationError('That is not your current password.')
        return old

    def clean(self):
        cleaned = super().clean()
        new = cleaned.get('new_password')
        confirm = cleaned.get('confirm_password')
        if new and confirm and new != confirm:
            self.add_error('confirm_password', 'The two passwords do not match.')
        if new:
            validate_password(new, self.user)
        return cleaned


class PasswordResetRequestForm(forms.Form):
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={'class': INPUT, 'autocomplete': 'email', 'autofocus': True}),
    )


class SetNewPasswordForm(forms.Form):
    new_password = forms.CharField(
        label='New password',
        widget=forms.PasswordInput(attrs={'class': INPUT, 'autocomplete': 'new-password', 'autofocus': True}),
    )
    confirm_password = forms.CharField(
        label='Confirm new password',
        widget=forms.PasswordInput(attrs={'class': INPUT, 'autocomplete': 'new-password'}),
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        new = cleaned.get('new_password')
        confirm = cleaned.get('confirm_password')
        if new and confirm and new != confirm:
            self.add_error('confirm_password', 'The two passwords do not match.')
        if new:
            validate_password(new, self.user)
        return cleaned
