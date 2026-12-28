# CRASE — Crowd Risk Assessment and Safety Engine

CRASE is an explainable crowd-risk screening application for event and venue planning. It combines structured operational inputs, a deterministic scoring model, practical recommendations and a persistent assessment history in a responsive dashboard.

> **Operational boundary:** CRASE is a decision-support screening aid. It is not an evacuation simulator, statutory capacity calculator, safety certificate or replacement for a competent event-safety professional. Its score weights and thresholds are planning assumptions that must be validated against venue conditions and local requirements.

## What it does

- Captures event profile, expected attendance, usable crowd area, access points and aggregate entry/exit throughput.
- Screens estimated crowd density, peak arrival pressure, nominal exit throughput, staffing, preparedness, weather and selected crowd-movement factors.
- Returns a bounded score from 0 to 100, risk band, transparent contributing factors and recommended actions.
- Stores a complete validated input snapshot alongside each result in SQLite.
- Tracks corrective actions with event/assessment links, accountable operating roles, priorities, due dates and controlled status transitions.
- Uses version-checked updates to prevent stale action writes and records changes in a separate SHA-256 hash-linked history.
- Exposes action filters, pagination and operational summary indicators for overdue and urgent open actions.
- Provides a same-origin operator dashboard to create, review and progress corrective actions.
- Reports persisted assessment trends, average scores and risk-level distribution across bounded UTC date windows.
- Compares up to eight what-if scenarios against a baseline using bounded attendance, area, throughput, staffing and operating-condition adjustments.
- Records assessment creation and deletion in a SHA-256 hash-linked audit chain and exposes full-chain integrity verification.
- Exports up to 5,000 recent assessments as CSV with spreadsheet formula-injection neutralization.
- Provides assessment creation, listing, retrieval and deletion through a JSON API.
- Includes a responsive operator dashboard, health endpoint, API documentation, tests, CI and container configuration.

## Risk bands

| Score | Band |
| ---: | --- |
| 0–24 | Low |
| 25–44 | Guarded |
| 45–69 | High |
| 70–100 | Critical |

The score is capped at 100. Bands describe only CRASE's internal screening output; they are not legal categories or permission to open an event.

## Quick start

Requirements: Python 3.12 or 3.13.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
$env:CRASE_DATABASE_PATH = "data/crase.sqlite3"
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

On macOS or Linux, use `python3 -m venv .venv`, activate with `source .venv/bin/activate`, then export `CRASE_DATABASE_PATH=data/crase.sqlite3`.

Open:

- Dashboard: [http://127.0.0.1:8000](http://127.0.0.1:8000)
- API reference: [http://127.0.0.1:8000/api/docs](http://127.0.0.1:8000/api/docs)
- Health: [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health)

The database directory is created automatically. The native process reads configuration from environment variables; it does not load `.env` automatically.

## Development and tests

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
ruff check .
python -m compileall -q main.py src tests
```

The test suite covers risk calculations and thresholds, validation boundaries, API responses, HTTP error handling, the dashboard route, and persistence across repository restarts.

## Docker Compose

```powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose ps
docker compose logs -f crase
```

The dashboard is available at [http://127.0.0.1:8000](http://127.0.0.1:8000). Compose binds to loopback and stores SQLite data in the named `crase-data` volume. Stop the service with `docker compose down`; the volume is retained. The example environment variables are in [`.env.example`](.env.example).

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| `CRASE_DATABASE_PATH` | `data/crase.sqlite3` | SQLite database location |
| `CRASE_ALLOWED_HOSTS` | Unrestricted if unset | Optional comma-separated host allow list |
| `CRASE_PORT` | `8000` | Host port exposed by Compose |

When setting `CRASE_ALLOWED_HOSTS`, include each hostname users send in the HTTP Host header. Keep the Compose loopback binding unless a secured reverse proxy is configured.

## API

| Method | Path | Description |
| --- | --- | --- |
| GET | `/api/health` | Liveness and version |
| POST | `/api/v1/assessments` | Create and persist an assessment |
| GET | `/api/v1/assessments?limit=20` | List recent assessments (limit 1–100) |
| GET | `/api/v1/assessments/{id}` | Retrieve one assessment |
| POST | `/api/v1/scenarios/compare` | Compare a baseline with up to eight validated stress scenarios |
| POST | `/api/v1/actions` | Create an operational corrective action |
| GET | `/api/v1/actions` | Filter and paginate the action register |
| GET | `/api/v1/actions/{id}` | Retrieve an action |
| PATCH | `/api/v1/actions/{id}` | Update an action using optimistic version control |
| GET | `/api/v1/operations/summary` | Summarize action status, overdue and urgent workload |
| GET | `/api/v1/operations/audit` | Verify and inspect the operational-action hash chain |
| GET | `/api/v1/analytics/overview?days=30` | Aggregate assessment trends for 7–365 UTC days |
| GET | `/api/v1/audit?limit=50` | Verify and inspect the hash-linked audit history |
| GET | `/api/v1/exports/assessments.csv?limit=1000` | Export recent assessment records as spreadsheet-safe CSV |
| DELETE | `/api/v1/assessments/{id}` | Delete one assessment |
| GET | `/api/docs` | OpenAPI / Swagger UI |

The create endpoint validates inputs and rejects unknown fields. Required numeric examples: attendance, venue area, entry/exit counts, aggregate entry/exit throughput, on-site staff, trained safety staff, busiest-window arrival share and PA coverage. Event category, crowd profile, weather and readiness flags have documented defaults in the request schema.

Example request:

```json
{
  "event_name": "Regional sports final",
  "event_type": "sports",
  "expected_attendees": 12000,
  "venue_area_m2": 8000,
  "entry_points": 5,
  "exit_points": 6,
  "entry_capacity_persons_per_minute": 250,
  "exit_capacity_persons_per_minute": 400,
  "on_site_staff": 90,
  "trained_safety_staff": 45,
  "peak_arrival_share": 0.4,
  "public_address_coverage_pct": 95,
  "crowd_profile": "family",
  "weather_risk": "none",
  "alcohol_present": false,
  "prior_crowd_incidents": false,
  "first_aid_team_present": true,
  "emergency_plan_reviewed": true,
  "accessibility_plan_ready": true,
  "counterflow_expected": false
}
```

A successful creation returns HTTP 201 and includes an identifier, UTC timestamp, validated input snapshot, score, risk band, factors and recommendations. Invalid values return HTTP 422; missing records return HTTP 404.

## Advanced analysis, audit and export

### Scenario stress testing

Use `POST /api/v1/scenarios/compare` to calculate a baseline and one to eight named what-if cases without changing saved assessment records. Each case may adjust attendance, usable area, aggregate entry capacity, aggregate exit capacity, staffing, weather and counterflow. Multipliers are bounded by the request schema. The response shows each case's screening score, risk band, delta from baseline, density, ingress utilization, nominal egress ratio, contributing factors and recommended actions. A scenario that moves any derived input outside the validated baseline range is rejected with HTTP 422.

Scenarios are deterministic sensitivity checks. They are not forecasts, probability estimates or an evacuation simulation.

### Audit chain

Every successful assessment creation and deletion appends an audit event in the same SQLite transaction as the underlying data change. Each event is hashed with SHA-256 using the previous event hash and a canonical JSON payload. `GET /api/v1/audit` verifies the entire chain and returns the latest events. A failed verification is an integrity warning. This is tamper-evident logging, not immutable storage: an administrator able to rewrite the database can also rewrite the chain. Preserve database backups and restrict host access.

### CSV export

`GET /api/v1/exports/assessments.csv?limit=1000` exports up to 5,000 recent records. Text cells beginning with spreadsheet formula characters are prefixed to prevent formula execution when opened in common spreadsheet software. The endpoint reports exported and total record counts in response headers.

### Operational action register

The action register turns identified operational gaps into accountable follow-up work. Actions can be linked to an existing assessment, assigned to an operating role, prioritized and given a due date. Event names must match the linked assessment when an assessment ID is supplied.

Create an action:

\`\`\`json
{
  "assessment_id": "optional-assessment-id",
  "event_name": "Regional sports final",
  "title": "Validate north entry queue layout",
  "description": "Confirm the queuing footprint and steward positions.",
  "owner_role": "safety_lead",
  "priority": "high",
  "due_date": "2027-01-15"
}
\`\`\`

The initial state is \`open\`. Permitted transitions are \`open → in_progress|blocked|cancelled\`, \`in_progress → blocked|closed|cancelled\`, and \`blocked → in_progress|cancelled\`. Closed and cancelled records are terminal. Closing an action requires a resolution note. Each update must send the current \`expected_version\`; stale writes return HTTP 409 instead of silently overwriting a newer change.

\`GET /api/v1/actions\` accepts \`status\`, \`priority\`, \`assessment_id\`, \`event_name\`, \`limit\` and \`offset\` filters. \`GET /api/v1/operations/summary\` reports workflow counts, overdue open actions and high/critical open actions. The action audit endpoint verifies its own hash chain.

Owner roles are workflow responsibility labels, not authenticated identities or access-control permissions. CRASE still has no built-in user authentication or authorization. The register supports operational follow-up; it does not establish that a venue or event is safe.


## Scoring assumptions and interpretation

The engine is deterministic and the output includes the non-zero scoring factors. Key assumptions:

- Density is expected attendance divided by entered usable public area. Internal screening contributions increase above 0.8, 1.5, 2.5 and 3.5 persons/m².
- Peak ingress uses the selected attendee share over a fixed 30-minute window, compared with stated aggregate entry throughput. Utilization contributions begin above 50%, 80% and 100%.
- Nominal egress minutes are expected attendance divided by aggregate exit throughput. This is a simple capacity ratio, not a predicted evacuation duration.
- Staffing ratios, trained safety staffing, public-address coverage and readiness flags add screening points when selected thresholds are crossed.
- Single declared entry and two-or-fewer declared exits for events above 2,000 attendees add configuration signals. Point count alone does not establish statutory exit width or suitability.
- The model also considers weather, crowd profile, alcohol service, previous incidents and expected counterflow.

The calculation does not represent physical layout, route distances, distribution of people, dynamic flow, obstructions, queuing interactions, mobility assistance, emergency responder actions or changing weather. Never use the numerical score as the sole event go/no-go decision.

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for components, request flow, persistence and model limits. See [docs/OPERATIONS.md](docs/OPERATIONS.md) for local/container operations, backup and production-readiness tasks. See [docs/OPERATIONAL_ACTIONS.md](docs/OPERATIONAL_ACTIONS.md) for the action workflow and API contract. See [docs/ANALYTICS.md](docs/ANALYTICS.md) for reporting definitions and limitations.

## Security and deployment

The API has strict request schemas, parameterized SQL, optional host validation and browser security headers. The Compose example binds only to loopback. CRASE does not include application authentication, authorization, multi-tenant isolation, encryption at rest or immutable audit storage. Assessment creation and deletion are written to a SHA-256 hash-linked, tamper-evident chain, but a database administrator can rewrite the database and its hashes. Assessment records can contain operationally sensitive event information.

Do not expose this installation directly to the internet or shared users. Before remote deployment, put it behind an authenticated identity-aware reverse proxy with TLS and network controls, define retention and access policies, and protect the host, database and backups. See [SECURITY.md](SECURITY.md).

## Troubleshooting

- **Port already in use:** set `CRASE_PORT` in the Compose `.env` file to another local port.
- **Host validation error:** add the requested host name to `CRASE_ALLOWED_HOSTS`, or leave it unset for a strictly local installation.
- **Database cannot be opened:** choose a writable `CRASE_DATABASE_PATH`; ensure the container data volume is mounted and writable by UID 10001.
- **History appears empty:** confirm that the process is using the same database path and that the volume was not replaced.
- **API unavailable:** check `/api/health`, service logs and the listening port.
- **Windows script activation is blocked:** activate the virtual environment using the PowerShell policy allowed by your organization or call its Python executable directly.

## License

No license was added or changed in this delivery. All rights remain as configured by the repository owner.
