# Nexus AI – Development Plan

**Version:** 1.25 · **Date:** 19 December 2026 · **Budget:** ₹0 (software and service costs)
**Replaces:** v1.1 (`plan/Nexus_AI_Development_Plan_v1.1.docx`)

## 1. Project overview
Nexus AI is a private, self-hosted AI document assistant for a small team. Users upload documents, ask questions about them, and get answers grounded in the relevant passages, with citations. It runs locally on open-source software, with no paid AI APIs or cloud inference. This is a learning project.

| Document | Contents |
|---|---|
| [SRS](SRS.md) | Requirements, each with an ID (AUTH-01, DOC-01, …) |
| [Architecture](ARCHITECTURE.md) | Components, flows and decision records (ADRs) |
| [Database](DATABASE.md) | Schema and access rules |
| [Working agreement](WORKING_AGREEMENT.md) | How work is done and when it counts as finished |
| [Prototype review](PROTOTYPE.md) | What the approved prototype covers, and decisions from its review |
| [API conventions](API.md) | Addresses, methods, JSON and the error format every endpoint follows |
| [Contributing](CONTRIBUTING.md) | Running the app, branches, commit messages, code style, checks |

## 2. Technology decisions
| Area | Choice | Notes |
|---|---|---|
| Frontend | React + TypeScript (Vite) | |
| Backend | Python + FastAPI | API and worker run from one codebase (ADR-001) |
| Database | PostgreSQL + pgvector | Qdrant is not part of the plan (ADR-003) |
| Embeddings | Sentence Transformers, all-MiniLM-L6-v2 | |
| LLM runtime | Ollama, native Windows app | ADR-010 |
| Generative model | `qwen3:1.7b`, 4-bit, thinking off, CPU only | Chosen by benchmark on 12 Dec 2026 (ADR-010) |
| Containers | Docker Compose | |
| Migrations | Alembic | |
| Testing | Pytest (backend), Playwright (UI) | |
| Formatting and linting | Ruff (backend); Prettier and oxlint (frontend) | Run locally and in CI |
| CI/CD | GitHub Actions | Basic in Phase 3, complete in Phase 9 |
| Source control | Git, private GitHub repository | |
| UI library | shadcn/ui + Tailwind CSS | ADR-012 |
| Prototype | Coded React app in `prototype/`, mock data only | ADR-012; the real app is built separately in `frontend/` |
| Progress tracking | Checklists in this file, plus Git history | Jira dropped in v1.2 |

Also fixed: modular monolith; English only; PDF (with a text layer) and TXT.

Development machine: Intel Core i5-1335U, 7.7 GB RAM, no usable GPU. Memory is the main constraint (ADR-010).

## 3. MVP scope

### In scope
- Sign-in for accounts created by an Admin; no self-registration.
- Two roles: Admin (full control) and User.
- Upload PDF and TXT files (default limit 20 MB, adjustable by the Admin).
- Document library: My documents, Shared with me, and All documents for Admins.
- Owners share documents with other users (view and ask only) and revoke access.
- Background processing: extract, clean, chunk, embed and store in pgvector, with status and retry.
- Delete documents together with all their data.
- Chat over accessible documents using a local LLM, with streamed answers and citations.
- Conversation history.
- Admin panel: user accounts and the upload size setting.
- Strict access boundaries between users.

### Out of scope
- Paid LLM APIs, paid AI services, cloud inference and hosting.
- OCR for scanned PDFs and images (planned for a later version).
- Languages other than English; file types other than PDF and TXT.
- Self-registration, email notifications, single sign-on.
- Mobile layouts and apps.
- Microservices, autonomous agents, enterprise-scale infrastructure.

## 4. Development principles

### Human-guided development
The AI assistant is the technical instructor and writes the code. For each step it:
- explains the concepts and technologies involved, and why the step matters, before any code;
- writes the code and configuration;
- gives the commands, waits for the user's output, reviews it and helps fix problems;
- moves on only after the user confirms the checkpoint.

The user runs every command (installs, Docker, migrations, tests), reviews the code, and commits and pushes. The AI assistant does not run commands, commit or push code, or change services on the user's behalf, unless the user explicitly asks.

### Engineering standards
- Clean, modular code (MNT-01).
- Git for version control; project documents kept in `docs/` as Markdown.
- Configuration and secrets in environment variables (SEC-05).
- Alembic for every schema change (MNT-02).
- Automated tests for critical functionality, run in CI (MNT-03).
- Architecture decisions recorded as ADRs (MNT-05).
- Security and user isolation proven by tests (SEC-06).
- No unnecessary infrastructure.

## 5. Roadmap
Pace: about 10 hours a week.

### Phase 1 – Requirements and architecture ✅ (completed 12 Dec 2026)
- [x] SRS (`docs/SRS.md`, v1.1)
- [x] Architecture and ADR-001 to ADR-010 (`docs/ARCHITECTURE.md`)
- [x] Database design (`docs/DATABASE.md`)
- [x] Machine check and model shortlist (ADR-010)
- [x] Working agreement
- [x] Git repository on GitHub (brought forward from Phase 3)
- [x] Plan v1.2

### Phase 2 – Clickable UI prototype, coded in `prototype/` ✅ (approved 12 Dec 2026)
Must be reviewed and approved before Phase 3 starts. Mock data only: no API calls, real sign-in or database (ADR-012).
- [x] Project set up: Vite, React, TypeScript, Tailwind CSS, shadcn/ui, React Router; demo-states panel
- [x] Sign-in, forced password change, change password
- [x] App shell, navigation and dashboard
- [x] Document library (My documents, Shared with me, All documents), upload, processing status, retry, delete
- [x] Share dialog
- [x] Chat with progress states, streaming answer, citations and source panel
- [x] Conversation history
- [x] Admin: users and settings
- [x] Loading, empty, success and error states on every screen
- [x] Review and approval recorded in `docs/PROTOTYPE.md`

### Phase 3 – Development environment ✅ (completed 17 Dec 2026)
The Ollama benchmark comes first. It tests the riskiest assumption, that a local model is fast enough on this CPU-only machine (PRF-02), and its result can change the design.
- [x] Ollama installed natively; model benchmark (`scripts/benchmark_ollama.py`); final model recorded in ADR-010 (`qwen3:1.7b`)
- [x] Backend project (FastAPI): CPU-only PyTorch, module folders, health endpoint
- [x] PostgreSQL + pgvector in Docker Compose; Docker Desktop memory capped at about 3 GB
- [x] SQLAlchemy and Alembic, first migration
- [x] Frontend project in `frontend/` (Vite + React + TypeScript + shadcn/ui), reusing the prototype's components; `/api` dev proxy, API client, connection-check page
- [x] Development conventions and local workflow (`docs/CONTRIBUTING.md`, README); Prettier for the frontend, one Ruff configuration for all Python
- [x] Basic CI: lint and tests on every pull request and on `main` (`.github/workflows/ci.yml`)

### Phase 4 – Backend foundation
- [x] API conventions and error format (ADR-013, `docs/API.md`, `app/core/errors.py`)
- [x] Setup command for the first Admin (`python -m app.cli create-admin`)
- [x] Sign-in, sign-out and sessions; lockout; password change (`app/modules/auth`)
- [x] Admin user management, audit log, upload size setting (`app/modules/users`, `audit`, `settings`)
- [x] Document upload, listing and deletion (`app/modules/documents`; Shared with me comes with sharing)
- [x] Sharing and revoking access (`app/modules/sharing`)
- [x] Access-control tests (`backend/tests/test_access_control.py`)

### Phase 5 – Document processing
- [x] Worker and job queue (`python -m app.worker`, `app/modules/processing`)
- [x] PDF and TXT extraction and cleaning (`app/modules/processing/extraction.py`)
- [x] Chunking (`app/modules/processing/chunking.py`, `document_chunks` table)
- [x] Embeddings stored in pgvector (`app/core/embeddings.py`, migration 0010)
- [x] Failure handling, retry, recovery of interrupted jobs (`POST /api/documents/{document_id}/retry`)

### Phase 6 – RAG and chat
- [x] Permission-filtered retrieval (`app/modules/chat/retrieval.py`)
- [x] Prompt building, relevance threshold, Ollama integration (ADR-015)
- [ ] Streaming answers (Server-Sent Events)
- [ ] Citations
- [ ] Saved conversations and history
- [ ] Follow-up questions, document selection, stop button (Should/Could)
- [ ] Evaluation set and Recall@5

### Phase 7 – Frontend implementation
- [ ] Sign-in and app shell
- [ ] Document library, upload, status and sharing
- [ ] Chat with streaming and citation viewer
- [ ] Conversation history
- [ ] Admin screens
- [ ] Shared loading, empty and error components

### Phase 8 – Quality and performance
- [ ] End-to-end tests (Playwright)
- [ ] Cross-user isolation tests for search and citations
- [ ] Retrieval latency P50/P95 (PRF-01)
- [ ] Time to first token and tokens per second (PRF-02)
- [ ] Processing time and concurrent use (PRF-03, PRF-04)
- [ ] RAG evaluation report and tuning (QLT-02, QLT-03)

### Phase 9 – Production readiness
- [ ] Production Docker images and Compose setup
- [ ] Complete CI pipeline
- [ ] Structured logging
- [ ] Health and readiness checks
- [ ] Backup and restore
- [ ] Deployment guide and troubleshooting guide
- [ ] Security and reliability review, including HTTPS

Production readiness must be shown with tests and operational evidence, not assumed from a successful local run.

## 6. Tracking progress
- Tick items in this file when they are finished, in the same commit as the work.
- Mention SRS requirement IDs in commit messages where relevant, e.g. "Add sharing API (SHR-01 to SHR-05)".
- Record decisions in `docs/ARCHITECTURE.md` as ADRs.

## 7. Next steps
1. Streaming answers (CHT-04, ADR-008): send the answer as Server-Sent Events, word by word as Ollama writes it, instead of all at once.

## 8. Success criteria
An authenticated user can upload an English PDF or TXT file, wait for processing to finish, ask a question about its contents, and receive an accurate answer with citations to the source. Users only ever see documents they own or that were shared with them. The application runs locally and has automated tests covering its critical workflows.

## 9. Change log
| Version | Date | Changes |
|---|---|---|
| 1.1 | 11 Dec 2026 | Baseline plan (Word document in `plan/`). |
| 1.2 | 12 Dec 2026 | Moved to Markdown. Added sharing and the admin panel to the scope (from the SRS). Five more prototype screens. Ollama runs natively on Windows with a small CPU model chosen by benchmark (ADR-010). Figma for the prototype (ADR-011). Basic CI moved to Phase 3. Git repository created in Phase 1. Jira dropped; progress tracked in this file. The AI assistant may make a specific change when the user explicitly asks. Phase 1 complete. |
| 1.3 | 12 Dec 2026 | Prototype built as code in `prototype/` instead of Figma (ADR-012); shadcn/ui chosen as the UI library; the real frontend stays separate in `frontend/`. |
| 1.4 | 12 Dec 2026 | Phase 2 complete: prototype approved (`docs/PROTOTYPE.md`). Passwords need at least 8 characters; sign-in is blocked for 15 minutes after 5 failed attempts. The AI assistant now writes the code and explains the concepts first; the user runs commands and commits. Ollama benchmark moved to the start of Phase 3. |
| 1.5 | 12 Dec 2026 | Generative model chosen by benchmark: `qwen3:1.7b` with thinking off (ADR-010). |
| 1.6 | 16 Dec 2026 | Day-to-day conventions in `docs/CONTRIBUTING.md`: branches and pull requests (squash merge) once CI exists, commit messages, code style, checks. Prettier added to format the frontend. |
| 1.7 | 17 Dec 2026 | Phase 3 complete: basic CI with GitHub Actions. From now on, every change reaches `main` through a pull request after CI passes. Ruff pinned to one exact version, like Prettier. |
| 1.8 | 17 Dec 2026 | API conventions and error format decided (ADR-013, `docs/API.md`). |
| 1.9 | 17 Dec 2026 | Database groundwork for Phase 4: the API's async engine, the `users` table (migration 0002), and database tests on a separate test database, locally and in CI. |
| 1.10 | 17 Dec 2026 | Setup command for the first Admin, with Argon2id password hashing. The prototype review's password rules are in the SRS (v1.2: AUTH-09, AUTH-10). |
| 1.11 | 17 Dec 2026 | Sign-in, sign-out and server-side sessions in an HttpOnly cookie, with the 15-minute block after 5 failed attempts (`sessions` table, migration 0003). |
| 1.12 | 17 Dec 2026 | Password change and the forced change of a temporary password (AUTH-07, AUTH-08). Every password check counts towards the lockout. Sign-in is complete. |
| 1.13 | 17 Dec 2026 | Admin user management (ADM-01 to ADM-07) under `/api/admin/users`: list, create, deactivate and reactivate, change role, reset password. Every database connection now works in UTC. |
| 1.14 | 17 Dec 2026 | Audit log of Admin actions (ADM-08) in a new `audit` module: `audit_entries` table (migration 0004) and `/api/admin/audit-entries`. |
| 1.15 | 18 Dec 2026 | Upload size setting (SET-01, SET-02): `app_settings` table (migration 0005), `GET /api/settings` and `PATCH /api/admin/settings`. Admin user management, audit log and upload size setting are complete. |
| 1.16 | 19 Dec 2026 | Document upload, listing and deletion (DOC-01 to DOC-05): `documents` table (migration 0006), files streamed to disk and checked by content and size (ADR-014). |
| 1.17 | 19 Dec 2026 | Sharing and revoking access (SHR-01 to SHR-05): `document_shares` table (migration 0007), the Shared with me list, and `GET /api/users` for the share picker. |
| 1.18 | 19 Dec 2026 | Access-control tests (SEC-06): every endpoint for one document, tried by the owner, a viewer, another user, an Admin and someone signed out. Phase 4 complete. |
| 1.19 | 19 Dec 2026 | Phase 5 started: the worker and its job queue (ADR-005): `processing_jobs` table (migration 0008), a job for every upload, and `python -m app.worker`. For now processing only checks the file is there; extraction, chunking and embeddings follow. |
| 1.20 | 19 Dec 2026 | PDF and TXT extraction and cleaning (PRC-03, PRC-04, PRC-07): pypdf added. The worker reads each PDF page's text, or the TXT file, and cleans it; a PDF without text, one that needs a password and a damaged one fail with a reason the owner can act on. Nothing is stored yet: chunking comes next. |
| 1.21 | 19 Dec 2026 | Chunking (PRC-05): `document_chunks` table (migration 0009). Chunks of at most 200 tokens, counted with the embedding model's tokenizer, break between sentences with up to 40 tokens of overlap and never cross pages. A document becomes Ready together with its chunks, in one transaction. Embeddings come next. |
| 1.22 | 19 Dec 2026 | Embeddings (PRC-06): each chunk's embedding from all-MiniLM-L6-v2, normalized, in a `vector(384)` column (migration 0010, which processes documents that were already Ready again). The worker loads the model when it starts. Tests use a stand-in model, except one file. |
| 1.23 | 19 Dec 2026 | Retry and recovery (PRC-08, PRC-09): `POST /api/documents/{document_id}/retry` for the owner or an Admin queues a new attempt for a failed document; when the worker starts, jobs left running by a crash are marked failed, with their documents. Phase 5 complete. |
| 1.24 | 19 Dec 2026 | Phase 6 started: permission-filtered search (CHT-02, SEC-02). One query finds the 5 passages most similar to a question among the Ready documents in the user's library, Admins included. The API loads the embedding model at the first question. |
| 1.25 | 19 Dec 2026 | Answers (CHT-03, CHT-06, ADR-015): the prompt from the passages found, a relevance threshold of 0.25 below which the API says it couldn't find the answer without asking the model, and the Ollama client. A temporary `POST /api/chat/ask` returns the whole answer at once, until answers stream and belong to conversations. |
