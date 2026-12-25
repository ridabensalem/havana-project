from modules.outreach.models import ColdPlan


def current_plan() -> ColdPlan | None:
    """Row-level security keeps this inside the person's own organisation."""
    return ColdPlan.objects.filter(closed_at=None).order_by("-opened_at").first()
