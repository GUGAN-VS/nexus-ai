# Nexus AI – Working Agreement

**Date:** 11 December 2026

## How we work
- Jira Scrum project NEX. Each phase of the development plan is an epic (E01–E09).
- Development is user-executed and AI-guided: Claude explains each step and reviews results; the developer runs every command, makes every code change and updates Jira.
- Work moves one checkpoint at a time. A checkpoint is done when its results have been reviewed.

## Priorities
| Jira priority | SRS priority |
|---|---|
| High | Must |
| Medium | Should |
| Low | Could |

## Definition of Ready (before an issue enters a sprint)
- Linked to its epic and its SRS requirement IDs.
- Description, acceptance criteria, dependencies and test expectations written.
- Small enough to finish within one sprint.
- Dependencies are done, or planned earlier in the same sprint.

## Definition of Done
- All acceptance criteria met.
- Tests written and passing, locally and in CI. Design and documentation tasks are reviewed and approved instead.
- Database changes made through an Alembic migration.
- Screens include loading, empty and error states (USB-01, USB-02).
- Changes reviewed in a pull request and merged to main.
- Documentation updated when a decision, setup step or behaviour changed (ADR, README).
- Results reviewed at the checkpoint.