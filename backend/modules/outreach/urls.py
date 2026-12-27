from django.urls import path

from modules.outreach import views

urlpatterns = [
    path("cold-plans/current", views.CurrentPlanView.as_view()),
    path("cold-plans/tonight", views.ColdNightView.as_view()),
    path("cold-plans", views.OpenPlanView.as_view()),
    path("cold-plans/<uuid:plan_id>/override", views.ClosePlanView.as_view()),
    path("cold-plans/rides/<uuid:team_id>", views.RideView.as_view()),
    path("cold-plans/extra-beds/<slug:slug>", views.ExtraBedsView.as_view()),
    path("cold-plans/extra-beds/<slug:slug>/show", views.ShowExtraBedsView.as_view()),
    path("outreach/tonight", views.TonightView.as_view()),
    path("sync/actions", views.SyncView.as_view()),
    path("outreach/requests", views.RequestsView.as_view()),
    path("outreach/requests/<uuid:ask_id>/no-bed", views.NoBedView.as_view()),
]
