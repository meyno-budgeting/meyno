# meyno

Personal budgeting and transaction tracker. Quicken-style: accounts, categories, payees,
transactions with splits, and transfers (paired opposite-sign transactions).
Single user, local SQLite database. A PySide6 GUI is planned.

## Stack

- Python 3.14+
- SQLAlchemy 2.1 ORM on SQLite (Alembic migrations)
- Pydantic for create/update schemas
- PySide6 (GUI not yet implemented)

## Setup

```bash
uv sync
uv run alembic upgrade head   # create/update the local database
```

The database file is hardcoded to the repository root as `meyno.db`
(see `meyno/database/connection.py`).

## Development

```bash
uv run pytest                                     # test suite
uv run pytest --cov meyno                         # with coverage
uv run ruff check .                               # lint
uv run ruff format                               # format
uv run alembic revision --autogenerate -m "..."   # new migration
```

The test suite uses function-scoped in-memory SQLite and never touches `meyno.db`.

## Layout

- `meyno/database/` — ORM models, engine/session factory
- `meyno/application/` — persistence functions (add/get/update/delete per entity)
- `meyno/controller/` — business rules: validation, transfer/split invariants, commit/rollback
- `meyno/schemas/` — Pydantic create/update schemas
- `meyno/exceptions/` — per-entity exception hierarchies
- `tests/` — mirrors the source layout

## Data model notes

- Amounts are integer cents.
- Primary keys are UUID7.
- A transfer is two paired transactions (`transfer_transaction_id`) with opposite amounts
  and no splits; a regular transaction has splits whose amounts sum to the transaction amount.
- Deleting an account deletes its transactions and breaks its transfers; deleting a payee or
  category sets the reference to NULL (the transactions/splits are kept).
