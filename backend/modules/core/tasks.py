from celery import shared_task

from modules.core import demo, live


@shared_task
def publish_due_events() -> None:
    """Sends live events that were missed, and those that come by themselves, as a hold ends."""
    live.publish_due()


@shared_task
def begin_demo_again() -> None:
    demo.begin_again()


@shared_task
def forget_old_events() -> None:
    live.forget_old()
