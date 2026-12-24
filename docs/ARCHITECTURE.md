# Architecture

## System shape

CRASE is a single-service application with a browser dashboard, JSON API, deterministic Python screening engine and SQLite persistence.

\`\`\`text
Browser dashboard (HTML / CSS / JavaScript)
              |
              | same-origin HTTP
              v
       FastAPI application
          /         \
         v           v
 Request schemas   Assessment engine
         |           |
         +-----+-----+
               v
       Assessment result
               |
               v
        SQLite repository
\`\`\`

## Components

- \`main.py\`: Uvicorn entry point and ASGI application export.
- \`src/crase/schemas.py\`: Pydantic request and response contracts, enumerations and bounds.
- \`src/crase/engine.py\`: pure deterministic calculation of screening factors, score and suggested actions.
- \`src/crase/repository.py\`: SQLite data access with parameterized statements and serialized assessment snapshots.
- \`src/crase/api.py\`: application factory, HTTP endpoints, security headers, optional host validation and static asset routing.
- \`src/crase/static/\`: accessible form and result dashboard.
- \`tests/\`: engine, API, application-entry and persistence coverage.

## Request lifecycle

1. The API validates the request and rejects unknown properties.
2. The engine calculates crowd density, a peak-arrival throughput ratio and a nominal exit-throughput duration.
3. The engine applies documented deterministic point contributions and caps the screening score at 100.
4. The API creates an identifier and UTC timestamp and embeds the full validated input snapshot.
5. The repository stores the record in SQLite and returns the same result to the caller.
6. The dashboard renders user-controlled text through DOM text nodes, not HTML string interpolation.

## Persistence

SQLite is used to keep the initial deployment self-contained. Records include the entire validated request, result, contributing factors and recommendations. This supports traceability, but it is not an immutable audit ledger. The database file and backups must be protected by host-level controls.

## Model boundaries

The model is deliberately explainable and deterministic. It does not ingest live sensor data, infer crowd movement, optimize capacity, simulate evacuation, forecast incidents or certify that an event is safe. Its point weights and thresholds are product assumptions, not legal limits. Use professional venue assessment and local regulations for real-world decisions.
