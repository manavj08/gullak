from decimal import Decimal

from django import forms

from wallet.models import Account, BLOCK_CAPABLE_CATEGORIES

INPUT = 'form-input'
SELECT = 'form-select'


def money(label):
    return forms.DecimalField(
        label=label, max_digits=12, decimal_places=2, min_value=Decimal('0.01'),
        widget=forms.NumberInput(attrs={'class': INPUT, 'step': '0.01', 'min': '0.01'}),
    )


class CreateSharedPairForm(forms.Form):
    """Two people, no admin, equal partners."""
    name = forms.CharField(
        label='Account name', max_length=100,
        widget=forms.TextInput(attrs={'class': INPUT, 'placeholder': 'e.g. Goa trip with Riya'}),
    )


class CreateSharedGroupForm(forms.Form):
    """Two or more people, run by an admin, usually pointed at one occasion."""
    name = forms.CharField(
        label='Account name', max_length=100,
        widget=forms.TextInput(attrs={'class': INPUT, 'placeholder': 'e.g. Flat 302'}),
    )
    occasion_name = forms.CharField(
        label='What is it for?', max_length=100,
        widget=forms.TextInput(attrs={'class': INPUT, 'placeholder': 'e.g. Farewell party'}),
    )
    occasion_date = forms.DateField(
        required=False, label='When (optional)',
        widget=forms.DateInput(attrs={'class': INPUT, 'type': 'date'}),
    )
    reminder_enabled = forms.BooleanField(
        required=False, label='Remind members as the date gets closer',
        widget=forms.CheckboxInput(attrs={'class': 'accent-marigold'}),
    )


class ContributeForm(forms.Form):
    from_account = forms.ModelChoiceField(
        queryset=Account.objects.none(), label='Take it from',
        widget=forms.Select(attrs={'class': SELECT}),
    )
    amount = money('Amount to contribute')
    client_request_id = forms.CharField(required=False, widget=forms.HiddenInput)

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['from_account'].queryset = Account.objects.filter(
            user=user, is_archived=False, category__in=BLOCK_CAPABLE_CATEGORIES,
        )


class SharedUnblockForm(forms.Form):
    """Members can only pull back what they themselves put in — the cap is
    enforced again in wallet.services.emergency_unblock_own_share."""
    to_account = forms.ModelChoiceField(
        queryset=Account.objects.none(), label='Send it to',
        widget=forms.Select(attrs={'class': SELECT}),
    )
    amount = money('Amount to take back')
    client_request_id = forms.CharField(required=False, widget=forms.HiddenInput)

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['to_account'].queryset = Account.objects.filter(
            user=user, is_archived=False, category__in=BLOCK_CAPABLE_CATEGORIES,
        )


class InviteForm(forms.Form):
    invited_username = forms.CharField(
        label='Username', max_length=150,
        widget=forms.TextInput(attrs={
            'class': INPUT, 'placeholder': 'their exact username', 'autocomplete': 'off',
            'data-username-check': 'true',
        }),
        help_text='They have to accept before they join. Nobody is added without approval.',
    )


class UsernameForm(forms.Form):
    username = forms.CharField(max_length=150, widget=forms.HiddenInput)
