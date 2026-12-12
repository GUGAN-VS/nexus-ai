# Nexus AI – Architecture and Decisions

**Version:** 1.2 (approved) · **Date:** 12 December 2026 · **Implements:** SRS v1.1

## 1. Overview

Nexus AI is a modular monolith: one Python codebase that runs as two processes, an API server and a background worker. Both use the same modules and database.

```mermaid
flowchart LR
  B["Browser: React app"] -->|"JSON + streamed answers"| API["API (FastAPI)"]
  API --> DB[("PostgreSQL + pgvector")]
  API --> FS[("File storage volume")]
  API -->|"generate answer"| OL["Ollama"]
  W["Worker"] --> DB
  W --> FS
```

| Component | Role |
|---|---|
| Web app (React + TypeScript) | All screens; talks only to the API. |
| API (FastAPI) | Sign-in, permissions, documents, sharing, chat; embeds questions; streams answers. |
| Worker | Processes uploads: extract, clean, chunk, embed, store. |
| PostgreSQL + pgvector | All application data, including chunk embeddings. |
| File storage | Uploaded original files, on a Docker volume. |
| Ollama | Runs the local generative model (native Windows app, outside Docker). |

### 1.1 Upload flow
1. The API checks permission, file type and size, saves the file, and creates the document (status Uploaded) and a processing job.
2. The worker picks up the job, sets status Processing, then extracts, cleans, chunks and embeds the text and saves the chunks.
3. The worker sets status Ready, or Failed with a reason.

### 1.2 Question flow
1. The API embeds the question with all-MiniLM-L6-v2.
2. One SQL query finds the most similar chunks among Ready documents the user can access; the permission filter is part of that query.
3. If no chunk passes the relevance threshold, the API returns the "not found in your documents" reply (CHT-06).
4. Otherwise it builds a prompt from the chunks and recent messages, and streams Ollama's answer to the browser.
5. The answer and its citations are saved to the conversation.

### 1.3 Modules
auth · users · documents · sharing · processing · chat · settings (MNT-01). Modules call each other through Python service functions, never over HTTP. Each module owns its own tables.

## 2. Decision records

Each record has Status, Context, Decision and Consequences. New decisions are added at the end. A replaced decision is marked Superseded, never deleted.

### ADR-001 Modular monolith with API and worker processes
- **Status:** Accepted
- **Context:** Plan v1.1 rules out microservices. Document processing is CPU-heavy and must not slow down chat (PRC-01, REL-01).
- **Decision:** One codebase and one Docker image, started either as the API or as the worker.
- **Consequences:** Simple to build and deploy; heavy processing is kept away from chat. Both processes load the embedding model (about 90 MB each).

### ADR-002 Core technology stack
- **Status:** Accepted (fixed by plan v1.1)
- **Decision:** React + TypeScript built with Vite, FastAPI, PostgreSQL, pgvector, Ollama, Sentence Transformers with all-MiniLM-L6-v2, Alembic, Docker Compose, Pytest, Playwright, GitHub Actions.
- **Consequences:** Everything is free, open-source and runs offline once the models are downloaded.

### ADR-003 Vector search in PostgreSQL, exact search first
- **Status:** Accepted
- **Context:** Plan v1.1 fixes pgvector (Qdrant rejected). SEC-02 requires the permission filter inside the search query. Expected size is up to 50,000 chunks (PRF-01).
- **Decision:** Store normalized 384-dimension embeddings in a `vector(384)` column and rank by cosine distance. Start with exact search (no approximate index). Add an HNSW index in Phase 8 only if PRF-01 is not met.
- **Consequences:** Permission filter and similarity search run in one SQL query. Exact search always returns the true closest chunks, while approximate indexes can return too few results when combined with filters. Exact search slows down as data grows; Phase 8 measures this.

### ADR-004 Server-side sessions and Argon2id passwords
- **Status:** Accepted
- **Context:** Deactivation and revocation must take effect on the next request (AUTH-03); sessions expire (AUTH-05); passwords must be strongly hashed (SEC-01).
- **Decision:** On sign-in the API creates a random session token, stores its hash in a `sessions` table, and sends the token in an HttpOnly, SameSite=Strict cookie. Every request looks up the session and checks that the user is still active. Passwords are hashed with Argon2id.
- **Rejected:** JWT access tokens. They can't be revoked before they expire without a database check, which removes their main benefit here.
- **Consequences:** Sign-out and deactivation are instant. Each request costs one small database lookup, which is fine at this scale. JavaScript cannot read the cookie, which limits the damage of a cross-site scripting bug. The cookie's Secure flag is turned on once HTTPS is set up (Phase 9).

### ADR-005 Background jobs stored in PostgreSQL
- **Status:** Accepted
- **Context:** Processing runs in the background (PRC-01), must survive restarts (PRC-09) and can be retried (PRC-08).
- **Decision:** An upload creates a row in a `processing_jobs` table. The worker claims jobs with `SELECT … FOR UPDATE SKIP LOCKED` and processes one document at a time.
- **Rejected:** FastAPI BackgroundTasks (jobs are lost on restart, and heavy work runs inside the API); Celery with Redis (an extra service to run and learn).
- **Consequences:** No extra infrastructure. Job state can be checked with SQL, and stuck jobs are found by a query when the worker starts. One document at a time is enough for a small team.

### ADR-006 Uploaded files on a disk volume
- **Status:** Accepted
- **Context:** SEC-04; files up to 50 MB.
- **Decision:** Store original files on a Docker volume under server-generated UUID names. The database keeps only metadata (original name, size, type, storage path).
- **Rejected:** Storing files inside PostgreSQL (bloats the database and its backups).
- **Consequences:** Backups must cover both the database and the volume (REL-03). Deleting a document must also delete its file (DOC-05).

### ADR-007 SQLAlchemy 2.0, psycopg 3, Alembic and UUID keys
- **Status:** Accepted
- **Decision:** SQLAlchemy 2.0 models shared by the API and the worker. The psycopg 3 driver runs async in the API and sync in the worker. Every schema change goes through Alembic (MNT-02). All primary keys are UUIDs.
- **Consequences:** One data model for both processes. UUIDs can't be guessed or counted, which supports SEC-03. Async code in the API is a bit harder to learn, but it suits long-running streamed answers.

### ADR-008 Streaming answers with Server-Sent Events
- **Status:** Accepted
- **Context:** Answers stream to the browser (CHT-04), and data only flows from server to browser while an answer is generated.
- **Decision:** The ask endpoint responds with `text/event-stream`: token events, then a final event with the citations and the saved message ID. The frontend reads it with `fetch` streams, because the browser's built-in `EventSource` only supports GET.
- **Rejected:** WebSockets (a two-way connection isn't needed and adds more to manage).
- **Consequences:** Plain HTTP that is easy to test. Stopping an answer (CHT-09) means closing the request.

### ADR-009 Text extraction and chunking
- **Status:** Accepted (starting values, tuned in Phases 5 and 8)
- **Context:** all-MiniLM-L6-v2 reads at most 256 tokens of input and silently ignores the rest, so oversized chunks lose text from search.
- **Decision:** Extract PDF text page by page with pypdf. Read TXT as UTF-8 and reject files that aren't valid UTF-8. Split text into chunks of about 200 tokens with 40 tokens of overlap, breaking at sentence boundaries and never across pages. Count tokens with the embedding model's own tokenizer.
- **Rejected for now:** PyMuPDF, which often extracts better but is AGPL-licensed. It is the fallback if pypdf's quality is poor.
- **Consequences:** Every chunk fits the model completely, and each chunk maps to exactly one page for citations. The starting values are checked against QLT-02.

### ADR-010 Generative model and where Ollama runs
- **Status:** Accepted (final model chosen by benchmark in Phase 3)
- **Context:** The machine check (11 Dec 2026) found an Intel Core i5-1335U (10 cores, 12 threads), 7.7 GB RAM, Intel UHD integrated graphics and no NVIDIA GPU. Answers are generated on the CPU, and memory is the tightest limit.
- **Decision:**
  - Run Ollama as the native Windows app, not in Docker. The API reaches it at `http://host.docker.internal:11434`.
  - Use a small model of 1–3 billion parameters, 4-bit quantized. Shortlist: `llama3.2:3b`, `qwen3:1.7b` (thinking mode off), and `llama3.2:1b` as a fallback.
  - Choose the final model in Phase 3 with a short benchmark: time to first token and tokens per second on a ~1,500-token prompt, plus answer quality on 5 sample questions.
  - Keep prompts to about 1,500 tokens: up to 5 chunks plus recent messages.
- **Rejected:** Ollama inside Docker, because memory inside Docker Desktop's VM is capped and harder to manage, and there is no GPU to pass through. 7–8 billion parameter models, because they need about 5 GB of RAM on their own.
- **Consequences:**
  - Answers are slow to start: roughly 10–30 seconds before the first word (to be measured). The UI needs clear "Searching your documents…" and "Writing answer…" states.
  - Ollama is a separate install, documented in the README.
  - Memory must be budgeted: cap Docker Desktop's VM at about 3 GB (Phase 3), install the CPU-only PyTorch build, and let Ollama unload the model when idle (default 5 minutes).
  - A future machine with more RAM or a GPU can use a larger model through a configuration change only.

### ADR-011 Figma for the clickable prototype
- **Status:** Superseded by ADR-012
- **Context:** The plan requires an approved, clickable prototype before implementation, and the tool must be free.
- **Decision:** Build the prototype in Figma on the free plan. The UI kit used for the style guide also decides the React component library for Phase 3, so screens carry over to code.
- **Rejected:** Penpot (open-source, but fewer ready-made kits and a smaller community); a coded prototype (needs the development environment first and tends to grow into a half-built app).
- **Consequences:** The prototype lives in Figma, outside the repository. Its link and approval date are recorded in `docs/PROTOTYPE.md`.

### ADR-012 Coded prototype in React with shadcn/ui, kept in `prototype/`
- **Status:** Accepted
- **Context:** The developer chose not to learn Figma (ADR-011). An approved, clickable prototype is still required before implementation, and shadcn/ui was chosen as the UI library.
- **Decision:** Build the prototype as a React app in `prototype/`: Vite, TypeScript, Tailwind CSS, shadcn/ui and React Router. It uses mock data only (no API calls, real sign-in or database), plus a development-only panel for switching demo states (errors, empty, loading). The real frontend is built separately in `frontend/` (Phases 3 and 7), and `prototype/` stays in the repository as the approved reference. shadcn/ui is the component library for both.
- **Rejected:** Figma (ADR-011); a design canvas, whose screens would be thrown away because nothing carries over to code.
- **Consequences:** The prototype is reviewed by running it locally. The frontend reuses its components and layouts by copying them. The prototype is frozen after approval, so only `frontend/` needs ongoing dependency updates.

## 3. Decided in later phases
- API conventions and error format (Phase 4)
- Relevance threshold and prompt template (Phase 6)
- Logging library (Phase 9)