from django.urls import path

from . import views

app_name = 'accounts'

urlpatterns = [
    path('', views.landing, name='landing'),
    path('register/', views.register, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('mpin/setup/', views.mpin_setup, name='mpin_setup'),
    path('unlock/', views.unlock, name='unlock'),
    path('lock/', views.lock_now, name='lock_now'),
    path('profile/', views.profile, name='profile'),
    path('password/reset/', views.password_reset_request, name='password_reset'),
    path('password/reset/<uidb64>/<token>/', views.password_reset_confirm, name='password_reset_confirm'),
    path('username-lookup/', views.username_lookup, name='username_lookup'),
]
