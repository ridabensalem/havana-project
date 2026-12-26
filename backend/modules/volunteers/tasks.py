from smtplib import SMTPException

from celery import shared_task
from django.core.mail import send_mail


class EmailNotSentError(Exception):
    """Without the address, because this ends up in logs."""


@shared_task(
    autoretry_for=(EmailNotSentError,), max_retries=3, retry_backoff=30, retry_jitter=False
)
def send_email(to: str, subject: str, text: str) -> None:
    try:
        send_mail(subject, text, None, [to])
    except (SMTPException, OSError):
        raise EmailNotSentError from None


@shared_task
def forget_old_volunteers() -> None:
    from modules.volunteers.services import forget_volunteers

    forget_volunteers()
