# Security policy

## Supported release

Security updates are applied to the current default branch.

## Reporting a vulnerability

Please do not publish exploit details, event plans, attendee records or database files in a public issue. Use GitHub's private vulnerability reporting feature when it is enabled for this repository. Otherwise contact the repository maintainer through a private channel and include a concise impact description and reproducible steps.

## Deployment security boundaries

- CRASE 1.1 is a single-installation decision-support application and does not implement user authentication, authorization, tenant separation or audit-log immutability.
- The Compose configuration binds the service to loopback by default. Keep it behind a trusted access boundary.
- Before making the application reachable by other users, add an authenticated identity-aware reverse proxy, TLS, network restrictions, backups and an operational access policy.
- Assessment data, operational actions and their hash-linked histories are stored in a local SQLite file. The application does not encrypt that file. Protect the host, volume, backups and filesystem permissions.
- Action owner roles are responsibility labels only. They are not authenticated users and do not provide role-based authorization. Do not treat the action API as an access-control boundary.
- Operational action changes are recorded in a separate SHA-256 hash chain. It is tamper-evident, not immutable against an administrator who can rewrite the database and its hashes.
- The SHA-256 audit chain detects accidental or unsophisticated record changes; it is not immutable or non-repudiable against an administrator who can rewrite the database. Export or copy audit records to a separately controlled system for stronger assurance.
- CSV exports are bounded and neutralize leading spreadsheet formula characters. Treat exported records as operationally sensitive data.
- Do not enter names, contact details, health data or other personal information into event names or records.
- Keep environment files, databases, exports and backups out of version control.
- Review dependency-audit and container-scan findings before each production rollout.
