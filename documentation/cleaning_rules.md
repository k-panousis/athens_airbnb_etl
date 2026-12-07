# Data Cleaning Rules



Source: Inside Airbnb – Athens, snapshot 2026-09-22. All rules are implemented in `etl_scripts/transform.py`.



## Listings (15,134 rows)

- **Empty columns:** 14 completely empty columns dropped.

- **Price:** text `"$1,234.00"` converted to a number. Prices below €10 or above €5,000 set to NULL (11 rows). Missing prices kept as NULL (920 rows).

- **Bathrooms:** text (`"1.5 baths"`, `"1 shared bath"`) converted to a number plus a shared-bathroom flag.

- **Booleans:** `"t"` / `"f"` converted to TRUE / FALSE.

- **Minimum nights:** values above 365 set to NULL (1 row).

- **Dates:** converted from text to DATE.

- **Columns:** only the 22 columns needed for analysis are kept.



## Reviews (986,851 rows)

- **Duplicates:** 5 duplicate review ids removed.

- **Privacy:** reviewer names, reviewer ids and comments dropped.



## Quality Checks

Unique keys and valid links between tables must pass 100%, otherwise the pipeline stops.

Overall pass rate must be at least 99.5%. Result: **99.97%**.

