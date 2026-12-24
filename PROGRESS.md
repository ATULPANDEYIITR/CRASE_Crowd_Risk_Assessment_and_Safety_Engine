# CRASE progress log

## 2026-12-24

### Completed
- Verified the connected GitHub account has admin and push permission to the public repository.
- Confirmed the original default-branch head was ebe02b2b1239a97a391bc965d388d5800f986669.
- Created and re-verified the backup-before-agent branch at that exact original commit. The backup branch has not been moved.
- Audited the initial repository tree, README, Python entry point, dependency file, tests, commit history, workflows, issues and pull requests. The starting test was a no-op assertion; no CI workflow, issues or pull requests existed.
- Added PLAN.md with product scope, assumptions, milestones and definition of done.
- Built the FastAPI service, strict request/response schemas, deterministic explainable scoring engine, SQLite assessment history with full input snapshots, responsive operator dashboard, health and CRUD endpoints, security headers and optional trusted-host validation.
- Added automated tests, Python dependency configuration, Ruff configuration, GitHub Actions CI, Dependabot, non-root Docker image, loopback-bound Compose configuration, security policy, changelog, architecture guide, operations guide and full README.
- Corrected README and guide Markdown escaping after reviewing the pushed content.
- Corrected the Ruff configuration after the first GitHub Actions run reported an unsupported B101 per-file ignore.
- Published Conventional Commit units to main:
  - 157ad8d docs: add delivery plan and progress tracker
  - 624db0a feat: build crowd risk assessment service and dashboard
  - b46ff5d build: add CI, container and operations documentation
  - e05798e docs: correct markdown formatting in project guides
  - 4e82060 fix: correct Ruff lint configuration
- Latest verified main head before this progress update: 4e820607a12202dc981c3afedb13ff21520f6187.
- Local verification passed: 16 pytest tests, Python bytecode compilation, Node.js JavaScript syntax check, YAML and HTML parsing, and a live Uvicorn HTTP smoke test covering health, dashboard, JavaScript, assessment creation and history retrieval.
- GitHub Actions Python 3.13 job installed dependencies and ran all 16 tests successfully before the lint step failed. The failure was the unsupported B101 per-file ignore, not a test failure. That rule was removed and a corrected CI run was queued.
- A limited scan for common credential and private-key markers found no matches in the reviewed local changes. No secrets were added to tracked files.

### Decisions and known limitations
- The connected GitHub write actions do not expose tag creation. The requested backup-before-agent tag is absent; the same-named backup branch exists and points to the original commit. No branch was misrepresented as a tag.
- A direct git clone from this execution environment failed because DNS could not resolve github.com. Repository contents were inspected through GitHub and exercised in a local working directory; a fresh network-enabled clone is still required for the final clean-room check.
- The GitHub Actions workflow is active. The corrected run for commit 4e820607a12202dc981c3afedb13ff21520f6187 was queued at the last check. Python 3.12 and Docker build jobs had not started, and a green CI conclusion is not yet verified.
- Ruff and pip-audit were not installed in the local environment. GitHub Actions installs them; the first lint attempt failed on configuration, and dependency audit did not run in that failed job.
- Docker CLI is not installed locally. The container build is configured in CI but remains unverified until its runner job completes.
- pip check in the shared local runner reports an unrelated pre-existing conflict: installed moviepy 2.2.1 requires pillow<12, while that shared runner has Pillow 12.3.0. Neither package is a CRASE dependency.
- No Vercel deployment team or linked project was returned by the connected deployment context. The repository had no prior hosting configuration or deployment credentials, so no deployment or live URL is claimed.
- CRASE 1.0 does not include app-level authentication, authorization, multi-tenant isolation, encryption at rest or immutable audit logging. Compose binds to loopback by default. Remote multi-user use requires an authenticated reverse proxy, TLS, access policy and operational safeguards.

### Next steps
1. Confirm the corrected GitHub Actions run completes on Python 3.12 and 3.13, including Ruff and pip-audit.
2. Confirm the Docker image build job completes.
3. Perform a fresh clone/install/build/run in a network-enabled clean environment.
4. Create the requested backup tag only when a tag-write mechanism is available.
5. Add authentication and operational controls before any shared or internet-facing deployment.
6. Tag a release only after all remaining definition-of-done checks are verified.

## Advanced development — 2026-12-24

### Implemented in the working change set
- Added baseline-relative stress testing for up to eight scenarios. Each scenario has bounded multipliers for attendance, usable area, entry/exit throughput and staffing, plus optional weather and counterflow changes.
- Added request revalidation after scenario multipliers so derived values cannot bypass the original input limits.
- Added SHA-256 hash-linked audit events for assessment creation and deletion, written in the same SQLite transaction as the data change.
- Added a full-chain audit verification API and an audit check in the operator dashboard.
- Added bounded CSV export (maximum 5,000 records) and leading-formula-character neutralization for text cells.
- Added dashboard scenario comparison cards and CSV download action.
- Added advanced API tests for comparison deltas, duplicate names, derived-input bounds, create/delete audit events, tampering detection and CSV formula injection.
- Updated README, architecture, operations and security documentation, plan and changelog.

### Safety and design boundaries
- Scenario cases are sensitivity checks, not probabilistic forecasts or evacuation simulations.
- The audit chain is tamper-evident, not immutable or non-repudiable against a database administrator with write access.
- CSV export contains operational event information and must be protected accordingly.
- No external services, paid dependencies or new application dependencies were introduced.

### Verification pending
- Run the expanded Python test suite and Ruff in GitHub Actions after the feature commit.
- Run JavaScript syntax validation for the new dashboard module.
- Re-check the audit-chain and scenario endpoints through live HTTP requests.
- Review the final push and CI job conclusions before marking the advanced milestone complete.

### Release consistency
- Aligned the package/API version, entry-point test and dashboard labels to version 1.1.0 to match CHANGELOG.md.
- Final CI for the release candidate is queued; no green run is claimed until it completes.
