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
make migrate
```

4. Create a superuser

```bash
make createsuperuser
```

5. Start Redis and the app

```bash
redis-server
make run
```

6. Start Celery workers when needed

```bash
uv run --env-file .env celery -A config worker -l info
uv run --env-file .env celery -A config beat -l info
```

## Docker

For local development, start the Compose stack with:

```bash
docker compose up --build
```

For the AWS EC2 production architecture, environment setup, CI/CD, migrations,
TLS renewal, and operational checks, see the
[Docker and AWS deployment guide](docker/README.md).

## API docs

Once the app is running:

- Swagger: http://localhost:8000/api/docs/swagger/
- Redoc: http://localhost:8000/api/docs/redoc/
- Schema: http://localhost:8000/api/schema/

## Useful commands

The Makefile provides shortcuts for Django management commands. Pass optional
command arguments with `ARGS`:

```bash
make run
make migrate
make makemigrations ARGS=accounts
make shell
make dbshell
make test
make test ARGS="apps.social --keepdb"
make createsuperuser
```

For any other Django management command, use the generic target:

```bash
make django CMD=check
```

Integration tests:

```bash
pytest tests/integration/ -v
```

This project uses `pyproject.toml` and `uv.lock` as the source of truth for dependencies.

