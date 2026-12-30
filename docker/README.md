# Docker and AWS deployment

This repository has separate Compose configurations for local development and
production. Do not combine them for the EC2 deployment.

## Local development

The root `docker-compose.yml` starts the Django development server, PostgreSQL,
Redis, Celery worker, Celery Beat, and the local mail service.

```bash
docker compose up --build
```

The example environment file is for local development:

```bash
cp .env.docker.example .env
```

Review the example values before using them. They are not production
credentials. Local PostgreSQL data is kept in a named Docker volume; `docker
compose down -v` deletes that data.

## Production architecture

The EC2 production stack uses:

```text
Internet -> host Nginx (80/443, TLS)
         -> Daphne in Docker (127.0.0.1:8000)
         -> external PostgreSQL (Neon)
         -> Redis in Docker
```

Nginx is installed and managed by systemd on the EC2 host; it is not a Compose
service. It proxies normal HTTP requests and WebSockets to Daphne. The
production Compose file publishes only `127.0.0.1:8000` and does not start a
PostgreSQL container. Redis, Daphne, Celery worker, Celery Beat, and the
one-shot migration service run in Compose.

Use an Elastic IP for the EC2 instance and point the DNS record at it. The TLS
certificate must cover the hostname used by clients. `ALLOWED_HOSTS` contains
bare hostnames/IPs; `CSRF_TRUSTED_ORIGINS` contains complete origins including
`https://`.

## EC2 environment

Create `~/studyzone/.env` on EC2 and restrict access to it:

```bash
chmod 600 ~/studyzone/.env
```

Required values include:

| Variable | Purpose |
|----------|---------|
| `SECRET_KEY` | Django secret key |
| `DATABASE_URL` | Neon pooled PostgreSQL URL for web and Celery |
| `DATABASE_URL_UNPOOLED` | Neon direct PostgreSQL URL for migrations |
| `ALLOWED_HOSTS` | Comma-separated bare hostnames/IPs |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated full origins, e.g. `https://studyzone.example` |
| `CORS_ALLOWED_ORIGINS` | Comma-separated frontend origins allowed by CORS |
| `DRF_THROTTLE_SOCIAL_AUTH` | Social sign-in and confirmation throttle, default `10/hour` |
| `DRF_THROTTLE_SOCIAL_LINK` | Linked-account management throttle, default `30/hour` |
| `SENTRY_DSN` | Optional Sentry project DSN; set it to enable error reporting |
| `REDIS_PASSWORD` | URL-safe password for the Compose Redis service |
| `AWS_STORAGE_BUCKET_NAME` | Private S3 media bucket name |
| `AWS_S3_REGION_NAME` | Bucket region |

The EC2 instance role supplies AWS credentials for S3 and ECR image pulls. Do
not put `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` in `.env`. The GitHub
Actions OIDC role supplies credentials for publishing images to ECR.

The deployment workflow writes `IMAGE_REPOSITORY` and `GIT_SHA` to `.env`;
normally, do not set or update these manually.

For HTTPS production, keep the security defaults enabled in Compose:
`SECURE_SSL_REDIRECT=true`, secure cookies, and HSTS. If TLS is intentionally
not configured during initial testing, disable the redirect, HSTS, and secure
cookies explicitly in `.env`; do not use that HTTP-only configuration for
real user credentials.

## Deployments

`.github/workflows/deploy.yml` runs CI on pushes to `main` (Markdown and
`docs/**`-only changes are ignored) and can also be started with
`workflow_dispatch` on `main`. After tests pass, it:

1. Assumes the GitHub OIDC role and pushes the production `linux/amd64` image
   to ECR tagged with the commit SHA and `latest`.
2. Connects to EC2 using the `EC2_HOST`, `EC2_USER`, and `EC2_SSH_KEY` GitHub
   secrets. `EC2_HOST` should be the Elastic IP or a DNS name resolving to it;
   `EC2_USER` is `ec2-user`.
3. Pulls the repository and image, then starts the production Compose stack.
   The one-shot `migrate` service runs Django migrations using the direct
   database URL. Web and Celery start only after migration succeeds.
4. Waits for service healthchecks and prints service status and migration logs
   if startup fails.

After an Elastic IP or `EC2_HOST` secret change, manually run the workflow on
`main` to verify the current SSH target and deployment path. Check
`docker compose -f docker-compose.prod.yml ps` on EC2 after deployment.

## Operational checks on EC2

Run these from `~/studyzone` on the EC2 host:

```bash
# Inspect production services
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs --tail=100 web celery-worker celery-beat

# Confirm all database migrations are applied ([X] for each migration)
docker compose -f docker-compose.prod.yml exec -T web \
  python manage.py showmigrations --list

# Check the public HTTPS health endpoint from a client or from EC2
curl -fsSI https://your-hostname/api/health/

# Check Certbot's certificate and renewal automation
sudo /opt/certbot/bin/certbot certificates
sudo systemctl list-timers --all | grep -i certbot
sudo /opt/certbot/bin/certbot renew --dry-run
```

The web healthcheck sends `X-Forwarded-Proto: https` because Django trusts the
TLS-terminating Nginx proxy and redirects headerless HTTP requests to HTTPS.
Celery worker and Beat have separate healthchecks appropriate to their
processes.

To verify Sentry error reporting:

1. Make sure EC2 has the current `docker-compose.prod.yml`, then add
   `SENTRY_DSN=<your-project-dsn>` to `~/studyzone/.env`. Keep the file
   restricted (`chmod 600 ~/studyzone/.env`); do not paste the DSN into logs
   or source control.
2. Recreate the application services so they receive the new environment:

   ```bash
   docker compose -f docker-compose.prod.yml up -d web celery-worker celery-beat
   ```

3. Confirm the web container received a DSN without printing its value:

   ```bash
   docker compose -f docker-compose.prod.yml exec -T web \
     python -c "import os; print('SENTRY_DSN configured' if os.getenv('SENTRY_DSN') else 'SENTRY_DSN missing')"
   ```

4. Send a uniquely named test event from the running app:

   ```bash
   docker compose -f docker-compose.prod.yml exec -T web \
     python manage.py shell -c \
     'import sentry_sdk; event_id = sentry_sdk.capture_message("StudyZone production Sentry smoke test", level="warning"); sentry_sdk.flush(timeout=10); print("Sentry event ID:", event_id)'
   ```

   A non-empty event ID means the SDK created an event. Confirm the
   `StudyZone production Sentry smoke test` event appears in the correct
   Sentry project; allow a short time for it to arrive. This checks event
   delivery, but does not intentionally trigger a production HTTP error.

To verify S3 media access, run a temporary upload/read/delete smoke test inside
the running `web` container using Django's `default_storage`. This confirms
the container can use its instance-role credentials without static AWS keys:

```bash
docker compose -f docker-compose.prod.yml exec -T web python - <<'PY'
import django
django.setup()

from uuid import uuid4
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage

name = f"health-checks/s3-write-test-{uuid4().hex}.txt"
saved = default_storage.save(name, ContentFile(b"StudyZone S3 access check"))
try:
    if not default_storage.exists(saved):
        raise RuntimeError("Uploaded S3 object could not be read back")
    print("S3 write/read succeeded")
finally:
    default_storage.delete(saved)

print("Temporary test object deleted")
PY
```

Production media uses the private S3 bucket; the EC2 instance role needs the
corresponding bucket/object permissions.

Do not drop tables or mark migrations as faked to get a deployment past a
schema error without first backing up the database and verifying the existing
schema against the migration. Normal deployments run the migrations recorded
in the repository.

## Image lifecycle

`infra/ecr-lifecycle-policy.json` retains the most recent two ECR images.
Retention of two images limits accumulation but does not guarantee a particular
storage size; image sizes determine actual ECR usage.
