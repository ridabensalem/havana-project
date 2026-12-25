"""Who is asking, and what they may do where."""

from dataclasses import dataclass

from modules.access.models import Role
from modules.core.rls import Context, Scope


@dataclass(frozen=True)
class SiteName:
    id: str
    slug: str
    name: str


@dataclass(frozen=True)
class HeldRole:
    role: Role
    organisation_id: str
    # Every site the role covers. For an organisation-wide role, all of its sites.
    sites: tuple[SiteName, ...]
    organisation_wide: bool


@dataclass(frozen=True)
class Actor:
    staff_id: str
    name: str
    held: tuple[HeldRole, ...]

    def has_role(self, *roles: Role) -> bool:
        return any(held.role in roles for held in self.held)

    def context(self) -> Context:
        scopes: dict[str, Scope] = {}
        for held in self.held:
            old = scopes.get(held.role.value, Scope())
            scopes[held.role.value] = Scope(
                organisations=old.organisations
                + ((held.organisation_id,) if held.organisation_wide else ()),
                sites=old.sites + tuple(site.id for site in held.sites),
            )
        return Context(
            staff_id=self.staff_id,
            organisations=tuple(sorted({held.organisation_id for held in self.held})),
            sites=tuple(sorted({site.id for held in self.held for site in held.sites})),
            roles=scopes,
        )
