# Athens Airbnb ETL Pipeline

**Author:** Konstantinos Panousis

ETL pipeline for Inside Airbnb Athens data: extract, clean, and load into PostgreSQL for analysis.

## Data Source

[Inside Airbnb](https://insideairbnb.com/get-the-data/) – Athens, Attica, Greece (licensed under CC BY 4.0)





\## Prerequisites

\- \[Git](https://git-scm.com/)

\- \[Python 3.11+](https://www.python.org/downloads/)

\- \[Docker Desktop](https://www.docker.com/products/docker-desktop/) (running)



\## How to Run

```bash

\# 1. Clone the repository

git clone https://github.com/k-panousis/athens\_airbnb\_etl.git

cd athens\_airbnb\_etl



\# 2. Create your .env file and set your own passwords

cp .env.example .env



\# 3. Start PostgreSQL and pgAdmin

docker compose up -d



\# 4. Create a virtual environment and install dependencies

python -m venv .venv

source .venv/Scripts/activate   # Windows (Git Bash)

\# source .venv/bin/activate     # macOS / Linux

pip install -r requirements.txt

```



pgAdmin is available at http://localhost:5050 (login with `PGADMIN\_EMAIL` / `PGADMIN\_PASSWORD` from `.env`).

