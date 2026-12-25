from allauth.headless.account.views import LoginView, SessionView
from allauth.headless.constants import Client
from allauth.headless.mfa.views import AuthenticateView
from django.urls import path

from modules.access import views

urlpatterns = [
    path("me", views.MeView.as_view()),
    path("session", views.SessionView.as_view()),
    path("audit-events", views.AuditEventsView.as_view()),
    path("demo/login", views.DemoLoginView.as_view()),
]

# Only what the sign-in pages use. django-allauth has many more, such as public sign-up.
sign_in_urlpatterns = [
    path("auth/login", LoginView.as_api_view(client=Client.BROWSER)),
    path("auth/session", SessionView.as_api_view(client=Client.BROWSER)),
    path("auth/2fa/authenticate", AuthenticateView.as_api_view(client=Client.BROWSER)),
    path("account/authenticators/totp", views.PhoneView.as_api_view(client=Client.BROWSER)),
    path(
        "account/authenticators/recovery-codes",
        views.RecoveryCodesView.as_api_view(client=Client.BROWSER),
    ),
]
