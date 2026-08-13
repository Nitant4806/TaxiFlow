"""Tests for src/cleaning/cleaner.py — cleaning pipeline functions."""

import hashlib

import numpy as np
import pandas as pd
import pytest

from src.cleaning.cleaner import (
    add_derived_columns,
    cap_outliers,
    cast_types,
    clean_dataset,
    handle_nulls,
    remove_duplicates,
    standardize_strings,
)


class TestCastTypes:
    """Tests for type casting."""

    def test_int_columns_cast(self, sample_raw_df):
        result = cast_types(sample_raw_df)
        assert result["VendorID"].dtype == "Int64"
        assert result["passenger_count"].dtype == "Int64"

    def test_float_columns_cast(self, sample_raw_df):
        result = cast_types(sample_raw_df)
        assert result["fare_amount"].dtype == "float64"
        assert result["trip_distance"].dtype == "float64"

    def test_datetime_columns_cast(self, sample_raw_df):
        result = cast_types(sample_raw_df)
        assert pd.api.types.is_datetime64_any_dtype(result["tpep_pickup_datetime"])
        assert pd.api.types.is_datetime64_any_dtype(result["tpep_dropoff_datetime"])


class TestHandleNulls:
    """Tests for null imputation."""

    def test_passenger_count_null_filled(self):
        df = pd.DataFrame({
            "passenger_count": [1, None, 3],
            "RatecodeID": [1, 1, 1],
            "store_and_fwd_flag": ["N", "N", "N"],
            "payment_type": [1, 1, 1],
            "extra": [0.0, 0.0, 0.0],
            "mta_tax": [0.5, 0.5, 0.5],
            "tip_amount": [3.0, 3.0, 3.0],
            "tolls_amount": [0.0, 0.0, 0.0],
            "improvement_surcharge": [0.3, 0.3, 0.3],
            "congestion_surcharge": [2.5, 2.5, 2.5],
            "Airport_fee": [0.0, 0.0, 0.0],
            "cbd_congestion_fee": [0.0, 0.0, 0.0],
        })
        result = handle_nulls(df)
        assert result["passenger_count"].isna().sum() == 0

    def test_payment_type_zero_remapped(self):
        df = pd.DataFrame({
            "passenger_count": [1],
            "RatecodeID": [1],
            "store_and_fwd_flag": ["N"],
            "payment_type": [0],
            "extra": [0.0],
            "mta_tax": [0.5],
            "tip_amount": [3.0],
            "tolls_amount": [0.0],
            "improvement_surcharge": [0.3],
            "congestion_surcharge": [2.5],
            "Airport_fee": [0.0],
            "cbd_congestion_fee": [0.0],
        })
        result = handle_nulls(df)
        assert result["payment_type"].iloc[0] == 5


class TestCapOutliers:
    """Tests for outlier capping."""

    def test_high_fare_capped(self):
        df = pd.DataFrame({
            "fare_amount": [600.0],
            "trip_distance": [3.0],
            "total_amount": [650.0],
            "tip_amount": [3.0],
            "tolls_amount": [0.0],
            "extra": [0.0],
            "congestion_surcharge": [2.5],
            "Airport_fee": [0.0],
            "cbd_congestion_fee": [0.0],
        })
        result = cap_outliers(df)
        assert result["fare_amount"].iloc[0] <= 500.0

    def test_negative_fare_capped(self):
        df = pd.DataFrame({
            "fare_amount": [-10.0],
            "trip_distance": [3.0],
            "total_amount": [0.0],
            "tip_amount": [0.0],
            "tolls_amount": [0.0],
            "extra": [0.0],
            "congestion_surcharge": [0.0],
            "Airport_fee": [0.0],
            "cbd_congestion_fee": [0.0],
        })
        result = cap_outliers(df)
        assert result["fare_amount"].iloc[0] >= 0.0


class TestRemoveDuplicates:
    """Tests for deduplication."""

    def test_exact_duplicates_removed(self):
        df = pd.DataFrame({
            "VendorID": [1, 1],
            "tpep_pickup_datetime": pd.to_datetime(["2026-01-01 10:00:00", "2026-01-01 10:00:00"]),
            "tpep_dropoff_datetime": pd.to_datetime(["2026-01-01 10:30:00", "2026-01-01 10:30:00"]),
            "PULocationID": [132, 132],
            "DOLocationID": [230, 230],
            "fare_amount": [15.0, 15.0],
            "total_amount": [18.8, 18.8],
        })
        result = remove_duplicates(df)
        assert len(result) == 1


class TestAddDerivedColumns:
    """Tests for derived column generation."""

    def test_trip_duration_added(self, sample_raw_df):
        result = add_derived_columns(sample_raw_df)
        assert "trip_duration_min" in result.columns
        assert result["trip_duration_min"].iloc[0] == 30.0

    def test_pickup_hour_added(self, sample_raw_df):
        result = add_derived_columns(sample_raw_df)
        assert "pickup_hour" in result.columns
        assert result["pickup_hour"].iloc[0] == 10

    def test_is_weekend_added(self, sample_raw_df):
        result = add_derived_columns(sample_raw_df)
        assert "is_weekend" in result.columns

    def test_speed_mph_computed(self, sample_raw_df):
        result = add_derived_columns(sample_raw_df)
        assert "speed_mph" in result.columns
        assert result["speed_mph"].iloc[0] > 0

    def test_tip_pct_computed(self, sample_raw_df):
        result = add_derived_columns(sample_raw_df)
        assert "tip_pct" in result.columns
        expected_tip_pct = (3.0 / 15.0) * 100
        assert abs(result["tip_pct"].iloc[0] - expected_tip_pct) < 0.01

    def test_raw_row_hash_computed(self, sample_raw_df):
        result = add_derived_columns(sample_raw_df)
        assert "raw_row_hash" in result.columns
        assert len(result["raw_row_hash"].iloc[0]) == 32

    def test_speed_zero_duration(self):
        df = pd.DataFrame({
            "tpep_pickup_datetime": pd.to_datetime(["2026-01-01 10:00:00"]),
            "tpep_dropoff_datetime": pd.to_datetime(["2026-01-01 10:00:00"]),
            "trip_distance": [3.0],
            "fare_amount": [15.0],
            "tip_amount": [3.0],
            "VendorID": [1],
            "PULocationID": [132],
            "DOLocationID": [230],
        })
        result = add_derived_columns(df)
        assert result["speed_mph"].iloc[0] == 0.0


class TestCleanDataset:
    """Tests for the full cleaning pipeline."""

    def test_full_pipeline(self, sample_raw_df):
        result = clean_dataset(sample_raw_df)
        assert len(result) == 2
        assert "trip_duration_min" in result.columns
        assert "pickup_hour" in result.columns
        assert "speed_mph" in result.columns
        assert "tip_pct" in result.columns
        assert "raw_row_hash" in result.columns

    def test_empty_df_raises(self):
        with pytest.raises(ValueError, match="empty"):
            clean_dataset(pd.DataFrame())

    def test_non_df_raises(self):
        with pytest.raises(TypeError, match="Expected DataFrame"):
            clean_dataset("not a dataframe")
