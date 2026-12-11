# PR-11: audit chain and private evidence files

Goal: a changed audit entry is visible, and no uploaded file is public.

| Item | Value |
| --- | --- |
| Branch | `pr-11-audit-evidence` |
| Depends on | PR-10 |
| Defects closed | the upload risk, the public file risk, and the audit risk of `overview.md` |
| User review before merge | no |

## Read first

- Sections 7 and 11 of `contracts.md`.
- `kitchentrace/evidence/models.py`, `audit.py`, and `views.py`.
- `kitchentrace/urls.py`, the lines for `MEDIA_URL`.
- Each file field: `grep -rn -e ImageField -e FileField kitchentrace --include=models.py`.

## Present state

- Any code can update or delete an `AuditEntry`.
- An upload accepts each file type and each size.
- With `DEBUG` on, Django serves each uploaded file without a login. With `DEBUG` off, no file is reachable.
- The report view builds its data inside the view function.

## Files

| Path | Action | Notes |
| --- | --- | --- |
| `kitchentrace/evidence/models.py` | edit | `AuditEntry` chain fields and write rules. `EvidenceItem` file fields |
| `kitchentrace/evidence/audit.py` | edit | `AuditLog.record` computes `seq`, `prev_hash`, and `entry_hash` |
| `kitchentrace/evidence/storage.py` | create | `private_storage`, `evidence_path`, `validate_upload`, `ALLOWED_UPLOADS` |
| `kitchentrace/evidence/dossier.py` | create | `Dossier`, `DossierBuilder` |
| `kitchentrace/evidence/views.py` | edit | `EvidenceFileView`. `DossierView` uses the builder |
| `kitchentrace/incidents/views.py`, `kitchentrace/operations/views.py` | edit | `HoldFileView`, `DeliveryLinePhotoView` |
| `kitchentrace/evidence/management/commands/verify_audit_chain.py` | create | See the contract below |
| `kitchentrace/operations/models.py`, `kitchentrace/incidents/models.py` | edit | The two image fields become private file fields |
| each `migrations/0002_*.py` | create | Normal migrations. No reset in this PR |
| `kitchentrace/settings/base.py`, `test.py` | edit | `STORAGES["private"]`, the two `KT_` variables, no `MEDIA_URL` |
| `kitchentrace/urls.py` | edit | Remove the `static(settings.MEDIA_URL, ...)` lines |
| the forms with a file field | edit | Each file field uses `validate_upload` |
| `templates/evidence/list.html`, `dossier.html`, `templates/incidents/holds.html` | edit | Links to the file views, and the digest on the report |
| `pyproject.toml` | edit | Remove `pillow`, because no `ImageField` stays |
| `.env.example`, `docker-compose.yml`, `.gitignore` | edit | `KT_PRIVATE_MEDIA_ROOT`, a volume for it, and `private_media/` |
| `tests/views/routes.py` | edit | Three rows for the file views |

## Audit chain

- `AuditLog.record` runs in a transaction and first locks the organization row with `select_for_update()`.
- It reads the last entry of the organization, and sets `seq` to the last `seq` plus 1.
- It computes `entry_hash` with the formula of section 11. The timestamp text is UTC with microseconds.
- `AuditEntry.save()` raises `TypeError` for a row that exists. `AuditEntry.delete()` raises `TypeError`.
- The queryset of `AuditEntry` raises `TypeError` in `update()`, `delete()`, and `bulk_update()`.
- The keys `actor` and `incident` change to `PROTECT`, because a `SET_NULL` change breaks the hash.
- The migration adds the three fields as nullable, and fills them for each present row in the order `timestamp`, `id`.
- The last operation of the migration sets `seq` to not null.

```python
# verify_audit_chain
class Command(BaseCommand):
    """Usage: manage.py verify_audit_chain [--org ID]
    Recomputes each hash in `seq` order for each organization.
    Prints `ok <org id> <number of entries>` for a good chain.
    Raises CommandError with the organization and the first bad `seq` for a broken chain."""
```

## Files and uploads

- `STORAGES["private"]` is a `FileSystemStorage` at `KT_PRIVATE_MEDIA_ROOT` with no base URL. The test configuration uses `InMemoryStorage`.
- `evidence_path` returns `<org id>/<model name>/<32 hex characters><extension>`.
- `validate_upload` accepts the four extensions of `ALLOWED_UPLOADS`, and compares the first bytes of the file with the table.
- It refuses a file larger than `KT_MAX_UPLOAD_BYTES`. The default is 10 MB.
- The form stores the name that the user gave in `file_name`, and the SHA-256 of the content in `file_sha256`.
- A file view loads its row with `for_org`, so a user of another organization gets 404.
- A file view returns a `FileResponse` with the content type of the extension and the header `X-Content-Type-Options: nosniff`.
- The field `HoldAction.evidence` gets the new name `evidence_file`.

## Report

- `DossierBuilder(incident).build()` returns the `Dossier` of section 11, with the rows of `HopTable` for the suspect lots.
- `digest` is the SHA-256 of a canonical JSON text of the report content, with sorted keys.
- The JSON text holds ids, states, texts, and file hashes. It holds no render time.
- The report page shows the digest, and the CSV response has the header `X-Dossier-Digest`.

## Steps

1. Write the tests of the table below. Make sure that they fail.
2. Add the chain fields, the write rules, and the migration with the fill step.
3. Change `AuditLog.record`, and write the command.
4. Write `storage.py`, and change the three file fields and the forms.
5. Write the three file views, and remove the `MEDIA_URL` lines.
6. Write `dossier.py`, and move the report view to it.
7. Remove `pillow`, and run `uv lock`.
8. Run the proof commands.

## Tests

| Test | File | Asserts |
| --- | --- | --- |
| `test_entry_hash_formula` | `tests/unit/test_audit_hash.py` | The hash of a fixed payload equals a value that the test computes with `hashlib` |
| `test_record_links_to_previous_entry` | `tests/services/test_audit_log.py` | The second entry has `seq` 2 and the hash of the first entry as `prev_hash` |
| `test_chains_of_two_orgs_are_separate` | same | Both organizations start with `seq` 1 |
| `test_entry_refuses_update` | same | A second `save()` raises `TypeError` |
| `test_entry_refuses_delete` | same | `delete()` on the row and on the queryset raises `TypeError` |
| `test_chain_command_passes` | same | The command prints `ok` for the seed data |
| `test_chain_command_finds_raw_edit` | same | After a raw SQL `UPDATE` of one `detail`, the command raises `CommandError` with that `seq` |
| `test_upload_refuses_html` | `tests/unit/test_upload_rules.py` | A file `x.html` raises `ValidationError` |
| `test_upload_refuses_wrong_first_bytes` | same | HTML content with the name `x.png` raises `ValidationError` |
| `test_upload_refuses_large_file` | same | A file of 11 MB raises `ValidationError` |
| `test_upload_accepts_png_jpeg_pdf` | same | One small file of each type passes |
| `test_evidence_path_is_random` | same | Two calls with one name give two paths, and no path holds the given name |
| `test_evidence_upload_stores_name_and_hash` | `tests/views/test_evidence.py` | The row holds the given name and the SHA-256 of the content |
| `test_file_view_serves_own_org` | same | 200, the right content type, and the `nosniff` header |
| `test_file_view_of_other_org_is_404` | same | 404 for each of the three file views |
| `test_file_view_needs_login` | same | An anonymous GET returns 302 to the login page |
| `test_media_url_is_gone` | same | `GET /media/x.png` returns 404 with `DEBUG` on |
| `test_dossier_digest_is_stable` | `tests/services/test_dossier.py` | Two builds give one digest |
| `test_dossier_digest_changes_with_evidence` | same | A new evidence item gives a new digest |

## Proof

- [ ] Unit: `uv run pytest` passes on SQLite, and the CI matrix passes on PostgreSQL.
- [ ] Unit: `uv run python manage.py verify_audit_chain` prints one `ok` line after the two seed commands.
- [ ] Unit: `grep -rn -e MEDIA_URL -e ImageField kitchentrace` prints nothing.
- [ ] Live: as `demo_storekeeper`, close a hold with a photo. As `demo_incident_manager`, open the photo link. Pass: the image shows.
- [ ] Live: open the same URL in a private window. Pass: the login page shows.
- [ ] Live: upload a file with the name `note.html` as evidence. Pass: the form shows an error, and the evidence list has no new row.
- [ ] Live: open `/incidents/1/report/` two times. Pass: both pages show the same digest.
- [ ] Perf: skip, because no hot path changes.

## Do not

- Do not write an audit entry outside `AuditLog.record`.
- Do not serve a file through the web server path or a public URL.
- Do not read image content with an image library. The first bytes are sufficient.
