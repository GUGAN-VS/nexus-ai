# Nexus AI – Backend

FastAPI API and the background worker. Python 3.12, with Python's own `venv` and `pip`.

## First-time setup
Run these in the Command Prompt, from the `backend` folder:
```
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -e ".[dev]"
copy .env.example .env
```
PyTorch is installed first, from PyTorch's CPU-only package index. The next command then keeps that build instead of downloading another one (ADR-010).

In `.env`, set `DATABASE_URL` to match the `.env` next to `compose.yaml`: the same user, password, database and port. Keep `127.0.0.1` as the host, not `localhost`: on Windows, `localhost` makes every new connection wait about 2 seconds (see Contributing, Common problems).

## Every time you work on the backend
Start the database first, from the repository root: `docker compose up -d`. Then, from `backend`:
```
.venv\Scripts\activate
alembic upgrade head
uvicorn app.main:app --reload
```
`alembic upgrade head` applies any new migrations. It's safe to run every time: already-applied migrations are skipped.

Keep `--reload` on Windows. Besides restarting on code changes, it makes Uvicorn use an event loop that psycopg's async mode supports. Without it, the first request that uses the database fails with "Psycopg cannot use the 'ProactorEventLoop'".
- Health check: http://localhost:8000/api/health
- Interactive API docs: http://localhost:8000/api/docs

Stop the server with Ctrl+C. Leave the virtual environment with `deactivate`.

## The worker
Uploaded documents are processed by a separate process, the worker (ADR-005). Start it in a second terminal, from `backend`:
```
.venv\Scripts\activate
python -m app.worker
```
It logs each document it processes. Without it, uploads stay at status Uploaded, and the worker picks them up whenever it starts. Ctrl+C stops it after the current document. If it stops in the middle of one instead (a crash, closing the terminal), that document is marked Failed when the worker starts again, and its owner can retry it.

When it starts, the worker loads the embedding model (all-MiniLM-L6-v2), which takes about 20 seconds. The first time, it needs an internet connection: it downloads the model (about 90 MB) and its tokenizer from Hugging Face, which keeps them in `%USERPROFILE%\.cache\huggingface`. It works offline from then on. The tests download them too, the first time; only `tests/test_embeddings.py` loads the real model, the other tests use a stand-in.

## Admin accounts
After the first `alembic upgrade head`, create the first Admin (AUTH-06):
```
python -m app.cli create-admin
```
It asks for an email, a full name and a password (typed twice and not shown). Admins create every other account in the app.

Run it again whenever another Admin is needed, for example if every Admin has lost access. It works for anyone who can run commands on the server, so it needs no sign-in.

To try signing in before the frontend has a sign-in page, use the API docs (http://localhost:8000/api/docs): open **POST /api/auth/sign-in**, choose **Try it out**, enter your email and password, and run it. The browser keeps the session cookie, so **GET /api/auth/me** then returns your account.

## Checks
```
pytest
ruff check .
ruff format --check .
python scripts\check_embeddings.py
python scripts\check_database.py
```
The database tests need PostgreSQL running (`docker compose up -d`). They use their own database, named after yours with `_test` added (`nexus_test`). Each run deletes and recreates it, so your development data is never touched.

## Database migrations (Alembic)
Every change to the tables is a migration file in `alembic/versions/`, committed with the code (MNT-02). Never change tables by hand.
```
alembic upgrade head          apply all migrations
alembic current               show which migration the database is at
alembic history               list all migrations
alembic downgrade -1          undo the last migration
alembic revision --autogenerate -m "add users table" --rev-id 0002
```
`--autogenerate` drafts a migration by comparing the models with the database. Always read and correct the draft before applying it.

## Layout
- `app/main.py`: creates the app and adds each module's routes.
- `app/core/`: shared pieces (configuration, the error format, health, the database and password hashing).
- `app/modules/`: one folder per feature module (ARCHITECTURE §1.3).
- `app/models.py`: imports every module's tables, for Alembic and the tests.
- `app/cli.py`: server commands, such as `create-admin`.
- `alembic/`: migration settings and the migrations themselves.
- `tests/`: Pytest tests. `tests/conftest.py` sets up the test database.
- `scripts/`: one-off developer scripts.
