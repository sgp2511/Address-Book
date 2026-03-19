# Address Book API

A RESTful address book built with **FastAPI** and **SQLite**.

## Features

- Full CRUD (Create, Read, Update, Delete) for addresses.
- Each address stores geographic **latitude / longitude** coordinates.
- **Proximity search** — find addresses within a given distance from a reference point (Haversine formula).
- Automatic request validation via Pydantic v2.
- Async database access with SQLAlchemy 2.x + aiosqlite.
- Structured logging.
- Interactive Swagger docs at `/docs`.

## Project Structure

```
address_book/
├── app/
│   ├── __init__.py          # Application package marker
│   ├── config.py            # Settings via pydantic-settings (env / .env)
│   ├── crud.py              # Database operations & Haversine proximity search
│   ├── database.py          # Async engine, session factory, get_db dependency
│   ├── main.py              # FastAPI app, lifespan, logging, exception handlers
│   ├── models.py            # SQLAlchemy ORM model (Address table)
│   ├── schemas.py           # Pydantic request/response schemas with validation
│   └── routers/
│       ├── __init__.py      # Router sub-package marker
│       └── addresses.py     # /addresses endpoints (CRUD + nearby search)
├── tests/
│   ├── __init__.py          # Tests package marker
│   ├── conftest.py          # Shared fixtures (in-memory SQLite, async client)
│   └── test_addresses.py    # Integration tests for all API endpoints
├── requirements.txt         # Python dependencies
└── README.md
```

## Quick Start

```bash
# 1. Create & activate a virtual environment
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the development server
uvicorn app.main:app --reload

# 4. Open Swagger UI
#    http://127.0.0.1:8000/docs
```

## Running Tests

The test suite uses **pytest** with an in-memory SQLite database (no setup required):

```bash
pytest tests/ -v
```

## API Endpoints

| Method   | Path                  | Description                       |
|----------|-----------------------|-----------------------------------|
| `POST`   | `/addresses`          | Create a new address              |
| `GET`    | `/addresses`          | List addresses (paginated)        |
| `GET`    | `/addresses/nearby`   | Find addresses within a radius    |
| `GET`    | `/addresses/{id}`     | Retrieve a single address         |
| `PUT`    | `/addresses/{id}`     | Fully replace an address          |
| `PATCH`  | `/addresses/{id}`     | Partially update an address       |
| `DELETE` | `/addresses/{id}`     | Delete an address                 |
| `GET`    | `/health`             | Liveness health check             |

## Configuration

Set via environment variables or a `.env` file in the project root:

| Variable       | Default                                    | Description                |
|----------------|--------------------------------------------|----------------------------|
| `DATABASE_URL` | `sqlite+aiosqlite:///./address_book.db`    | Async SQLAlchemy DB URL    |
| `LOG_LEVEL`    | `INFO`                                     | Python logging level       |
| `DEBUG`        | `false`                                    | Enable SQL echo & debug    |
