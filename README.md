# CRASE — Crowd Risk Assessment and Safety Engine

CRASE is an explainable crowd-risk screening application for event and venue planning. It combines structured operational inputs, a deterministic scoring model, practical recommendations and a persistent assessment history in a responsive dashboard.

> **Operational boundary:** CRASE is a decision-support screening aid. It is not an evacuation simulator, statutory capacity calculator, safety certificate or replacement for a competent event-safety professional. Its score weights and thresholds are planning assumptions that must be validated against venue conditions and local requirements.

## What it does

- Captures event profile, expected attendance, usable crowd area, access points and aggregate entry/exit throughput.
- Screens estimated crowd density, peak arrival pressure, nominal exit throughput, staffing, preparedness, weather and selected crowd-movement factors.
- Returns a bounded score from 0 to 100, risk band, transparent contributing factors and recommended actions.
- Stores a complete validated input snapshot alongside each result in SQLite.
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

\`\`\`powershell
py -3.12 -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
$env:CRASE_DATABASE_PATH = "data/crase.sqlite3"
python -m uvicorn main:app --host 127.0.0.1 --port 8000
\`\`\`

On macOS or Linux, use \`python3 -m venv .venv\`, activate with \`source .venv/bin/activate\`, then export \`CRASE_DATABASE_PATH=data/crase.sqlite3\`.

Open:

- Dashboard: [http://127.0.0.1:8000](http://127.0.0.1:8000)
- API reference: [http://127.0.0.1:8000/api/docs](http://127.0.0.1:8000/api/docs)
- Health: [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health)

The database directory is created automatically. The native process reads configuration from environment variables; it does not load \`.env\` automatically.

## Development and tests

\`\`\`powershell
python -m pip install -r requirements-dev.txt
python -m pytest
ruff check .
python -m compileall -q main.py src tests
\`\`\`

The test suite covers risk calculations and thresholds, validation boundaries, API responses, HTTP error handling, the dashboard route, and persistence across repository restarts.

## Docker Compose

\`\`\`powershell
Copy-Item .env.example .env
docker compose up --build -d
docker compose ps
docker compose logs -f crase
\`\`\`

The dashboard is available at [http://127.0.0.1:8000](http://127.0.0.1:8000). Compose binds to loopback and stores SQLite data in the named \`crase-data\` volume. Stop the service with \`docker compose down\`; the volume is retained. The example environment variables are in [\`.env.example\`](.env.example).

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| \`CRASE_DATABASE_PATH\` | \`data/crase.sqlite3\` | SQLite database location |
| \`CRASE_ALLOWED_HOSTS\` | Unrestricted if unset | Optional comma-separated host allow list |
| \`CRASE_PORT\` | \`8000\` | Host port exposed by Compose |

When setting \`CRASE_ALLOWED_HOSTS\`, include each hostname users send in the HTTP Host header. Keep the Compose loopback binding unless a secured reverse proxy is configured.

## API

| Method | Path | Description |
| --- | --- | --- |
| GET | \`/api/health\` | Liveness and version |
| POST | \`/api/v1/assessments\` | Create and persist an assessment |
| GET | \`/api/v1/assessments?limit=20\` | List recent assessments (limit 1–100) |
| GET | \`/api/v1/assessments/{id}\` | Retrieve one assessment |
| DELETE | \`/api/v1/assessments/{id}\` | Delete one assessment |
| GET | \`/api/docs\` | OpenAPI / Swagger UI |

The create endpoint validates inputs and rejects unknown fields. Required numeric examples: attendance, venue area, entry/exit counts, aggregate entry/exit throughput, on-site staff, trained safety staff, busiest-window arrival share and PA coverage. Event category, crowd profile, weather and readiness flags have documented defaults in the request schema.

Example request:

\`\`\`json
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
\`\`\`

A successful creation returns HTTP 201 and includes an identifier, UTC timestamp, validated input snapshot, score, risk band, factors and recommendations. Invalid values return HTTP 422; missing records return HTTP 404.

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

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for components, request flow, persistence and model limits. See [docs/OPERATIONS.md](docs/OPERATIONS.md) for local/container operations, backup and production-readiness tasks.

## Security and deployment

The API has strict request schemas, parameterized SQL, optional host validation and browser security headers. The Compose example binds only to loopback. CRASE 1.0 does not include application authentication, authorization, multi-tenant isolation, encryption at rest or immutable audit logging. Assessment records can contain operationally sensitive event information.

Do not expose this installation directly to the internet or shared users. Before remote deployment, put it behind an authenticated identity-aware reverse proxy with TLS and network controls, define retention and access policies, and protect the host, database and backups. See [SECURITY.md](SECURITY.md).

## Troubleshooting

- **Port already in use:** set \`CRASE_PORT\` in the Compose \`.env\` file to another local port.
- **Host validation error:** add the requested host name to \`CRASE_ALLOWED_HOSTS\`, or leave it unset for a strictly local installation.
- **Database cannot be opened:** choose a writable \`CRASE_DATABASE_PATH\`; ensure the container data volume is mounted and writable by UID 10001.
- **History appears empty:** confirm that the process is using the same database path and that the volume was not replaced.
- **API unavailable:** check \`/api/health\`, service logs and the listening port.
- **Windows script activation is blocked:** activate the virtual environment using the PowerShell policy allowed by your organization or call its Python executable directly.

## License

No license was added or changed in this delivery. All rights remain as configured by the repository owner.
