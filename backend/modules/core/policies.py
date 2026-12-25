"""Every endpoint names its policy. An endpoint without one is closed."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from rest_framework.permissions import BasePermission
from rest_framework.request import Request

if TYPE_CHECKING:  # DRF loads this file while it is still loading its own views.
    from rest_framework.views import APIView


class Policy(ABC):
    @abstractmethod
    def allows(self, request: Request) -> bool: ...


class Public(Policy):
    """Open to visitors. The reason is for the person who reviews it."""

    def __init__(self, reason: str) -> None:
        self.reason = reason

    def allows(self, request: Request) -> bool:
        return True


class PolicyPermission(BasePermission):
    def has_permission(self, request: Request, view: APIView) -> bool:
        policy = getattr(view, "policy", None)
        return isinstance(policy, Policy) and policy.allows(request)
