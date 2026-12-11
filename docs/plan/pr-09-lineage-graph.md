# PR-09: one lineage graph for each trace

Goal: one traversal serves each page, uses a fixed number of queries, and cannot leave its organization.

| Item | Value |
| --- | --- |
| Branch | `pr-09-lineage-graph` |
| Depends on | PR-08 |
| Defects closed | B2 in full |
| User review before merge | no |

## Read first

- Section 9 of `contracts.md`.
- `kitchentrace/lineage/engine.py` and `kitchentrace/lineage/tree.py` in full.
- `kitchentrace/lineage/views.py`, `templates/trace/_lineage.html`, and the script in `templates/trace/explorer.html`.
- Each caller: `grep -rn -e forward_trace -e backward_trace -e exposure_scope -e forward_tree -e backward_tree kitchentrace tests`.

## Present state

- `engine.py` and `tree.py` walk the same data in two ways, each with its own provenance rules.
- Both load rows inside loops. The forward trace of the pork lot uses 14 queries.
- `forward_trace(lot_id)` takes a bare id and applies no organization filter.
- A hop is a dictionary with a tuple, and templates read it by index.

## Files

| Path | Action | Notes |
| --- | --- | --- |
| `tests/golden/traces.json` | create | Recorded from the old code, as the first commit |
| `kitchentrace/lineage/graph.py` | create | `NodeKind`, `NodeKey`, `Node`, `Edge`, `LineageGraph` |
| `kitchentrace/lineage/rules.py` | create | `ProvenanceRules`, the rule table of section 9 |
| `kitchentrace/lineage/builder.py` | create | Row types, `assemble_forward`, `assemble_backward`, `LineageGraphBuilder` |
| `kitchentrace/lineage/service.py` | create | `Exposure`, `TraceResult`, `TraceService` |
| `kitchentrace/lineage/presenters.py` | create | `HopRow`, `HopTable` |
| `kitchentrace/lineage/layout.py` | create | `TreeLayout` |
| `kitchentrace/lineage/views.py` | edit | The four trace views use `TraceService` |
| `kitchentrace/incidents/views.py` | edit | The detail view and the trace view use `TraceService` |
| `kitchentrace/evidence/views.py` | edit | The report and the CSV use `HopTable` |
| `kitchentrace/operations/management/commands/evaluate.py` | edit | Uses `TraceService` |
| `templates/trace/_lineage.html`, `forward.html`, `backward.html`, `explorer.html` | edit | Read `HopRow` attributes |
| `templates/incidents/detail.html`, `trace.html`, `templates/evidence/dossier.html` | edit | Read `Exposure` and `HopRow` attributes |
| `kitchentrace/lineage/engine.py`, `tree.py` | delete | After the last caller moves |
| `pyproject.toml` | edit | Dev dependency `hypothesis`. Remove the last ruff ignore line for blind `except` |

## Golden file

Record the results of the old code before any other change.

```json
{
  "forward": {"<lot id>": [["batch", 3, "CONFIRMED"], ["lot", 1, "MISSING"]]},
  "backward_session": {"<session id>": [["lot", 1, "MISSING"], ["session", 1, "CONFIRMED"]]},
  "backward_meal": {"<meal id>": [["meal", 1, "CONFIRMED"]]},
  "gap_counts": {"backward_session": {"<session id>": 1}, "backward_meal": {"<meal id>": 0}}
}
```

1. Create a new database, and run the two seed commands.
2. For each lot, session, and meal of the seed organization, call the old trace function.
3. Store the sorted set of `[type, id, provenance]` for each hop that is not a gap.
4. Store the number of gap hops for each backward root.
5. Write the file with a throwaway script, commit the file, and paste the script into the PR description.

## Design rules

- `assemble_forward` and `assemble_backward` are pure functions of `LineageRows`. They use no query and no model class.
- `LineageGraphBuilder` loads one level with one query, with `__in` filters and `select_related`.
- Each query of the builder starts from `for_org(self.org)`.
- `TraceService.forward` raises `CrossOrgLink` for a lot of another organization. The backward method does the same for a session or a meal.
- An incident with three suspect lots gives one graph with three roots, and one `Exposure`.
- A lot with two delivery lines gives two delivery edges. The old engine showed the first line only.
- `TreeLayout.compute()` keeps the key names that the explorer script reads today. Read the script before you write the layout.
- The CSV header stays `hop_type,id,label,provenance,basis`.

Query plan of the builder:

| Direction | Query | Rows |
| --- | --- | --- |
| forward | 1 | the root lots, with product and supplier |
| forward | 2 | `BatchLotUse` for the lots, with the batch |
| forward | 3 | `MealBatch` for the batches, with the meal |
| forward | 4 | `SessionMeal` for the meals, with the session and its location |
| backward | 1 | the root sessions with location, or the root meals |
| backward | 2 | `SessionMeal` for the sessions, with the meal |
| backward | 3 | `MealBatch` for the meals, with the batch |
| backward | 4 | `BatchLotUse` for the batches, with the lot, its product, and its supplier |
| backward | 5 | `DeliveryLine` for the lots, with the delivery and its supplier |

## Steps

1. Record and commit `tests/golden/traces.json`.
2. Write `graph.py` and `rules.py`, with their unit tests.
3. Write the row types and the two assemble functions, with the gap tests and the property test.
4. Write `LineageGraphBuilder` and `TraceService`, with the golden test and the query count tests.
5. Write `HopTable` and `TreeLayout`.
6. Move the four trace views, and then the incident views, the report, and `evaluate.py`.
7. Change the templates to attribute access.
8. Delete `engine.py` and `tree.py`, and delete the old parity test.
9. Port each ground truth test of `tests/services/test_trace.py` to the new API. Keep each assertion.
10. Run the proof commands.

## Tests

| Test | File | Asserts |
| --- | --- | --- |
| one test for each row of the rule table | `tests/unit/test_lineage_rules.py` | The rule returns the provenance and the basis of section 9 |
| `test_weakest_order` | `tests/unit/test_enums.py` | `Provenance.weakest` follows the order of section 2 |
| one test for each row of the gap table | `tests/unit/test_lineage_assemble.py` | The graph holds one gap node with the label of section 9 |
| `test_session_without_roster_gives_missing_group` | same | The group edge has `MISSING` |
| `test_shared_meal_is_one_node` | same | A meal that two batches reach is one node with two edges |
| `test_each_edge_has_both_nodes` | same | A Hypothesis test: each edge of a random graph points to two nodes of the graph |
| `test_forward_and_backward_agree` | same | A Hypothesis test: a session is in the forward result of a lot exactly in the case that the lot is in the backward result of the session |
| `test_forward_matches_golden[lot]` | `tests/services/test_trace_service.py` | The set of rows without gaps equals the golden set |
| `test_backward_matches_golden[root]` | same | The golden set is a subset of the new set. Each extra row is a batch, a delivery, or a supplier |
| `test_backward_gap_count_matches_golden[root]` | same | The number of gap rows equals the golden number |
| `test_forward_uses_at_most_6_queries` | same | `django_assert_max_num_queries(6)` for the pork lot |
| `test_backward_uses_at_most_6_queries` | same | The same limit for the session with the roster `R-D1` |
| `test_trace_refuses_other_org` | same | A lot of `other_org` raises `CrossOrgLink` |
| `test_exposure_sums_headcount` | same | The headcount equals the sum over the sessions of the result |
| `test_multi_root_trace_is_a_union` | same | Two lots give the union of their two single results |
| `test_explorer_uses_at_most_20_queries` | `tests/views/test_trace_views.py` | `GET /trace/?lot=<pork id>` stays under the limit |
| `test_report_csv_has_stable_header` | `tests/views/test_evidence.py` | The first CSV line equals the header above |

Hypothesis builds a random `LineageRows` value with at most 6 rows for each row type.

## Proof

- [ ] Unit: `uv run pytest` passes, and coverage is 85% or more.
- [ ] Unit: `grep -rn -e forward_trace -e backward_trace -e forward_tree kitchentrace` prints nothing.
- [ ] Live: record `uv run python manage.py evaluate` on `main` first. Run it on the branch. Pass: each metric value is equal.
- [ ] Live: as `demo_incident_manager`, open `/trace/`, select the lot `LOT-HP-0610-A`, and select one node. Pass: the tree shows each node one time, and the side panel shows the node details.
- [ ] Live: download `/incidents/1/report/?format=csv`. Pass: the file has the header above and one row for each row of the trace table.
- [ ] Live: as a user of a second organization, open `/trace/forward/<pork id>/`. Pass: the page is the 404 page.
- [ ] Perf: the metric is SQL queries. The baseline is 14 for the forward trace and 70 for `GET /trace/`. Fail: more than 6 for a trace, or more than 20 for the page.

## Do not

- Do not change a provenance rule. The golden test must pass with the rules of the old engine.
- Do not change the page design of the explorer. PR-17 owns it.
- Do not keep `engine.py` as a wrapper around the new code.
