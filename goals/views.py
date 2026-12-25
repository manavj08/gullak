from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from wallet.views import _report

from . import services
from .forms import AddFundsForm, GoalForm, SplitSuggestionForm
from .models import Goal, PendingGoalDeduction


def _goal_for_user(user, goal_id):
    """A goal is reachable if it is the person's own, or a common goal of a
    shared account they belong to."""
    goal = Goal.objects.filter(pk=goal_id).first()
    if not goal:
        return None
    if goal.user_id == user.id:
        return goal
    if goal.is_common_goal:
        from social.models import SharedAccountMember
        if SharedAccountMember.objects.filter(
            account_id=goal.funding_shared_account_id, user=user,
        ).exists():
            return goal
    return None


@login_required
def goal_list(request):
    user = request.user
    form = GoalForm(user, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        goal = form.save(commit=False)
        goal.user = user
        goal.save()
        messages.success(request, f'Goal "{goal.name}" created.')
        return redirect('goals:list')

    personal = Goal.objects.filter(user=user, funding_shared_account_id__isnull=True)
    from social.models import SharedAccountMember
    shared_ids = list(
        SharedAccountMember.objects.filter(user=user).values_list('account_id', flat=True)
    )
    common = Goal.objects.filter(funding_shared_account_id__in=shared_ids)

    return render(request, 'goals/goal_list.html', {
        'form': form,
        'personal_goals': personal,
        'common_goals': common,
        'unallocated': services.unallocated_gullak(user),
        'add_funds_form': AddFundsForm(),
    })


@login_required
@require_POST
def goal_add_funds(request, pk):
    goal = _goal_for_user(request.user, pk)
    if goal is None:
        messages.error(request, 'That goal was not found.')
        return redirect('goals:list')
    form = AddFundsForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Enter an amount above zero.')
        return redirect(request.POST.get('next') or 'goals:list')
    try:
        services.add_funds_to_goal(
            user=goal.user, goal=goal,
            add_amount=form.cleaned_data['add_amount'],
            contributor=request.user,
        )
        messages.success(request, f"₹{form.cleaned_data['add_amount']} put towards {goal.name}.")
    except DjangoValidationError as exc:
        _report(request, exc)
    return redirect(request.POST.get('next') or 'goals:list')


@login_required
@require_POST
def goal_delete(request, pk):
    goal = get_object_or_404(Goal, pk=pk, user=request.user)
    name = goal.name
    services.delete_goal(user=request.user, goal=goal)
    messages.success(request, f'"{name}" removed. Its money is unallocated again.')
    return redirect('goals:list')


@login_required
def split_suggestion(request):
    """
    Smart split: propose how a new deposit should be spread across
    underfunded goals by urgency, then let the person edit every figure
    before anything is committed.
    """
    user = request.user
    form = SplitSuggestionForm(user, request.POST or None)
    suggestion = None
    amount = None

    if request.method == 'POST' and request.POST.get('step') == 'suggest' and form.is_valid():
        amount = form.cleaned_data['new_amount']
        requested = [int(i) for i in form.cleaned_data['shared_account_ids']]
        from social.models import SharedAccountMember
        valid_ids = list(
            SharedAccountMember.objects.filter(account_id__in=requested, user=user)
            .values_list('account_id', flat=True)
        )
        suggestion = services.compute_urgency_split(user, amount, shared_account_ids=valid_ids)
        if not suggestion:
            messages.info(
                request,
                'Nothing to suggest yet — a goal needs a deadline and room left to fill '
                'before it can appear here.',
            )

    return render(request, 'goals/split_suggestion.html', {
        'form': form,
        'suggestion': suggestion,
        'amount': amount,
        'unallocated': services.unallocated_gullak(user),
    })


@login_required
@require_POST
def split_suggestion_apply(request):
    """Applies the (possibly edited) split through the normal add-funds path."""
    from social.models import SharedAccountMember

    applied_total = Decimal('0.00')
    for key, raw in request.POST.items():
        if not key.startswith('amount_'):
            continue
        try:
            amount = Decimal(raw or '0')
        except InvalidOperation:
            continue
        if amount <= 0:
            continue
        goal = Goal.objects.filter(pk=int(key.removeprefix('amount_'))).first()
        if not goal:
            continue
        if goal.is_common_goal:
            if not SharedAccountMember.objects.filter(
                account_id=goal.funding_shared_account_id, user=request.user,
            ).exists():
                messages.error(request, 'You are not a member of the account funding one of these goals.')
                return redirect('goals:split_suggestion')
            owner = goal.user
        else:
            if goal.user_id != request.user.id:
                messages.error(request, 'One of those goals was not found.')
                return redirect('goals:split_suggestion')
            owner = request.user
        try:
            services.add_funds_to_goal(
                user=owner, goal=goal, add_amount=amount, contributor=request.user,
            )
            applied_total += amount
        except DjangoValidationError as exc:
            _report(request, exc)
            return redirect('goals:split_suggestion')

    if applied_total > 0:
        messages.success(request, f'₹{applied_total} spread across your goals.')
    else:
        messages.info(request, 'Nothing was applied.')
    return redirect('goals:list')


@login_required
@require_POST
def resolve_deduction(request, pk):
    """
    Legacy manual path for an emergency-unblock overage. Unblocks now deduct
    automatically, so this only ever runs for a deduction recorded before that
    change — kept working rather than dropped.
    """
    deduction = get_object_or_404(PendingGoalDeduction, pk=pk, user=request.user)
    allocations = []
    for key, raw in request.POST.items():
        if not key.startswith('goal_'):
            continue
        try:
            amount = Decimal(raw or '0')
        except InvalidOperation:
            continue
        if amount > 0:
            allocations.append({'goal_id': int(key.removeprefix('goal_')), 'amount': amount})
    try:
        services.resolve_pending_deduction(user=request.user, deduction=deduction, allocations=allocations)
        messages.success(request, 'Goal funds adjusted.')
    except DjangoValidationError as exc:
        _report(request, exc)
    return redirect('wallet:home')


@login_required
def shared_goal_detail(request, pk):
    """
    A common goal's page. Your own contribution shows in full; everyone
    else's is one combined figure, the same rule the shared account itself
    follows.
    """
    from social.models import SharedAccountMember
    from wallet.models import Account

    goal = Goal.objects.filter(pk=pk, funding_shared_account_id__isnull=False).first()
    if not goal or not SharedAccountMember.objects.filter(
        account_id=goal.funding_shared_account_id, user=request.user,
    ).exists():
        # 404 rather than 403 — a non-member shouldn't learn the goal exists.
        from django.http import Http404
        raise Http404

    visibility = services.get_visible_goal_contributions(goal=goal, requesting_user=request.user)
    return render(request, 'goals/shared_goal_detail.html', {
        'goal': goal,
        'account': Account.objects.filter(pk=goal.funding_shared_account_id).first(),
        'own_contribution': visibility['own_contribution'],
        'others_aggregate': visibility['others_aggregate'],
        'remaining': max(goal.target_amount - goal.allocated_amount, Decimal('0.00')),
        'add_funds_form': AddFundsForm(),
    })
