# Development and AI-Use Log — Add-on 2 (Venue Changes and Notifications)

**Date:** 2026-12-10

## AI assistance

The venue-change feature was built with assistance from Claude (an AI assistant made by Anthropic). Claude read the existing project (API, reservation processor, schema, Docker setup) and generated the following, which were then run against a local PostgreSQL 16 and Redis instance:

- Schema additions (`app/database/add_venue_changes.sql`, appended to `schema.sql`)
- `app/database/venue_changes.py`, `app/messaging/venue_notifications.py`
- `app/notifier/worker.py` and `app/notifier/status.py`
- API endpoints and event-card / notification changes in `app/api/main.py`, `app/database/queries.py`, `app/templates/index.html`
- `test_venue_notifications.py` (experiments N01–N06)
- Documentation: `docs/venue_change_notifications.md` and updates to `README.md`, `docs/architecture.md`, `docs/final_test_report.md`, `docs/decision_log.md`, `docs/syllabus_coverage_checklist.md`

## Verification performed

- All 21 experiment checks passed against the real API, worker and Redis (`docs/venue_change_experiment_results.md`).
- The experiments were run in a cloud sandbox with a local PostgreSQL and Redis, **not** in the Docker Compose environment from the project. They should be re-run there before submission.

## Student responsibilities

The student must be able to explain and demonstrate the design in the individual defense. Review this file and edit it so it accurately describes your own contribution before submitting.
