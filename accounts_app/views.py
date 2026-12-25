from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.tokens import default_token_generator
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from django.views.decorators.http import require_POST

from . import services
from .forms import (
    ChangePasswordForm, LoginForm, MpinForm, PasswordResetRequestForm, ProfileForm,
    RegisterForm, SetMpinForm, SetNewPasswordForm,
)
from .middleware import lock_session, unlock_session

User = get_user_model()


def landing(request):
    """Public front page. Someone already signed in goes straight to their dashboard."""
    if request.user.is_authenticated:
        return redirect('wallet:home')
    return render(request, 'accounts/landing.html')


def register(request):
    if request.user.is_authenticated:
        return redirect('wallet:home')
    form = RegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user, backend='accounts_app.backends.EmailOrPhoneBackend')
        messages.success(request, 'Welcome to Gullak. Set an MPIN to protect your money.')
        return redirect('accounts:mpin_setup')
    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('wallet:home')
    form = LoginForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = authenticate(
            request,
            username=form.cleaned_data['identifier'],
            password=form.cleaned_data['password'],
        )
        if user is None:
            form.add_error(None, 'Those details do not match an account.')
        else:
            login(request, user)
            unlock_session(request)
            if not user.has_mpin():
                return redirect('accounts:mpin_setup')
            return redirect(request.GET.get('next') or 'wallet:home')
    return render(request, 'accounts/login.html', {'form': form})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'Signed out. Your Gullak is locked.')
    return redirect('accounts:landing')


@login_required
def mpin_setup(request):
    form = SetMpinForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        request.user.set_mpin(form.cleaned_data['mpin'])
        request.user.save(update_fields=['mpin_hash'])
        unlock_session(request)
        messages.success(request, 'MPIN saved.')
        return redirect('wallet:home')
    return render(request, 'accounts/mpin_setup.html', {'form': form})


@login_required
def unlock(request):
    """Quick-unlock for a signed-in but locked session."""
    if not request.user.has_mpin():
        return redirect('accounts:mpin_setup')
    form = MpinForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        if request.user.check_mpin(form.cleaned_data['mpin']):
            unlock_session(request)
            return redirect(request.POST.get('next') or request.GET.get('next') or 'wallet:home')
        form.add_error('mpin', 'That MPIN is not right.')
    return render(request, 'accounts/unlock.html', {
        'form': form,
        'next': request.GET.get('next', ''),
    })


@login_required
@require_POST
def lock_now(request):
    lock_session(request)
    return redirect('accounts:unlock')


@login_required
def profile(request):
    profile_form = ProfileForm(instance=request.user)
    password_form = ChangePasswordForm(request.user)
    mpin_form = SetMpinForm()

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'profile':
            profile_form = ProfileForm(request.POST, instance=request.user)
            if profile_form.is_valid():
                profile_form.save()
                messages.success(request, 'Profile updated.')
                return redirect('accounts:profile')
        elif action == 'password':
            password_form = ChangePasswordForm(request.user, request.POST)
            if password_form.is_valid():
                request.user.set_password(password_form.cleaned_data['new_password'])
                request.user.save()
                update_session_auth_hash(request, request.user)
                messages.success(request, 'Password changed.')
                return redirect('accounts:profile')
        elif action == 'mpin':
            mpin_form = SetMpinForm(request.POST)
            if mpin_form.is_valid():
                request.user.set_mpin(mpin_form.cleaned_data['mpin'])
                request.user.save(update_fields=['mpin_hash'])
                messages.success(request, 'MPIN changed.')
                return redirect('accounts:profile')

    return render(request, 'accounts/profile.html', {
        'profile_form': profile_form,
        'password_form': password_form,
        'mpin_form': mpin_form,
    })


def password_reset_request(request):
    form = PasswordResetRequestForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = User.objects.filter(email__iexact=form.cleaned_data['email']).first()
        if user:
            services.send_password_reset_email(user)
        # Same answer either way, so this page can't be used to find out
        # which email addresses have accounts.
        return render(request, 'accounts/password_reset_sent.html')
    return render(request, 'accounts/password_reset_request.html', {'form': form})


def password_reset_confirm(request, uidb64, token):
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uidb64)))
    except (User.DoesNotExist, ValueError, TypeError, OverflowError):
        user = None

    if user is None or not default_token_generator.check_token(user, token):
        return render(request, 'accounts/password_reset_invalid.html', status=400)

    form = SetNewPasswordForm(user, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user.set_password(form.cleaned_data['new_password'])
        user.save()
        messages.success(request, 'Password reset. Sign in with your new password.')
        return redirect('accounts:login')
    return render(request, 'accounts/password_reset_confirm.html', {'form': form})


@login_required
def username_lookup(request):
    """
    Small JSON helper behind the invite and split-group member pickers. Returns
    only whether the username exists — never any other profile field.
    """
    from django.http import JsonResponse

    username = request.GET.get('username', '').strip()
    if not username:
        return JsonResponse({'found': False})
    user = User.objects.filter(username__iexact=username).exclude(pk=request.user.pk).first()
    if not user:
        return JsonResponse({'found': False})
    return JsonResponse({'found': True, 'username': user.username, 'id': user.id})
