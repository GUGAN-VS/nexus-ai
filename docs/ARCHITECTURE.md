# Nexus AI – Architecture and Decisions

**Version:** 1.12 (approved) · **Date:** 19 December 2026 · **Implements:** SRS v1.1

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
auth · users · audit · documents · sharing · processing · chat · settings (MNT-01). Modules call each other through Python service functions, never over HTTP. Each module owns its own tables.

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
- **Implementation (Phases 5 and 6):** `app/core/embeddings.py` loads the model once per process, on the CPU, and is shared by the worker (chunks) and the API (questions). Importing sentence-transformers and PyTorch takes about 15 seconds. The worker loads the model when it starts. The API loads it at the first question instead, in a separate thread, so that restarts during development (`uvicorn --reload`) stay quick; a lock makes sure only one thread loads it. It embeds chunks in batches of 32: about 300 chunks of 170 tokens in 8 seconds on the development laptop, well within PRF-03. Tests use a stand-in, except `tests/test_embeddings.py`.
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
- **Decision:** Extract PDF text page by page with pypdf. Read TXT as UTF-8 and reject files that aren't valid UTF-8. Clean both the same way (`app/modules/processing/extraction.py`): Unicode NFKC normalization (ligatures such as "ﬁ" and non-breaking spaces become plain letters and spaces), every kind of line break becomes `\n`, invisible characters go, spaces collapse, and at most one blank line in a row remains. Pages without text are left out, and a PDF with none fails with the PRC-07 message. A PDF encrypted with an empty password (common, to restrict printing or copying) is read; one that needs a password fails. Split text into chunks of at most 200 tokens with up to 40 tokens of overlap, breaking at sentence boundaries and never across pages (`app/modules/processing/chunking.py`):
  - A sentence ends at `.`, `!` or `?` followed by whitespace, or at a blank line. A sentence longer than 200 tokens, such as a list without full stops, is cut before a token that starts a word.
  - Each chunk takes as many whole sentences as fit. The next chunk starts with the last sentences of the one before, up to 40 tokens, if the sentence after them still fits.
  - Count tokens with the embedding model's own tokenizer: its `tokenizer.json`, read by the small `tokenizers` library rather than the whole `transformers` library, which takes about 15 seconds to import. Both give the same tokens.
- **Rejected for now:** PyMuPDF, which often extracts better but is AGPL-licensed. It is the fallback if pypdf's quality is poor.
- **Consequences:** Every chunk fits the model completely, and each chunk maps to exactly one page for citations. The starting values are checked against QLT-02. NFKC also turns a few symbols into plain characters ("m²" becomes "m2"), which search doesn't mind but a citation shows.

### ADR-010 Generative model and where Ollama runs
- **Status:** Accepted. Model chosen by benchmark on 12 Dec 2026: `qwen3:1.7b`.
- **Context:** The machine check (11 Dec 2026) found an Intel Core i5-1335U (10 cores, 12 threads), 7.7 GB RAM, Intel UHD integrated graphics and no NVIDIA GPU. Answers are generated on the CPU, and memory is the tightest limit.
- **Decision:**
  - Run Ollama as the native Windows app, not in Docker. The API reaches it at `http://host.docker.internal:11434` from a container, or `http://127.0.0.1:11434` when run directly on Windows. The address is a setting.
  - Use `qwen3:1.7b` (1.7 billion parameters, 4-bit quantized) with thinking mode turned off (`think: false`) in every request. Thinking mode writes hundreds of hidden tokens before the answer, which is far too slow on a CPU.
  - Use a context window of 4,096 tokens (`num_ctx`).
  - Keep prompts to about 1,500 tokens at most: up to 5 chunks plus recent messages. On this machine, the time to the first word is roughly the prompt's token count divided by 77, plus about 2 seconds. Most of those 2 seconds were a connection delay that the app avoids (see the note below the table).
- **Benchmark (12 Dec 2026):** `scripts/benchmark_ollama.py`, Ollama 0.40.21, Docker Desktop closed. Prompt: rules, 5 passages, one earlier exchange and a question (about 1,100 tokens); temperature 0; 3 measured runs per model, each with a fresh prompt so Ollama's prompt cache can't help.

  | Model | RAM | Cold start | Reading speed | First token, median / worst | Writing speed | Answer quality |
  |---|---|---|---|---|---|---|
  | `llama3.2:3b` | 2.4 GB | 6.8 s | 44 tokens/s | 26.9 s / 29.0 s | 7.3 tokens/s | Correct; cited only one of its two facts |
  | `qwen3:1.7b` | 1.8 GB | 2.9 s | 77 tokens/s | 16.5 s / 17.8 s | 13.1 tokens/s | Correct; each fact cited to the right passage |
  | `llama3.2:1b` | 1.4 GB | 2.1 s | 60 tokens/s | 20.3 s / 21.6 s | 13.3 tokens/s | Copied the passage layout and cited a passage that doesn't support the claim |

  **Note (17 Dec 2026):** the script connected to `localhost`. Windows tries that over IPv6 first, but Ollama listens on IPv4 only, so each measured request waited about 2 seconds before connecting. The first-token times above include that wait, so they are about 2 seconds too high for every model, and the choice doesn't change. Reading speed, writing speed and cold start are Ollama's own measurements and are unaffected. The script and the app now use `127.0.0.1`.

  All three replied "I couldn't find this in your documents" to a question the passages couldn't answer. Quality was checked on these two questions only; Phase 6 builds a full evaluation set (QLT-02, QLT-03).
- **Why `qwen3:1.7b`:**
  - It has the fastest first word, with room to spare: about 21 seconds expected at the full 1,500-token budget.
  - It writes at twice the PRF-02 minimum.
  - It gave the best-cited answer.
  - `llama3.2:3b` met the target only just. It slowed on each run (21 s, then 27 s, then 29 s), likely because the CPU throttled as it heated up, and at 1,500 tokens it would need about 34 seconds.
  - `llama3.2:1b` is ruled out, because a citation that doesn't support the claim is the worst failure for this app.
- **Rejected:** Ollama inside Docker, because memory inside Docker Desktop's VM is capped and harder to manage, and there is no GPU to pass through. 7–8 billion parameter models, because they need about 5 GB of RAM on their own.
- **Consequences:**
  - Answers start after about 15–21 seconds. The UI needs clear "Searching your documents…" and "Writing answer…" states.
  - PRF-02 is measured again in Phase 8 with everything running at once (Docker, PostgreSQL, the API and the embedding model).
  - Fallback: if `qwen3:1.7b`'s quality falls short in Phase 6, use `llama3.2:3b` with fewer passages, to stay under 30 seconds.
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

### ADR-013 API conventions and error format
- **Status:** Accepted
- **Context:**
  - From Phase 4, every module adds endpoints, and the frontend has to handle all of them the same way.
  - Errors must tell the user what to do next (USB-02), and must not reveal documents the user can't access (SEC-03).
  - FastAPI's own errors come in two shapes: `detail` is a string for most errors and a list for validation errors. Its validation errors also send back the submitted values, passwords included.
- **Decision:**
  - The conventions in `docs/API.md`: everything under `/api` with no version number, plural collection names, PATCH for updates, `snake_case` JSON, UUIDs, UTC timestamps, lists wrapped in `items`, and Admin-only endpoints under `/api/admin/`.
  - Every error has the body `{"code", "detail", "errors"?}`. Exception handlers in `app/core/errors.py` produce it for our own errors, FastAPI's errors and unexpected exceptions alike.
- **Rejected:**
  - The full RFC 9457 "problem details" format. It's a standard, but its `type` URIs and `title` would go unused here. Our shape keeps its `detail` field and adds a short code.
  - A version prefix (`/api/v1`). There is one frontend, deployed together with the API, so two versions are never needed at once.
  - `camelCase` JSON. It would need an alias on every Pydantic field, for no benefit.
- **Consequences:**
  - The frontend handles every endpoint's errors with one type, `ApiError`, and checks `code` rather than message text.
  - Error codes are part of the API: once used, they don't change.
  - Validation messages come from Pydantic, in English. The frontend validates first, so users rarely see them.

### ADR-014 Uploads sent as the raw request body
- **Status:** Accepted
- **Context:**
  - Files can be up to 50 MB (SET-01), and the server must check their size and type (DOC-02).
  - FastAPI reads a multipart form completely, saving its files to temporary storage, before any dependency runs, including the sign-in check. Anyone, even signed out, could make the server store a huge file before being refused.
- **Decision:**
  - The browser sends the file itself as the body of `POST /api/documents`, with its name in the `filename` query parameter.
  - The route checks the session first, and refuses at once if `Content-Length` is over the Admin's limit. It then streams the body to disk, counting bytes and checking the content as it arrives, and stops at the first failed check (`app/modules/documents/storage.py`).
- **Rejected:**
  - A multipart form with FastAPI's `UploadFile`: the usual way, but the whole body is read before any check.
  - Limiting the request size only in a proxy in front of the API: the Admin's limit is in the database, which a proxy can't read.
- **Consequences:**
  - Nothing is read from a signed-out or over-limit request, and no `python-multipart` dependency is needed.
  - One file per request: uploading several at once (DOC-06) means several requests.
  - The frontend sends the `File` as the `fetch` body, not a `FormData`. The route describes its body for the API docs by hand (`openapi_extra`).

### ADR-015 Prompt and relevance threshold
- **Status:** Accepted (starting values, tuned in Phase 8)
- **Context:** Answers must come from the passages found only (CHT-03), and say "not found" rather than guess (CHT-06). A small model such as qwen3:1.7b follows short, explicit rules best.
- **Decision:**
  - The prompt is the one benchmarked for ADR-010 (`app/modules/chat/prompt.py`). A system message gives five rules: use only the passages, cite them as [1], reply exactly "I couldn't find this in your documents." when they don't hold the answer, use at most four sentences, and don't mention the rules. The user message holds the numbered passages, each with its document's name and page, then the question.
  - Each passage found must have a similarity of at least 0.25 to the question (`MIN_SIMILARITY` in `app/modules/chat/service.py`); weaker ones are left out. If none is left, the API replies "I couldn't find this in your documents." without asking the model.
  - 0.25 comes from a measurement on 19 Dec 2026, with the benchmark's 5 passages. For 8 questions they answer, the best passage scored 0.31 to 0.79. For 8 they don't, it scored 0.09 to 0.22, except one: the office wifi password scored 0.42 against the IT security passage.
  - Ollama settings: temperature 0, so the same question gets the same answer and the evaluation can be repeated; at most 300 answer tokens; `think: false`, which the fallback llama3.2 accepts too.
- **Consequences:**
  - Off-topic questions are answered at once, without the 15 to 30 seconds the model takes.
  - A question close to a passage's topic that the passage doesn't answer (the wifi password) still reaches the model, and rule 3 has to catch it.
  - Focused questions send fewer passages: a smaller prompt, and a quicker first word.
  - Phase 8 tunes the threshold with the evaluation set (QLT-02, QLT-03).

## 3. Decided in later phases
- Logging library (Phase 9)