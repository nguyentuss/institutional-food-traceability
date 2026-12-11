# PR-04: product documents with diagrams

Goal: a new reader learns the product, its users, and its use cases from pages with drawn diagrams.

| Item | Value |
| --- | --- |
| Branch | `pr-04-docs-product` |
| Depends on | PR-03 |
| Defects closed | none |
| User review before merge | no |

## Read first

- `README.md`, `PRODUCT.md`, and `docs/REQUIREMENTS.md`.
- `docs/research/domain-research.md`, sections 4, 12, 13, 14, 17, and 18.
- The document rules in `conventions.md`.

## Files

| Path | Action | Notes |
| --- | --- | --- |
| `README.md` | rewrite | See the outline below |
| `mkdocs.yml` | create | See the block below |
| `docs/index.md` | create | One paragraph and a link list to the product pages |
| `docs/product/overview.md` | create | Problem, users, scope, and terms. Takes the content of `PRODUCT.md` |
| `docs/product/actors-and-use-cases.md` | create | Actor diagram, use case diagram, and one table for UC1 to UC9 |
| `docs/product/user-journeys.md` | create | Two journeys, each with a sequence diagram |
| `docs/product/requirements.md` | create | FR-001 to FR-015 in full sentences, with one acceptance rule each |
| `PRODUCT.md` | delete | After the move of its content |
| `docs/REQUIREMENTS.md` | delete | After the move of its content |
| `tools/render_mermaid.py` | create | Renders each Mermaid block with `mmdc` |
| `tools/puppeteer.json` | create | `{"args": ["--no-sandbox"]}` for the CI runner |
| `.github/workflows/docs.yml` | create | Strict build and Mermaid render on each PR that changes a document |
| `pyproject.toml` | edit | A dependency group `docs` with `mkdocs-material` |

## Target content

```yaml
# mkdocs.yml
site_name: KitchenTrace Respond
docs_dir: docs
theme:
  name: material
markdown_extensions:
  - admonition
  - tables
  - toc:
      permalink: true
  - pymdownx.superfences:
      custom_fences:
        - name: mermaid
          class: mermaid
          format: !!python/name:pymdownx.superfences.fence_code_format
nav:
  - Home: index.md
  - Product:
      - Overview: product/overview.md
      - Actors and use cases: product/actors-and-use-cases.md
      - User journeys: product/user-journeys.md
      - Requirements: product/requirements.md
not_in_nav: |
  /plan/
  /research/
  /ARCHITECTURE.md
  /DOMAIN_MODEL.md
  /TESTING.md
  /UI_AUDIT.md
```

```python
# tools/render_mermaid.py
def mermaid_blocks(path: Path) -> list[tuple[int, str]]:
    """Each Mermaid block of a Markdown file as (line number, source)."""


def main(argv: list[str] | None = None) -> int:
    """Renders each block of README.md and docs/**/*.md to SVG in a temporary folder.
    Runs `npx -y @mermaid-js/mermaid-cli -p tools/puppeteer.json -i <in> -o <out>`.
    Prints the file and the line of each block that fails, and returns 1 for one or more failures."""
```

README outline, in this order:

1. One paragraph that says what the application does and for whom.
2. A screenshot placeholder line that PR-14 replaces.
3. Quick start: the five commands of the live test setup.
4. Demo script: ten numbered steps from a delivery to the incident report.
5. The seven demo users in a table, without the password.
6. Links to the product pages and to `docs/plan/`.

## Diagrams

Write each diagram as a Mermaid block.
GitHub and MkDocs both draw these block types.

| Page | Diagram | Mermaid type | Content |
| --- | --- | --- | --- |
| `overview.md` | Food flow | `flowchart LR` | Supplier, delivery, lot, batch, meal, session, eating group |
| `actors-and-use-cases.md` | Actors | `flowchart TB` | The seven roles, and the three outside parties that get notifications |
| `actors-and-use-cases.md` | Use cases | `flowchart LR` | Actors on the left, UC1 to UC9 as rounded nodes in one `subgraph` |
| `user-journeys.md` | Normal day | `sequenceDiagram` | Storekeeper, cook, and site manager record UC1, UC2, and UC3 |
| `user-journeys.md` | Incident | `sequenceDiagram` | Report, trace, holds, notifications, and report, from UC4 to UC8 |

Mermaid has no use case diagram type.
Draw each actor as a node with the shape `(["name"])`, and draw each use case as a node with the shape `(("UC1 Log receiving"))`.
Put the use cases inside `subgraph System["KitchenTrace Respond"]`.

The use case table has one row for each use case.

| Id | Name | Main actor |
| --- | --- | --- |
| UC1 | Log receiving | `KITCHEN_STAFF`, `STOREKEEPER` |
| UC2 | Log preparation batch | `KITCHEN_STAFF` |
| UC3 | Bind meal, session, and samples | `KITCHEN_STAFF`, `SITE_MANAGER` |
| UC4 | Report suspicion | each internal role |
| UC5 | Run forward and backward trace | `INCIDENT_MANAGER` |
| UC6 | Place and close holds | `INCIDENT_MANAGER`, then `STOREKEEPER` or `SITE_MANAGER` |
| UC7 | Notify audiences | `INCIDENT_MANAGER` |
| UC8 | Compile authority report | `FOOD_SERVICE_MANAGER` |
| UC9 | Record rejection, substitution, or transfer | `KITCHEN_STAFF`, `STOREKEEPER` |

For each use case, the page gives the input, the output, the exception path, and the screen.
Take these facts from section 13 of the research file and from the URL table in `contracts.md`.

## Steps

1. Add the `docs` dependency group, and run `uv lock`.
2. Write `mkdocs.yml`, `tools/render_mermaid.py`, and `tools/puppeteer.json`.
3. Write the four product pages and `docs/index.md`.
4. Rewrite `README.md` with the outline above.
5. Delete `PRODUCT.md` and `docs/REQUIREMENTS.md`, and repair each link to them.
6. Write `.github/workflows/docs.yml` with two steps: the strict build and the render script.
7. Run the proof commands.

The docs workflow runs on a pull request that changes `docs/**`, `README.md`, `mkdocs.yml`, or `tools/render_mermaid.py`.
It installs with `uv sync --frozen --group docs`.
PR-20 adds the publish job.

## Tests

| Test | Asserts |
| --- | --- |
| `test_mermaid_blocks_finds_each_block` | The function returns two blocks with the right line numbers for a text with two blocks |
| `test_mermaid_blocks_ignores_other_code` | A `python` block gives no result |

Put both tests in `tests/test_repo_hygiene.py`.

## Proof

- [ ] Unit: `uv run pytest tests/test_repo_hygiene.py` passes.
- [ ] Unit: `uv run --group docs mkdocs build --strict` exits with 0 and prints no warning.
- [ ] Unit: `uv run python tools/render_mermaid.py` exits with 0 for all five diagrams and for the diagrams in `docs/plan/`.
- [ ] Live: run `uv run --group docs mkdocs serve`, and open the four product pages. Pass: each of the five diagrams shows as a drawing.
- [ ] Live: after the push, open `README.md` and `docs/product/actors-and-use-cases.md` on GitHub. Pass: each diagram shows as a drawing.
- [ ] Perf: skip, because the PR changes documents only.

## Do not

- Do not describe a feature that a later PR builds as a present feature. Mark it as planned, with the PR id.
- Do not write the architecture pages. PR-19 owns them.
- Do not put the demo password in a document.
