# Operational action register

## Purpose and boundary

The operational action register converts findings from crowd-risk assessments and event-planning reviews into trackable work. Each action records an event, accountable operating role, priority, due date, workflow state and optional resolution note.

This workflow is administrative support. An action marked closed does not certify a venue, event, route or control as safe. CRASE does not independently inspect evidence or authorize event opening.

## Data model

An action contains:

- A unique action ID and event name.
- An optional link to an existing assessment.
- A title and non-personal operational description.
- An owner role: event director, operations manager, safety lead, steward lead, security lead, medical lead or venue manager.
- A priority: low, medium, high or critical.
- A due date, where one is known.
- A workflow state, created/updated timestamps and a monotonically increasing version.
- A resolution note when the action is closed.

When an assessment ID is supplied, CRASE checks that the assessment exists and that its event name matches the action. The database keeps the action if the linked assessment is later deleted; the foreign key is set to null so operational history is retained.

## Workflow transitions

    open ───────> in_progress ───────> closed
      │                 │
      ├────> blocked <──┘
      │          │
      └────> cancelled
                 ^
    blocked ─────┘

Permitted transitions:

| Current state | Allowed next states |
|---|---|
| open | in_progress, blocked, cancelled |
| in_progress | blocked, closed, cancelled |
| blocked | in_progress, cancelled |
| closed | None |
| cancelled | None |

Closing an action requires a resolution note of at least 10 characters. Closed and cancelled states are terminal. Updates to terminal actions are rejected.

## API usage

### Create

POST /api/v1/actions

Request body:

    {
      "assessment_id": "optional-assessment-id",
      "event_name": "Regional sports final",
      "title": "Validate the north entry queue plan",
      "description": "Walk the queue footprint and confirm steward positions.",
      "owner_role": "safety_lead",
      "priority": "high",
      "due_date": "2027-01-15"
    }

The successful response is HTTP 201 and returns an id, status (open) and version (1) with the saved action fields.

### List and filter

GET /api/v1/actions?status=open&priority=high&limit=50&offset=0

Supported query fields:

| Query | Meaning |
|---|---|
| status | open, in_progress, blocked, closed or cancelled |
| priority | low, medium, high or critical |
| assessment_id | Limit to one linked assessment |
| event_name | Case-insensitive partial event-name match |
| limit | Page size, 1–100; default 50 |
| offset | Zero-based offset; default 0 |

Results are ordered by priority, then due date, then creation time. The response includes items, total, limit and offset.

### Update

PATCH /api/v1/actions/{action_id}

Request body:

    {
      "expected_version": 1,
      "status": "in_progress",
      "priority": "critical"
    }

Always send the latest expected_version returned by the API. A successful update increments the version. A stale update returns HTTP 409; retrieve the action and reconcile the latest state before trying again.

Closing an action:

    {
      "expected_version": 2,
      "status": "closed",
      "resolution_note": "The route was walked and the revised queue plan was recorded."
    }

### Summary and audit

- GET /api/v1/operations/summary returns counts by workflow state, overdue open actions and high/critical open actions.
- GET /api/v1/operations/audit?limit=50 verifies the complete operational-action hash chain and returns the newest events first.

## Integrity and security

Action creation and updates append audit events in the same SQLite transaction as the action write. Each event is hashed with SHA-256 using canonical JSON and the prior event hash. Integrity verification detects changed payloads, missing links and inconsistent event metadata.

This is tamper-evident logging, not immutable storage. An administrator who can rewrite the SQLite database can also rewrite its audit rows and hashes. Keep database and backups under controlled host access and copy important audit records to a separately managed system when stronger assurance is required.

Owner roles describe responsibility categories. They are not authenticated identities and do not enforce permissions. CRASE does not yet implement user authentication, authorization, multi-tenant isolation or encryption at rest. Keep the application on loopback or behind an authenticated identity-aware reverse proxy with TLS and network controls.
