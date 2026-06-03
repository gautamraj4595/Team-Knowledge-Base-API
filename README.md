# Team Knowledge Base API

Backend service for an internal team knowledge base built with FastAPI, PostgreSQL, and Redis. It supports authentication, article publishing, comments, bookmarks, tags, admin controls, and selective Redis caching.

## Stack

- FastAPI
- SQLAlchemy
- PostgreSQL
- Redis
- Alembic
- Pytest

## Prerequisites

- Docker and Docker Compose

Optional for local non-Docker run:

- Python 3.11+

## Quick Start

Recommended:

1. Copy the environment file:

```bash
cp .env.example .env
```

2. Start the full stack:

```bash
docker compose up --build
```

3. Open:

- API: `http://localhost:8000`
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- Health check: `http://localhost:8000/health`

The Compose stack runs migrations in a one-off `migrate` service before the API starts.

## Environment

Use `.env.example` as a local development reference. It contains no real secrets.

Important variables:

- `DATABASE_URL`: async database connection used by FastAPI
- `SYNC_DATABASE_URL`: sync database connection used by Alembic
- `REDIS_URL`: Redis connection used for caching and health checks
- `JWT_SECRET_KEY`: local development secret, replace with your own value

Notes:

- `.env.example` is set up for Docker Compose and uses service names `db` and `redis`.
- If you run the API directly on your machine, change those hostnames to `localhost`.
- Do not commit a real `.env`.

## Demo Data

To load demo users, articles, tags, comments, and bookmarks:

```bash
docker compose exec api python -m app.seed
```

If running locally without the API container:

```bash
python -m app.seed
```

Seeded users:

- `admin@example.com`
- `author@example.com`
- `reader@example.com`

Seeded password for all users:

- `password123`

## Bootstrap Admin

If you do not want to load demo data, create or promote an admin user directly:

```bash
docker compose exec api python -m app.bootstrap_admin --email admin@example.com --password password123 --display-name "Admin User"
```

If running locally without the API container:

```bash
python -m app.bootstrap_admin --email admin@example.com --password password123 --display-name "Admin User"
```

Use this when admin access is needed without seeding the full dataset.

## Health Check

Check service status:

```bash
curl http://localhost:8000/health
```

Expected healthy response:

```json
{
  "status": "ok",
  "database": "ok",
  "redis": "ok"
}
```

If Redis is not reachable, the API may return:

```json
{
  "status": "degraded",
  "database": "ok",
  "redis": "error"
}
```

That usually means the value in `REDIS_URL` does not match how the app is being run.

## API Documentation

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- OpenAPI JSON: `http://localhost:8000/openapi.json`

Base API prefix:

- `/api/v1`

## Local Run Without Docker

If you want to run only PostgreSQL and Redis in containers:

```bash
docker compose up db redis
```

Install dependencies:

```bash
pip install -e .[test]
```

Run migrations:

```bash
alembic upgrade head
```

If you want to run the migration container directly:

```bash
docker compose run --rm migrate
```

Start the API:

```bash
uvicorn app.main:app --reload
```

## Testing

Run the full test suite:

```bash
pytest
```

Run the rate-limit test only:

```bash
pytest tests/integration/test_rate_limiting.py -q
```

Manual rate-limit check script:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\test_rate_limit.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\test_rate_limit.ps1 -Endpoint login
```

## Notes

- Redis is used for selective caching on read-heavy endpoints.
- Article list, article detail, and tag list responses are cached.
- Swagger documentation is available out of the box for quick review.
