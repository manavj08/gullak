from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.utils import timezone as dj_timezone
from django.views.decorators.http import require_POST

from .services import record_check_in


@login_required
@require_POST
def check_in(request):
    """
    Manual "I'm on track" tap for a day with nothing logged. The date comes
    from the browser when it can, so a late-night check-in lands on the right
    calendar day for the person rather than the server.
    """
    local_date = dj_timezone.localdate()
    submitted = request.POST.get('date')
    if submitted:
        from django.utils.dateparse import parse_date
        parsed = parse_date(submitted)
        if parsed:
            local_date = parsed
    record_check_in(user=request.user, local_date=local_date, is_manual=True)
    messages.success(request, 'Checked in. Streak kept alive.')
    return redirect(request.POST.get('next') or 'wallet:home')
