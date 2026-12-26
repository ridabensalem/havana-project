from django.urls import path

from modules.beds import arrivals_views, registration_views, shelters_views, views

urlpatterns = [
    path("live", views.LiveView.as_view()),
    path("sites/<slug:slug>/board", views.BoardView.as_view()),
    path("sites/<slug:slug>/arrivals", arrivals_views.ArrivalsView.as_view()),
    path("sites/<slug:slug>/bed-suggestions/<uuid:who_id>", arrivals_views.OtherBedsView.as_view()),
    path("arrivals/<uuid:who_id>/steps", arrivals_views.StepsView.as_view()),
    path("arrivals/<uuid:who_id>/food-needs", arrivals_views.FoodNeedsView.as_view()),
    path("bed-holds", views.HoldsView.as_view()),
    path("bed-holds/<uuid:allocation_id>", views.HoldView.as_view()),
    path("bed-holds/<uuid:allocation_id>/move", views.MoveHoldView.as_view()),
    path("beds/<uuid:bed_id>/ready", views.ReadyView.as_view()),
    path("beds/<uuid:bed_id>/close", shelters_views.CloseBedView.as_view()),
    path("beds/<uuid:bed_id>/open", shelters_views.OpenBedView.as_view()),
    path("rooms/<uuid:room_id>/beds", shelters_views.AddBedView.as_view()),
    path("shelters", shelters_views.SheltersView.as_view()),
    path("shelters/<slug:slug>", shelters_views.ShelterView.as_view()),
    path("shelters/<slug:slug>/rooms", shelters_views.AddRoomView.as_view()),
    path("consent-options", registration_views.ConsentOptionsView.as_view()),
    path("guests", registration_views.GuestsView.as_view()),
    path("guests/duplicate-check", registration_views.DuplicateCheckView.as_view()),
    path("bed-suggestions", registration_views.SuggestionsView.as_view()),
    path("stays", views.StaysView.as_view()),
    path("stays/<uuid:allocation_id>/move", views.MoveStayView.as_view()),
    path("stays/<uuid:allocation_id>/check-out", views.CheckOutView.as_view()),
]
