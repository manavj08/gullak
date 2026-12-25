from decimal import Decimal

from django import forms

from .models import Goal

INPUT = 'form-input'
SELECT = 'form-select'


class GoalForm(forms.ModelForm):
    """
    A goal is funded either from personal Gullak or from exactly one shared
    account — never both. The picker below is the only place that choice is
    made; goals/services enforces it from then on.
    """
    funding_source = forms.ChoiceField(
        label='Funded from',
        choices=[('personal_gullak', 'My Gullak')],
        widget=forms.Select(attrs={'class': SELECT}),
    )

    class Meta:
        model = Goal
        fields = ('name', 'target_amount', 'deadline', 'item_link')
        labels = {
            'name': 'What are you saving for?',
            'target_amount': 'Target amount',
            'deadline': 'Deadline (optional)',
            'item_link': 'Link (optional)',
        }
        widgets = {
            'name': forms.TextInput(attrs={'class': INPUT, 'placeholder': 'e.g. Noise-cancelling headphones'}),
            'target_amount': forms.NumberInput(attrs={'class': INPUT, 'step': '0.01', 'min': '1'}),
            'deadline': forms.DateInput(attrs={'class': INPUT, 'type': 'date'}),
            'item_link': forms.URLInput(attrs={'class': INPUT, 'placeholder': 'https://'}),
        }

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from social.models import SharedAccountMember
        shared = SharedAccountMember.objects.filter(user=user).select_related('account')
        self.fields['funding_source'].choices = [('personal_gullak', 'My Gullak')] + [
            (f'shared:{m.account_id}', f'{m.account.name} (shared)')
            for m in shared if not m.account.is_archived
        ]

    def clean_target_amount(self):
        amount = self.cleaned_data['target_amount']
        if amount <= 0:
            raise forms.ValidationError('A target has to be more than zero.')
        return amount

    def save(self, commit=True):
        goal = super().save(commit=False)
        source = self.cleaned_data['funding_source']
        goal.funding_shared_account_id = int(source.split(':')[1]) if source.startswith('shared:') else None
        if commit:
            goal.save()
        return goal


class AddFundsForm(forms.Form):
    add_amount = forms.DecimalField(
        label='Add to this goal', max_digits=12, decimal_places=2, min_value=Decimal('0.01'),
        widget=forms.NumberInput(attrs={'class': INPUT, 'step': '0.01', 'min': '0.01', 'placeholder': '0.00'}),
    )


class SplitSuggestionForm(forms.Form):
    """Step one of the smart split: how much is going in, and whether any
    shared accounts should get their own suggestion alongside."""
    new_amount = forms.DecimalField(
        label='Amount to split', max_digits=12, decimal_places=2, min_value=Decimal('0.01'),
        widget=forms.NumberInput(attrs={'class': INPUT, 'step': '0.01', 'min': '0.01', 'autofocus': True}),
    )
    shared_account_ids = forms.MultipleChoiceField(
        required=False, label='Also suggest for these shared accounts',
        widget=forms.CheckboxSelectMultiple(attrs={'class': 'accent-marigold'}),
    )

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from social.models import SharedAccountMember
        memberships = SharedAccountMember.objects.filter(user=user).select_related('account')
        self.fields['shared_account_ids'].choices = [
            (str(m.account_id), m.account.name) for m in memberships if not m.account.is_archived
        ]
