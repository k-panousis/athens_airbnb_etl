"""Central configuration for the Athens Airbnb ETL pipeline."""
import logging
from pathlib import Path

# --- Source data (Inside Airbnb) ---------------------------------------------
SNAPSHOT_DATE = "2026-09-22" 
BASE_URL = f"https://data.insideairbnb.com/greece/attica/athens/{SNAPSHOT_DATE}"

# local file name -> path on the Inside Airbnb server
SOURCE_FILES = {
    "listings.csv.gz": "data/listings.csv.gz",
    "reviews.csv.gz": "data/reviews.csv.gz",
    "neighbourhoods.csv": "visualisations/neighbourhoods.csv",
    "neighbourhoods.geojson": "visualisations/neighbourhoods.geojson",
}

# columns that must exist, otherwise the source format has changed
REQUIRED_COLUMNS = {
    "listings": ["id", "host_id", "neighbourhood_cleansed", "latitude", "longitude",
                 "room_type", "price"],
    "reviews": ["listing_id", "id", "date"],
    "neighbourhoods": ["neighbourhood"],
}

# --- Paths -------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIR = PROJECT_ROOT / "data" / "source" / SNAPSHOT_DATE
WAREHOUSE_DIR = PROJECT_ROOT / "data" / "warehouse"
LOG_DIR = PROJECT_ROOT / "logs"

# --- Download settings -------------------------------------------------------
REQUEST_TIMEOUT = (10, 120)  # seconds: (connect, read)
MAX_RETRIES = 3


def get_logger(name: str) -> logging.Logger:
    """Return a logger that writes to the console and to logs/pipeline.log."""
    logger = logging.getLogger(name)
    if logger.handlers:  # already configured
        return logger
    LOG_DIR.mkdir(exist_ok=True)
    formatter = logging.Formatter("%(asctime)s | %(levelname)-8s | %(name)s | %(message)s")
    for handler in (logging.StreamHandler(),
                    logging.FileHandler(LOG_DIR / "pipeline.log", encoding="utf-8")):
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    return logger