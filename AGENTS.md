# Agent Notes: meyno

Personal budgeting/transaction tracker. Python 3.14–3.15, SQLAlchemy 2.1 ORM on SQLite,
Pydantic for schemas, Alembic for migrations. `uv` manages the environment; Ruff lints
and formats (no mypy). A PySide6 GUI is planned (not yet started; `src/meyno/gui/`
does not exist yet).

## Commands

```bash
uv run pytest                          # run test suite
uv run pytest tests/database/test_x.py # single file
uv run ruff check .                    # lint
uv run ruff format                     # format
nox                                    # test on Python 3.14 (3.15 allowed but untested until PySide6 6.13)
uv run alembic upgrade head            # apply migrations
uv run alembic revision --autogenerate -m "describe change"  # new migration
```

No pytest config/markers — discovery is default. Coverage: `uv run pytest --cov meyno`.

## Architecture

Layered, with each entity (account, category, payee, transaction) having one module per layer:

```
src/meyno/
├── application/    # business logic (per-entity services)
├── controller/     # orchestration over the application layer
├── database/       # base.py (Declarative Base), connection.py (engine), models.py (ORM)
├── exceptions/     # per-entity exception classes (not-found, conflict, cascade rules)
├── schemas/        # Pydantic schemas (transaction.py only, so far)
├── gui/            # empty, placeholder for PySide6 UI
└── utils.py
tests/              # mirrors src/: application/, controller/, database/ + conftest.py
```

Models in `database/models.py`: `Account`, `Category`, `Payee`, `Transaction`,
`TransactionSplit`. All primary keys are UUID7 (`uuid6.uuid7`).

## Testing

- `tests/conftest.py` provides a function-scoped `session` fixture: fresh
  in-memory SQLite (`sqlite:///:memory:`) with `Base.metadata.create_all()`.
  Tests never touch the on-disk database and never run Alembic.
- Reuse the `session` fixture; don't create engines ad hoc in tests.

## Pitfalls

1. **DB path is hardcoded** in `src/meyno/database/connection.py`:
   `Path(__file__).resolve().parents[3] / "meyno.db"` → `<repo root>/meyno.db`.
   There is **no `DATABASE_URL` environment variable override** — the name in the
   code is a module constant. To change the location, edit the constant.
   (`.gitignore` excludes `*.db`; the file at repo root is a local artifact.)
2. **No `meyno` CLI entrypoint exists.** The `meyno = "meyno:main"` script was
   declared in pyproject.toml but `main()` never existed; the broken declaration
   has been removed. Re-add it once a real entrypoint (e.g. the GUI) exists.
3. **Foreign keys are off by default in SQLite.** Integrity depends on the
   `PRAGMA Foreign_keys=ON` event listener registered on the engine in
   `connection.py`. Code paths that open their own SQLite connections bypass it.
4. **Engine is created at import time** (`connection.py` line 29). Importing
   `meyno.database.connection` touches the real on-disk DB path; tests avoid this
   by calling `create_engine_and_session_factory("sqlite:///:memory:")` instead.
5. Alembic `env.py` also imports the same hardcoded `DATABASE_URL`, so migrations
   run against `<repo root>/meyno.db` regardless of working directory.
6. Ruff config: `D1` (missing docstrings) and `E501` are ignored globally; test
   files (`test_*.py`, `*_test.py`, `conftest.py`) additionally ignore `S101`, `ANN`,
   `D`, `SLF001`, `ARG001`, etc. via `per-file-ignores`. Other `D2`/`D4` rules are
   still enforced — docstrings you add must be well-formed.
