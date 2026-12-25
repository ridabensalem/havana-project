from django.urls import path

from modules.outreach import views

urlpatterns = [path("cold-plans/current", views.CurrentPlanView.as_view())]
