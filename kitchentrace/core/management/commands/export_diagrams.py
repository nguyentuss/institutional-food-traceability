"""Writes the state diagrams, the entity diagram and the permission table of the documents from the code."""

from pathlib import Path
from typing import Any

from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import models

from kitchentrace.core import policy
from kitchentrace.core.enums import HoldState, IncidentState, Provenance, Role
from kitchentrace.incidents.workflow import HoldWorkflow, IncidentWorkflow
from kitchentrace.lineage.provenance import ProvenanceMachine

HEADER = "<!-- Written by `manage.py export_diagrams`. Do not edit by hand. -->"

INCIDENT_FILE = "docs/architecture/generated/incident-states.md"
HOLD_FILE = "docs/architecture/generated/hold-states.md"
PROVENANCE_FILE = "docs/architecture/generated/provenance-states.md"
PERMISSION_FILE = "docs/security/generated/permission-matrix.md"
ERD_FILE = "docs/architecture/generated/erd.md"

# The column type that the entity diagram shows for each Django field type
COLUMN_TYPES = {
    "AutoField": "int",
    "BigAutoField": "bigint",
    "BigIntegerField": "bigint",
    "BooleanField": "bool",
    "CharField": "string",
    "DateField": "date",
    "DateTimeField": "datetime",
    "DecimalField": "decimal",
    "EmailField": "string",
    "FileField": "file",
    "ImageField": "file",
    "IntegerField": "int",
    "JSONField": "json",
    "PositiveBigIntegerField": "bigint",
    "PositiveIntegerField": "int",
    "PositiveSmallIntegerField": "int",
    "SlugField": "string",
    "SmallIntegerField": "int",
    "TextField": "text",
    "UUIDField": "uuid",
}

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


def _project_models() -> list[type[models.Model]]:
    found = [m for m in apps.get_models() if m.__module__.startswith("kitchentrace.")]
    return sorted(found, key=lambda m: (m._meta.app_label, m.__name__))


def _column_type(field: Any) -> str:
    if field.is_relation:
        target = field.target_field
        return _column_type(target)
    return COLUMN_TYPES.get(field.get_internal_type(), "string")


def _column(field: Any) -> str:
    keys = []
    if field.primary_key:
        keys.append("PK")
    if field.is_relation:
        keys.append("FK")
    if field.unique and not field.primary_key:
        keys.append("UK")
    line = f"{_column_type(field)} {field.column}"
    if keys:
        line += " " + ", ".join(keys)
    if (field.null or field.blank) and not field.primary_key:
        line += ' "optional"'
    return line


def _relation(model: type[models.Model], field: Any) -> str:
    if field.many_to_many:
        shape = "}o--o{"
    elif field.one_to_one:
        shape = "|o--o|" if field.null else "|o--||"
    else:
        shape = "}o--o|" if field.null else "}o--||"
    return f"{model.__name__} {shape} {field.related_model.__name__} : {field.name}"


def _drawn(field: Any, names: set[str]) -> bool:
    """A relation to a project model. A many-to-many link with its own join model is drawn there."""
    target = getattr(field, "related_model", None)  # None for a generic foreign key
    if (
        field.auto_created
        or not field.is_relation
        or target is None
        or target.__name__ not in names
    ):
        return False
    if field.many_to_many:
        return bool(field.remote_field.through._meta.auto_created)
    return bool(field.concrete)


def _erd_block(area: list[type[models.Model]], names: set[str], *, with_org: bool) -> str:
    entities: list[str] = []
    relations: list[str] = []
    for model in area:
        entities.append(f"{model.__name__} {{")
        entities.extend(f"    {_column(f)}" for f in model._meta.concrete_fields)
        entities.append("}")
        for field in model._meta.get_fields():
            if not _drawn(field, names):
                continue
            target = getattr(field.related_model, "__name__", "")
            if not with_org and field.name == "org" and target == "Organization":
                continue
            relations.append(_relation(model, field))
    lines = [*relations, *entities]
    return "\n".join(["```mermaid", "erDiagram", *(f"    {line}" for line in lines), "```"])


def erd() -> str:
    """One entity diagram for each app, then one for all tables.

    Each diagram shows the columns of its models and each relation between project models.
    A relation to a Django table, such as `Group` or `ContentType`, is left out. The column stays.
    An app diagram leaves out the `org` relation of each tenant table, because every one has it.
    """
    models_ = _project_models()
    names = {m.__name__ for m in models_}
    # In the order of INSTALLED_APPS, which follows the flow of the food
    used = {m._meta.app_label for m in models_}
    labels = [config.label for config in apps.get_app_configs() if config.label in used]
    sections = [HEADER]
    for label in labels:
        area = [m for m in models_ if m._meta.app_label == label]
        title = apps.get_app_config(label).verbose_name
        sections += [f"### {title}", _erd_block(area, names, with_org=label == "accounts")]
    sections += ["### All tables", _erd_block(models_, names, with_org=True)]
    return "\n\n".join(sections) + "\n"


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
        ERD_FILE: erd(),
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
