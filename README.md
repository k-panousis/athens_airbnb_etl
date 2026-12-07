# Athens Airbnb ETL Pipeline

**Author:** Konstantinos Panousis

ETL pipeline for Inside Airbnb Athens data: extract, clean, and load into PostgreSQL for analysis.

## Overview

The pipeline downloads the public Inside Airbnb data for Athens, cleans it, models it as a star schema and loads it into a PostgreSQL data warehouse running in Docker.
One command runs the whole pipeline. Every step is logged, and data quality is checked before anything is loaded.

**Questions answered** (`sql_scripts/validation_queries.sql`):
1. Which neighbourhoods are the most expensive?
2. How much of the market is held by professional hosts?
3. How do reviews (a proxy for stays) change by month and year?

## Data Source

[Inside Airbnb](https://insideairbnb.com/get-the-data/) – Athens, Attica, Greece, snapshot 2026-09-22.
Data licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The data has been cleaned and transformed for this project.

Files used: `listings.csv.gz`, `reviews.csv.gz`, `neighbourhoods.csv`, `neighbourhoods.geojson`.
The raw files are downloaded automatically by `extract.py` and are not stored in this repository.

## ETL Flow

![ETL flow](documentation/etl_flow.png)

| Step | Script | What it does |
|---|---|---|
| Extract | `etl_scripts/extract.py` | Downloads the files with automatic retries, skips files already downloaded, checks required columns |
| Transform | `etl_scripts/transform.py` | Cleans the data ([cleaning rules](documentation/cleaning_rules.md)), builds the star schema, runs data quality checks |
| Load | `etl_scripts/load_to_postgres.py` | Creates the tables (`create_tables.sql`) and bulk-loads them with COPY in one transaction |
| Orchestration | `etl_scripts/run_pipeline.py` | Runs all steps with one command; logs to `logs/pipeline.log` |

## Data Model

```
dim_neighbourhood ──┐
dim_host ───────────┼──< fact_listing ──< fact_review >── dim_date
```

| Table | One row per | Rows |
|---|---|---|
| `dim_neighbourhood` | neighbourhood | 45 |
| `dim_host` | host | 5,798 |
| `dim_date` | calendar day | 5,806 |
| `fact_listing` | listing | 15,134 |
| `fact_review` | review | 986,846 |

## Success Criteria

| Criterion | Target | Result |
|---|---|---|
| Listings loaded | all 15,134 | 15,134 ✅ |
| Reviews loaded | all valid reviews | 986,846 ✅ (5 duplicates removed) |
| Duplicate keys and orphan rows | 0 | 0 ✅ |
| Data quality pass rate | ≥ 99.5% | 99.97% ✅ |
| Pipeline runs end-to-end without errors | yes | yes, in ~11 seconds ✅ |

## Key Findings

- **Most expensive neighbourhoods:** Zappeio (median €164/night), Acropolis (€153) and Kolonaki (€145).
- **Professional hosts:** 82 hosts with 21+ listings each hold 25% of all listings.
- **Growing demand:** reviews grow 10–25% year over year, with a peak from May to October.

## Prerequisites

- [Git](https://git-scm.com/)
- [Python 3.11+](https://www.python.org/downloads/)
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (running)

## How to Run

```bash
# 1. Clone the repository
git clone https://github.com/k-panousis/athens_airbnb_etl.git
cd athens_airbnb_etl

# 2. Create your .env file and set your own passwords
cp .env.example .env

# 3. Start PostgreSQL and pgAdmin
docker compose up -d

# 4. Create a virtual environment and install dependencies
python -m venv .venv
source .venv/Scripts/activate   # Windows (Git Bash)
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt

# 5. Run the full pipeline
python etl_scripts/run_pipeline.py

# 6. Run the validation and analysis queries
docker compose exec -T postgres psql -U airbnb -d airbnb_dwh < sql_scripts/validation_queries.sql
```

pgAdmin is available at http://localhost:5050 (login with `PGADMIN_EMAIL` / `PGADMIN_PASSWORD` from `.env`).

**Restore the warehouse without running the pipeline:**

```bash
docker compose exec -T postgres pg_restore -U airbnb -d airbnb_dwh --clean --if-exists --no-owner < data/warehouse/airbnb_dwh.dump
```

## Project Structure

```
athens_airbnb_etl/
├── data/
│   ├── source/                  # raw files (downloaded, not in git)
│   └── warehouse/               # PostgreSQL database export (airbnb_dwh.dump)
├── etl_scripts/
│   ├── config.py                # settings and logging
│   ├── extract.py
│   ├── transform.py
│   ├── load_to_postgres.py
│   └── run_pipeline.py
├── sql_scripts/
│   ├── create_tables.sql        # star schema (PK, FK, CHECK, indexes)
│   └── validation_queries.sql   # validation checks + 3 analysis queries
├── documentation/
│   ├── etl_flow.png
│   └── cleaning_rules.md
├── pgadmin/servers.json         # pre-registered pgAdmin connection
├── docker-compose.yml
├── requirements.txt
├── .env.example
└── README.md
```

## Assumptions & Decisions

- **Docker** runs PostgreSQL and pgAdmin, so the project can be reproduced without installing a database. Port 5433 avoids conflicts with a local PostgreSQL on 5432.
- **Calendar data is not used:** "unavailable" does not mean "booked", so it cannot measure occupancy reliably.
- **Personal data is removed:** reviewer and host names are not stored.
- **Idempotent:** the pipeline can be re-run safely. Downloads are skipped when files exist, and tables are recreated in one transaction.