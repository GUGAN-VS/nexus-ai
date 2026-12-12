# Nexus AI – Development Plan

**Version:** 1.2 · **Date:** 12 December 2026 · **Budget:** ₹0 (software and service costs)
**Replaces:** v1.1 (`plan/Nexus_AI_Development_Plan_v1.1.docx`)

## 1. Project overview
Nexus AI is a private, self-hosted AI document assistant for a small team. Users upload documents, ask questions about them, and get answers grounded in the relevant passages, with citations. It runs locally on open-source software, with no paid AI APIs or cloud inference. This is a learning project.

| Document | Contents |
|---|---|
| [SRS](SRS.md) | Requirements, each with an ID (AUTH-01, DOC-01, …) |
| [Architecture](ARCHITECTURE.md) | Components, flows and decision records (ADRs) |
| [Database](DATABASE.md) | Schema and access rules |
| [Working agreement](WORKING_AGREEMENT.md) | How work is done and when it counts as finished |

## 2. Technology decisions
| Area | Choice | Notes |
|---|---|---|
| Frontend | React + TypeScript (Vite) | |
| Backend | Python + FastAPI | API and worker run from one codebase (ADR-001) |
| Database | PostgreSQL + pgvector | Qdrant is not part of the plan (ADR-003) |
| Embeddings | Sentence Transformers, all-MiniLM-L6-v2 | |
| LLM runtime | Ollama, native Windows app | ADR-010 |
| Generative model | 1–3B parameters, 4-bit, CPU only | Chosen by benchmark in Phase 3 (ADR-010) |
| Containers | Docker Compose | |
| Migrations | Alembic | |
| Testing | Pytest (backend), Playwright (UI) | |
| CI/CD | GitHub Actions | Basic in Phase 3, complete in Phase 9 |
| Source control | Git, private GitHub repository | |
| Prototype | Figma (free plan) | ADR-011 |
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
The AI assistant acts as technical instructor, reviewer and troubleshooting guide. It:
- explains each task and why it matters;
- provides commands and code when needed;
- guides one checkpoint at a time, waits for the user's output, reviews it and helps fix problems;
- moves on only after the user confirms the checkpoint.

The AI assistant does not run commands, install packages, create repositories, modify files, run migrations, commit or push code, or change services on the user's behalf, unless the user explicitly asks for a specific change.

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

### Phase 2 – Clickable UI prototype in Figma (about 3 weeks)
Must be reviewed and approved before Phase 3 starts.
- [ ] Figma set up; basic style guide: colours, type, spacing, components (ADR-011)
- [ ] Sign-in, forced password change, change password
- [ ] App shell, navigation and dashboard
- [ ] Document library (My documents, Shared with me, All documents), upload, processing status, retry, delete
- [ ] Share dialog
- [ ] Chat with progress states, streaming answer, citations and source panel
- [ ] Conversation history
- [ ] Admin: users and settings
- [ ] Loading, empty, success and error states on every screen
- [ ] Review and approval recorded in `docs/PROTOTYPE.md`

### Phase 3 – Development environment
- [ ] Backend project (FastAPI): CPU-only PyTorch, module folders, health endpoint
- [ ] Frontend project (Vite + React + TypeScript): component library matching the prototype
- [ ] PostgreSQL + pgvector in Docker Compose; Docker Desktop memory capped at about 3 GB
- [ ] SQLAlchemy and Alembic, first migration
- [ ] Ollama installed natively; model benchmark; final model recorded in ADR-010
- [ ] Development conventions and local workflow (`docs/CONTRIBUTING.md`, README)
- [ ] Basic CI: lint and tests on every push

### Phase 4 – Backend foundation
- [ ] API conventions and error format
- [ ] Setup command for the first Admin
- [ ] Sign-in, sign-out and sessions; lockout; password change
- [ ] Admin user management, audit log, upload size setting
- [ ] Document upload, listing and deletion
- [ ] Sharing and revoking access
- [ ] Access-control tests

### Phase 5 – Document processing
- [ ] Worker and job queue
- [ ] PDF and TXT extraction and cleaning
- [ ] Chunking
- [ ] Embeddings stored in pgvector
- [ ] Failure handling, retry, recovery of interrupted jobs

### Phase 6 – RAG and chat
- [ ] Permission-filtered retrieval
- [ ] Prompt building, relevance threshold, Ollama integration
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
1. Set up Figma and the style guide.
2. Build the prototype screens.
3. Review and approve the prototype.
4. Start Phase 3.

## 8. Success criteria
An authenticated user can upload an English PDF or TXT file, wait for processing to finish, ask a question about its contents, and receive an accurate answer with citations to the source. Users only ever see documents they own or that were shared with them. The application runs locally and has automated tests covering its critical workflows.

## 9. Change log
| Version | Date | Changes |
|---|---|---|
| 1.1 | 11 Dec 2026 | Baseline plan (Word document in `plan/`). |
| 1.2 | 12 Dec 2026 | Moved to Markdown. Added sharing and the admin panel to the scope (from the SRS). Five more prototype screens. Ollama runs natively on Windows with a small CPU model chosen by benchmark (ADR-010). Figma for the prototype (ADR-011). Basic CI moved to Phase 3. Git repository created in Phase 1. Jira dropped; progress tracked in this file. The AI assistant may make a specific change when the user explicitly asks. Phase 1 complete. |
