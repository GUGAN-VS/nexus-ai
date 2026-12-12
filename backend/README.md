# Nexus AI – Backend

FastAPI API (and, from Phase 5, the worker). Python 3.12, with Python's own `venv` and `pip`.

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

## Every time you work on the backend
```
.venv\Scripts\activate
uvicorn app.main:app --reload
```
- Health check: http://localhost:8000/api/health
- Interactive API docs: http://localhost:8000/api/docs

Stop the server with Ctrl+C. Leave the virtual environment with `deactivate`.

## Checks
```
pytest
ruff check .
ruff format --check .
python scripts\check_embeddings.py
```

## Layout
- `app/main.py`: creates the app and adds each module's routes.
- `app/core/`: shared pieces (configuration, health; later the database and security).
- `app/modules/`: one folder per feature module (ARCHITECTURE §1.3).
- `tests/`: Pytest tests.
- `scripts/`: one-off developer scripts.
