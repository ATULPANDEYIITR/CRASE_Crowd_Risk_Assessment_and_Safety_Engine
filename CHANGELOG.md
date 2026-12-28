# Changelog

All notable changes to CRASE are documented here.

## [Unreleased]

### Added
- Bounded UTC analytics for persisted assessment trends, average scores and risk-level distributions, with empty-date completion for charts.
- Operational corrective-action register with assessment linking, accountable operating roles, priorities, due dates and workflow status transitions.
- Optimistic concurrency checks and hash-linked audit history for operational-action changes.
- Filtered/paginated action APIs and overdue/urgent workload summary metrics.
- Action lifecycle, concurrency, audit and assessment-link integration tests.

## [1.1.0] - 2026-12-24

### Added
- Baseline-relative stress testing for up to eight named scenarios.
- Bounded modifiers for attendance, area, entry/exit throughput, staffing, weather and counterflow.
- Transactional SHA-256 hash-linked audit events for assessment creation and deletion.
- Full-chain audit verification endpoint and dashboard control.
- Bounded CSV export with spreadsheet-formula neutralization.
- Dashboard stress-test comparisons and CSV export action.
- Advanced scenario, integrity and export integration tests.

## [1.0.0] - 2026-12-24

### Added
- FastAPI service for crowd-risk screening and assessment history.
- Deterministic scoring factors for crowd density, ingress pressure, nominal exit throughput, staffing, preparedness, weather and crowd movement.
- Input validation, score bounds, factor explanations and event-specific recommended actions.
- SQLite persistence with a complete copy of the input conditions on each assessment.
- Responsive browser dashboard with event form, result panel and saved assessment history.
- Health endpoint and API documentation at `/api/docs`.
- Unit and API integration tests.
- CI, dependency update configuration, a non-root Docker image and Compose deployment.
- Architecture, operating, security and model-assumption documentation.
