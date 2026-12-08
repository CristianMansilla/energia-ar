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

## Author

Cristian Mansilla

Developed as a final project for the
Devlights Data & Cloud Bootcamp.