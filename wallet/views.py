import csv
import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone as dj_timezone
from django.views.decorators.http import require_POST

from goals.models import Goal
from goals.services import total_allocated
from streaks.services import compute_current_streak, record_check_in

from . import services
from .forms import (
    AccountForm, BlockForm, EmergencyUnblockForm, TransactionFilterForm,
    TransactionForm, TransferForm,
)
from .models import Account, AccountCategory, Transaction, TransactionType

GULLAK_LEG_TYPES = [TransactionType.GULLAK_BLOCK, TransactionType.GULLAK_UNBLOCK]


def _report(request, exc: DjangoValidationError):
    """Turn a service-layer ValidationError into flash messages."""
    if hasattr(exc, 'message_dict'):
        for field_messages in exc.message_dict.values():
            for message in field_messages:
                messages.error(request, message)
    else:
        for message in exc.messages:
            messages.error(request, message)


def _gullak_summary(user):
    gullak_total = services.compute_gullak_total(user)
    allocated = total_allocated(user)
    return {
        'account': services.get_or_create_gullak(user),
        'total': gullak_total,
        'allocated': allocated,
        'unallocated': gullak_total - allocated,
        'net_worth': services.compute_net_worth(user),
    }


@login_required
def home(request):
    user = request.user
    today = dj_timezone.localdate()
    summary = _gullak_summary(user)

    spendable = list(
        Account.objects.filter(user=user, is_archived=False)
        .exclude(category=AccountCategory.GULLAK)
        .filter(category__in=['daily_transaction', 'savings'])[:4]
    )
    recent = list(
        Transaction.objects.filter(user=user)
        .exclude(type__in=GULLAK_LEG_TYPES)
        .select_related('account')[:5]
    )
    net_worth_series = services.net_worth_history(user, days=30)
    spend_series = services.spend_by_category(user, days=30)

    return render(request, 'wallet/home.html', {
        'summary': summary,
        'accounts': spendable,
        'recent_transactions': recent,
        'streak': compute_current_streak(user=user, as_of_date=today),
        'checked_in_today': user.check_ins.filter(date=today).exists(),
        'today': today,
        'goals': Goal.objects.filter(user=user, funding_shared_account_id__isnull=True)[:3],
        'pending_deductions': user.pending_deductions.filter(resolved=False),
        'eligible_goals': Goal.objects.filter(
            user=user, funding_shared_account_id__isnull=True, allocated_amount__gt=0,
        ),
        # Charts read these through {{ ...|json_script }}, so they stay plain
        # JSON-serialisable values rather than Decimals.
        'net_worth_json': [
            {'date': row['date'], 'net_worth': float(row['net_worth'])} for row in net_worth_series
        ],
        'spend_json': [
            {'category': row['category'], 'amount': float(row['amount'])} for row in spend_series
        ],
        'block_form': BlockForm(user, initial={'client_request_id': uuid.uuid4()}),
        'unblock_form': EmergencyUnblockForm(user, initial={'client_request_id': uuid.uuid4()}),
    })


# ---------------------------------------------------------------------------
# Accounts
# ---------------------------------------------------------------------------

@login_required
def account_list(request):
    accounts = Account.objects.filter(user=request.user, is_archived=False)
    layout = request.GET.get('layout')
    if layout in ('grid', 'list'):
        request.session['accounts_layout'] = layout
    return render(request, 'wallet/account_list.html', {
        'gullak': services.get_or_create_gullak(request.user),
        'summary': _gullak_summary(request.user),
        'accounts': accounts.exclude(category=AccountCategory.GULLAK),
        'archived_count': Account.objects.filter(user=request.user, is_archived=True).count(),
        'layout': request.session.get('accounts_layout', 'grid'),
    })


@login_required
def account_create(request):
    form = AccountForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        account = form.save(commit=False)
        account.user = request.user
        account.save()
        messages.success(request, f'{account.name} added.')
        return redirect('wallet:account_detail', pk=account.pk)
    return render(request, 'wallet/account_form.html', {'form': form, 'is_edit': False})


@login_required
def account_edit(request, pk):
    account = get_object_or_404(Account, pk=pk, user=request.user)
    if account.is_gullak:
        messages.error(request, 'The Gullak account cannot be edited.')
        return redirect('wallet:account_detail', pk=pk)
    form = AccountForm(request.POST or None, instance=account)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Account updated.')
        return redirect('wallet:account_detail', pk=pk)
    return render(request, 'wallet/account_form.html', {
        'form': form, 'is_edit': True, 'account': account,
    })


@login_required
def account_detail(request, pk):
    account = get_object_or_404(Account, pk=pk, user=request.user)
    transactions = Transaction.objects.filter(user=request.user, account=account)
    if not account.is_gullak:
        # Block/unblock legs live on the Gullak's own page, not here.
        transactions = transactions.exclude(type__in=GULLAK_LEG_TYPES)

    context = {
        'account': account,
        'transactions': transactions.select_related('account')[:50],
        'summary': _gullak_summary(request.user) if account.is_gullak else None,
        'block_form': BlockForm(request.user, initial={'client_request_id': uuid.uuid4()}),
        'unblock_form': EmergencyUnblockForm(request.user, initial={'client_request_id': uuid.uuid4()}),
    }
    return render(request, 'wallet/account_detail.html', context)


@login_required
@require_POST
def account_archive(request, pk):
    account = get_object_or_404(Account, pk=pk, user=request.user)
    if account.is_gullak:
        messages.error(request, 'The Gullak account cannot be removed.')
        return redirect('wallet:account_detail', pk=pk)
    account.is_archived = True
    account.save(update_fields=['is_archived', 'updated_at'])
    messages.success(request, f'{account.name} archived. Its history stays in your transactions.')
    return redirect('wallet:account_list')


# ---------------------------------------------------------------------------
# Blocking money into (and back out of) the Gullak
# ---------------------------------------------------------------------------

@login_required
@require_POST
def gullak_block(request):
    form = BlockForm(request.user, request.POST)
    if not form.is_valid():
        messages.error(request, 'Check the amount and account, then try again.')
        return redirect(request.POST.get('next') or 'wallet:home')
    try:
        services.block_funds(
            user=request.user,
            account=form.cleaned_data['account'],
            amount=form.cleaned_data['amount'],
            client_request_id=form.cleaned_data.get('client_request_id') or None,
        )
        messages.success(request, f"₹{form.cleaned_data['amount']} blocked into your Gullak.")
    except DjangoValidationError as exc:
        _report(request, exc)
    return redirect(request.POST.get('next') or 'wallet:home')


@login_required
@require_POST
def gullak_unblock(request):
    form = EmergencyUnblockForm(request.user, request.POST)
    if not form.is_valid():
        messages.error(request, 'Check the amount and account, then try again.')
        return redirect(request.POST.get('next') or 'wallet:home')
    try:
        services.emergency_unblock_funds(
            user=request.user,
            account=form.cleaned_data['account'],
            amount=form.cleaned_data['amount'],
            client_request_id=form.cleaned_data.get('client_request_id') or None,
        )
        messages.success(request, f"₹{form.cleaned_data['amount']} unblocked. Spend it carefully.")
    except DjangoValidationError as exc:
        _report(request, exc)
    return redirect(request.POST.get('next') or 'wallet:home')


# ---------------------------------------------------------------------------
# Transactions
# ---------------------------------------------------------------------------

@login_required
def transaction_list(request):
    filter_form = TransactionFilterForm(request.user, request.GET or None)
    qs = (
        Transaction.objects.filter(user=request.user)
        .exclude(type__in=GULLAK_LEG_TYPES)
        .select_related('account')
    )
    if filter_form.is_valid():
        data = filter_form.cleaned_data
        if data.get('type'):
            qs = qs.filter(type=data['type'])
        if data.get('category'):
            qs = qs.filter(category=data['category'])
        if data.get('account'):
            qs = qs.filter(account=data['account'])

    search = request.GET.get('q', '').strip()
    if search:
        qs = qs.filter(Q(note__icontains=search) | Q(account__name__icontains=search))

    page = Paginator(qs, 25).get_page(request.GET.get('page'))
    query = request.GET.copy()
    query.pop('page', None)
    return render(request, 'wallet/transaction_list.html', {
        'filter_form': filter_form,
        'page_obj': page,
        'search': search,
        'querystring': query.urlencode(),
    })


@login_required
def transaction_add(request):
    user = request.user
    mode = request.POST.get('mode') or request.GET.get('mode') or 'single'
    single_form = TransactionForm(user, initial={'client_request_id': uuid.uuid4()})
    transfer_form = TransferForm(user, initial={'client_request_id': uuid.uuid4()})

    if request.method == 'POST':
        if mode == 'transfer':
            transfer_form = TransferForm(user, request.POST)
            if transfer_form.is_valid():
                data = transfer_form.cleaned_data
                try:
                    services.create_transfer(
                        user=user, from_account=data['from_account'], to_account=data['to_account'],
                        amount=data['amount'], note=data.get('note', ''),
                        client_request_id=data.get('client_request_id') or None,
                    )
                    record_check_in(user=user, local_date=dj_timezone.localdate(), had_transaction=True)
                    messages.success(request, 'Transfer recorded.')
                    return redirect('wallet:transaction_list')
                except DjangoValidationError as exc:
                    _report(request, exc)
        else:
            single_form = TransactionForm(user, request.POST)
            if single_form.is_valid():
                data = single_form.cleaned_data
                try:
                    services.create_transaction(
                        user=user, account=data['account'], type_=data['type'], amount=data['amount'],
                        category=data.get('category'), note=data.get('note', ''),
                        client_request_id=data.get('client_request_id') or None,
                    )
                    record_check_in(user=user, local_date=dj_timezone.localdate(), had_transaction=True)
                    messages.success(request, 'Transaction recorded.')
                    return redirect('wallet:transaction_list')
                except DjangoValidationError as exc:
                    _report(request, exc)

    return render(request, 'wallet/transaction_form.html', {
        'form': single_form,
        'transfer_form': transfer_form,
        'mode': mode,
    })


@login_required
@require_POST
def transaction_settle(request, pk):
    txn = get_object_or_404(Transaction, pk=pk, user=request.user)
    if txn.type not in (TransactionType.LEND, TransactionType.BORROW):
        messages.error(request, 'Only money you lent or borrowed can be settled.')
    else:
        txn.settled = not txn.settled
        txn.save(update_fields=['settled'])
        messages.success(request, 'Marked settled.' if txn.settled else 'Marked unsettled.')
    return redirect(request.POST.get('next') or 'wallet:transaction_list')


@login_required
def transaction_export(request):
    """CSV of whatever the person is currently looking at on the Transactions page."""
    qs = (
        Transaction.objects.filter(user=request.user)
        .select_related('account').order_by('-timestamp')
    )
    if request.GET.get('include_gullak', 'false').lower() != 'true':
        qs = qs.exclude(type__in=GULLAK_LEG_TYPES)
    for field in ('account', 'type', 'category', 'settled'):
        value = request.GET.get(field)
        if value:
            qs = qs.filter(**{field: value})

    response = HttpResponse(content_type='text/csv')
    filename = f'gullak_transactions_{dj_timezone.localdate().isoformat()}.csv'
    response['Content-Disposition'] = f'attachment; filename="{filename}"'

    writer = csv.writer(response)
    writer.writerow(['Date', 'Type', 'Category', 'Amount', 'Account', 'Description'])
    for txn in qs.iterator():
        writer.writerow([
            dj_timezone.localtime(txn.timestamp).date().isoformat(),
            txn.get_type_display(),
            txn.get_category_display(),
            txn.amount,
            txn.account.name,
            txn.note,
        ])
    return response
