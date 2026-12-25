from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('accounts_app.urls')),
    path('', include('wallet.urls')),
    path('goals/', include('goals.urls')),
    path('streaks/', include('streaks.urls')),
    path('', include('social.urls')),
    path('shared-accounts/', include('expenses.urls')),
    path('splits/', include('splits.urls')),
]

handler404 = 'config.error_views.handler404'
handler403 = 'config.error_views.handler403'
handler500 = 'config.error_views.handler500'
