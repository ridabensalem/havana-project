from allauth.account.adapter import DefaultAccountAdapter
from allauth.mfa.adapter import DefaultMFAAdapter
from cryptography.fernet import Fernet
from django.conf import settings
from django.http import HttpRequest


class AccountAdapter(DefaultAccountAdapter):  # type: ignore[misc]
    def is_open_for_signup(self, request: HttpRequest) -> bool:
        return False

    def is_reauthentication_required(self, *, app: str) -> bool:
        """Our own rule replaces this one. See JustSignedIn in views.py."""
        return False


class TwoStepAdapter(DefaultMFAAdapter):  # type: ignore[misc]
    """Encrypts the authenticator secret and recovery codes with their own key."""

    def encrypt(self, text: str) -> str:
        return Fernet(settings.TWO_STEP_KEY).encrypt(text.encode()).decode()

    def decrypt(self, encrypted_text: str) -> str:
        return Fernet(settings.TWO_STEP_KEY).decrypt(encrypted_text.encode()).decode()
