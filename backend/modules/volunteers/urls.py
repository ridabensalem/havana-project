from django.urls import path

from modules.volunteers import views

urlpatterns = [
    path("public/shifts", views.PublicShiftsView.as_view()),
    path("public/shifts/<slug:code>", views.PublicShiftView.as_view()),
    path("public/signups", views.SignupsView.as_view()),
    path("public/my-shifts", views.MyShiftsView.as_view()),
    path("public/my-shifts/give-back", views.GiveBackView.as_view()),
    path("public/my-shifts/new-link", views.NewLinkView.as_view()),
    path("sites/<slug:slug>/shifts", views.SiteShiftsView.as_view()),
    path("shifts/<uuid:shift_id>/cancel", views.CancelShiftView.as_view()),
    path("signups/<uuid:signup_id>/skill-seen", views.SkillSeenView.as_view()),
]
