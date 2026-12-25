from django.urls import path

from . import views

app_name = 'goals'

urlpatterns = [
    path('', views.goal_list, name='list'),
    path('split-suggestion/', views.split_suggestion, name='split_suggestion'),
    path('split-suggestion/apply/', views.split_suggestion_apply, name='split_suggestion_apply'),
    path('shared/<int:pk>/', views.shared_goal_detail, name='shared_detail'),
    path('<int:pk>/add-funds/', views.goal_add_funds, name='add_funds'),
    path('<int:pk>/delete/', views.goal_delete, name='delete'),
    path('deductions/<int:pk>/resolve/', views.resolve_deduction, name='resolve_deduction'),
]
