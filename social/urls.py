from django.urls import path

from . import views

app_name = 'social'

urlpatterns = [
    path('shared-accounts/', views.shared_account_list, name='shared_account_list'),
    path('shared-accounts/new/', views.shared_account_create, name='shared_account_create'),
    path('shared-accounts/<int:pk>/', views.shared_account_detail, name='shared_account_detail'),
    path('shared-accounts/<int:pk>/contribute/', views.shared_contribute, name='shared_contribute'),
    path('shared-accounts/<int:pk>/emergency-unblock/', views.shared_emergency_unblock, name='shared_emergency_unblock'),
    path('shared-accounts/<int:pk>/invite/', views.send_invite, name='send_invite'),
    path('shared-accounts/<int:pk>/remove-member/', views.remove_member, name='remove_member'),
    path('shared-accounts/<int:pk>/leave/', views.leave_account, name='leave_account'),
    path('shared-accounts/<int:pk>/request-admin-transfer/', views.request_admin_transfer, name='request_admin_transfer'),
    path('invites/<int:pk>/respond/', views.respond_invite, name='respond_invite'),
    path('admin-transfers/<int:pk>/respond/', views.respond_admin_transfer, name='respond_admin_transfer'),
    path('notifications/', views.notifications, name='notifications'),
]
