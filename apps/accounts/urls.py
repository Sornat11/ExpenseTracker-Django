from django.urls import path

from .views import (
    AccountCreateView,
    AccountDeleteView,
    AccountsDashboardView,
    AccountTransactionCreateView,
    AccountTransactionDeleteView,
    AccountUpdateView,
)

app_name = 'accounts'

urlpatterns = [
    path('', AccountsDashboardView.as_view(), name='dashboard'),
    path('create/', AccountCreateView.as_view(), name='account-create'),
    path('<int:pk>/edit/', AccountUpdateView.as_view(), name='account-edit'),
    path('<int:pk>/delete/', AccountDeleteView.as_view(), name='account-delete'),
    path('transaction/create/', AccountTransactionCreateView.as_view(), name='tx-create'),
    path('transaction/<int:pk>/delete/', AccountTransactionDeleteView.as_view(), name='tx-delete'),
]
