# HRIS Import Preview

A small Django application for the Diversio Engineer I exercise. Upload an HRIS CSV
export in the browser and get an import preview: total source rows, the employees
accepted for analysis, row-level validation errors with source row numbers, root
employees, managers with their direct-report counts, and employees that are part of a
reporting cycle. Everything is analysed before anything is written to a database.

## Setup and run

Requirements: Python 3.13 (3.10+ works), and Docker if you want the container route.

### Locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python manage.py migrate      # creates the ImportRun table in a local SQLite file
python manage.py runserver
```

Open http://127.0.0.1:8000/ and upload `imports/tests/fixtures/sample_hris.csv`.

No environment variables are needed for local use. Copy `.env.example` to `.env` if
you want to change anything, then load it with `set -a; source .env; set +a` before
running `manage.py`. Keep `DATABASE_URL` in quotes as in the example; Neon URLs contain
`&`, which the shell would otherwise treat as a command separator.

### With Docker

```bash
cp .env.example .env          # edit DATABASE_URL, or delete the line to use SQLite
docker compose up --build
```

The container runs `migrate` and then gunicorn on http://localhost:8000/.

### Postgres / Neon

Set `DATABASE_URL` to a Postgres connection string (Neon strings already carry
`?sslmode=require`; both the direct and the `-pooler` endpoint work) and
`PERSIST_IMPORT_RUNS=1`. After each successful analysis one
`ImportRun` row is written with counts and timing. Employee data is never stored. If
`DATABASE_URL` is unset the app falls back to a local SQLite file, and if the database
is unreachable the failure is logged and the preview still renders.

## Tests

```bash
python manage.py test
```

Run them without `DATABASE_URL` set so the test database is SQLite. Domain, service and
view tests are `SimpleTestCase`s, which means the upload-to-preview path is proven not
to touch the database; only `test_repository.py` needs one.

| Test module | What it proves |
|---|---|
| `imports/tests/test_parser.py` | BOM handling, quoted commas, trimming and lowercasing, header order, short rows, and the file-level errors (empty, non-UTF-8, missing/duplicate headers, unparsable) |
| `imports/tests/test_validation.py` | `employee_id`/`email` required; a duplicated ID or email rejects every row that shares it |
| `imports/tests/test_hierarchy.py` | manager lookup by ID/email, conflicts, unknown and self managers, invalid rows never act as managers, direct-report counts, cycle members vs employees that merely report into a cycle |
| `imports/tests/test_service.py` | the supplied sample end to end (25 rows, 25 accepted, errors on rows 10 and 21, one root, 13 managers, cycle DIV-1701/1702/1703) and error ordering |
| `imports/tests/test_view.py` | the page renders every section, malformed uploads get a clear message instead of a 500 |
| `imports/tests/test_repository.py` | metadata is stored only after success, is off by default, and a database failure never breaks the page |

## How it works

```
imports/views.py            receives the upload, catches MalformedUpload, renders
imports/services/import_preview.py   runs the passes below in order
imports/domain/parser.py    decode utf-8-sig, csv.DictReader, trim, lowercase emails
imports/domain/validation.py   count IDs/emails across the file, reject invalid identity rows
imports/domain/hierarchy.py    lookups from accepted rows only, manager resolution, edges,
                               roots, direct-report counts, cycle detection
imports/repositories/import_run_repository.py   optional ImportRun write, after analysis
```

The order matters. Duplicate IDs and emails are counted over the whole file first, so
every row sharing a duplicate is rejected, and the lookup tables are built only from
the rows that survived. A rejected row therefore can never be resolved as somebody's
manager. Employees whose manager reference is unknown, conflicting or self-referential
stay accepted but get no reporting edge and are not roots.

Cycle detection treats the edges as a functional graph (each employee has at most one
manager) and walks manager pointers iteratively with three states: unvisited, on the
current path, done. If a walk reaches a node that is on the current path, only the
slice from that node onward is a cycle; anything before it merely reports into the
cycle and is not flagged. Reaching a done node or the end of a chain adds nothing.

Complexity for n rows: parsing, duplicate counting, lookups, manager resolution,
report counts and cycle detection are each one pass, so O(n) time and O(n) memory
overall. The walk is iterative, so a 100,000-employee file with a very deep chain does
not hit the recursion limit. On the sample the whole analysis takes about a
millisecond.

Logging is stdlib `logging` with key=value lines and a per-upload `request_id`; only
counts and timings are logged, never names, emails, rows or the filename.

## Assumptions and known limitations

- Source row numbers are physical line numbers with the header as line 1, so the first
  data row is row 2. This matches what you see in a text editor or spreadsheet.
- A missing or whitespace-only cell is treated as blank; extra columns are ignored.
- Only UTF-8 (with or without BOM) is accepted; other encodings get a clear error.
- If both manager fields are supplied and only one of them resolves, the error names
  the field that failed rather than calling it a conflict.
- Uploads are capped at 20 MB (`MAX_UPLOAD_BYTES`); a 100k-row export is roughly 12 MB.
- The whole file is held in memory during analysis. That is fine at 100k rows; a
  streaming design would be the next step for much larger files.
- Persistence is metadata only and uses a direct Neon connection; a pooled endpoint
  would be the change to make if many workers were added.
- There is no authentication and no styling beyond a few lines of CSS, per the brief.

## Time spent

TODO: fill in the approximate time spent on the implementation, excluding the recording.

## AI tools used

Claude Code was used as a coding agent throughout, together with a few skills.sh skill
files for Django, Docker, Postgres, logging, security and Python testing conventions.
Every file was read, run and tested before it was committed. Examples of how its
suggestions were handled:

- Accepted: decoding the whole upload with `utf-8-sig` up front so a bad byte anywhere
  in the file surfaces as one clear error before any row is processed.
- Changed: the first cycle-detection suggestion was a recursive depth-first search; it
  was replaced with the iterative three-state walk so a very deep reporting chain
  cannot exhaust the recursion limit.
- Rejected: adding pytest, python-dotenv and JSON logging dependencies. The Django test
  runner, `os.environ` and stdlib logging are enough for an application this size.
