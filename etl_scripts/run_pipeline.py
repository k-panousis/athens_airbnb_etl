# Run the full ETL pipeline: extract -> transform -> load.

import sys
import time

from config import get_logger
from extract import extract
from load_to_postgres import load
from transform import transform

logger = get_logger("pipeline")


def main() -> None:
    """Run all ETL steps in order and report the total duration."""
    start = time.perf_counter()
    logger.info("##### PIPELINE started #####")

    data = extract()
    tables = transform(data)
    load(tables)

    logger.info("##### PIPELINE finished successfully in %.1f s #####", time.perf_counter() - start)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        logger.exception("PIPELINE failed")
        sys.exit(1)