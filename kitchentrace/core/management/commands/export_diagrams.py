"""Writes the state diagrams and the permission table of the documents from the code."""

from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser

from kitchentrace.core import policy
from kitchentrace.core.enums import HoldState, IncidentState, Provenance, Role
from kitchentrace.incidents.workflow import HoldWorkflow, IncidentWorkflow
from kitchentrace.lineage.provenance import ProvenanceMachine

HEADER = "<!-- Written by `manage.py export_diagrams`. Do not edit by hand. -->"

INCIDENT_FILE = "docs/architecture/generated/incident-states.md"
HOLD_FILE = "docs/architecture/generated/hold-states.md"
PROVENANCE_FILE = "docs/architecture/generated/provenance-states.md"
PERMISSION_FILE = "docs/security/generated/permission-matrix.md"

# The one rule in `HoldWorkflow.can` that is not a source state
HOLD_RULES = {
    HoldState.ASSIGNED: "assignee set",
    HoldState.ESCALATED: "deadline passed",
}


def _diagram(lines: list[str]) -> str:
    body = "\n".join(["```mermaid", "stateDiagram-v2", *(f"    {line}" for line in lines), "```"])
    return f"{HEADER}\n\n{body}\n"


def incident_diagram() -> str:
    transitions = IncidentWorkflow.TRANSITIONS
    sources = {t.source for t in transitions}
    lines = [f"[*] --> {transitions[0].source.name}"]
    for t in transitions:
        guards = ", ".join(type(g).__name__ for g in t.guards)
        lines.append(f"{t.source.name} --> {t.target.name}: {guards}")
    ends = {t.target for t in transitions} - sources
    lines.extend(f"{state.name} --> [*]" for state in IncidentState if state in ends)
    return _diagram(lines)


def hold_diagram() -> str:
    lines = [f"[*] --> {HoldState.PENDING.name}"]
    for target in HoldState:
        for source in HoldState:
            if source in HoldWorkflow.SOURCES.get(target, ()):
                rule = HOLD_RULES.get(target)
                label = f": {rule}" if rule else ""
                lines.append(f"{source.name} --> {target.name}{label}")
    lines.append(f"{HoldState.RESOLVED.name} --> [*]")
    return _diagram(lines)


def provenance_diagram() -> str:
    lines: list[str] = []
    for source, targets in ProvenanceMachine.ALLOWED.items():
        origin = source.name if source else "[*]"
        lines.extend(f"{origin} --> {t.name}" for t in Provenance if t in targets)
        if source is not None and not targets:
            lines.append(f"{origin} --> [*]")
    return _diagram(lines)


def permission_table() -> str:
    roles = list(Role)
    header = "| Permission | " + " | ".join(f"`{r.name}`" for r in roles) + " |"
    rule = "| --- |" + " --- |" * len(roles)
    rows = [
        f"| `{p.value}` | "
        + " | ".join("yes" if policy.POLICY.allows(r, p) else "no" for r in roles)
        + " |"
        for p in policy.Permission
    ]
    return "\n".join([HEADER, "", header, rule, *rows]) + "\n"


def render_all() -> dict[str, str]:
    return {
        INCIDENT_FILE: incident_diagram(),
        HOLD_FILE: hold_diagram(),
        PROVENANCE_FILE: provenance_diagram(),
        PERMISSION_FILE: permission_table(),
    }


class Command(BaseCommand):
    help = "Write the generated diagrams and the permission table of the documents."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--check",
            action="store_true",
            help="Write nothing. Fail if a file differs from the code.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        root = Path(settings.BASE_DIR)
        stale: list[str] = []
        for name, text in render_all().items():
            path = root / name
            current = path.read_text(encoding="utf-8") if path.exists() else None
            if current == text:
                continue
            stale.append(name)
            if not options["check"]:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
        if options["check"]:
            for name in stale:
                self.stderr.write(f"Differs from the code: {name}")
            if stale:
                raise CommandError("Run `manage.py export_diagrams` to write the files again.")
        else:
            self.stdout.write(f"Wrote {len(stale)} file(s).")
