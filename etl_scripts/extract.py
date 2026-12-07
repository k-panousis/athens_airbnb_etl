# download the Inside Airbnb Athens files and read them into memory.

import json
import sys
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config import (BASE_URL, MAX_RETRIES, REQUEST_TIMEOUT, REQUIRED_COLUMNS,
                    SNAPSHOT_DATE, SOURCE_DIR, SOURCE_FILES, get_logger)

logger = get_logger("extract")


def build_session() -> requests.Session:
    """HTTP session that retries automatically on network errors and server errors."""
    retry = Retry(
        total=MAX_RETRIES,
        backoff_factor=2,  # wait longer between each retry
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def download_file(session: requests.Session, url: str, destination: Path) -> None:
    """
    Download url to destination, skipping files that already exist.
    The file is written as <name>.part and renamed only when complete,
    so an interrupted download never leaves a broken file behind.
    """
    if destination.exists() and destination.stat().st_size > 0:
        logger.info("Skip (already downloaded): %s", destination.name)
        return

    tmp = destination.with_name(destination.name + ".part")
    logger.info("Downloading %s", url)
    try:
        with session.get(url, stream=True, timeout=REQUEST_TIMEOUT) as response:
            response.raise_for_status()  # 404, 403, ... -> error
            expected = int(response.headers.get("Content-Length", 0))
            compressed_in_transit = "Content-Encoding" in response.headers
            written = 0
            with open(tmp, "wb") as f:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    f.write(chunk)
                    written += len(chunk)

        if expected and not compressed_in_transit and written != expected:
            raise IOError(f"Incomplete download: {written} of {expected} bytes")
    except Exception:
        tmp.unlink(missing_ok=True)  # never keep half-downloaded files
        raise

    tmp.replace(destination)
    logger.info("Saved %s (%.1f MB)", destination.name, written / 1_048_576)


def check_columns(name: str, df: pd.DataFrame) -> None:
    """Fail if the file is empty or required columns are missing."""
    if df.empty:
        raise ValueError(f"{name}: file has no rows")
    missing = set(REQUIRED_COLUMNS.get(name, [])) - set(df.columns)
    if missing:
        raise ValueError(f"{name}: missing required columns {sorted(missing)}")


def read_sources() -> dict:
    """Read the downloaded files into DataFrames (and the GeoJSON into a dict)."""
    data = {
        "listings": pd.read_csv(SOURCE_DIR / "listings.csv.gz", low_memory=False),
        "reviews": pd.read_csv(SOURCE_DIR / "reviews.csv.gz", low_memory=False),
        "neighbourhoods": pd.read_csv(SOURCE_DIR / "neighbourhoods.csv"),
    }
    for name, df in data.items():
        check_columns(name, df)
        logger.info("Read %-15s %9d rows x %3d columns", name, len(df), df.shape[1])

    with open(SOURCE_DIR / "neighbourhoods.geojson", encoding="utf-8") as f:
        geo = json.load(f)
    if not geo.get("features"):
        raise ValueError("neighbourhoods.geojson: no features found")
    logger.info("Read %-15s %9d features", "neighbourhoods_geo", len(geo["features"]))
    data["neighbourhoods_geo"] = geo
    return data


def extract() -> dict:
    """Download all source files (if needed) and return them as in-memory data."""
    logger.info("=== EXTRACT started (snapshot %s) ===", SNAPSHOT_DATE)
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)

    with build_session() as session:
        for local_name, remote_path in SOURCE_FILES.items():
            download_file(session, f"{BASE_URL}/{remote_path}", SOURCE_DIR / local_name)

    data = read_sources()
    logger.info("=== EXTRACT finished ===")
    return data


if __name__ == "__main__":
    try:
        extract()
    except Exception:
        logger.exception("EXTRACT failed")
        sys.exit(1)