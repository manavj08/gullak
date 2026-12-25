from decimal import Decimal

from django import forms
from django.contrib.auth import get_user_model
from django.utils import timezone

from .models import SettlementMode, SplitGroupMember, SplitType

User = get_user_model()

INPUT = 'form-input'
SELECT = 'form-select'


class SplitGroupForm(forms.Form):
    name = forms.CharField(
        max_length=100, label='Group name',
        widget=forms.TextInput(attrs={'class': INPUT, 'placeholder': 'e.g. Hostel block C'}),
    )
    settlement_mode = forms.ChoiceField(
        label='How should payments be worked out?',
        choices=SettlementMode.choices, initial=SettlementMode.GLOBAL,
        widget=forms.RadioSelect,
    )
    usernames = forms.CharField(
        required=False, label='Add people by username',
        widget=forms.TextInput(attrs={
            'class': INPUT, 'placeholder': 'riya, aman, kabir', 'autocomplete': 'off',
        }),
        help_text='Comma separated. You can add more people later.',
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_usernames(self):
        raw = self.cleaned_data.get('usernames', '')
        names = [n.strip() for n in raw.split(',') if n.strip()]
        if not names:
            return []
        found = list(User.objects.filter(username__in=names).exclude(pk=self.user.pk))
        missing = set(names) - {u.username for u in found}
        if missing:
            raise forms.ValidationError(f"No account found for: {', '.join(sorted(missing))}.")
        return [u.id for u in found]


class AddMemberForm(forms.Form):
    username = forms.CharField(
        max_length=150, label='Username',
        widget=forms.TextInput(attrs={'class': INPUT, 'placeholder': 'their username', 'autocomplete': 'off'}),
    )


class SplitExpenseForm(forms.Form):
    description = forms.CharField(
        max_length=200, label='What was it?',
        widget=forms.TextInput(attrs={'class': INPUT, 'placeholder': 'e.g. Cab to station'}),
    )
    amount = forms.DecimalField(
        label='Total amount', max_digits=12, decimal_places=2, min_value=Decimal('0.01'),
        widget=forms.NumberInput(attrs={'class': INPUT, 'step': '0.01', 'min': '0.01'}),
    )
    paid_by = forms.ChoiceField(label='Paid by', widget=forms.Select(attrs={'class': SELECT}))
    expense_date = forms.DateField(
        label='Date', initial=timezone.localdate,
        widget=forms.DateInput(attrs={'class': INPUT, 'type': 'date'}),
    )
    split_type = forms.ChoiceField(
        label='Split', choices=SplitType.choices, initial=SplitType.EQUAL,
        widget=forms.RadioSelect(attrs={'data-split-type': 'true'}),
    )
    participants = forms.MultipleChoiceField(
        label='Split between',
        widget=forms.CheckboxSelectMultiple(attrs={'class': 'accent-marigold', 'data-participant': 'true'}),
    )
    note = forms.CharField(
        required=False, max_length=255, label='Note (optional)',
        widget=forms.TextInput(attrs={'class': INPUT}),
    )

    def __init__(self, group, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.group = group
        members = SplitGroupMember.objects.filter(group=group).select_related('user')
        choices = [(str(m.user_id), m.user.get_full_name() or m.user.username) for m in members]
        self.fields['paid_by'].choices = choices
        self.fields['participants'].choices = choices
        self.member_choices = choices

    def clean_participants(self):
        participants = [int(pid) for pid in self.cleaned_data['participants']]
        if not participants:
            raise forms.ValidationError('Pick at least one person to split this with.')
        return participants

    def _collect(self, prefix, participants, label):
        values = {}
        for user_id in participants:
            raw = self.data.get(f'{prefix}_{user_id}')
            try:
                value = Decimal(raw) if raw not in (None, '') else None
            except Exception:
                value = None
            if value is None or value < 0:
                raise forms.ValidationError(f'Enter {label} for every person you selected.')
            values[user_id] = value
        return values

    def clean(self):
        cleaned = super().clean()
        split_type = cleaned.get('split_type')
        participants = cleaned.get('participants') or []
        if split_type == SplitType.CUSTOM:
            shares = self._collect('exact', participants, 'an exact amount')
            total = sum(shares.values(), Decimal('0.00'))
            if total != cleaned.get('amount'):
                raise forms.ValidationError(
                    f"Those amounts add up to ₹{total}, but the expense is ₹{cleaned.get('amount')}."
                )
            cleaned['exact_shares'] = shares
        elif split_type == SplitType.PERCENTAGE:
            percentages = self._collect('pct', participants, 'a percentage')
            total = sum(percentages.values(), Decimal('0'))
            if total != Decimal('100'):
                raise forms.ValidationError(f'Percentages have to add up to 100, not {total}.')
            cleaned['percentages'] = percentages
        return cleaned


class UpiIdForm(forms.Form):
    upi_id = forms.CharField(
        max_length=100, label='Your UPI ID',
        widget=forms.TextInput(attrs={'class': INPUT, 'placeholder': 'name@bank'}),
        help_text='People who owe you money use this to pay you. Gullak never verifies or moves money.',
    )

    def clean_upi_id(self):
        from .services.upi import UPI_ID_RE
        value = self.cleaned_data['upi_id'].strip()
        if not UPI_ID_RE.match(value):
            raise forms.ValidationError('Enter a valid UPI ID, for example name@bank.')
        return value
