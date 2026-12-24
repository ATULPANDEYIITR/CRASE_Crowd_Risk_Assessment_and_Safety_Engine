# CRASE delivery plan

## Product intent

Deliver a practical, explainable crowd-risk screening and event-readiness tool. Keep the
first release focused on structured venue/event inputs, transparent scoring, actionable
recommendations, and a durable assessment record. It is not an evacuation simulator, a
statutory capacity calculator, or a substitute for competent safety advice.

## Definition of done

- [x] Replace the initialization placeholder with a runnable application.
- [x] Validate event, venue, throughput, staffing and preparedness inputs.
- [x] Calculate a deterministic, bounded score with visible contributing factors.
- [x] Return practical recommendations and state model assumptions/limitations.
- [x] Persist, list, retrieve and delete assessment records in SQLite, preserving the full input snapshot for audit review.
- [x] Provide a responsive, keyboard-operable dashboard with clear validation states.
- [x] Add unit and API integration coverage for normal, boundary, invalid and high-risk cases.
- [x] Add security headers, strict request schemas and safe rendering of user-provided text.
- [x] Document local setup, configuration, API, model assumptions and deployment.
- [x] Add CI for linting, tests, compilation and container builds.
- [x] Add a non-root container and persistent volume configuration.
- [x] Add deterministic scenario stress testing with bounded inputs and baseline deltas.
- [x] Add transactional SHA-256 hash-linked audit events and full-chain verification.
- [x] Add bounded CSV exports with spreadsheet formula-injection protection.
- [x] Add dashboard controls for scenario comparisons, audit verification and exports.
- [ ] Verify a fresh Git clone/install/build/run using a network-enabled clean environment.
- [ ] Observe the first GitHub Actions result after the changes are pushed.
- [ ] Create the requested `backup-before-agent` tag when a tag-write mechanism is available.
- [ ] Perform an authenticated deployment and operational readiness review before production use.

## Prioritized milestones

1. **Foundation:** FastAPI application, request/response contracts, SQLite repository and baseline tests.
2. **Risk engine:** transparent density, ingress, egress, staffing and readiness factors; validation and action guidance.
3. **Operator experience:** responsive dashboard, live result panel, assessment history and accessible interaction.
4. **Engineering quality:** integration tests, security headers, lint/CI, dependency policy and container build.
5. **Operational handoff:** deployment instructions, model caveats, progress log and release verification.
6. **Advanced operations:** what-if stress testing, tamper-evident event history and controlled data export.

## Decisions and assumptions

- Use Python 3.12+ with FastAPI and SQLite to keep installation simple and data self-contained.
- Use a deterministic rules-based screening model; no live sensors, geospatial feeds, ML model or external service is assumed.
- Ingress pressure uses the selected attendee share over an assumed 30-minute peak window.
- Nominal egress minutes are attendance divided by declared aggregate exit throughput. They do not model route geometry, crowd interactions, delays or assisted evacuation.
- Density and score bands are product screening assumptions, not legal thresholds or certification criteria. Local codes, venue-specific conditions and professional review take precedence.
- Keep deployment private by default in operational use. Authentication/SSO is not part of this initial single-installation release and must be added before exposing event plans to untrusted users.
