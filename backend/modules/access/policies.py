from rest_framework.request import Request

from modules.access.actors import Actor
from modules.access.models import Role
from modules.core.policies import Policy


def actor_of(request: Request) -> Actor:
    actor: Actor = request.actor  # type: ignore[attr-defined]
    return actor


class AnyStaff(Policy):
    """Everyone who has signed in with two steps and has a role today."""

    def allows(self, request: Request) -> bool:
        return isinstance(getattr(request, "actor", None), Actor)


class HasRole(AnyStaff):
    def __init__(self, *roles: Role) -> None:
        self.roles = roles

    def allows(self, request: Request) -> bool:
        return super().allows(request) and actor_of(request).has_role(*self.roles)
