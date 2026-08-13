"""Tests for src/database/loader.py — database loading.

Uses SQLite in-memory for unit tests (no PostgreSQL needed).
"""

import pandas as pd
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from src.database.base import Base
from src.database.loader import _prepare_records, load_trips
from src.database.models import TaxiTrip


@pytest.fixture
def sqlite_engine():
    """In-memory SQLite engine with ORM tables."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return engine


@pytest.fixture
def sqlite_session(sqlite_engine):
    """Session bound to SQLite engine."""
    Session = sessionmaker(bind=sqlite_engine)
    return Session()


@pytest.fixture
def sample_clean_df():
    """Clean DataFrame ready for DB insert."""
    return pd.DataFrame({
        "VendorID": [1, 2],
        "tpep_pickup_datetime": pd.to_datetime(["2026-01-01 10:00:00", "2026-01-01 11:00:00"]),
        "tpep_dropoff_datetime": pd.to_datetime(["2026-01-01 10:30:00", "2026-01-01 11:45:00"]),
        "passenger_count": [1, 2],
        "trip_distance": [3.5, 7.2],
        "RatecodeID": [1, 1],
        "PULocationID": [132, 138],
        "DOLocationID": [230, 132],
        "payment_type": [1, 2],
        "fare_amount": [15.0, 25.0],
        "extra": [0.0, 0.0],
        "mta_tax": [0.5, 0.5],
        "tip_amount": [3.0, 0.0],
        "tolls_amount": [0.0, 0.0],
        "improvement_surcharge": [0.3, 0.3],
        "total_amount": [18.8, 25.8],
        "congestion_surcharge": [2.5, 2.5],
        "Airport_fee": [0.0, 0.0],
        "cbd_congestion_fee": [0.0, 0.0],
        "raw_row_hash": ["abc123", "def456"],
        "trip_duration_min": [30.0, 45.0],
        "pickup_hour": [10, 11],
        "pickup_day": [3, 3],
        "pickup_date": ["2026-01-01", "2026-01-01"],
        "is_weekend": [0, 0],
        "speed_mph": [7.0, 9.6],
        "tip_pct": [20.0, 0.0],
    })


class TestPrepareRecords:
    """Tests for _prepare_records function."""

    def test_column_mapping(self, sample_clean_df):
        result = _prepare_records(sample_clean_df)
        assert "vendor_id" in result.columns
        assert "pickup_datetime" in result.columns
        assert "fare_amount" in result.columns

    def test_derived_columns_included(self, sample_clean_df):
        result = _prepare_records(sample_clean_df)
        assert "trip_duration_min" in result.columns
        assert "pickup_hour" in result.columns
        assert "speed_mph" in result.columns
        assert "tip_pct" in result.columns

    def test_raw_row_hash_included(self, sample_clean_df):
        result = _prepare_records(sample_clean_df)
        assert "raw_row_hash" in result.columns

    def test_int_columns_typed(self, sample_clean_df):
        result = _prepare_records(sample_clean_df)
        assert result["vendor_id"].dtype == "int64"

    def test_float_columns_typed(self, sample_clean_df):
        result = _prepare_records(sample_clean_df)
        assert result["fare_amount"].dtype == "float64"


class TestLoadTrips:
    """Tests for load_trips function."""

    def test_load_returns_count(self, sample_clean_df, sqlite_session):
        count = load_trips(sample_clean_df, sqlite_session, truncate_first=False)
        assert count == 2

    def test_empty_df_returns_zero(self, sqlite_session):
        count = load_trips(pd.DataFrame(), sqlite_session)
        assert count == 0

    def test_data_persisted(self, sample_clean_df, sqlite_session):
        load_trips(sample_clean_df, sqlite_session, truncate_first=False)
        result = sqlite_session.execute(text("SELECT COUNT(*) FROM taxi_trips")).scalar()
        assert result == 2

    def test_truncate_first(self, sample_clean_df, sqlite_session):
        load_trips(sample_clean_df, sqlite_session, truncate_first=False)
        load_trips(sample_clean_df, sqlite_session, truncate_first=True)
        result = sqlite_session.execute(text("SELECT COUNT(*) FROM taxi_trips")).scalar()
        assert result == 2

    def test_batch_insert(self, sample_clean_df, sqlite_session):
        count = load_trips(sample_clean_df, sqlite_session, batch_size=1, truncate_first=False)
        assert count == 2
