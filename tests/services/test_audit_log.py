import hashlib
import io

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection

from kitchentrace.evidence.audit import AuditLog
from kitchentrace.evidence.models import AuditEntry
from tests.factories import IncidentFactory


def _log(org):
    return AuditLog(org=org, actor=None)


@pytest.mark.django_db
def test_record_links_to_previous_entry(org):
    first = _log(org).record("a.one")
    second = _log(org).record("a.two")
    assert (first.seq, first.prev_hash) == (1, "")
    assert second.seq == 2
    assert second.prev_hash == first.entry_hash
    assert len(second.entry_hash) == len(hashlib.sha256().hexdigest())


@pytest.mark.django_db
def test_chains_of_two_orgs_are_separate(org, other_org):
    a = _log(org).record("a.one")
    b = _log(other_org).record("a.one")
    assert (a.seq, b.seq) == (1, 1)
    assert b.prev_hash == ""


@pytest.mark.django_db
def test_entry_refuses_update(org):
    entry = _log(org).record("a.one")
    entry.detail = "changed"
    with pytest.raises(TypeError):
        entry.save()
    with pytest.raises(TypeError):
        AuditEntry.objects.filter(pk=entry.pk).update(detail="changed")
    with pytest.raises(TypeError):
        AuditEntry.objects.bulk_update([entry], ["detail"])


@pytest.mark.django_db
def test_entry_refuses_delete(org):
    entry = _log(org).record("a.one")
    with pytest.raises(TypeError):
        entry.delete()
    with pytest.raises(TypeError):
        AuditEntry.objects.filter(pk=entry.pk).delete()
    assert AuditEntry.objects.filter(pk=entry.pk).exists()


@pytest.mark.django_db
def test_incident_with_audit_entries_cannot_be_deleted(org):
    from django.db.models import ProtectedError

    incident = IncidentFactory(org=org)
    _log(org).record("a.one", incident=incident)
    with pytest.raises(ProtectedError):
        incident.delete()


@pytest.mark.django_db
def test_chain_command_passes(seeded):
    out = io.StringIO()
    call_command("verify_audit_chain", stdout=out)
    lines = out.getvalue().strip().splitlines()
    assert len(lines) == 1
    assert lines[0].startswith(f"ok {seeded.pk} ")


@pytest.mark.django_db
def test_chain_command_finds_raw_edit(org):
    for number in range(3):
        _log(org).record(f"a.{number}", detail="before")
    with connection.cursor() as cursor:
        cursor.execute("UPDATE evidence_auditentry SET detail = %s WHERE seq = %s", ["after", 2])
    with pytest.raises(CommandError, match=rf"{org.pk}.*\b2\b"):
        call_command("verify_audit_chain", "--org", str(org.pk), stdout=io.StringIO())
