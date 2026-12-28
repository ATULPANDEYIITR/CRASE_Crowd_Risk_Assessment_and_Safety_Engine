# Architecture

## System shape

CRASE is a single-service application with a browser dashboard, JSON API, deterministic Python screening engine and SQLite persistence.

```text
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
```

## Components

- `main.py`: Uvicorn entry point and ASGI application export.
- `src/crase/schemas.py`: Pydantic request and response contracts, enumerations and bounds.
- `src/crase/engine.py`: pure deterministic calculation of screening factors, score and suggested actions.
- `src/crase/scenarios.py`: validated what-if transformations and baseline-relative comparison results.
- `src/crase/repository.py`: SQLite data access with parameterized statements and serialized assessment snapshots.
- `src/crase/api.py`: application factory, HTTP endpoints, security headers, optional host validation and static asset routing.
- `src/crase/static/`: accessible form, result dashboard and operational-action register UI (`operations.js` / `operations.css`).
- `src/crase/operations/schemas.py`: validated corrective-action contracts and workflow states.
- `src/crase/operations/repository.py`: transactional action persistence, optimistic version checks, due-date aggregation and a separate SHA-256 audit chain.
- `src/crase/operations/api.py`: action creation, retrieval, filtering, updates, summary and audit endpoints.
- `AssessmentRepository.analytics()`: bounded SQL aggregates over persisted assessment rows; the analytics endpoint returns UTC daily counts and risk distributions.
- `tests/`: engine, API, application-entry and persistence coverage.

## Request lifecycle

1. The API validates the request and rejects unknown properties.
2. The engine calculates crowd density, a peak-arrival throughput ratio and a nominal exit-throughput duration.
3. The engine applies documented deterministic point contributions and caps the screening score at 100.
4. The API creates an identifier and UTC timestamp and embeds the full validated input snapshot.
5. The repository stores the record and appends a linked audit event in one SQLite transaction.
6. The dashboard renders user-controlled text through DOM text nodes, not HTML string interpolation.
7. Scenario analysis applies bounded multipliers to a validated baseline and evaluates each derived request without persisting a new assessment.
8. Operational actions can reference an assessment, must match its event name, and move through an explicit state-transition map. Version checks reject stale updates.
9. Action creation and updates append a canonical-JSON SHA-256 event to a separate hash-linked operational history.
10. Analytics queries aggregate persisted assessment columns over an explicit UTC date window. Empty dates are returned as zero-count points; no synthetic assessments are created.

## Persistence

SQLite is used to keep the deployment self-contained. Assessment records include the entire validated request, result, contributing factors and recommendations.

Each create/delete operation appends an event in the same transaction. Its digest is SHA-256 over the previous digest concatenated with canonical JSON for the event payload. The API recomputes the full chain when reporting integrity. This detects edits, missing links and accidental corruption, but is not immutable against an administrator who can replace both database rows and digests. The database file and backups must be protected by host-level controls. The operational-action history uses its own hash chain and has the same limitation: a database administrator can rewrite the rows and hashes together.

## Model boundaries

The model is deliberately explainable and deterministic. It does not ingest live sensor data, infer crowd movement, optimize capacity, simulate evacuation, forecast incidents or certify that an event is safe. Its point weights and thresholds are product assumptions, not legal limits. Use professional venue assessment and local regulations for real-world decisions.
