from django.urls import path

from modules.reports import views

urlpatterns = [
    path("reports", views.ReportsView.as_view()),
    path("reports/next-nights", views.NextNightsView.as_view()),
]
