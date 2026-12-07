-- Star schema for the Athens Airbnb data warehouse (PostgreSQL).
-- Re-runnable: drops and recreates all tables on every pipeline run.

DROP TABLE IF EXISTS fact_review, fact_listing, dim_date, dim_host, dim_neighbourhood CASCADE;

-- One row per neighbourhood
CREATE TABLE dim_neighbourhood (
    neighbourhood_id    INTEGER PRIMARY KEY,
    neighbourhood_name  TEXT    NOT NULL UNIQUE
);

-- One row per host (no personal names stored)
CREATE TABLE dim_host (
    host_id             BIGINT  PRIMARY KEY,
    host_is_superhost   BOOLEAN,
    total_listings      INTEGER,
    athens_listings     INTEGER
);

-- One row per calendar day
CREATE TABLE dim_date (
    date_key    INTEGER  PRIMARY KEY,          -- YYYYMMDD
    full_date   DATE     NOT NULL UNIQUE,
    year        SMALLINT NOT NULL,
    quarter     SMALLINT NOT NULL,
    month       SMALLINT NOT NULL,
    month_name  TEXT     NOT NULL,
    day_name    TEXT     NOT NULL,
    is_weekend  BOOLEAN  NOT NULL
);

-- One row per listing (snapshot)
CREATE TABLE fact_listing (
    listing_id            BIGINT  PRIMARY KEY,
    host_id               BIGINT  NOT NULL REFERENCES dim_host (host_id),
    neighbourhood_id      INTEGER NOT NULL REFERENCES dim_neighbourhood (neighbourhood_id),
    property_type         TEXT,
    room_type             TEXT    NOT NULL,
    accommodates          SMALLINT,
    bedrooms              NUMERIC(4,1),
    beds                  NUMERIC(4,1),
    bathrooms             NUMERIC(4,1),
    is_shared_bath        BOOLEAN,
    price_eur             NUMERIC(10,2) CHECK (price_eur BETWEEN 10 AND 5000),
    minimum_nights        INTEGER       CHECK (minimum_nights BETWEEN 1 AND 365),
    availability_365      SMALLINT      CHECK (availability_365 BETWEEN 0 AND 365),
    number_of_reviews     INTEGER,
    review_scores_rating  NUMERIC(3,2)  CHECK (review_scores_rating BETWEEN 0 AND 5),
    est_occupancy_days    SMALLINT,
    est_revenue_eur       NUMERIC(12,2),
    latitude              DOUBLE PRECISION NOT NULL,
    longitude             DOUBLE PRECISION NOT NULL,
    has_license           BOOLEAN NOT NULL,
    first_review          DATE,
    last_review           DATE,
    snapshot_date         DATE    NOT NULL
);

-- One row per review
CREATE TABLE fact_review (
    review_id   BIGINT  PRIMARY KEY,
    listing_id  BIGINT  NOT NULL REFERENCES fact_listing (listing_id),
    date_key    INTEGER NOT NULL REFERENCES dim_date (date_key)
);

-- Indexes on foreign keys for faster joins
CREATE INDEX idx_fact_listing_host          ON fact_listing (host_id);
CREATE INDEX idx_fact_listing_neighbourhood ON fact_listing (neighbourhood_id);
CREATE INDEX idx_fact_review_listing        ON fact_review (listing_id);
CREATE INDEX idx_fact_review_date           ON fact_review (date_key);