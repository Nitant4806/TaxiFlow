"""Seed lookup tables with reference data.

Populates vendors, rate_codes, payment_types, and locations
from known NYC taxi reference data.
"""

import pandas as pd
from sqlalchemy.orm import Session

from src.database.models import Location, PaymentType, RateCode, Vendor
from src.utils.logger import logger

VENDORS = [
    (1, "Creative Mobile Technologies"),
    (2, "VeriFone Inc."),
]

PAYMENT_TYPES = [
    (1, "Credit card"),
    (2, "Cash"),
    (3, "No charge"),
    (4, "Dispute"),
    (5, "Unknown"),
    (6, "Voided trip"),
]

RATE_CODES = [
    (1, "Standard rate"),
    (2, "JFK"),
    (3, "Newark"),
    (4, "Nassau or Westchester"),
    (5, "Negotiated fare"),
    (6, "Group ride"),
    (99, "Other / Unknown"),
]


def seed_simple_lookups(session: Session) -> None:
    """Insert vendors, payment types, and rate codes (idempotent)."""
    for vendor_id, name in VENDORS:
        if session.get(Vendor, vendor_id) is None:
            session.add(Vendor(vendor_id=vendor_id, vendor_name=name))
            logger.info(f"Seeded vendor {vendor_id}: {name}")

    for pt_id, name in PAYMENT_TYPES:
        if session.get(PaymentType, pt_id) is None:
            session.add(PaymentType(payment_type_id=pt_id, payment_name=name))
            logger.info(f"Seeded payment_type {pt_id}: {name}")

    for rc_id, name in RATE_CODES:
        if session.get(RateCode, rc_id) is None:
            session.add(RateCode(rate_code_id=rc_id, rate_name=name))
            logger.info(f"Seeded rate_code {rc_id}: {name}")

    session.commit()
    logger.info("Lookup tables seeded (vendors, payment_types, rate_codes)")


def seed_locations(session: Session, csv_path: str) -> None:
    """Insert taxi zones from the reference CSV (idempotent)."""
    df = pd.read_csv(csv_path)
    required = {"LocationID", "Borough", "Zone", "service_zone"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"taxi_zone_lookup.csv missing columns: {missing}")

    added = 0
    for _, row in df.iterrows():
        loc_id = int(row["LocationID"])
        if session.get(Location, loc_id) is None:
            session.add(
                Location(
                    location_id=loc_id,
                    borough=str(row["Borough"]),
                    zone=str(row["Zone"]),
                    service_zone=str(row["service_zone"]),
                )
            )
            added += 1

    session.commit()
    logger.info(f"Seeded {added} locations from {csv_path}")


def seed_all(session: Session, zone_lookup_path: str) -> None:
    """Run all seeding steps."""
    seed_simple_lookups(session)
    seed_locations(session, zone_lookup_path)
    logger.info("Seeding complete")


if __name__ == "__main__":
    from src.database.connection import init_db
    from src.database import models  # noqa: F401

    engine, SessionFactory = init_db()
    from src.database.base import Base

    Base.metadata.create_all(engine)

    with SessionFactory() as session:
        seed_all(session, "data/raw/taxi_zone_lookup.csv")

    logger.info("Seed script finished")
