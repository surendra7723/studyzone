# StudyZone Backend

Minimal setup for the StudyZone Django backend.

## Requirements

- Python 3.12
- PostgreSQL
- Redis
- uv

## Quick start

1. Install dependencies

```bash
uv sync --group dev
```

2. Create a local environment file

```bash
cp .env.docker.example .env
```

Update the values for your local PostgreSQL, Redis, and email settings.

3. Run database migrations

```bash
uv run python manage.py migrate
```

4. Create a superuser

```bash
uv run python manage.py createsuperuser
```

5. Start Redis and the app

```bash
redis-server
uv run python manage.py runserver
```

6. Start Celery workers when needed

```bash
uv run celery -A config worker -l info
uv run celery -A config beat -l info
```

## Docker

```bash
docker compose up --build
```

## API docs

Once the app is running:

- Swagger: http://localhost:8000/api/docs/swagger/
- Redoc: http://localhost:8000/api/docs/redoc/
- Schema: http://localhost:8000/api/schema/

## Useful commands

```bash
# tests
uv run python manage.py test

# integration tests
pytest tests/integration/ -v

# single app tests
uv run python manage.py test apps.social --keepdb
```

This project uses `pyproject.toml` and `uv.lock` as the source of truth for dependencies.

