import uuid

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from wallet.models import Account, AccountOwnerType
from wallet.views import _report

from . import services
from .forms import (
    ContributeForm, CreateSharedGroupForm, CreateSharedPairForm, InviteForm, SharedUnblockForm,
)
from .models import AdminTransferRequest, GroupInvite, SharedAccountMember, SharedAccountRole

User = get_user_model()


def _member_account_or_404(user, account_id):
    """Non-members get a 404, not a 403 — a shared account shouldn't announce
    itself to people outside it."""
    account = Account.objects.filter(pk=account_id).first()
    if not account or not account.is_shared:
        raise Http404
    if not SharedAccountMember.objects.filter(account=account, user=user).exists():
        raise Http404
    return account


@login_required
def shared_account_list(request):
    account_ids = SharedAccountMember.objects.filter(user=request.user).values_list('account_id', flat=True)
    accounts = Account.objects.filter(id__in=account_ids, is_archived=False)
    return render(request, 'social/shared_account_list.html', {
        'accounts': accounts,
        'pending_invites': GroupInvite.objects.filter(
            invited_user=request.user, status='pending',
        ).select_related('account', 'invited_by'),
    })


@login_required
def shared_account_create(request):
    kind = request.POST.get('kind') or request.GET.get('kind') or 'pair'
    pair_form = CreateSharedPairForm(request.POST if kind == 'pair' else None)
    group_form = CreateSharedGroupForm(request.POST if kind == 'group' else None)

    if request.method == 'POST':
        if kind == 'pair' and pair_form.is_valid():
            account = services.create_shared_pair_account(
                creator=request.user, name=pair_form.cleaned_data['name'],
            )
            messages.success(request, 'Shared account created. Invite the other person to join.')
            return redirect('social:shared_account_detail', pk=account.pk)
        if kind == 'group' and group_form.is_valid():
            data = group_form.cleaned_data
            account = services.create_shared_group_account(
                creator=request.user, name=data['name'], occasion_name=data['occasion_name'],
                occasion_date=data.get('occasion_date'),
                reminder_enabled=data.get('reminder_enabled', False),
            )
            messages.success(request, 'Group created. Invite the others to join.')
            return redirect('social:shared_account_detail', pk=account.pk)

    return render(request, 'social/shared_account_form.html', {
        'kind': kind, 'pair_form': pair_form, 'group_form': group_form,
    })


@login_required
def shared_account_detail(request, pk):
    account = _member_account_or_404(request.user, pk)
    from goals.models import Goal

    members = SharedAccountMember.objects.filter(account=account).select_related('user')
    visibility = services.get_visible_contributions(account=account, requesting_user=request.user)
    my_membership = next((m for m in members if m.user_id == request.user.id), None)

    return render(request, 'social/shared_account_detail.html', {
        'account': account,
        'members': members,
        'is_group': account.owner_type == AccountOwnerType.SHARED_GROUP,
        'is_admin': bool(my_membership and my_membership.role == SharedAccountRole.ADMIN),
        'own_contribution': visibility['own_contribution'],
        'others_aggregate': visibility['others_aggregate'],
        'pooled_total': account.unblock_balance + account.block_balance,
        'common_goals': Goal.objects.filter(funding_shared_account_id=account.id),
        'occasion': getattr(account, 'occasion', None),
        'pending_invites': GroupInvite.objects.filter(account=account, status='pending').select_related('invited_user'),
        'contribute_form': ContributeForm(request.user, initial={'client_request_id': uuid.uuid4()}),
        'unblock_form': SharedUnblockForm(request.user, initial={'client_request_id': uuid.uuid4()}),
        'invite_form': InviteForm(),
    })


@login_required
@require_POST
def shared_contribute(request, pk):
    account = _member_account_or_404(request.user, pk)
    form = ContributeForm(request.user, request.POST)
    if not form.is_valid():
        messages.error(request, 'Check the amount and account, then try again.')
        return redirect('social:shared_account_detail', pk=pk)
    from wallet.services import contribute_to_shared_account
    try:
        contribute_to_shared_account(
            user=request.user, from_account=form.cleaned_data['from_account'], shared_account=account,
            amount=form.cleaned_data['amount'],
            client_request_id=form.cleaned_data.get('client_request_id') or None,
        )
        messages.success(request, f"₹{form.cleaned_data['amount']} added to {account.name}.")
    except DjangoValidationError as exc:
        _report(request, exc)
    return redirect('social:shared_account_detail', pk=pk)


@login_required
@require_POST
def shared_emergency_unblock(request, pk):
    account = _member_account_or_404(request.user, pk)
    form = SharedUnblockForm(request.user, request.POST)
    if not form.is_valid():
        messages.error(request, 'Check the amount and account, then try again.')
        return redirect('social:shared_account_detail', pk=pk)
    from wallet.services import emergency_unblock_own_share
    try:
        emergency_unblock_own_share(
            user=request.user, shared_account=account, to_account=form.cleaned_data['to_account'],
            amount=form.cleaned_data['amount'],
            client_request_id=form.cleaned_data.get('client_request_id') or None,
        )
        messages.success(request, f"₹{form.cleaned_data['amount']} moved back to your own account.")
    except DjangoValidationError as exc:
        _report(request, exc)
    return redirect('social:shared_account_detail', pk=pk)


@login_required
@require_POST
def send_invite(request, pk):
    account = _member_account_or_404(request.user, pk)
    form = InviteForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Enter a username to invite.')
        return redirect('social:shared_account_detail', pk=pk)
    try:
        services.send_invite(
            inviter=request.user, invited_username=form.cleaned_data['invited_username'], account=account,
        )
        messages.success(request, 'Invite sent. They will see it in their notifications.')
    except DjangoValidationError as exc:
        _report(request, exc)
    return redirect('social:shared_account_detail', pk=pk)


@login_required
@require_POST
def respond_invite(request, pk):
    invite = get_object_or_404(GroupInvite, pk=pk)
    accept = request.POST.get('accept') == 'true'
    try:
        services.respond_to_invite(user=request.user, invite=invite, accept=accept)
        messages.success(request, 'You joined the account.' if accept else 'Invite declined.')
    except DjangoValidationError as exc:
        _report(request, exc)
    if accept:
        return redirect('social:shared_account_detail', pk=invite.account_id)
    return redirect(request.POST.get('next') or 'social:notifications')


@login_required
@require_POST
def remove_member(request, pk):
    account = _member_account_or_404(request.user, pk)
    target = User.objects.filter(username=request.POST.get('username', '')).first()
    if not target:
        messages.error(request, 'That person was not found.')
        return redirect('social:shared_account_detail', pk=pk)
    try:
        services.remove_member(account=account, actor=request.user, target_user=target)
        messages.success(request, f'{target.username} removed. Their contribution stays in the pool.')
    except DjangoValidationError as exc:
        _report(request, exc)
    return redirect('social:shared_account_detail', pk=pk)


@login_required
@require_POST
def leave_account(request, pk):
    account = _member_account_or_404(request.user, pk)
    try:
        services.leave_account(account=account, user=request.user)
        messages.success(request, f'You left {account.name}.')
        return redirect('social:shared_account_list')
    except DjangoValidationError as exc:
        _report(request, exc)
    return redirect('social:shared_account_detail', pk=pk)


@login_required
@require_POST
def request_admin_transfer(request, pk):
    account = _member_account_or_404(request.user, pk)
    target = User.objects.filter(username=request.POST.get('target_username', '')).first()
    if not target:
        messages.error(request, 'That person was not found.')
        return redirect('social:shared_account_detail', pk=pk)
    try:
        services.request_admin_transfer(account=account, actor=request.user, target_user=target)
        messages.success(request, f'Asked {target.username} to take over as admin.')
    except DjangoValidationError as exc:
        _report(request, exc)
    return redirect('social:shared_account_detail', pk=pk)


@login_required
@require_POST
def respond_admin_transfer(request, pk):
    request_obj = get_object_or_404(AdminTransferRequest, pk=pk)
    accept = request.POST.get('accept') == 'true'
    try:
        services.respond_to_admin_transfer(user=request.user, request_obj=request_obj, accept=accept)
        messages.success(request, 'You are the admin now.' if accept else 'Request declined.')
    except DjangoValidationError as exc:
        _report(request, exc)
    return redirect(request.POST.get('next') or 'social:notifications')


@login_required
def notifications(request):
    items = list(services.list_notifications(request.user)[:100])
    # Opening this page is what marks things read.
    services.mark_visible_as_read(request.user)
    return render(request, 'social/notifications.html', {'notifications': items})
