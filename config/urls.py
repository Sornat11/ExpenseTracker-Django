from django.contrib import admin
from django.urls import include, path
from django.views.generic.base import RedirectView

urlpatterns = [
    path('i18n/', include('django.conf.urls.i18n')),
    path('admin/', admin.site.urls),
    path(
        '',
        RedirectView.as_view(pattern_name='expenses:expense-list'),
        name='dashboard',
    ),
    path(
        'expenses/',
        include(('apps.expenses.urls', 'expenses'), namespace='expenses'),
    ),
    path(
        'accounts/',
        include(('apps.accounts.urls', 'accounts'), namespace='accounts'),
    ),
]
