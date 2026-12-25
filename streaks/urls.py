from django.urls import path

from . import views

app_name = 'streaks'

urlpatterns = [
    path('check-in/', views.check_in, name='check_in'),
]
