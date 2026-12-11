# User Management API — DevOps Challenge

REST API for user lifecycle management built with FastAPI, SQLAlchemy 2, Pydantic v2, pytest and Docker. Designed as a compact, maintainable challenge submission.

## Architecture

```mermaid
flowchart LR
  C[API Consumer] -->|HTTPS / JSON| CR[Cloud Run]
  CR --> F[FastAPI routes]
  F --> S[Pydantic validation]
  F --> ORM[SQLAlchemy repository access]
  ORM --> DB[(Database)]
  F --> L[Structured application logs]
  CB[Cloud Build] --> T[pytest]
  T -->|pass| D[Docker build and push]
  D --> CR
```

**Request flow:** Client → FastAPI router → Pydantic validation → SQLAlchemy → database. OpenAPI/Swagger is generated from endpoint and schema definitions. Cloud Build runs tests before building and deploying the container to Cloud Run.

## Technology decisions

- **FastAPI:** typed endpoints, automatic OpenAPI documentation and request validation.
- **SQLAlchemy 2:** persistence layer independent of API schemas; SQLite for local execution and PostgreSQL-compatible connection configuration.
- **Pydantic:** input validation and response contracts.
- **pytest + TestClient:** endpoint and lifecycle tests, including validation and conflict cases.
- **Docker + Cloud Build + Cloud Run:** repeatable container build and managed deployment.

For a production rollout, use Cloud SQL for PostgreSQL, Secret Manager for credentials, Alembic migrations, authenticated access (OIDC/OAuth2), rate limiting, centralized tracing/metrics, and a private-by-default Cloud Run ingress policy as required by the product security model. The challenge does not specify authentication, so it is not invented as a functional requirement here.

## Project structure

```text
app/
  api/users.py       # CRUD endpoints
  config.py          # Environment configuration
  database.py        # Engine, session and dependency
  main.py            # FastAPI application, health and request logging
  models.py          # SQLAlchemy model and role enum
  schemas.py         # Pydantic request/response contracts
tests/
  conftest.py        # Isolated in-memory test database
  test_users.py     # CRUD, validation, conflict, pagination tests
Dockerfile
cloudbuild.yaml
requirements.txt
.env.example
```

## Run locally

Requires Python 3.12+.

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # Windows: copy .env.example .env
uvicorn app.main:app --reload
```

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- Health: http://127.0.0.1:8000/health

## Run tests

```bash
pytest -q
```

The tests use an isolated in-memory SQLite database and do not require a running database server.

## API contract and examples

Base path: `/api/v1/users`

### Create — `POST /api/v1/users`

```bash
curl -X POST http://127.0.0.1:8000/api/v1/users \
  -H 'Content-Type: application/json' \
  -d '{"username":"juan.delgado","email":"juan@example.com","first_name":"Juan","last_name":"Delgado","role":"admin","active":true}'
```
Returns `201 Created` and the created resource.

### List — `GET /api/v1/users?skip=0&limit=20&active=true`

```bash
curl 'http://127.0.0.1:8000/api/v1/users?skip=0&limit=20'
```
Returns `200 OK`; `skip` defaults to 0, `limit` defaults to 20 and is capped at 100; optional `active` filter.

### Read — `GET /api/v1/users/{id}`

```bash
curl http://127.0.0.1:8000/api/v1/users/1
```
Returns `200 OK` or `404 Not Found`.

### Update — `PATCH /api/v1/users/{id}`

```bash
curl -X PATCH http://127.0.0.1:8000/api/v1/users/1 \
  -H 'Content-Type: application/json' \
  -d '{"first_name":"Juan Alberto","active":false}'
```
Partial update; omitted fields remain unchanged. Returns `200 OK` or `404 Not Found`.

### Delete — `DELETE /api/v1/users/{id}`

```bash
curl -i -X DELETE http://127.0.0.1:8000/api/v1/users/1
```
Returns `204 No Content` or `404 Not Found`.

### Health — `GET /health`

```bash
curl http://127.0.0.1:8000/health
```
Checks database connectivity and returns service status.

## Validation and error semantics

| HTTP | Meaning |
|---|---|
| 201 | User created |
| 200 | Read/list/update successful |
| 204 | User deleted |
| 404 | User does not exist |
| 409 | Username or email already exists |
| 422 | Invalid payload, email, role, or query parameter |
| 500 | Unexpected server error; response includes request ID |

Username is 3–50 characters and restricted to letters, digits, underscore, dot and hyphen. Email is validated. Names are trimmed and must not be blank. Role is one of `admin`, `user`, `guest`. Database uniqueness constraints remain the final integrity guard against concurrent duplicate requests.

## Docker

```bash
docker build -t user-management-api:local .
docker run --rm -p 8080:8080 -e DATABASE_URL=sqlite:////tmp/users.db user-management-api:local
```

## Google Cloud deployment

Prerequisites: a GCP project with billing enabled; Cloud Run, Cloud Build and Artifact Registry APIs enabled; an Artifact Registry Docker repository; and a Cloud Build service account permitted to push images and deploy Cloud Run.

Create the Artifact Registry repository once:

```bash
gcloud artifacts repositories create challenge-images \
  --repository-format=docker --location=us-central1
```

Submit the build from the repository root:

```bash
gcloud builds submit --config=cloudbuild.yaml \
  --substitutions=_REGION=us-central1,_REPOSITORY=challenge-images,_SERVICE=user-management-api
```

Cloud Build executes pytest first. Only if tests pass does it build and push the image and deploy Cloud Run. The deployment URL is printed by `gcloud run services describe user-management-api --region=us-central1 --format='value(status.url)'`.

**Database note:** the default SQLite file is suitable for local demonstration, not durable multi-instance Cloud Run production storage. Before a production deployment, provision Cloud SQL for PostgreSQL, configure a secure connection and store the database URL/password in Secret Manager. Do not commit secrets. The current challenge pipeline is deployable as-is for a functional demonstration, but should not be represented as production-persistent until that database step is completed.

## CI/CD and operational considerations

- Pipeline stages: test → container build → registry push → Cloud Run deployment.
- Health endpoint: `/health` performs a database connectivity check.
- Request logging includes method, path, status, latency and request ID; clients can supply `X-Request-ID`.
- Container runs as a non-root user and uses a slim Python base image.
- Runtime configuration is environment-driven; no credentials are committed.
- Suggested next hardening: vulnerability scanning/SBOM, image digest pinning, staged environments, approval gates, rollback policy, database migrations, authentication/authorization, audit events and alerting on SLOs.

## Scope and assumptions

The supplied challenge requires CRUD, validation, OpenAPI, database integration, pytest, logging, Docker/Cloud Build and GCP deployment. It does not define authentication, soft deletion, roles/permissions matrix, rate limits or a database engine. This implementation models `role` as validated user data and uses hard deletion; authorization policy and soft deletion would require product requirements.
