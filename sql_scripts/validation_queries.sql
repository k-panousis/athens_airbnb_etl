
-- Part A: data validation checks (every check should return 0 or the expected count)
-- Part B: three analysis queries that prove the warehouse is ready for analysis


-- A1. Row counts per table
SELECT 'dim_neighbourhood' AS table_name, COUNT(*) AS row_count FROM dim_neighbourhood
UNION ALL SELECT 'dim_host',     COUNT(*) FROM dim_host
UNION ALL SELECT 'dim_date',     COUNT(*) FROM dim_date
UNION ALL SELECT 'fact_listing', COUNT(*) FROM fact_listing
UNION ALL SELECT 'fact_review',  COUNT(*) FROM fact_review;

-- A2. Orphan and range checks (all values should be 0)
SELECT
    (SELECT COUNT(*) FROM fact_review r
       LEFT JOIN fact_listing l USING (listing_id) WHERE l.listing_id IS NULL)       AS orphan_reviews,
    (SELECT COUNT(*) FROM fact_listing
      WHERE price_eur IS NOT NULL AND price_eur NOT BETWEEN 10 AND 5000)             AS price_out_of_range,
    (SELECT COUNT(*) FROM fact_listing
      WHERE latitude NOT BETWEEN 37.85 AND 38.10
         OR longitude NOT BETWEEN 23.60 AND 23.90)                                    AS coords_outside_athens,
    (SELECT COUNT(*) FROM fact_review r
       JOIN dim_date d USING (date_key) WHERE d.full_date > CURRENT_DATE)            AS reviews_in_future;


-- B1. Most expensive neighbourhoods (CTE + window function + percentile)
--     Ranks neighbourhoods with at least 50 priced listings by median nightly price.
WITH neighbourhood_stats AS (
    SELECT
        n.neighbourhood_name,
        COUNT(*)                                                           AS listings,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY f.price_eur)          AS median_price_eur,
        ROUND(AVG(f.price_eur), 2)                                         AS avg_price_eur,
        ROUND(AVG(f.review_scores_rating), 2)                              AS avg_rating,
        ROUND(100.0 * AVG((f.room_type = 'Entire home/apt')::INT), 1)      AS pct_entire_home
    FROM fact_listing f
    JOIN dim_neighbourhood n USING (neighbourhood_id)
    WHERE f.price_eur IS NOT NULL
    GROUP BY n.neighbourhood_name
    HAVING COUNT(*) >= 50
)
SELECT
    RANK() OVER (ORDER BY median_price_eur DESC) AS price_rank,
    neighbourhood_name,
    listings,
    median_price_eur,
    avg_price_eur,
    avg_rating,
    pct_entire_home
FROM neighbourhood_stats
ORDER BY price_rank
LIMIT 10;

-- B2. Professional vs. casual hosts (CTE + CASE + window totals)
--     Share of listings and estimated revenue held by each host segment.
WITH host_segments AS (
    SELECT
        host_id,
        CASE
            WHEN athens_listings = 1   THEN 1
            WHEN athens_listings <= 5  THEN 2
            WHEN athens_listings <= 20 THEN 3
            ELSE 4
        END AS segment_order,
        CASE
            WHEN athens_listings = 1   THEN '1 listing'
            WHEN athens_listings <= 5  THEN '2-5 listings'
            WHEN athens_listings <= 20 THEN '6-20 listings'
            ELSE '21+ listings'
        END AS host_segment
    FROM dim_host
)
SELECT
    s.host_segment,
    COUNT(DISTINCT s.host_id)                                                      AS hosts,
    COUNT(*)                                                                       AS listings,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)                             AS pct_of_listings,
    ROUND(100.0 * SUM(f.est_revenue_eur) / SUM(SUM(f.est_revenue_eur)) OVER (), 1) AS pct_of_est_revenue
FROM fact_listing f
JOIN host_segments s USING (host_id)
WHERE f.price_eur IS NOT NULL
GROUP BY s.segment_order, s.host_segment
ORDER BY s.segment_order;

-- B3. Seasonality and year-over-year growth of reviews (CTE + LAG window function)
--     Reviews are a proxy for stays: each month is compared with the same month last year.
--     The last (incomplete) month of the snapshot is excluded.
WITH monthly AS (
    SELECT d.year, d.month, d.month_name, COUNT(*) AS reviews
    FROM fact_review r
    JOIN dim_date d USING (date_key)
    GROUP BY d.year, d.month, d.month_name
),
with_growth AS (
    SELECT
        year,
        month,
        month_name,
        reviews,
        LAG(reviews) OVER (PARTITION BY month ORDER BY year) AS reviews_prev_year
    FROM monthly
)
SELECT
    year,
    month_name,
    reviews,
    reviews_prev_year,
    ROUND(100.0 * (reviews - reviews_prev_year) / NULLIF(reviews_prev_year, 0), 1) AS yoy_growth_pct
FROM with_growth
WHERE year >= 2024
  AND MAKE_DATE(year, month, 1) < DATE_TRUNC('month', (SELECT MAX(full_date) FROM dim_date))
ORDER BY year, month;