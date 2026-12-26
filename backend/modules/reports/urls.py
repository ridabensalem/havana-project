from django.urls import path

from modules.reports import views

urlpatterns = [path("reports", views.ReportsView.as_view())]
