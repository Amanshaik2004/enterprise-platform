# Enterprise Platform

Production-grade enterprise platform built with FastAPI, Python 3.11, and MySQL.

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                    Ingress / LB                      │
├─────────────────────────────────────────────────────┤
│                 FastAPI Application                   │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐ │
│  │ Auth     │ │ Users    │ │ Workflows│ │Integr. │ │
│  └──────────┘ └──────────┘ └──────────┘ └────────┘ │
├─────────────────────────────────────────────────────┤
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐ │
│  │ Redis    │ │ MySQL    │ │ Celery   │ │ Storage│ │
│  └──────────┘ └──────────┘ └──────────┘ └────────┘ │
├─────────────────────────────────────────────────────┤
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐ │
│  │Prometheus│ │ Grafana  │ │ ELK      │ │ Jaeger │ │
│  └──────────┘ └──────────┘ └──────────┘ └────────┘ │
└─────────────────────────────────────────────────────┘
```

## Tech Stack

| Component          | Technology                              |
|-------------------|-----------------------------------------|
| Framework         | FastAPI                                 |
| Language          | Python 3.11+                            |
| Database          | MySQL 8.0 (async with asyncmy)          |
| ORM               | SQLAlchemy 2.0                          |
| Migrations        | Alembic                                 |
| Cache             | Redis 7                                 |
| Queue             | Celery + Redis                          |
| Auth              | JWT (access + refresh tokens)           |
| API Docs          | OpenAPI / Swagger / Redoc               |
| Monitoring        | Prometheus + Grafana                    |
| Logging           | ELK Stack (Elasticsearch, Logstash, Kibana) |
| Tracing           | OpenTelemetry + Jaeger                  |
| Containerization  | Docker + Docker Compose                 |
| Orchestration     | Kubernetes                              |
| CI/CD             | GitHub Actions                          |
| IaC               | Terraform (Helm charts)                 |

## Quick Start

### Prerequisites

- Python 3.11+
- MySQL 8.0+
- Redis 7+
- Docker (optional)

### Local Development

```bash
# Clone and setup
git clone <repo> && cd enterprise-platform

# Environment
cp .env.example .env
# Edit .env with your local settings

# Virtual environment
python -m venv .venv && source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Database setup
alembic upgrade head
python scripts/init_db.py

# Run server
uvicorn app.main:app --reload --port 8000
```

### Docker

```bash
docker-compose up -d
```

Access:
- API: http://localhost:8000
- Docs: http://localhost:8000/docs
- Grafana: http://localhost:3000
- Kibana: http://localhost:5601
- Jaeger: http://localhost:16686

## Project Structure

```
enterprise-platform/
├── app/
│   ├── api/             # API routes (v1 versioned)
│   ├── config/          # Settings & logging
│   ├── core/            # Security, cache, exceptions
│   ├── db/              # Models, session, migrations
│   ├── middleware/       # CORS, WAF, audit, metrics
│   ├── schemas/         # Pydantic models
│   ├── services/        # Business logic
│   └── workers/         # Celery background tasks
├── k8s/                 # Kubernetes manifests
├── prometheus/          # Monitoring configs
├── grafana/             # Dashboard configs
├── elk/                 # Logging configs
├── tests/               # Test suite
├── scripts/             # DB init & seed
└── docker-compose.yml   # Local infrastructure
```

## API Documentation

Interactive API documentation is available at `/docs` (Swagger) and `/redoc` (ReDoc) in non-production environments.

### Key Endpoints

| Method | Path                    | Description              |
|--------|-------------------------|--------------------------|
| POST   | /api/v1/auth/login      | User login               |
| POST   | /api/v1/auth/register   | User registration        |
| POST   | /api/v1/auth/refresh    | Refresh access token     |
| GET    | /api/v1/users/me        | Current user profile     |
| GET    | /api/v1/users           | List users (paginated)   |
| GET    | /health                 | Health check             |
| GET    | /metrics                | Prometheus metrics       |

## Testing

```bash
# Run all tests
pytest

# With coverage
pytest --cov=app --cov-report=html

# Security scan
safety check -r requirements.txt
bandit -r app/
```

## Deployment

### Kubernetes

```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/secrets.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/hpa.yaml
kubectl apply -f k8s/ingress.yaml
```

### Blue-Green / Canary

Refer to `.github/workflows/cd.yml` for automated canary deployment pipeline.

## Monitoring & Observability

- **Metrics**: Prometheus scrapes `/metrics` endpoint
- **Dashboards**: Pre-configured Grafana dashboards
- **Logging**: JSON structured logging shipped to ELK
- **Tracing**: OpenTelemetry distributed tracing with Jaeger
- **Alerts**: Prometheus AlertManager rules configured

## Security

- WAF (Web Application Firewall) middleware
- SQL injection, XSS, path traversal protection
- Rate limiting (slowapi)
- Security headers (HSTS, CSP, X-Frame-Options, etc.)
- JWT authentication with refresh tokens
- Password hashing (bcrypt)
- Data encryption at rest
- Audit logging for compliance
- GDPR compliance ready

## License

Proprietary - All rights reserved.
