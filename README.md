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

## Author

Cristian Mansilla

Developed as a final project for the
Devlights Data & Cloud Bootcamp.