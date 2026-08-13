"""Shared test fixtures for TaxiFlow test suite."""

import pandas as pd
import pytest


@pytest.fixture
def sample_raw_df():
    """Minimal raw DataFrame that passes all 13 validation rules."""
    return pd.DataFrame({
        "VendorID": [1, 2],
        "tpep_pickup_datetime": pd.to_datetime(["2026-01-01 10:00:00", "2026-01-01 11:00:00"]),
        "tpep_dropoff_datetime": pd.to_datetime(["2026-01-01 10:30:00", "2026-01-01 11:45:00"]),
        "passenger_count": [1, 2],
        "trip_distance": [3.5, 7.2],
        "RatecodeID": [1, 1],
        "store_and_fwd_flag": ["N", "N"],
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
    })


@pytest.fixture
def raw_df_with_rejections():
    """DataFrame containing rows that will be rejected by each validation rule."""
    return pd.DataFrame({
        "VendorID": [1, 99, 1, 1, 1],
        "tpep_pickup_datetime": pd.to_datetime([
            "2026-01-01 10:00:00",
            "2026-01-01 11:00:00",
            "2026-01-01 10:00:00",
            "2026-01-01 10:00:00",
            "2026-01-01 10:00:00",
        ]),
        "tpep_dropoff_datetime": pd.to_datetime([
            "2026-01-01 10:30:00",
            "2026-01-01 11:30:00",
            "2026-01-01 09:00:00",  # pickup > dropoff
            "2026-01-02 10:00:00",  # trip > 24h
            "2026-01-01 10:30:00",
        ]),
        "passenger_count": [1, 1, 1, 1, 1],
        "trip_distance": [3.0, 3.0, 3.0, 3.0, 0.0],
        "RatecodeID": [1, 1, 1, 1, 1],
        "store_and_fwd_flag": ["N", "N", "N", "N", "N"],
        "PULocationID": [132, 132, 132, 132, 132],
        "DOLocationID": [230, 230, 230, 230, 230],
        "payment_type": [1, 1, 1, 1, 1],
        "fare_amount": [15.0, 15.0, 15.0, 15.0, 0.0],  # last row: zero fare + zero distance
        "extra": [0.0, 0.0, 0.0, 0.0, 0.0],
        "mta_tax": [0.5, 0.5, 0.5, 0.5, 0.5],
        "tip_amount": [3.0, 3.0, 3.0, 3.0, 0.0],
        "tolls_amount": [0.0, 0.0, 0.0, 0.0, 0.0],
        "improvement_surcharge": [0.3, 0.3, 0.3, 0.3, 0.3],
        "total_amount": [18.8, 18.8, 18.8, 18.8, 0.8],
        "congestion_surcharge": [2.5, 2.5, 2.5, 2.5, 0.0],
        "Airport_fee": [0.0, 0.0, 0.0, 0.0, 0.0],
        "cbd_congestion_fee": [0.0, 0.0, 0.0, 0.0, 0.0],
    })


@pytest.fixture
def cleaned_df(sample_raw_df):
    """DataFrame after full cleaning pipeline."""
    from src.cleaning.cleaner import clean_dataset
    from src.validation.validator import validate_dataframe

    valid_df, _, _ = validate_dataframe(sample_raw_df)
    return clean_dataset(valid_df)
