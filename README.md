# Nexus AI

A private, self-hosted AI assistant that answers questions about your documents, with citations to the source passages. It runs entirely on local, open-source models.

**Status:** Phase 6, RAG and chat. Document processing is done (Phase 5): the worker extracts, chunks and embeds every upload, with retry and recovery. Before that, the backend foundation (Phase 4): sign-in, Admin user management, the audit log, the upload limit, documents and sharing, with access-control tests. The clickable prototype in `prototype/` is approved.

## Documents
- [Development plan](docs/PLAN.md), v1.25 (the original v1.1 is in `plan/`)
- [Prototype review](docs/PROTOTYPE.md)
- [Software Requirements Specification](docs/SRS.md)
- [Architecture and decisions](docs/ARCHITECTURE.md)
- [Database design](docs/DATABASE.md)
- [API conventions](docs/API.md)
- [Working agreement](docs/WORKING_AGREEMENT.md)
- [Contributing](docs/CONTRIBUTING.md): setup, the daily routine, branches, commits and checks

## Code
To set up and run the app, start with [Contributing](docs/CONTRIBUTING.md).

- [`backend/`](backend/README.md): FastAPI backend. Setup and run commands are in its README.
- [`frontend/`](frontend/README.md): React web app. Setup and run commands are in its README.
- [`prototype/`](prototype/): the approved clickable prototype (mock data only).
- [`scripts/`](scripts/): developer scripts, such as the Ollama model benchmark.
- [`.github/workflows/ci.yml`](.github/workflows/ci.yml): CI, the checks that run on every pull request and on `main`.
- [`ruff.toml`](ruff.toml): applies the backend's Python style rules to the rest of the repository.
- [`compose.yaml`](compose.yaml): local services for development (PostgreSQL with pgvector). Copy `.env.example` to `.env` and set a password, then run `docker compose up -d`.
