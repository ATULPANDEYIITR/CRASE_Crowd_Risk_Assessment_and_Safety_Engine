# Operations guide

## Local run

1. Use Python 3.12 or 3.13.
2. Create and activate a virtual environment.
3. Install runtime dependencies with `python -m pip install -r requirements.txt`.
4. Set `CRASE_DATABASE_PATH` to a writable local SQLite path, for example `data/crase.sqlite3`.
5. Run `python -m uvicorn main:app --host 127.0.0.1 --port 8000`.
6. Open `http://127.0.0.1:8000`. API documentation is at `/api/docs`.

## Container run

1. Copy `.env.example` to `.env`.
2. Run `docker compose up --build -d`.
3. Open `http://127.0.0.1:8000`.
4. Check `docker compose ps` and `docker compose logs -f crase`.
5. Stop with `docker compose down`. The named `crase-data` volume is retained unless explicitly removed.

The service binds to loopback by default. Use an authenticated reverse proxy with TLS and a documented access policy before remote or multi-user exposure.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `CRASE_DATABASE_PATH` | `data/crase.sqlite3` | SQLite database file path |
| `CRASE_ALLOWED_HOSTS` | unset | Optional comma-separated trusted host names |
| `CRASE_PORT` | `8000` | Host port in Docker Compose |

The native Python process does not load a `.env` file automatically. Export variables in the process environment. Compose reads the project `.env` file for interpolation.

## Health and diagnostics

- `GET /api/health` returns service status and version.
- `GET /api/docs` exposes the interactive API schema.
- `POST /api/v1/scenarios/compare` compares up to eight what-if cases with a validated baseline.
- `GET /api/v1/audit` verifies the complete SHA-256 audit chain and returns the latest events.
- `GET /api/v1/exports/assessments.csv?limit=1000` exports up to 5,000 recent assessment rows.
- Inspect application logs for startup or database errors. Do not log event attendee lists or sensitive personal information.
- Confirm the SQLite volume is mounted and writable when records do not persist.

## Backup and restore

Stop the service or take a consistent SQLite backup using SQLite's backup facilities. The database includes both assessment records and audit events; retain both together. Protect backup files with the same access controls as the primary database. Restore by placing the file at the configured database path with correct ownership before starting CRASE. Run `GET /api/v1/audit` after restore and investigate any integrity warning.

## Production checklist

- Add authentication and authorization at a trusted reverse proxy.
- Terminate TLS and enforce network access controls.
- Establish data retention, backup, restore and incident-response procedures.
- Define who can create, view and delete assessments.
- Review local crowd-safety requirements and have the model independently assessed before operational reliance.
- Re-run tests, dependency audit and container build for each release.
