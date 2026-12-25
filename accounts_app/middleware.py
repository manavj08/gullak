"""
MPIN quick-unlock gate.

V2 asked for the MPIN on every app open because the React app remembered
nothing across reloads. V3 has a real session, so the rule is: a session is
unlocked when you sign in with your password or enter your MPIN, and stays
unlocked until you sign out or tap "Lock now" on your profile. Every app page
is behind that gate; the public pages below are not.
"""
from django.shortcuts import redirect
from django.urls import reverse

SESSION_KEY = 'gullak_unlocked'

# Paths that must stay reachable while the session is locked.
EXEMPT_PREFIXES = (
    '/static/',
    '/admin/',
    '/unlock/',
    '/mpin/setup/',
    '/login/',
    '/register/',
    '/logout/',
    '/password/',
)


class MpinLockMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, 'user', None)
        if user is None or not user.is_authenticated or user.is_staff:
            return self.get_response(request)
        if request.path.startswith(EXEMPT_PREFIXES):
            return self.get_response(request)
        if request.session.get(SESSION_KEY):
            return self.get_response(request)
        if not user.has_mpin():
            return redirect(reverse('accounts:mpin_setup'))
        return redirect(f"{reverse('accounts:unlock')}?next={request.path}")


def unlock_session(request):
    request.session[SESSION_KEY] = True


def lock_session(request):
    request.session.pop(SESSION_KEY, None)
