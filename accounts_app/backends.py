"""
V2 logged in with email only (JWT). V3 keeps that, and also accepts the
phone number people register with, since both are unique on the User model.
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q

User = get_user_model()


class EmailOrPhoneBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        identifier = (username or kwargs.get('email') or '').strip()
        if not identifier or password is None:
            return None
        user = User.objects.filter(Q(email__iexact=identifier) | Q(phone=identifier)).first()
        if user and user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
