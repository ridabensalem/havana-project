from django.urls import path

from modules.outreach import views

urlpatterns = [
    path("cold-plans/current", views.CurrentPlanView.as_view()),
    path("outreach/tonight", views.TonightView.as_view()),
    path("sync/actions", views.SyncView.as_view()),
    path("outreach/requests", views.RequestsView.as_view()),
    path("outreach/requests/<uuid:ask_id>/no-bed", views.NoBedView.as_view()),
]
