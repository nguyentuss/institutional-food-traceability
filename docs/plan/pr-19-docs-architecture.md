# PR-19: architecture documents that follow the code

Goal: each architecture diagram matches the code, and CI stops a diagram that drifts.

| Item | Value |
| --- | --- |
| Branch | `pr-19-docs-architecture` |
| Depends on | PR-12, PR-13 |
| Defects closed | none |
| User review before merge | no |

## Read first

- `contracts.md` in full. The pages describe the code that exists, and `contracts.md` is the map.
- `docs/ARCHITECTURE.md`, `docs/DOMAIN_MODEL.md`, `docs/TESTING.md`, `docs/UI_AUDIT.md`, and `DESIGN.md`.
- `mkdocs.yml` and `tools/render_mermaid.py` from PR-04.
- The document rules in `conventions.md`.

## Files

| Path | Action | Notes |
| --- | --- | --- |
| `kitchentrace/core/management/commands/export_diagrams.py` | create | See the contract below |
| `docs/architecture/overview.md` | create | Context diagram, layer diagram, and the rules between layers |
| `docs/architecture/domain-model.md` | create | Entity diagram, class diagram, and the tenant rule |
| `docs/architecture/lineage.md` | create | The graph model, the rule table, and the sequence of one trace request |
| `docs/architecture/workflows.md` | create | The three generated state diagrams, with the guard table |
| `docs/architecture/deployment.md` | create | Deployment diagram and the environment variables |
| `docs/architecture/generated/` | create | Output of the command. Three files |
| `docs/security/auth-and-roles.md` | create | Login sequence, session rules, and the generated permission table |
| `docs/security/generated/permission-matrix.md` | create | Output of the command |
| `docs/dev/setup.md`, `docs/dev/testing.md` | create | Local setup, and the test layout with one example for each folder |
| `docs/design/ui.md` | create | Tokens, partials, and the rules of `DESIGN.md` and `docs/UI_AUDIT.md` |
| `docs/adr/0001-*.md` to `0008-*.md` | create | See the record table |
| `docs/ARCHITECTURE.md`, `DOMAIN_MODEL.md`, `TESTING.md`, `UI_AUDIT.md`, `DESIGN.md` | delete | After the move of their content |
| `mkdocs.yml` | edit | The new menu, and `pymdownx.snippets` for the generated files |
| `.github/workflows/docs.yml` | edit | One step that runs the command with `--check` |
| `README.md` | edit | Links to the architecture pages |

## Diagrams

| Number | Page | Diagram | Mermaid type | Source |
| --- | --- | --- | --- | --- |
| 1 | `overview.md` | System context | `flowchart LR` | by hand |
| 2 | `overview.md` | Layers and packages | `flowchart TB` | by hand |
| 3 | `domain-model.md` | Entities and relations | `erDiagram` | by hand, from section 7 of `contracts.md` |
| 4 | `domain-model.md` | Services, workflows, and the lineage classes | `classDiagram` | by hand |
| 5 | `lineage.md` | One trace request | `sequenceDiagram` | by hand |
| 6 | `workflows.md` | Incident states | `stateDiagram-v2` | generated |
| 7 | `workflows.md` | Hold states | `stateDiagram-v2` | generated |
| 8 | `workflows.md` | Provenance states | `stateDiagram-v2` | generated |
| 9 | `deployment.md` | Containers and volumes | `flowchart LR` | by hand |
| 10 | `auth-and-roles.md` | Login with the second factor | `sequenceDiagram` | by hand |

```python
# export_diagrams
class Command(BaseCommand):
    """Usage: manage.py export_diagrams [--check]
    Writes four Markdown files from the code:
      docs/architecture/generated/incident-states.md    from IncidentWorkflow.TRANSITIONS
      docs/architecture/generated/hold-states.md        from the HoldWorkflow table
      docs/architecture/generated/provenance-states.md  from ProvenanceMachine.ALLOWED
      docs/security/generated/permission-matrix.md      from POLICY
    With --check, writes nothing, prints each file that differs, and raises CommandError for a difference."""
```

- Each generated file starts with one comment line that names the command.
- A transition label in the incident diagram lists the guard class names.
- The permission table has one row for each permission and one column for each role, in enum order.
- A page includes a generated file with the snippet syntax of `pymdownx.snippets`.

## Decision records

Each record has four parts: context, decision, consequences, and status.
Each record has at most one page.

| Number | Decision |
| --- | --- |
| 0001 | Pages from the server with Django templates and htmx, and no single-page frontend |
| 0002 | One package with layers, and one service class for each use case group |
| 0003 | A custom user model, and one membership for each user |
| 0004 | PostgreSQL in production, and SQLite for a local start |
| 0005 | Six provenance states, and a gap node for each missing link |
| 0006 | An audit log with a hash chain for each organization |
| 0007 | Private file storage, served through views with the tenant rule |
| 0008 | Simulated notifications only |

Take each fact of the old pages into the new page that owns the topic, or into a record.
Do not copy a sentence of the old pages. They use a telegraphic style.

## Steps

1. Write the command and its tests, and create the four generated files.
2. Write the architecture pages, one page in one commit.
3. Write the security page, the two developer pages, and the design page.
4. Write the eight records.
5. Delete the five old files, and repair each link.
6. Change `mkdocs.yml` and the docs workflow.
7. Run the proof commands.

## Tests

| Test | File | Asserts |
| --- | --- | --- |
| `test_generated_files_are_current` | `tests/unit/test_export_diagrams.py` | `call_command("export_diagrams", check=True)` raises no error |
| `test_check_finds_a_stale_file` | same | With one extra permission in a patched `POLICY`, the command raises `CommandError` |
| `test_incident_diagram_has_each_transition` | same | The text holds one arrow for each row of `IncidentWorkflow.TRANSITIONS` |
| `test_permission_table_has_each_cell` | same | The table has 22 rows and 7 role columns |

## Proof

- [ ] Unit: `uv run pytest tests/unit/test_export_diagrams.py` passes.
- [ ] Unit: `uv run --group docs mkdocs build --strict` exits with 0 and prints no warning.
- [ ] Unit: `uv run python tools/render_mermaid.py` exits with 0.
- [ ] Unit: `uv run python manage.py export_diagrams --check` exits with 0.
- [ ] Live: run `uv run --group docs mkdocs serve`, and open each architecture page and the security page. Pass: each of the ten diagrams shows as a drawing.
- [ ] Live: add one transition to `IncidentWorkflow.TRANSITIONS` in a scratch edit, and run the command with `--check`. Pass: the command fails and names the file. Then undo the edit.
- [ ] Perf: skip, because the PR changes documents and one command only.

## Do not

- Do not write a state diagram or the permission table by hand.
- Do not describe a plan as a present fact. The pages describe `main`.
- Do not copy the content of `contracts.md`. Link to the code, and explain the reason for each design.
