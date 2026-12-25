from django.urls import path

from . import views

app_name = 'splits'

urlpatterns = [
    path('', views.group_list, name='group_list'),
    path('new/', views.group_create, name='group_create'),
    path('settings/', views.settings_page, name='settings'),
    path('<int:pk>/', views.group_detail, name='group_detail'),
    path('<int:pk>/settlement-mode/', views.update_settlement_mode, name='update_settlement_mode'),
    path('<int:pk>/members/add/', views.add_member, name='add_member'),
    path('<int:pk>/members/<int:user_id>/remove/', views.remove_member, name='remove_member'),
    path('<int:pk>/expenses/new/', views.expense_add, name='expense_add'),
    path('<int:pk>/expenses/<int:expense_id>/delete/', views.expense_delete, name='expense_delete'),
    path('<int:pk>/settlements/', views.settlements, name='settlements'),
    path('<int:pk>/settlements/recalculate/', views.recalculate, name='recalculate'),
    path('<int:pk>/settlements/<int:settlement_id>/mark-paid/', views.mark_paid, name='mark_paid'),
    path('<int:pk>/settlements/<int:settlement_id>/calculation/', views.settlement_calculation, name='settlement_calculation'),
]
