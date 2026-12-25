from django.urls import path

from . import views

app_name = 'expenses'

urlpatterns = [
    path('<int:pk>/expenses/', views.group_expenses, name='group_expenses'),
    path('<int:pk>/expenses/<int:expense_id>/delete/', views.delete_expense, name='delete_expense'),
    path('<int:pk>/settlements/', views.settlements, name='settlements'),
    path('<int:pk>/settlements/generate/', views.generate_settlements, name='generate_settlements'),
    path('<int:pk>/settlements/<int:settlement_id>/mark-paid/', views.mark_paid, name='mark_paid'),
]
