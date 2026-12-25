from django.urls import path

from . import views

app_name = 'wallet'

urlpatterns = [
    path('home/', views.home, name='home'),
    path('accounts/', views.account_list, name='account_list'),
    path('accounts/new/', views.account_create, name='account_create'),
    path('accounts/<int:pk>/', views.account_detail, name='account_detail'),
    path('accounts/<int:pk>/edit/', views.account_edit, name='account_edit'),
    path('accounts/<int:pk>/archive/', views.account_archive, name='account_archive'),
    path('gullak/block/', views.gullak_block, name='gullak_block'),
    path('gullak/unblock/', views.gullak_unblock, name='gullak_unblock'),
    path('transactions/', views.transaction_list, name='transaction_list'),
    path('transactions/add/', views.transaction_add, name='transaction_add'),
    path('transactions/<int:pk>/settle/', views.transaction_settle, name='transaction_settle'),
    path('transactions/export/', views.transaction_export, name='transaction_export'),
]
