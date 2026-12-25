import base64
import io
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from wallet.views import _report

from .forms import AddMemberForm, SplitExpenseForm, SplitGroupForm, UpiIdForm
from .models import (
    SettlementMode, SettlementStatus, SplitExpense, SplitGroup, SplitGroupMember,
)
from .services import expenses as expense_service
from .services import groups as group_service
from .services import settlement as settlement_service
from .services import upi as upi_service
from .models import Settlement

User = get_user_model()
ZERO = Decimal('0.00')


def _group_or_404(user, group_id):
    group = SplitGroup.objects.filter(pk=group_id).first()
    if not group or not group_service.is_member(group, user.id):
        raise Http404
    return group


def _qr_data_uri(payload: str) -> str:
    """
    V2 drew the settlement QR in the browser with a JS library. With no SPA to
    hang that on, the image is rendered here and inlined into the page — no
    extra request, no third-party script.
    """
    import qrcode

    image = qrcode.make(payload)
    buffer = io.BytesIO()
    image.save(buffer, format='PNG')
    return 'data:image/png;base64,' + base64.b64encode(buffer.getvalue()).decode('ascii')


@login_required
def group_list(request):
    group_ids = SplitGroupMember.objects.filter(user=request.user).values_list('group_id', flat=True)
    groups = SplitGroup.objects.filter(id__in=group_ids).prefetch_related('members__user')
    summaries = []
    for group in groups:
        balances = settlement_service._net_balances(group)
        summaries.append({
            'group': group,
            'member_count': group.members.count(),
            'your_balance': balances.get(request.user.id, ZERO),
        })
    return render(request, 'splits/group_list.html', {'summaries': summaries})


@login_required
def group_create(request):
    form = SplitGroupForm(request.user, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        group = group_service.create_group(
            name=form.cleaned_data['name'], created_by=request.user,
            settlement_mode=form.cleaned_data['settlement_mode'],
            member_ids=form.cleaned_data['usernames'],
        )
        messages.success(request, f'"{group.name}" created.')
        return redirect('splits:group_detail', pk=group.pk)
    return render(request, 'splits/group_form.html', {'form': form})


@login_required
def group_detail(request, pk):
    group = _group_or_404(request.user, pk)
    totals = settlement_service._per_user_totals(group)
    balances = settlement_service._net_balances(group)
    members = SplitGroupMember.objects.filter(group=group).select_related('user')

    member_rows = []
    for member in members:
        member_totals = totals.get(member.user_id, {'paid': ZERO, 'share': ZERO})
        member_rows.append({
            'membership': member,
            'user': member.user,
            'paid': member_totals['paid'],
            'share': member_totals['share'],
            'balance': balances.get(member.user_id, ZERO),
            'is_you': member.user_id == request.user.id,
        })

    expenses = (
        SplitExpense.objects.filter(group=group)
        .select_related('paid_by').prefetch_related('shares__user')
        .order_by('-expense_date', '-created_at')
    )
    return render(request, 'splits/group_detail.html', {
        'group': group,
        'member_rows': member_rows,
        'expenses': expenses,
        'your_balance': balances.get(request.user.id, ZERO),
        'is_creator': group.created_by_id == request.user.id,
        'add_member_form': AddMemberForm(),
        'settlement_modes': SettlementMode.choices,
        'calculation': settlement_service.explain_group(group),
    })


@login_required
@require_POST
def update_settlement_mode(request, pk):
    group = _group_or_404(request.user, pk)
    mode = request.POST.get('settlement_mode')
    if mode not in dict(SettlementMode.choices):
        messages.error(request, 'Pick one of the two settlement modes.')
        return redirect('splits:group_detail', pk=pk)
    try:
        group_service.update_settlement_mode(group=group, settlement_mode=mode, requesting_user=request.user)
        messages.success(request, 'Settlement mode updated. Recalculate to see the new payments.')
    except DjangoValidationError as exc:
        _report(request, exc)
    return redirect('splits:group_detail', pk=pk)


@login_required
@require_POST
def add_member(request, pk):
    group = _group_or_404(request.user, pk)
    form = AddMemberForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Enter a username.')
        return redirect('splits:group_detail', pk=pk)
    user = User.objects.filter(username=form.cleaned_data['username']).first()
    if not user:
        messages.error(request, 'No account has that username.')
        return redirect('splits:group_detail', pk=pk)
    try:
        group_service.add_member(group=group, user_id=user.id, requesting_user=request.user)
        messages.success(request, f'{user.username} added to the group.')
    except DjangoValidationError as exc:
        _report(request, exc)
    return redirect('splits:group_detail', pk=pk)


@login_required
@require_POST
def remove_member(request, pk, user_id):
    group = _group_or_404(request.user, pk)
    try:
        group_service.remove_member(group=group, user_id=user_id, requesting_user=request.user)
        messages.success(request, 'Member removed.')
    except DjangoValidationError as exc:
        _report(request, exc)
        return redirect('splits:group_detail', pk=pk)
    if user_id == request.user.id:
        return redirect('splits:group_list')
    return redirect('splits:group_detail', pk=pk)


@login_required
def expense_add(request, pk):
    group = _group_or_404(request.user, pk)
    form = SplitExpenseForm(group, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        try:
            expense_service.create_expense(
                group=group, created_by=request.user, paid_by_id=int(data['paid_by']),
                description=data['description'], amount=data['amount'], split_type=data['split_type'],
                expense_date=data['expense_date'], note=data.get('note', ''),
                participant_ids=data['participants'], exact_shares=data.get('exact_shares'),
                percentages=data.get('percentages'),
            )
            messages.success(request, 'Expense added.')
            return redirect('splits:group_detail', pk=pk)
        except DjangoValidationError as exc:
            _report(request, exc)
    return render(request, 'splits/expense_form.html', {'group': group, 'form': form})


@login_required
@require_POST
def expense_delete(request, pk, expense_id):
    group = _group_or_404(request.user, pk)
    expense = get_object_or_404(SplitExpense, pk=expense_id, group=group)
    try:
        expense_service.delete_expense(expense=expense, requesting_user=request.user)
        messages.success(request, 'Expense removed.')
    except DjangoValidationError as exc:
        _report(request, exc)
    return redirect('splits:group_detail', pk=pk)


@login_required
def settlements(request, pk):
    group = _group_or_404(request.user, pk)
    rows = []
    for settlement in Settlement.objects.filter(group=group).select_related('payer', 'payee'):
        info = upi_service.payment_info(settlement=settlement)
        rows.append({
            'settlement': settlement,
            'you_pay': settlement.payer_id == request.user.id,
            'you_receive': settlement.payee_id == request.user.id,
            'upi_link': info['upi_link'],
            'payee_upi_id': info['payee_upi_id'],
            'qr': _qr_data_uri(info['upi_link']) if info['upi_link'] else None,
        })
    return render(request, 'splits/settlements.html', {
        'group': group,
        'rows': rows,
        'your_upi_id': request.user.upi_id,
        'has_pending': any(r['settlement'].status == SettlementStatus.PENDING for r in rows),
    })


@login_required
@require_POST
def recalculate(request, pk):
    group = _group_or_404(request.user, pk)
    created = settlement_service.generate_settlements(group=group)
    if created:
        messages.success(request, f'{len(created)} payment(s) worked out.')
    else:
        messages.info(request, 'Everyone is square — nothing to settle.')
    return redirect('splits:settlements', pk=pk)


@login_required
@require_POST
def mark_paid(request, pk, settlement_id):
    group = _group_or_404(request.user, pk)
    settlement = get_object_or_404(Settlement, pk=settlement_id, group=group)
    try:
        settlement_service.mark_settlement_paid(settlement=settlement, requesting_user=request.user)
        messages.success(request, 'Marked as received.')
    except DjangoValidationError as exc:
        _report(request, exc)
    return redirect('splits:settlements', pk=pk)


@login_required
def settlement_calculation(request, pk, settlement_id):
    group = _group_or_404(request.user, pk)
    settlement = get_object_or_404(Settlement, pk=settlement_id, group=group)
    return render(request, 'splits/settlement_calculation.html', {
        'group': group,
        'settlement': settlement,
        'explanation': settlement_service.explain_settlement(settlement),
    })


@login_required
def settings_page(request):
    form = UpiIdForm(request.POST or None, initial={'upi_id': request.user.upi_id})
    if request.method == 'POST' and form.is_valid():
        upi_service.save_upi_id(user=request.user, upi_id=form.cleaned_data['upi_id'])
        messages.success(request, 'UPI ID saved.')
        return redirect('splits:settings')
    return render(request, 'splits/settings.html', {'form': form})
