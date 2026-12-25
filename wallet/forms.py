from decimal import Decimal

from django import forms

from .models import (
    ACCOUNT_TYPE_SUGGESTIONS, Account, AccountCategory, BLOCK_CAPABLE_CATEGORIES,
    TransactionCategory, TransactionType,
)

INPUT = 'form-input'
SELECT = 'form-select'

# Every category except Gullak — that one is created once per person at
# registration and is never created or deleted by hand.
CREATABLE_CATEGORIES = [
    (value, label) for value, label in AccountCategory.choices if value != AccountCategory.GULLAK
]

USER_TRANSACTION_TYPES = [
    (TransactionType.EXPENSE, 'Expense'),
    (TransactionType.INCOME, 'Income'),
    (TransactionType.LEND, 'Lend'),
    (TransactionType.BORROW, 'Borrow'),
]


def money(**kwargs):
    kwargs.setdefault('max_digits', 12)
    kwargs.setdefault('decimal_places', 2)
    kwargs.setdefault('min_value', Decimal('0.01'))
    kwargs.setdefault('widget', forms.NumberInput(attrs={
        'class': INPUT, 'step': '0.01', 'min': '0.01', 'inputmode': 'decimal',
    }))
    return forms.DecimalField(**kwargs)


class AccountForm(forms.ModelForm):
    """
    One form for all four creatable categories. Which balance fields matter
    depends on the category, exactly as in Account.clean() — the extra fields
    are hidden by the template's category switcher and re-checked here.
    """

    class Meta:
        model = Account
        fields = (
            'name', 'category', 'account_type',
            'unblock_balance', 'block_balance',
            'principal', 'current_value', 'maturity_date',
            'credit_limit', 'amount_used', 'amount_owed', 'due_date',
        )
        labels = {
            'name': 'Account name',
            'account_type': 'Type',
            'unblock_balance': 'Spendable balance',
            'block_balance': 'Already blocked',
            'principal': 'Amount invested',
            'current_value': 'Current value',
            'credit_limit': 'Credit limit',
            'amount_used': 'Amount used',
            'amount_owed': 'Amount owed',
        }
        widgets = {
            'name': forms.TextInput(attrs={'class': INPUT, 'placeholder': 'e.g. SBI Savings'}),
            'category': forms.Select(attrs={'class': SELECT, 'data-category-select': 'true'}),
            'account_type': forms.TextInput(attrs={'class': INPUT, 'list': 'account-type-options'}),
            'unblock_balance': forms.NumberInput(attrs={'class': INPUT, 'step': '0.01', 'min': '0'}),
            'block_balance': forms.NumberInput(attrs={'class': INPUT, 'step': '0.01', 'min': '0'}),
            'principal': forms.NumberInput(attrs={'class': INPUT, 'step': '0.01', 'min': '0'}),
            'current_value': forms.NumberInput(attrs={'class': INPUT, 'step': '0.01', 'min': '0'}),
            'credit_limit': forms.NumberInput(attrs={'class': INPUT, 'step': '0.01', 'min': '0'}),
            'amount_used': forms.NumberInput(attrs={'class': INPUT, 'step': '0.01', 'min': '0'}),
            'amount_owed': forms.NumberInput(attrs={'class': INPUT, 'step': '0.01', 'min': '0'}),
            'maturity_date': forms.DateInput(attrs={'class': INPUT, 'type': 'date'}),
            'due_date': forms.DateInput(attrs={'class': INPUT, 'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['category'].choices = CREATABLE_CATEGORIES
        self.fields['account_type'].required = False
        for name in ('unblock_balance', 'block_balance', 'principal', 'current_value',
                     'credit_limit', 'amount_used', 'amount_owed'):
            self.fields[name].required = False
        self.type_suggestions = sorted(
            {t for types in ACCOUNT_TYPE_SUGGESTIONS.values() for t in types}
        )

    def clean(self):
        cleaned = super().clean()
        category = cleaned.get('category')
        zero = Decimal('0.00')

        if category in BLOCK_CAPABLE_CATEGORIES:
            cleaned['unblock_balance'] = cleaned.get('unblock_balance') or zero
            cleaned['block_balance'] = cleaned.get('block_balance') or zero
            if cleaned['unblock_balance'] < 0 or cleaned['block_balance'] < 0:
                self.add_error('unblock_balance', 'Balances cannot be negative.')
        elif category == AccountCategory.REVENUE_GENERATION:
            if cleaned.get('principal') is None:
                self.add_error('principal', 'Tell us what you put in.')
            if cleaned.get('current_value') is None:
                self.add_error('current_value', 'Tell us what it is worth now.')
        elif category == AccountCategory.LOAN_DEBT:
            if cleaned.get('amount_owed') is None:
                self.add_error('amount_owed', 'Tell us how much is still owed.')
        return cleaned


class TransactionForm(forms.Form):
    """income / expense / lend / borrow. Transfers and Gullak moves have their own forms."""
    account = forms.ModelChoiceField(
        queryset=Account.objects.none(),
        widget=forms.Select(attrs={'class': SELECT}),
    )
    type = forms.ChoiceField(choices=USER_TRANSACTION_TYPES, widget=forms.RadioSelect)
    amount = money(label='Amount')
    category = forms.ChoiceField(
        choices=TransactionCategory.choices,
        initial=TransactionCategory.UNCATEGORIZED,
        widget=forms.Select(attrs={'class': SELECT}),
    )
    note = forms.CharField(
        required=False, max_length=255,
        widget=forms.TextInput(attrs={'class': INPUT, 'placeholder': 'What was it for?'}),
    )
    client_request_id = forms.CharField(required=False, widget=forms.HiddenInput)

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['account'].queryset = Account.objects.filter(
            user=user, is_archived=False,
        ).exclude(category=AccountCategory.GULLAK)


class TransferForm(forms.Form):
    from_account = forms.ModelChoiceField(
        queryset=Account.objects.none(), label='From',
        widget=forms.Select(attrs={'class': SELECT}),
    )
    to_account = forms.ModelChoiceField(
        queryset=Account.objects.none(), label='To',
        widget=forms.Select(attrs={'class': SELECT}),
    )
    amount = money(label='Amount')
    note = forms.CharField(
        required=False, max_length=255,
        widget=forms.TextInput(attrs={'class': INPUT, 'placeholder': 'Optional note'}),
    )
    client_request_id = forms.CharField(required=False, widget=forms.HiddenInput)

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        qs = Account.objects.filter(user=user, is_archived=False).exclude(category=AccountCategory.GULLAK)
        self.fields['from_account'].queryset = qs
        self.fields['to_account'].queryset = qs

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('from_account') and cleaned.get('from_account') == cleaned.get('to_account'):
            self.add_error('to_account', 'Pick a different account to move the money into.')
        return cleaned


class BlockForm(forms.Form):
    """Move money out of a spendable account and into the Gullak."""
    account = forms.ModelChoiceField(
        queryset=Account.objects.none(), label='Block from',
        widget=forms.Select(attrs={'class': SELECT}),
    )
    amount = money(label='Amount to block')
    client_request_id = forms.CharField(required=False, widget=forms.HiddenInput)

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['account'].queryset = Account.objects.filter(
            user=user, is_archived=False, category__in=BLOCK_CAPABLE_CATEGORIES,
        )


class EmergencyUnblockForm(BlockForm):
    """Pull money back out of the Gullak. Same shape, different wording."""

    def __init__(self, user, *args, **kwargs):
        super().__init__(user, *args, **kwargs)
        self.fields['account'].label = 'Send it to'
        self.fields['amount'].label = 'Amount to unblock'


class TransactionFilterForm(forms.Form):
    type = forms.ChoiceField(
        required=False,
        choices=[('', 'All types')] + list(TransactionType.choices),
        widget=forms.Select(attrs={'class': SELECT, 'onchange': 'this.form.submit()'}),
    )
    category = forms.ChoiceField(
        required=False,
        choices=[('', 'All categories')] + list(TransactionCategory.choices),
        widget=forms.Select(attrs={'class': SELECT, 'onchange': 'this.form.submit()'}),
    )
    account = forms.ModelChoiceField(
        queryset=Account.objects.none(), required=False, empty_label='All accounts',
        widget=forms.Select(attrs={'class': SELECT, 'onchange': 'this.form.submit()'}),
    )

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['account'].queryset = Account.objects.filter(user=user)
