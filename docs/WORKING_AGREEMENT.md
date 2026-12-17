# Nexus AI – Working Agreement

**Version:** 1.3 · **Date:** 16 December 2026

## How we work
- Work follows the phases in `docs/PLAN.md`, and progress is ticked off there.
- Claude explains the concepts and technologies of each step first, then writes the code and configuration.
- The developer runs every command (installs, Docker, migrations, tests), reviews the code and the results, and commits and pushes. Claude doesn't run commands or commit unless explicitly asked.
- Work moves one checkpoint at a time. A checkpoint is done when its results have been reviewed.
- Pace: about 10 hours a week.
- Day-to-day conventions (running the app, branches, commit messages, code style, checks) are in `docs/CONTRIBUTING.md`.

## Priorities
When time is short, SRS priorities decide the order: Must first, then Should, then Could.

## Definition of Ready (before starting a piece of work)
- Linked to its SRS requirement IDs.
- Acceptance criteria and how it will be tested are clear.
- Small enough to finish within a week.
- Anything it depends on is finished.

## Definition of Done
- All acceptance criteria met.
- Tests written and passing, locally and in CI. Design and documentation tasks are reviewed and approved instead.
- Database changes made through an Alembic migration.
- Screens include loading, empty and error states (USB-01, USB-02).
- Merged to main through a pull request once CI exists (Phase 3); until then, committed to main directly.
- Documentation updated when a decision, setup step or behaviour changed (ADR, README).
- The item is ticked in `docs/PLAN.md`.
