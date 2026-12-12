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


def _project_models():
    from django.apps import apps

    return [m for m in apps.get_models() if m.__module__.startswith("kitchentrace.")]


def _diagrams(text):
    """The heading and the body of each Mermaid block in the generated file."""
    parts = {}
    heading = None
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("### "):
            heading = line[4:]
        if line == "```mermaid":
            end = lines.index("```", i)
            parts[heading] = "\n".join(lines[i + 1 : end])
    return parts


def test_erd_has_each_model_of_the_project():
    text = export_diagrams.erd()
    full = _diagrams(text)["All tables"]
    assert full.splitlines()[0] == "erDiagram"
    for model in _project_models():
        assert f"    {model.__name__} {{" in full


def test_erd_has_one_diagram_for_each_app_with_its_models():
    parts = _diagrams(export_diagrams.erd())
    for model in _project_models():
        area = parts[model._meta.app_config.verbose_name]
        assert f"    {model.__name__} {{" in area


def test_erd_areas_leave_out_the_organization_link_but_keep_the_column():
    parts = _diagrams(export_diagrams.erd())
    assert "Lot }o--|| Organization : org" not in parts["Operations"]
    assert "bigint org_id FK" in parts["Operations"]
    assert "Membership }o--|| Organization : org" in parts["Accounts"]
    assert "Lot }o--|| Organization : org" in parts["All tables"]


def _shown_relations():
    """Relations the diagram draws: to a project model, and many-to-many only without a join model."""
    names = {m.__name__ for m in _project_models()}
    for model in _project_models():
        for field in model._meta.get_fields():
            if field.auto_created or not field.is_relation:
                continue
            if field.related_model is None or field.related_model.__name__ not in names:
                continue
            if field.many_to_many and not field.remote_field.through._meta.auto_created:
                continue
            if field.concrete or field.many_to_many:
                yield model.__name__, field


def test_erd_has_each_relation_with_its_field_name():
    text = export_diagrams.erd()
    relations = list(_shown_relations())
    assert relations
    for name, field in relations:
        line = next(
            row
            for row in text.splitlines()
            if row.endswith(f" : {field.name}") and row.strip().startswith(name + " ")
        )
        assert line.strip().split()[2] == field.related_model.__name__


def test_erd_leaves_out_django_tables_and_drawn_join_models():
    text = export_diagrams.erd()
    for name in ("Group", "Permission", "ContentType"):
        assert f" {name} :" not in text
    assert "Meal }o--o{ PreparationBatch" not in text
    assert "MealBatch }o--|| PreparationBatch : batch" in text


def test_erd_marks_keys_and_optional_columns():
    text = export_diagrams.erd()
    assert "        bigint id PK" in text
    assert "        bigint org_id FK" in text
    assert '        string external_code "optional"' in text


def test_erd_shows_many_to_many_relations():
    text = export_diagrams.erd()
    assert "    Incident }o--o{ Lot : suspect_lots" in text
