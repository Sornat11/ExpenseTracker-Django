from django.urls import include, path
from django.views.generic.base import RedirectView

urlpatterns = [
    path('i18n/', include('django.conf.urls.i18n')),
    path('',
         RedirectView.as_view(pattern_name='expenses:expense-list'),
         name='dashboard'),
    path('expenses/',
         include(('expenses.urls', 'expenses'), namespace='expenses')),
]
