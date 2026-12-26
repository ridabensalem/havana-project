from django.urls import path

from modules.records import views

urlpatterns = [
    path("keeping", views.KeepingView.as_view()),
    path("sites/<slug:slug>/guest-data", views.FindGuestView.as_view()),
    path("sites/<slug:slug>/guest-data/<uuid:who_id>/copy", views.CopyGuestView.as_view()),
    path("sites/<slug:slug>/guest-data/<uuid:who_id>/delete", views.DeleteGuestView.as_view()),
]
