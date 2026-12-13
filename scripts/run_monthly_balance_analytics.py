"""Load the CAMMESA monthly balance star from Core, independently of hourly demand."""

import logging

from energia_ar.analytics.monthly_balance import load_monthly_balance_analytics
from energia_ar.config import DatabaseSettings
from energia_ar.database import check_connection, create_connection


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    try:
        settings = DatabaseSettings.from_env()
        if not check_connection(settings):
            raise ConnectionError("PostgreSQL connectivity check failed.")
        with create_connection(settings) as connection:
            result = load_monthly_balance_analytics(connection)
    except Exception:
        logging.exception("CAMMESA monthly balance Analytics load failed")
        return 1
    logging.info(
        "Monthly Analytics completed: core=%s months_affected=%s "
        "metrics_affected=%s facts_affected=%s facts=%s",
        result.core_records,
        result.months_affected,
        result.metrics_affected,
        result.facts_affected,
        result.fact_records,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
