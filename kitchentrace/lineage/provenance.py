"""The six-state provenance machine. Each change of a stored provenance goes through `change`."""

from collections.abc import Mapping
from datetime import date, datetime

from django.db import models, transaction
from django.utils import timezone

from kitchentrace.accounts.models import User
from kitchentrace.core.enums import Provenance
from kitchentrace.core.errors import ProvenanceError
from kitchentrace.operations.models import ProvenanceChange

P = Provenance

# provenance values that count as a gap, and the subset that stays unknown
GAP_STATES = (P.MISSING, P.UNCERTAIN, P.CONFLICTING)
UNKNOWN_STATES = (P.MISSING, P.CONFLICTING)

__all__ = [
    "GAP_STATES",
    "UNKNOWN_STATES",
    "ProvenanceError",
    "ProvenanceMachine",
    "confirmed_fields",
]


def _jsonable(value: object) -> object:
    if isinstance(value, datetime | date):
        return value.isoformat()
    if value is None or isinstance(value, bool | int | float | str):
        return value
    return str(value)


class ProvenanceMachine:
    # None means a new record
    ALLOWED: Mapping[Provenance | None, frozenset[Provenance]] = {
        None: frozenset({P.CONFIRMED, P.PROBABLE, P.UNCERTAIN, P.MISSING, P.CONFLICTING}),
        P.MISSING: frozenset({P.PROBABLE, P.CONFIRMED, P.CONFLICTING}),
        P.PROBABLE: frozenset({P.CONFIRMED, P.UNCERTAIN, P.CONFLICTING, P.OUTDATED}),
        P.UNCERTAIN: frozenset({P.PROBABLE, P.CONFIRMED, P.CONFLICTING, P.OUTDATED}),
        P.CONFIRMED: frozenset({P.CONFLICTING, P.OUTDATED}),
        P.CONFLICTING: frozenset({P.CONFIRMED, P.PROBABLE, P.OUTDATED}),
        P.OUTDATED: frozenset(),
    }
    REQUIRED_FIELDS: Mapping[Provenance, tuple[str, ...]] = {
        P.CONFIRMED: ("author", "event_time", "entry_time", "artifact_ref"),
        P.PROBABLE: ("basis", "corroborator"),
        P.UNCERTAIN: ("note", "accepted_by"),
        P.MISSING: ("marker",),
        P.CONFLICTING: ("value_a", "value_b", "resolution_state"),
        P.OUTDATED: ("superseded_by",),
    }

    @classmethod
    def require(
        cls, source: Provenance | None, target: Provenance, fields: Mapping[str, object]
    ) -> None:
        """Raises ProvenanceError for an illegal change or for a missing field."""
        if target not in cls.ALLOWED.get(source, frozenset()):
            raise ProvenanceError(f"Không thể đổi nguồn gốc từ {source} sang {target}.")
        missing = [name for name in cls.REQUIRED_FIELDS[target] if not fields.get(name)]
        if missing:
            raise ProvenanceError(f"Trạng thái {target} cần các trường: {', '.join(missing)}.")

    @classmethod
    @transaction.atomic
    def change(
        cls,
        obj: models.Model,
        target: Provenance,
        *,
        fields: Mapping[str, object],
        actor: User | None,
        attr: str | None = "provenance",
        source: Provenance | None = None,
    ) -> ProvenanceChange:
        """Calls `require`, sets `obj.<attr>` and saves the object, and creates the ProvenanceChange row.
        With `attr=None`, the provenance is a computed value, the caller gives its old value as `source`,
        and the method only records the change."""
        if attr is not None:
            source = Provenance(getattr(obj, attr))
        cls.require(source, target, fields)
        if attr is not None:
            setattr(obj, attr, target)
            obj.save(update_fields=[attr])
        org = obj.org if hasattr(obj, "org") else obj.delivery.org  # type: ignore[attr-defined]  # a child row of a delivery
        return ProvenanceChange.objects.create(
            org=org,
            target=obj,
            from_state=source or "",
            to_state=target,
            fields={name: _jsonable(value) for name, value in fields.items()},
            actor=actor,
        )


def confirmed_fields(actor: User | None, artifact: str = "logbook") -> dict[str, object]:
    now = timezone.now()
    return {"author": str(actor), "event_time": now, "entry_time": now, "artifact_ref": artifact}
