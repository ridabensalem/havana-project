"""Module boundaries, checked by import-linter.

A module may use its own files, everything in core, and the api.py of other modules.
Core uses no other module.
"""

from collections.abc import Iterable
from typing import Any

from grimp import ImportGraph
from importlinter import Contract, ContractCheck, output

Import = tuple[str, str]


def _module(name: str) -> str | None:
    parts = name.split(".")
    return parts[1] if parts[0] == "modules" and len(parts) > 1 else None


def find_violations(imports: Iterable[Import]) -> list[Import]:
    violations = []
    for importer, imported in imports:
        source, target = _module(importer), _module(imported)
        if source is None or target is None or source == target or target == "core":
            continue
        if source == "core" or imported != f"modules.{target}.api":
            violations.append((importer, imported))
    return violations


class ModulesUseApiOnly(Contract):
    def check(self, graph: ImportGraph, verbose: bool, **kwargs: Any) -> ContractCheck:
        imports = [
            (importer, imported)
            for importer in sorted(graph.modules)
            for imported in sorted(graph.find_modules_directly_imported_by(importer))
        ]
        violations = find_violations(imports)
        return ContractCheck(kept=not violations, metadata={"violations": violations})

    def render_broken_contract(self, check: ContractCheck) -> None:
        for importer, imported in check.metadata["violations"]:
            output.print_error(f"{importer} may not import {imported}")
