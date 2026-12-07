"""
Transform step: clean the raw Inside Airbnb data and shape it into a star schema.
Run from the project root:  python etl_scripts/transform.py
"""
import sys

import pandas as pd

from config import SNAPSHOT_DATE, get_logger

logger = get_logger("transform")

# --- Cleaning rules (see documentation/cleaning_rules.md) --------------------
PRICE_MIN, PRICE_MAX = 10, 5000            # EUR per night
MAX_MINIMUM_NIGHTS = 365                   # longer minimum stays are data errors
ATHENS_BBOX = {"lat": (37.85, 38.10), "lon": (23.60, 23.90)}
MIN_PASS_RATE = 0.995                      # success criterion for quality checks

#  CLEANING
def clean_price(price: pd.Series) -> pd.Series:
    """'$1,234.00' -> 1234.0. Missing or out-of-range prices become NULL."""
    numeric = pd.to_numeric(price.str.replace(r"[$,]", "", regex=True), errors="coerce")
    out_of_range = (numeric < PRICE_MIN) | (numeric > PRICE_MAX)
    logger.info("price: %d missing, %d outside %d-%d set to NULL",
                numeric.isna().sum(), out_of_range.sum(), PRICE_MIN, PRICE_MAX)
    return numeric.mask(out_of_range)


def parse_bathrooms(text: pd.Series) -> tuple[pd.Series, pd.Series]:
    """'1.5 baths' -> 1.5, 'Half-bath' -> 0.5, plus a flag for shared bathrooms."""
    lower = text.str.lower()
    count = pd.to_numeric(lower.str.extract(r"(\d+\.?\d*)")[0], errors="coerce")
    count = count.mask(count.isna() & lower.str.contains("half", na=False), 0.5)
    is_shared = lower.str.contains("shared", na=False)
    return count, is_shared


def to_bool(flag: pd.Series) -> pd.Series:
    """Inside Airbnb stores booleans as 't' / 'f' text."""
    return flag.map({"t": True, "f": False}).astype("boolean")


def clean_listings(raw: pd.DataFrame) -> pd.DataFrame:
    """Apply the cleaning rules to the listings file."""
    df = raw.copy()

    empty_cols = [c for c in df.columns if df[c].isna().all()]
    logger.info("listings: dropping %d empty columns %s", len(empty_cols), empty_cols)
    df = df.drop(columns=empty_cols)

    before = len(df)
    df = df.drop_duplicates(subset="id").dropna(subset=["id", "host_id", "neighbourhood_cleansed"])
    logger.info("listings: removed %d duplicate/incomplete rows", before - len(df))

    df["price"] = clean_price(df["price"])
    df["bathrooms"], df["is_shared_bath"] = parse_bathrooms(df["bathrooms_text"])
    df["host_is_superhost"] = to_bool(df["host_is_superhost"])
    df["has_license"] = df["license"].notna()

    too_long = df["minimum_nights"] > MAX_MINIMUM_NIGHTS
    logger.info("minimum_nights: %d values above %d set to NULL", too_long.sum(), MAX_MINIMUM_NIGHTS)
    df["minimum_nights"] = df["minimum_nights"].mask(too_long)

    for col in ("first_review", "last_review"):
        df[col] = pd.to_datetime(df[col], errors="coerce")
    return df


def clean_reviews(raw: pd.DataFrame, listing_ids: pd.Series) -> pd.DataFrame:
    """One row per review, no personal data, valid dates, known listings only."""
    df = raw.drop(columns=["reviewer_id", "reviewer_name", "comments"])

    before = len(df)
    df = df.drop_duplicates(subset="id", keep="first")
    logger.info("reviews: removed %d duplicate review ids", before - len(df))

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    invalid = df["date"].isna() | ~df["listing_id"].isin(listing_ids)
    logger.info("reviews: removed %d rows with invalid date or unknown listing", invalid.sum())
    return df[~invalid]

# SHAPING (star schema)
def build_dim_neighbourhood(neighbourhoods: pd.DataFrame) -> pd.DataFrame:
    """One row per neighbourhood with a numeric surrogate key."""
    dim = (neighbourhoods[["neighbourhood"]].drop_duplicates()
           .sort_values("neighbourhood").reset_index(drop=True)
           .rename(columns={"neighbourhood": "neighbourhood_name"}))
    dim.insert(0, "neighbourhood_id", range(1, len(dim) + 1))
    return dim


def build_dim_host(listings: pd.DataFrame) -> pd.DataFrame:
    """One row per host (no names stored)."""
    return (listings[["host_id", "host_is_superhost", "host_listings_count",
                      "calculated_host_listings_count"]]
            .drop_duplicates(subset="host_id")
            .rename(columns={"host_listings_count": "total_listings",
                             "calculated_host_listings_count": "athens_listings"})
            .reset_index(drop=True))


def build_dim_date(dates: pd.Series) -> pd.DataFrame:
    """Calendar table covering every day between the first and last review."""
    days = pd.date_range(dates.min(), dates.max(), freq="D")
    return pd.DataFrame({
        "date_key": days.strftime("%Y%m%d").astype(int),
        "full_date": days,
        "year": days.year,
        "quarter": days.quarter,
        "month": days.month,
        "month_name": days.strftime("%B"),
        "day_name": days.strftime("%A"),
        "is_weekend": days.dayofweek >= 5,
    })


# source column -> warehouse column
FACT_LISTING_COLUMNS = {
    "id": "listing_id", "host_id": "host_id", "neighbourhood_id": "neighbourhood_id",
    "property_type": "property_type", "room_type": "room_type",
    "accommodates": "accommodates", "bedrooms": "bedrooms", "beds": "beds",
    "bathrooms": "bathrooms", "is_shared_bath": "is_shared_bath",
    "price": "price_eur", "minimum_nights": "minimum_nights",
    "availability_365": "availability_365", "number_of_reviews": "number_of_reviews",
    "review_scores_rating": "review_scores_rating",
    "estimated_occupancy_l365d": "est_occupancy_days",
    "estimated_revenue_l365d": "est_revenue_eur",
    "latitude": "latitude", "longitude": "longitude", "has_license": "has_license",
    "first_review": "first_review", "last_review": "last_review",
}


def build_fact_listing(listings: pd.DataFrame, dim_neighbourhood: pd.DataFrame) -> pd.DataFrame:
    """One row per listing, linked to its host and neighbourhood."""
    df = listings.merge(dim_neighbourhood, how="left",
                        left_on="neighbourhood_cleansed", right_on="neighbourhood_name")
    fact = df[list(FACT_LISTING_COLUMNS)].rename(columns=FACT_LISTING_COLUMNS)
    fact["snapshot_date"] = pd.Timestamp(SNAPSHOT_DATE)
    return fact


def build_fact_review(reviews: pd.DataFrame) -> pd.DataFrame:
    """One row per review, linked to its listing and date."""
    return pd.DataFrame({
        "review_id": reviews["id"],
        "listing_id": reviews["listing_id"],
        "date_key": reviews["date"].dt.strftime("%Y%m%d").astype(int),
    }).reset_index(drop=True)

# DATA QUALITY CHECKS

def run_quality_checks(t: dict) -> None:
    """Fail if any key check fails or the overall pass rate is below MIN_PASS_RATE."""
    fl, fr = t["fact_listing"], t["fact_review"]
    lat, lon = ATHENS_BBOX["lat"], ATHENS_BBOX["lon"]
    # name: (failed rows, checked rows, critical)
    checks = {
        "listing_id is unique":       (fl["listing_id"].duplicated().sum(), len(fl), True),
        "review_id is unique":        (fr["review_id"].duplicated().sum(), len(fr), True),
        "review -> listing exists":   ((~fr["listing_id"].isin(fl["listing_id"])).sum(), len(fr), True),
        "review -> date exists":      ((~fr["date_key"].isin(t["dim_date"]["date_key"])).sum(), len(fr), True),
        "listing -> host exists":     ((~fl["host_id"].isin(t["dim_host"]["host_id"])).sum(), len(fl), True),
        "listing -> neighbourhood":   (fl["neighbourhood_id"].isna().sum(), len(fl), True),
        "coordinates inside Athens":  ((~fl["latitude"].between(*lat) | ~fl["longitude"].between(*lon)).sum(), len(fl), False),
        "listing has a valid price":  (fl["price_eur"].isna().sum(), len(fl), False),
    }
    for name, (failed, checked, critical) in checks.items():
        status = "PASS" if failed == 0 else ("FAIL" if critical else "WARN")
        logger.info("check %-28s %s  (%d of %d rows failed)", name, status, failed, checked)

    failed_total = sum(f for f, _, _ in checks.values())
    checked_total = sum(n for _, n, _ in checks.values())
    pass_rate = 1 - failed_total / checked_total
    logger.info("quality pass rate: %.3f%% (target %.1f%%)", pass_rate * 100, MIN_PASS_RATE * 100)

    broken = [name for name, (f, _, critical) in checks.items() if critical and f]
    if broken:
        raise ValueError(f"Critical data quality checks failed: {broken}")
    if pass_rate < MIN_PASS_RATE:
        raise ValueError(f"Pass rate {pass_rate:.3%} is below {MIN_PASS_RATE:.1%}")

# MAIN

def transform(data: dict) -> dict:
    """Clean the extracted data and return the star schema tables."""
    logger.info("=== TRANSFORM started ===")
    listings = clean_listings(data["listings"])
    reviews = clean_reviews(data["reviews"], listings["id"])
    dim_neighbourhood = build_dim_neighbourhood(data["neighbourhoods"])

    tables = {
        "dim_neighbourhood": dim_neighbourhood,
        "dim_host": build_dim_host(listings),
        "dim_date": build_dim_date(reviews["date"]),
        "fact_listing": build_fact_listing(listings, dim_neighbourhood),
        "fact_review": build_fact_review(reviews),
    }
    for name, df in tables.items():
        logger.info("table %-18s %9d rows x %2d columns", name, len(df), df.shape[1])

    run_quality_checks(tables)
    logger.info("=== TRANSFORM finished ===")
    return tables


if __name__ == "__main__":
    from extract import extract
    try:
        transform(extract())
    except Exception:
        logger.exception("TRANSFORM failed")
        sys.exit(1)