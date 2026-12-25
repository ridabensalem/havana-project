from django.urls import path

from modules.core import views

urlpatterns = [
    path("health", views.HealthView.as_view()),
    path("settings", views.SettingsView.as_view()),
    path("demo/reset", views.DemoResetView.as_view()),
]
