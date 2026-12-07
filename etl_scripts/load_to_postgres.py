# Load step: create the star schema in PostgreSQL and bulk-load the tables.

import os
import sys

import pandas as pd
import psycopg
from dotenv import load_dotenv

from config import PROJECT_ROOT, get_logger

logger = get_logger("load")

CREATE_TABLES_SQL = PROJECT_ROOT / "sql_scripts" / "create_tables.sql"
# dimensions first, so that foreign keys always point to existing rows
LOAD_ORDER = ["dim_neighbourhood", "dim_host", "dim_date", "fact_listing", "fact_review"]


def get_connection() -> psycopg.Connection:
    """Connect to PostgreSQL using the settings in .env."""
    load_dotenv(PROJECT_ROOT / ".env")
    required = ["POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD"]
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        raise RuntimeError(f"Missing settings in .env: {missing}")
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST"),
        port=os.getenv("POSTGRES_PORT"),
        dbname=os.getenv("POSTGRES_DB"),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
        connect_timeout=10,
    )


def to_rows(df: pd.DataFrame):
    """Yield rows as plain Python values; missing values (NaN/NaT/NA) become NULL."""
    out = df.copy()
    for col in out.select_dtypes(include="datetime").columns:
        out[col] = out[col].dt.date
    out = out.astype(object).where(out.notna(), None)
    return out.itertuples(index=False, name=None)


def copy_table(cur: psycopg.Cursor, name: str, df: pd.DataFrame) -> None:
    """Bulk-load a DataFrame with PostgreSQL COPY (much faster than INSERT)."""
    columns = ", ".join(df.columns)
    with cur.copy(f"COPY {name} ({columns}) FROM STDIN") as copy:
        for row in to_rows(df):
            copy.write_row(row)
    logger.info("loaded %-18s %9d rows", name, len(df))


def load(tables: dict) -> None:
    """Recreate the schema and load all tables in ONE transaction (all or nothing)."""
    logger.info("=== LOAD started ===")
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(CREATE_TABLES_SQL.read_text(encoding="utf-8"))
            logger.info("schema created from %s", CREATE_TABLES_SQL.name)

            for name in LOAD_ORDER:
                copy_table(cur, name, tables[name])

            for name in LOAD_ORDER:
                cur.execute(f"SELECT COUNT(*) FROM {name}")
                db_rows = cur.fetchone()[0]
                if db_rows != len(tables[name]):
                    raise RuntimeError(f"{name}: {db_rows} rows in database, expected {len(tables[name])}")
            logger.info("row counts in the database match the transformed data")
    logger.info("=== LOAD finished ===")


if __name__ == "__main__":
    from extract import extract
    from transform import transform
    try:
        load(transform(extract()))
    except Exception:
        logger.exception("LOAD failed")
        sys.exit(1)