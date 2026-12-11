import hashlib
import json
from datetime import UTC, datetime

from kitchentrace.evidence.audit import entry_hash_of


def test_entry_hash_formula():
    when = datetime(2026, 3, 4, 5, 6, 7, 8, tzinfo=UTC)
    payload = json.dumps(
        {
            "seq": 2,
            "org": 7,
            "actor": 9,
            "action": "hold.create",
            "object_type": "holdaction",
            "object_id": "5",
            "detail": "Kho lạnh",
            "incident": 3,
            "timestamp": "2026-03-04T05:06:07.000008+00:00",
        },
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    expected = hashlib.sha256(("abc" + payload).encode("utf-8")).hexdigest()
    got = entry_hash_of(
        prev_hash="abc",
        seq=2,
        org_id=7,
        actor_id=9,
        action="hold.create",
        object_type="holdaction",
        object_id="5",
        detail="Kho lạnh",
        incident_id=3,
        timestamp=when,
    )
    assert got == expected
