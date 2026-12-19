# Contributing to Nexus AI

**Version:** 1.6 · **Date:** 19 December 2026

How day-to-day work is done: running the app, branches, commits, code style and the checks to run before committing. When a piece of work counts as finished is in the [working agreement](WORKING_AGREEMENT.md).

Commands are for the Windows Command Prompt.

## 1. Running the app

### First-time setup
1. Install Git, Python 3.12, Node 22 or later, Docker Desktop and Ollama.
2. In the repository root, copy `.env.example` to `.env` and set a password. If PostgreSQL is already installed on Windows, port 5432 is taken: set `POSTGRES_PORT=5433`.
3. Set up the backend: [backend/README.md](../backend/README.md).
4. Set up the frontend: [frontend/README.md](../frontend/README.md).
5. With the database running and migrated, create your Admin account: `python -m app.cli create-admin` in `backend` (see [backend/README.md](../backend/README.md#admin-accounts)).

### Every day
Start Docker Desktop, then:

| Where | Command | Leave running? |
|---|---|---|
| Repository root | `docker compose up -d` | Runs in the background |
| `backend` (terminal 1) | `.venv\Scripts\activate`, then `alembic upgrade head`, then `uvicorn app.main:app --reload` | Yes |
| `backend` (terminal 2) | `.venv\Scripts\activate`, then `python -m app.worker` (processes uploads) | Yes |
| `frontend` (terminal 3) | `npm run dev` | Yes |

Open http://localhost:5173. Ollama runs in the background as a Windows app; the app needs it from Phase 6.

After `git pull`, catch up with whatever changed:
- `backend/pyproject.toml` changed: `pip install -e ".[dev]"` (with the virtual environment active).
- `frontend/package-lock.json` changed: `npm ci`.
- New files in `backend/alembic/versions/`: `alembic upgrade head`.

To stop, press Ctrl+C in each terminal, then run `docker compose stop` in the root. The database keeps its data. Never run `docker compose down -v` unless you mean to delete the database: `-v` removes its volume.

### Ports
| Port | Service |
|---|---|
| 5173 | Frontend (Vite dev server). It forwards `/api` to the backend. |
| 8000 | Backend API (Uvicorn) |
| 5433 | PostgreSQL in Docker (`POSTGRES_PORT`; 5432 if nothing else uses it) |
| 11434 | Ollama |

## 2. Branches and pull requests
Since 17 December 2026, every change reaches `main` through a pull request, after CI (`.github/workflows/ci.yml`) has checked it.

- `main` always works: it builds and its tests pass. Don't commit to it directly.
- Each piece of work, usually one checklist item in `docs/PLAN.md`, gets its own short-lived branch.
- Branch names are lowercase with hyphens, starting with the kind of work:
  - `feature/`: new behaviour, e.g. `feature/sign-in`
  - `fix/`: a bug fix, e.g. `fix/upload-size-limit`
  - `docs/`: documentation only, e.g. `docs/deployment-guide`
  - `chore/`: tooling, dependencies or CI, e.g. `chore/basic-ci`

The workflow:
```
git switch main
git pull
git switch -c feature/sign-in
```
Work and commit as often as you like, then push and open a pull request:
```
git push -u origin feature/sign-in
gh pr create --fill
```
When CI has passed and you've read the whole diff on GitHub, merge it and go back to `main`:
```
gh pr merge --squash --delete-branch
git switch main
git pull
```
A squash merge turns the whole pull request into one commit on `main`, titled with the pull request's title. Small commits like "Fix typo" stay on the branch.

GitHub's free plan can't enforce branch rules on a private repository, so nothing stops a direct push to `main`. It's a rule we keep ourselves.

## 3. Commit messages
- Write the subject in the imperative: "Add sign-in API", not "Added sign-in API" or "Adds sign-in API".
- Start with a capital letter, leave out the final full stop, and keep the subject to 72 characters or fewer.
- Add the SRS requirement IDs the change covers: "Add sharing API (SHR-01 to SHR-05)".
- If the reason isn't obvious, add a body after a blank line that explains why. The diff already shows what changed.
- Keep one logical change per commit. Don't mix a refactor with a new feature.
- Pull request titles follow the same rules, because the title becomes the commit on `main`.

Examples from this repository:
```
Add backend skeleton: FastAPI, health endpoint, CPU-only PyTorch, first test
Choose qwen3:1.7b by benchmark (ADR-010)
```

## 4. Code style
A formatter decides layout, so there's nothing to argue about and diffs show only real changes. A linter finds likely bugs. Both run in CI.

**Python (backend and scripts)**
- Format with `ruff format` (line length 120). Lint with `ruff check`, using the rules in `backend/pyproject.toml`. The root `ruff.toml` applies the same rules to Python outside `backend/`, such as `scripts/`.
- Add type hints to every function.
- Each feature module in `app/modules/` follows the same layout: router, service, models, schemas (see `app/modules/__init__.py`).
- File and module names use `snake_case`.

**Frontend (TypeScript and React)**
- Format with Prettier (no semicolons, double quotes, line length 120). Lint with oxlint.
- Prettier doesn't touch `src/components/ui/`, because shadcn/ui writes those files.
- File names use `kebab-case` (`api-check-page.tsx`). Components use `PascalCase` (`ApiCheckPage`).
- Call the API only through `src/lib/api.ts`. The frontend contains no mock data.

**Everywhere**
- Use English for code, comments and documents.
- Comments explain why, not what. Delete code instead of commenting it out: Git keeps the history.
- Files use LF line endings. `.gitattributes` enforces this, even on Windows.

## 5. Checks before every commit
Python, from the repository root, with the backend's virtual environment active. Ruff checks `backend/` and `scripts/` together:
```
ruff format .
ruff check .
```
Backend tests, in `backend`. The app reads `.env` from the current folder, so tests that need settings only find `backend/.env` from there:
```
pytest
```
The database tests need PostgreSQL running. They use their own database, `nexus_test`, which they delete and recreate on every run, so they never touch your development data.
Frontend, in `frontend`:
```
npm run format
npm run lint
npm run build
```
Then, in the root, run `git status` and read the list. It must never include `.env` files, `node_modules`, `dist` or `.venv`.

CI (`.github/workflows/ci.yml`) runs the same checks on a fresh Linux machine for every pull request, and again on `main` after each merge. It uses `ruff format --check` and `npm run format:check`, which report unformatted files instead of fixing them. Lint warnings count as failures, on your machine and in CI. If the checks pass on your machine, they pass in CI.

## 6. Making changes
- **Dependencies.** Everything must be free and open source. For the backend, add the package to `pyproject.toml` with a minimum version, then run `pip install -e ".[dev]"`. For the frontend, run `npm install <package>`, and commit `package.json` and `package-lock.json` together. Say why the package is needed in the commit message.
- **API.** New endpoints follow [API.md](API.md): addresses, methods, JSON and the error format.
- **Access.** A new endpoint for one document (such as download or retry) also gets a row in `RULES` in `backend/tests/test_access_control.py`, saying what each kind of user gets (SEC-06). A test fails until it has one.
- **Database.** Change tables only through an Alembic migration, committed with the code that needs it (MNT-02). See [backend/README.md](../backend/README.md).
- **Configuration.** Add each new setting to `Settings` in `backend/app/core/config.py` and to `.env.example`, with a harmless placeholder value (SEC-05).
- **Decisions.** Record any significant or hard-to-reverse choice as an ADR in [ARCHITECTURE.md](ARCHITECTURE.md) (MNT-05).
- **Requirements.** If the behaviour changes from what the [SRS](SRS.md) says, update the SRS in the same pull request.
- **Progress.** Tick the item in [PLAN.md](PLAN.md) in the same pull request as the work.

## 7. Secrets and test data
- Secrets live only in `.env` files, which Git ignores. Commit only `.env.example`, with placeholders.
- If a secret is ever committed, change the secret itself. Deleting the file in a later commit doesn't remove it from the history.
- Test documents contain made-up content only. Uploaded files never go into Git: they're stored on a Docker volume in production, and in a `storage/` folder (ignored by Git) during development.

## 8. Common problems
| Symptom | Cause and fix |
|---|---|
| `docker compose up` fails with "access a socket in a way forbidden" on port 5432 | Another PostgreSQL is using the port. Set `POSTGRES_PORT=5433` in the root `.env`, and use the same port in `DATABASE_URL` in `backend/.env`. |
| The editor shows "Cannot find type definition file for 'vite/client'" | The frontend's packages aren't installed. Run `npm ci` in `frontend`, then run **TypeScript: Restart TS Server** in VS Code. |
| The connection check shows "API not reachable" with HTTP 500 | The backend isn't running, so Vite's proxy can't reach it. Start Uvicorn. |
| `pytest` takes close to a minute, or every new database connection takes about 2 seconds | `DATABASE_URL` in `backend/.env` uses `localhost`. Windows tries it over IPv6 first, but Docker publishes PostgreSQL on IPv4 only, so each connection waits about 2 seconds before falling back. Use `127.0.0.1` instead, as `.env.example` does. The same applies to `OLLAMA_URL`. |
| `pytest` fails with "Can't reach PostgreSQL for the database tests" | The database isn't running. Start Docker Desktop, then run `docker compose up -d` in the root. |
| A request fails with "Psycopg cannot use the 'ProactorEventLoop' to run in async mode" | Uvicorn was started without `--reload`. On Windows, `--reload` also makes Uvicorn use an event loop that psycopg supports. Start it with `uvicorn app.main:app --reload`. |
| CI fails on a pull request, but the checks pass on your machine | On the pull request, open the failed check (**Details**) and read the step that failed. Common causes: a file that wasn't committed, or a last edit made after running the formatter. |
| Docker uses most of the memory | The WSL limit isn't applied. `%UserProfile%\.wslconfig` must contain `[wsl2]` and `memory=3GB`. Then run `wsl --shutdown` and restart Docker Desktop. |

## 9. Editor (optional)
For VS Code, these extensions help: Python, Ruff, Prettier and Tailwind CSS IntelliSense. With "Format on Save" turned on, files are formatted as you work. Open the `nexus-ai` folder itself, not your home folder, so the editor finds each project's settings.
