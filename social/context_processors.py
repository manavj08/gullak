"""Puts the unread notification count behind the header bell on every page."""
from .services import unread_count


def notification_badge(request):
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated:
        return {}
    return {'unread_notifications': unread_count(user)}
