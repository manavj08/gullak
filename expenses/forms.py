from decimal import Decimal

from django import forms
from django.contrib.auth import get_user_model
from django.utils import timezone

from social.models import SharedAccountMember

from .models import ExpenseCategory, ExpenseSplitType

User = get_user_model()

INPUT = 'form-input'
SELECT = 'form-select'


class GroupExpenseForm(forms.Form):
    """
    Logs who paid for what, and who it should be split between. This is a
    debt ledger only — it never touches the group's pooled balance or
    anyone's contribution.
    """
    description = forms.CharField(
        max_length=200, label='What was it?',
        widget=forms.TextInput(attrs={'class': INPUT, 'placeholder': 'e.g. Dinner at Anna\u2019s'}),
    )
    amount = forms.DecimalField(
        label='Total amount', max_digits=12, decimal_places=2, min_value=Decimal('0.01'),
        widget=forms.NumberInput(attrs={'class': INPUT, 'step': '0.01', 'min': '0.01'}),
    )
    paid_by = forms.ChoiceField(label='Paid by', widget=forms.Select(attrs={'class': SELECT}))
    category = forms.ChoiceField(
        choices=ExpenseCategory.choices, initial=ExpenseCategory.OTHER,
        widget=forms.Select(attrs={'class': SELECT}),
    )
    expense_date = forms.DateField(
        label='Date', initial=timezone.localdate,
        widget=forms.DateInput(attrs={'class': INPUT, 'type': 'date'}),
    )
    split_type = forms.ChoiceField(
        label='Split', choices=ExpenseSplitType.choices, initial=ExpenseSplitType.EQUAL,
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

    def __init__(self, account, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.account = account
        members = SharedAccountMember.objects.filter(account=account).select_related('user')
        choices = [(str(m.user_id), m.user.get_full_name() or m.user.username) for m in members]
        self.fields['paid_by'].choices = choices
        self.fields['participants'].choices = choices
        self.member_choices = choices

    def clean_participants(self):
        participants = [int(pid) for pid in self.cleaned_data['participants']]
        if not participants:
            raise forms.ValidationError('Pick at least one person to split this with.')
        return participants

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('split_type') == ExpenseSplitType.EXACT:
            exact = {}
            total = Decimal('0.00')
            for user_id in cleaned.get('participants', []):
                raw = self.data.get(f'exact_{user_id}')
                try:
                    value = Decimal(raw) if raw not in (None, '') else None
                except Exception:
                    value = None
                if value is None or value < 0:
                    raise forms.ValidationError('Enter an exact amount for every person you selected.')
                exact[user_id] = value
                total += value
            if total != cleaned.get('amount'):
                raise forms.ValidationError(
                    f"The exact amounts add up to ₹{total}, but the expense is ₹{cleaned.get('amount')}."
                )
            cleaned['exact_shares'] = exact
        return cleaned
