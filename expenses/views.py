from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from social.models import SharedAccountMember
from social.views import _member_account_or_404
from wallet.models import AccountOwnerType
from wallet.views import _report

from . import services
from .forms import GroupExpenseForm
from .models import ExpenseEntry, Settlement, SettlementStatus


def _group_account_or_404(user, account_id):
    """Expense splitting is a group-account feature — pair accounts don't have it."""
    account = _member_account_or_404(user, account_id)
    if account.owner_type != AccountOwnerType.SHARED_GROUP:
        from django.http import Http404
        raise Http404
    return account


@login_required
def group_expenses(request, pk):
    account = _group_account_or_404(request.user, pk)
    form = GroupExpenseForm(account, request.POST or None)

    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        try:
            services.log_expense(
                account=account, created_by=request.user, paid_by_id=int(data['paid_by']),
                description=data['description'], amount=data['amount'], category=data['category'],
                split_type=data['split_type'], expense_date=data['expense_date'],
                note=data.get('note', ''), participant_ids=data['participants'],
                exact_shares=data.get('exact_shares'),
            )
            messages.success(request, 'Expense logged.')
            return redirect('expenses:group_expenses', pk=pk)
        except DjangoValidationError as exc:
            _report(request, exc)

    expenses = (
        ExpenseEntry.objects.filter(account=account)
        .select_related('paid_by', 'created_by').prefetch_related('shares__user')
    )
    return render(request, 'expenses/group_expenses.html', {
        'account': account,
        'form': form,
        'expenses': expenses,
        'members': SharedAccountMember.objects.filter(account=account).select_related('user'),
    })


@login_required
@require_POST
def delete_expense(request, pk, expense_id):
    account = _group_account_or_404(request.user, pk)
    expense = get_object_or_404(ExpenseEntry, pk=expense_id, account=account)
    try:
        services.delete_expense(expense=expense, requesting_user=request.user)
        messages.success(request, 'Expense removed.')
    except DjangoValidationError as exc:
        _report(request, exc)
    return redirect('expenses:group_expenses', pk=pk)


@login_required
def settlements(request, pk):
    account = _group_account_or_404(request.user, pk)
    rows = (
        Settlement.objects.filter(account=account)
        .select_related('payer', 'payee').order_by('status', '-generated_at')
    )
    return render(request, 'expenses/settlements.html', {
        'account': account,
        'settlements': rows,
        'has_pending': rows.filter(status=SettlementStatus.PENDING).exists(),
    })


@login_required
@require_POST
def generate_settlements(request, pk):
    account = _group_account_or_404(request.user, pk)
    created = services.generate_settlements(account=account)
    if created:
        messages.success(request, f'{len(created)} payment(s) worked out.')
    else:
        messages.info(request, 'Everyone is square — nothing to settle.')
    return redirect('expenses:settlements', pk=pk)


@login_required
@require_POST
def mark_paid(request, pk, settlement_id):
    account = _group_account_or_404(request.user, pk)
    settlement = get_object_or_404(Settlement, pk=settlement_id, account=account)
    try:
        services.mark_settlement_paid(settlement=settlement, requesting_user=request.user)
        messages.success(request, 'Marked as received.')
    except DjangoValidationError as exc:
        _report(request, exc)
    return redirect('expenses:settlements', pk=pk)
