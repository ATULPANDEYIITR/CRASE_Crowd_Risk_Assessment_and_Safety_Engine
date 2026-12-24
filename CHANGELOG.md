# Changelog

All notable changes to CRASE are documented here.

## [1.0.0] - 2026-12-24

### Added
- FastAPI service for crowd-risk screening and assessment history.
- Deterministic scoring factors for crowd density, ingress pressure, nominal exit throughput, staffing, preparedness, weather and crowd movement.
- Input validation, score bounds, factor explanations and event-specific recommended actions.
- SQLite persistence with a complete copy of the input conditions on each assessment.
- Responsive browser dashboard with event form, result panel and saved assessment history.
- Health endpoint and API documentation at \`/api/docs\`.
- Unit and API integration tests.
- CI, dependency update configuration, a non-root Docker image and Compose deployment.
- Architecture, operating, security and model-assumption documentation.
