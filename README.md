# EnergiaAR

> Argentine Energy Intelligence Platform

An end-to-end data engineering and analytics platform
for the Argentine electricity market.

## Overview

EnergiaAR integrates public electricity market data,
meteorological information, and geographic datasets
to provide reliable and reproducible energy analytics.

## Objectives

- Integrate historical and operational energy data.
- Implement automated data ingestion pipelines.
- Ensure data quality and traceability.
- Build a normalized relational database.
- Design an analytical data warehouse.
- Deliver actionable energy insights.
- Deploy selected components on AWS.

## Data Sources

- CAMMESA
- Open-Meteo
- Argentina Georef API

## Technology Stack

Planned architecture:

- Python 3.12
- PostgreSQL
- SQL
- Docker and Docker Compose
- AWS
- FastAPI
- dbt Core
- GitHub Actions

Development tools:

- uv
- Ruff
- Mypy
- Pytest

## Getting Started

### Prerequisites

- Git
- uv
- Docker

### Install dependencies

```bash
uv sync --locked
```

### Run the application

```bash
uv run energia-ar
```

### Run quality checks

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest --cov=energia_ar
```

## Project Status

Under active development.

## Local Data Infrastructure

EnergiaAR uses Docker Compose to provision a reproducible
local PostgreSQL environment.

### Infrastructure components

- PostgreSQL 17.12.
- Docker Compose for service lifecycle management.
- Persistent Docker volume for database storage.
- Environment variables for database configuration.
- Health checks for database readiness.
- Localhost-only database port exposure.

### Environment setup

Create a local environment configuration:

```powershell
Copy-Item .env.example .env
```

Replace the placeholder password in `.env` with a secure
local password before starting the database.

The `.env` file must never be committed to version control.

### Start the infrastructure

```powershell
docker compose up -d --wait
```

### Verify service status

```powershell
docker compose ps
```

### Connect to PostgreSQL

```powershell
docker compose exec postgres psql -U energia_ar_admin -d energia_ar
```

### Stop the infrastructure

```powershell
docker compose down
```

Database data is preserved in the named Docker volume
when containers are removed and recreated.

Do not use `docker compose down -v` unless permanent
deletion of local database data is intended.

### Infrastructure validation

The following manual integration checks were completed:

- PostgreSQL container startup.
- Database health check.
- SQL connection and query execution.
- Record creation and retrieval.
- Data persistence after container recreation.
- Temporary test data cleanup.

All listed checks passed successfully.

## Database Connectivity

EnergiaAR uses Psycopg 3 to establish connections between
Python and PostgreSQL.

### Configuration Management

Database connection settings are loaded from environment
variables using python-dotenv.

The configuration module provides:

- Centralized database settings.
- Required environment variable validation.
- Database port validation.
- Immutable configuration objects.
- Password protection in object representations.

Required environment variables:

| Variable | Description |
| --- | --- |
| POSTGRES_HOST | Database server hostname |
| POSTGRES_PORT | Database server port |
| POSTGRES_DB | Database name |
| POSTGRES_USER | Database username |
| POSTGRES_PASSWORD | Database password |

The `.env.example` file provides a configuration template.
Actual credentials must remain in the local `.env` file,
which is excluded from version control.

### Database Connection

The database module provides:

- Centralized PostgreSQL connection creation.
- Connection timeout configuration.
- Application identification.
- Parameterized SQL query support.
- Automatic resource cleanup using context managers.
- Database connectivity verification using `SELECT 1`.

### Automated Testing

The project separates tests into two categories:

- **Unit tests:** validate configuration and isolated behavior.
- **Integration tests:** validate interaction with PostgreSQL.

Run unit tests:

```bash
uv run --locked pytest -m unit
```

Start the local database:

```bash
docker compose up -d --wait
```

Run integration tests:

```bash
uv run --locked pytest -m integration
```

Run the complete test suite with coverage:

```bash
uv run --locked pytest --cov=energia_ar --cov-report=term-missing
```

### Continuous Integration

GitHub Actions is configured to provision a temporary
PostgreSQL service container during workflow execution.

The workflow includes:

- Reproducible dependency installation.
- Code formatting validation.
- Static code analysis.
- Static type checking.
- Unit and integration tests.
- Code coverage reporting.

Local and CI environments use the same PostgreSQL version
to reduce environment-related inconsistencies.

CI database credentials are exclusively intended for
temporary automated testing environments.

## Author

Cristian Mansilla

Developed as a final project for the
Devlights Data & Cloud Bootcamp.