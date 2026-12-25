from django.urls import path

from modules.beds import views

urlpatterns = [
    path("live", views.LiveView.as_view()),
    path("sites/<slug:slug>/board", views.BoardView.as_view()),
    path("bed-holds", views.HoldsView.as_view()),
    path("bed-holds/<uuid:allocation_id>", views.HoldView.as_view()),
    path("bed-holds/<uuid:allocation_id>/move", views.MoveHoldView.as_view()),
    path("beds/<uuid:bed_id>/ready", views.ReadyView.as_view()),
    path("stays", views.StaysView.as_view()),
    path("stays/<uuid:allocation_id>/move", views.MoveStayView.as_view()),
    path("stays/<uuid:allocation_id>/check-out", views.CheckOutView.as_view()),
]
