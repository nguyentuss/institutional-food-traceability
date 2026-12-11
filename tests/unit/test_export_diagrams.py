import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from kitchentrace.core import policy
from kitchentrace.core.enums import Role
from kitchentrace.core.management.commands import export_diagrams
from kitchentrace.incidents.workflow import IncidentWorkflow


def test_generated_files_are_current():
    call_command("export_diagrams", check=True)


def test_check_finds_a_stale_file(monkeypatch):
    table = {p: policy.POLICY.roles_for(p) for p in policy.Permission}
    table[policy.Permission.USER_MANAGE] |= {Role.KITCHEN_STAFF}
    monkeypatch.setattr(policy, "POLICY", policy.Policy(table))
    with pytest.raises(CommandError):
        call_command("export_diagrams", check=True)


def test_incident_diagram_has_each_transition():
    text = export_diagrams.incident_diagram()
    arrows = [
        line
        for line in text.splitlines()
        if line.startswith("    ") and "-->" in line and "[*]" not in line
    ]
    assert len(arrows) == len(IncidentWorkflow.TRANSITIONS)
    for t in IncidentWorkflow.TRANSITIONS:
        assert f"{t.source.name} --> {t.target.name}:" in text


def test_permission_table_has_each_cell():
    rows = [
        line for line in export_diagrams.permission_table().splitlines() if line.startswith("|")
    ]
    header, _rule, *body = rows
    assert len(body) == 22
    assert header.count("|") - 1 == 1 + 7
    assert all(row.count("|") == header.count("|") for row in body)
