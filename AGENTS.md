# AGENTS.md — HRIS Import Preview

Living snapshot of the implementation levers and hard rules for this repository.
Read it before changing code. If a change alters anything recorded here, update this
file **in the same commit** and add a row to the change log at the bottom.

## 1. Purpose

Small Django app for the Diversio "HRIS Import Preview" exercise: upload an HRIS CSV
in the browser and show the total source rows, accepted employees, row-level errors
with source row numbers, root employees, managers with direct-report counts, and
employees that are members of a reporting cycle. Analysis happens before anything is
written to a database.

## 2. Scope

| In scope | Out of scope (per the brief) |
|---|---|
| The six preview outputs above | Authentication or user accounts |
| CSV contract: any header order, quoted values, UTF-8 with/without BOM | Production deployment |
| Trim all values, lowercase emails, case-sensitive IDs | Persisting employees or relationships |
| Identity + manager + cycle rules (section 5) | JavaScript frontend framework |
| Clear error for malformed uploads (no unhandled exception) | Elaborate styling |
| Focused automated tests, README, Docker | Features unrelated to the import preview |

Optional extra kept deliberately small: persist per-upload `ImportRun` metadata
(counts, duration) to Postgres/Neon **after** analysis. Never employee data.

## 3. Architecture invariant

```
HTTP (imports/forms.py, imports/views.py)
  -> imports/services/import_preview.py  (orchestration only)
      -> imports/domain/*                (pure Python, no Django imports)
  -> ImportPreview DTO -> template
  -> optional: imports/repositories/*   (runs only after the DTO exists)
```

- No validation rules in views or forms beyond upload size.
- `imports/domain` must not import Django. Tests for it run without a database.
- A repository/persistence failure is logged and never changes the rendered preview.

## 4. Pipeline order

1. Decode (`utf-8-sig`) and parse with `csv.DictReader`; normalize every row.
2. Count employee IDs and emails across the whole file.
3. Identity validation -> invalid identity rows become errors and are dropped.
4. Build `by_id` / `by_email` lookups **from accepted rows only**.
5. Resolve each accepted employee's manager -> root, valid edge, or manager error.
6. Direct-report counts from valid edges only.
7. Cycle detection on the edge map (iterative, three states).
8. Assemble the immutable `ImportPreview`.

Source row numbers are physical line numbers with the header as line 1, so the first
data row is row 2.

## 5. Hard rules

| Rule | Error code | Enforced in |
|---|---|---|
| `employee_id` and `email` are required | `missing_employee_id`, `missing_email` | domain/validation.py |
| Duplicate ID or email (after normalization) invalidates **every** row sharing it | `duplicate_employee_id`, `duplicate_email` | domain/validation.py |
| Invalid identity rows never enter the lookups or hierarchy | — | domain/hierarchy.py (indexes built from accepted rows) |
| Both manager fields blank -> root | — | domain/hierarchy.py |
| Only `manager_id` -> lookup by ID (case-sensitive) | `manager_not_found` | domain/hierarchy.py |
| Only `manager_email` -> lookup by lowercased email | `manager_not_found` | domain/hierarchy.py |
| Both supplied -> must resolve to the same employee | `manager_reference_conflict` | domain/hierarchy.py |
| One supplied ref resolves, the other does not | `manager_not_found` (names the failing field) | domain/hierarchy.py |
| Employee manages themselves | `self_manager` | domain/hierarchy.py |
| Manager-error employee stays accepted, has no edge, is not a root | — | domain/hierarchy.py |
| Manager = accepted employee with >= 1 valid inbound edge | — | services/import_preview.py |
| Cycle members only; reporting *into* a cycle is not cyclic | — | domain/hierarchy.py |
| Missing or whitespace-only cell = blank; extra columns ignored | — | domain/parser.py |
| Missing/duplicate headers, empty file, non-UTF-8, unparsable CSV -> file-level error | `missing_headers`, `duplicate_headers`, `empty_file`, `invalid_encoding`, `csv_parse_error` | domain/parser.py |
| Upload size cap (`MAX_UPLOAD_BYTES`, default 20 MB) | `file_too_large` | imports/forms.py |

## 6. Decision levers

| Lever | Choice | Tradeoff |
|---|---|---|
| Django version | 5.2 LTS | Longer support, nothing in 6.x needed |
| Passes | Multi-pass, all rows in memory, O(n) time and space | Simple to prove correct; 100k rows is fine |
| Cycle detection | Iterative walk with UNVISITED/VISITING/DONE | No recursion limit; slightly more code than DFS |
| Database | Only after analysis, only `ImportRun` metadata, off by default | Preview never depends on the DB |
| Neon connection | `DATABASE_URL` (`?sslmode=require`), direct or `-pooler` endpoint both verified, `conn_max_age` 600, `conn_health_checks` on; SQLite file when unset | Pooling unnecessary for one process; health check absorbs Neon scale-to-zero |
| Tests | Django test runner (`unittest`), `SimpleTestCase` for non-DB paths | No pytest dependency |
| Logging | stdlib `logging`, key=value events with `request_id` | No JSON logger dependency |
| Config | `os.environ` only, no dotenv package | `set -a; source .env` locally, `env_file` in compose |
| Container | `python:3.13-slim`, non-root, gunicorn | Single image, secrets stay outside |

## 7. Logging standard

Events (INFO unless noted), each carrying `request_id`:
`import_started size_bytes=`, `csv_parsed source_rows= duration_ms=`,
`identity_validation_complete accepted= rejected=`,
`hierarchy_analysis_complete roots= edges= managers= cycle_members= manager_errors=`,
`import_analysis_complete duration_ms=`, WARNING `malformed_upload code=`,
ERROR `import_failed`, `import_run_persisted import_run_id=`, ERROR `persistence_failed error_type=`.

Never log: employee names, emails, manager emails, raw CSV rows, the uploaded filename
(it may name a client), `DATABASE_URL`. Level for the `imports` logger comes from
`IMPORTS_LOG_LEVEL` (default INFO).

## 8. Error code registry

All codes and user-facing message templates live in `imports/domain/codes.py`.
Templates and tests refer to codes, not to message text.

## 9. Test -> behaviour map

| Test module | Proves |
|---|---|
| tests/test_parser.py | BOM, quoted commas, trimming/lowercasing, header order, short rows, encoding/header errors |
| tests/test_validation.py | required fields; duplicates reject every sharing row; invalid rows cannot be managers |
| tests/test_hierarchy.py | manager resolution rules, roots, counts, cycle members vs inbound chains |
| tests/test_service.py | sample file end to end: 25 rows, 25 accepted, errors on rows 10 and 21, root DIV-1001, 13 managers, cycle DIV-1701/1702/1703 |
| tests/test_view.py | form renders, sample renders all sections, malformed uploads get a friendly error (all without a database) |
| tests/test_repository.py | ImportRun stores counts only, nothing on malformed uploads, off by default, a failing save never breaks the page |

## 10. Commit conventions

`feat:`, `fix:`, `test:`, `docs:`, `chore:`, `refactor:`, `build:`; imperative lowercase
subject up to 60 characters; a short prose body only when a decision needs recording;
no trailers. Every commit leaves `python manage.py test` green.

## 11. How to update this file

Any commit that changes a lever, a hard rule, an error code, the pipeline order or the
scope edits the relevant section here in the same commit and appends a change-log row.
Tick the status boxes as milestones land.

## 12. Status

- [x] Django scaffold
- [x] Domain types
- [x] CSV parser
- [x] Identity validation
- [x] Manager resolution
- [x] Edges, roots, direct-report counts
- [x] Cycle detection
- [x] Preview service
- [x] Upload form, view, template
- [x] Malformed upload handling
- [x] Logging
- [x] ImportRun persistence
- [x] Neon / DATABASE_URL settings
- [x] Docker
- [x] README
- [x] Verification checklist passed (tests, sample numbers, malformed uploads, SQLite fallback, unreachable-DB path, `docker compose up`, live Neon persistence from both runserver and the container)

## 13. Change log

| Date | Commit | Change |
|---|---|---|
| 2026-08-18 | initial | File created with the levers and rules from the plan |
| 2026-08-18 | refactor codes registry | Error codes and message templates now live in `imports/domain/codes.py`; `MalformedUpload` moved there from the parser |
| 2026-08-18 | malformed uploads | File-level codes wired end to end; `MAX_UPLOAD_BYTES` setting (20 MB default) added as the only view-side validation; malformed upload renders a 400 banner, unexpected errors a generic 500 message |
| 2026-08-18 | logging | Lifecycle events wired with per-upload `request_id`; filename added to the never-log list; `IMPORTS_LOG_LEVEL` env var |
| 2026-08-18 | persistence | `ImportRun` model + migration, repository with non-fatal save, `PERSIST_IMPORT_RUNS` env flag (default off); the uploaded filename is stored in the DB but still never logged |
| 2026-08-18 | docker + neon | `dj-database-url` settings with SQLite fallback, `DB_CONN_MAX_AGE` env; Dockerfile (python:3.13-slim, non-root, gunicorn), compose runs migrate then gunicorn, `.env.example` gains DATABASE_URL/PERSIST_IMPORT_RUNS |
| 2026-08-18 | verification | Checklist run: 52 tests green, sample renders 25/25/2/1/13/3, malformed uploads return 400 banners, compose smoke passed with SQLite, unreachable DB logs `persistence_failed` and still renders |
| 2026-08-18 | neon live | Verified `migrate` + `ImportRun` writes on Neon (pooler endpoint) locally and from compose; `.env.example` now quotes `DATABASE_URL` because Neon URLs contain `&` and broke `source .env` |
