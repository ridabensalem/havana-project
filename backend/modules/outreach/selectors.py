from modules.core import rls
from modules.outreach.models import ColdPlan


def current_plan() -> ColdPlan | None:
    """Row-level security keeps this inside the person's own organisation."""
    return ColdPlan.objects.filter(closed_at=None).order_by("-opened_at").first()


def cold_plan_is_open(organisation_id: str) -> bool:
    """For every role. It says nothing about guests, teams or places."""
    with rls.system():
        return ColdPlan.objects.filter(organisation_id=organisation_id, closed_at=None).exists()
