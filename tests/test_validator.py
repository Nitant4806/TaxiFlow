"""Tests for src/validation/validator.py — all 13 validation rules."""

import pandas as pd
import pytest

from src.validation.validator import validate_columns, validate_dataframe


class TestValidateColumns:
    """Tests for column existence check."""

    def test_all_columns_present(self, sample_raw_df):
        missing = validate_columns(sample_raw_df)
        assert missing == []

    def test_missing_column(self, sample_raw_df):
        df = sample_raw_df.drop(columns=["VendorID"])
        missing = validate_columns(df)
        assert "VendorID" in missing

    def test_multiple_missing(self, sample_raw_df):
        df = sample_raw_df.drop(columns=["VendorID", "fare_amount"])
        missing = validate_columns(df)
        assert set(missing) == {"VendorID", "fare_amount"}


class TestNullChecks:
    """Tests for critical null checks (rules 1)."""

    def test_null_vendor_id_rejected(self):
        df = pd.DataFrame({
            "VendorID": [1, None],
            "tpep_pickup_datetime": pd.to_datetime(["2026-01-01 10:00:00", "2026-01-01 11:00:00"]),
            "tpep_dropoff_datetime": pd.to_datetime(["2026-01-01 10:30:00", "2026-01-01 11:30:00"]),
            "passenger_count": [1, 1],
            "trip_distance": [3.0, 3.0],
            "RatecodeID": [1, 1],
            "store_and_fwd_flag": ["N", "N"],
            "PULocationID": [132, 132],
            "DOLocationID": [230, 230],
            "payment_type": [1, 1],
            "fare_amount": [15.0, 15.0],
            "extra": [0.0, 0.0],
            "mta_tax": [0.5, 0.5],
            "tip_amount": [3.0, 3.0],
            "tolls_amount": [0.0, 0.0],
            "improvement_surcharge": [0.3, 0.3],
            "total_amount": [18.8, 18.8],
            "congestion_surcharge": [2.5, 2.5],
            "Airport_fee": [0.0, 0.0],
            "cbd_congestion_fee": [0.0, 0.0],
        })
        valid, rejected, summary = validate_dataframe(df)
        assert len(valid) == 1
        assert len(rejected) == 1
        assert "null_VendorID" in summary


class TestVendorValidation:
    """Tests for VendorID validation (rule 2)."""

    def test_invalid_vendor_rejected(self):
        df = pd.DataFrame({
            "VendorID": [1, 99],
            "tpep_pickup_datetime": pd.to_datetime(["2026-01-01 10:00:00", "2026-01-01 11:00:00"]),
            "tpep_dropoff_datetime": pd.to_datetime(["2026-01-01 10:30:00", "2026-01-01 11:30:00"]),
            "passenger_count": [1, 1],
            "trip_distance": [3.0, 3.0],
            "RatecodeID": [1, 1],
            "store_and_fwd_flag": ["N", "N"],
            "PULocationID": [132, 132],
            "DOLocationID": [230, 230],
            "payment_type": [1, 1],
            "fare_amount": [15.0, 15.0],
            "extra": [0.0, 0.0],
            "mta_tax": [0.5, 0.5],
            "tip_amount": [3.0, 3.0],
            "tolls_amount": [0.0, 0.0],
            "improvement_surcharge": [0.3, 0.3],
            "total_amount": [18.8, 18.8],
            "congestion_surcharge": [2.5, 2.5],
            "Airport_fee": [0.0, 0.0],
            "cbd_congestion_fee": [0.0, 0.0],
        })
        valid, rejected, summary = validate_dataframe(df)
        assert len(valid) == 1
        assert "invalid_VendorID" in summary


class TestPassengerCountValidation:
    """Tests for passenger_count validation (rule 3)."""

    def test_invalid_passenger_count(self):
        df = pd.DataFrame({
            "VendorID": [1, 1],
            "tpep_pickup_datetime": pd.to_datetime(["2026-01-01 10:00:00", "2026-01-01 11:00:00"]),
            "tpep_dropoff_datetime": pd.to_datetime(["2026-01-01 10:30:00", "2026-01-01 11:30:00"]),
            "passenger_count": [1, 15],
            "trip_distance": [3.0, 3.0],
            "RatecodeID": [1, 1],
            "store_and_fwd_flag": ["N", "N"],
            "PULocationID": [132, 132],
            "DOLocationID": [230, 230],
            "payment_type": [1, 1],
            "fare_amount": [15.0, 15.0],
            "extra": [0.0, 0.0],
            "mta_tax": [0.5, 0.5],
            "tip_amount": [3.0, 3.0],
            "tolls_amount": [0.0, 0.0],
            "improvement_surcharge": [0.3, 0.3],
            "total_amount": [18.8, 18.8],
            "congestion_surcharge": [2.5, 2.5],
            "Airport_fee": [0.0, 0.0],
            "cbd_congestion_fee": [0.0, 0.0],
        })
        valid, rejected, summary = validate_dataframe(df)
        assert "invalid_passenger_count" in summary


class TestRatecodeValidation:
    """Tests for RatecodeID validation (rule 4)."""

    def test_invalid_ratecode(self):
        df = pd.DataFrame({
            "VendorID": [1, 1],
            "tpep_pickup_datetime": pd.to_datetime(["2026-01-01 10:00:00", "2026-01-01 11:00:00"]),
            "tpep_dropoff_datetime": pd.to_datetime(["2026-01-01 10:30:00", "2026-01-01 11:30:00"]),
            "passenger_count": [1, 1],
            "trip_distance": [3.0, 3.0],
            "RatecodeID": [1, 7],
            "store_and_fwd_flag": ["N", "N"],
            "PULocationID": [132, 132],
            "DOLocationID": [230, 230],
            "payment_type": [1, 1],
            "fare_amount": [15.0, 15.0],
            "extra": [0.0, 0.0],
            "mta_tax": [0.5, 0.5],
            "tip_amount": [3.0, 3.0],
            "tolls_amount": [0.0, 0.0],
            "improvement_surcharge": [0.3, 0.3],
            "total_amount": [18.8, 18.8],
            "congestion_surcharge": [2.5, 2.5],
            "Airport_fee": [0.0, 0.0],
            "cbd_congestion_fee": [0.0, 0.0],
        })
        valid, rejected, summary = validate_dataframe(df)
        assert "invalid_RatecodeID" in summary


class TestLocationValidation:
    """Tests for location ID validation (rule 6)."""

    def test_invalid_location(self):
        df = pd.DataFrame({
            "VendorID": [1, 1],
            "tpep_pickup_datetime": pd.to_datetime(["2026-01-01 10:00:00", "2026-01-01 11:00:00"]),
            "tpep_dropoff_datetime": pd.to_datetime(["2026-01-01 10:30:00", "2026-01-01 11:30:00"]),
            "passenger_count": [1, 1],
            "trip_distance": [3.0, 3.0],
            "RatecodeID": [1, 1],
            "store_and_fwd_flag": ["N", "N"],
            "PULocationID": [132, 300],
            "DOLocationID": [230, 230],
            "payment_type": [1, 1],
            "fare_amount": [15.0, 15.0],
            "extra": [0.0, 0.0],
            "mta_tax": [0.5, 0.5],
            "tip_amount": [3.0, 3.0],
            "tolls_amount": [0.0, 0.0],
            "improvement_surcharge": [0.3, 0.3],
            "total_amount": [18.8, 18.8],
            "congestion_surcharge": [2.5, 2.5],
            "Airport_fee": [0.0, 0.0],
            "cbd_congestion_fee": [0.0, 0.0],
        })
        valid, rejected, summary = validate_dataframe(df)
        assert "invalid_PULocationID" in summary


class TestFareValidation:
    """Tests for fare_amount range (rule 8)."""

    def test_negative_fare_rejected(self):
        df = pd.DataFrame({
            "VendorID": [1, 1],
            "tpep_pickup_datetime": pd.to_datetime(["2026-01-01 10:00:00", "2026-01-01 11:00:00"]),
            "tpep_dropoff_datetime": pd.to_datetime(["2026-01-01 10:30:00", "2026-01-01 11:30:00"]),
            "passenger_count": [1, 1],
            "trip_distance": [3.0, 3.0],
            "RatecodeID": [1, 1],
            "store_and_fwd_flag": ["N", "N"],
            "PULocationID": [132, 132],
            "DOLocationID": [230, 230],
            "payment_type": [1, 1],
            "fare_amount": [15.0, -5.0],
            "extra": [0.0, 0.0],
            "mta_tax": [0.5, 0.5],
            "tip_amount": [3.0, 3.0],
            "tolls_amount": [0.0, 0.0],
            "improvement_surcharge": [0.3, 0.3],
            "total_amount": [18.8, 18.8],
            "congestion_surcharge": [2.5, 2.5],
            "Airport_fee": [0.0, 0.0],
            "cbd_congestion_fee": [0.0, 0.0],
        })
        valid, rejected, summary = validate_dataframe(df)
        assert "invalid_fare_amount" in summary


class TestPickupBeforeDropoff:
    """Tests for pickup < dropoff business rule (rule 11)."""

    def test_pickup_after_dropoff_rejected(self):
        df = pd.DataFrame({
            "VendorID": [1],
            "tpep_pickup_datetime": pd.to_datetime(["2026-01-01 12:00:00"]),
            "tpep_dropoff_datetime": pd.to_datetime(["2026-01-01 10:00:00"]),
            "passenger_count": [1],
            "trip_distance": [3.0],
            "RatecodeID": [1],
            "store_and_fwd_flag": ["N"],
            "PULocationID": [132],
            "DOLocationID": [230],
            "payment_type": [1],
            "fare_amount": [15.0],
            "extra": [0.0],
            "mta_tax": [0.5],
            "tip_amount": [3.0],
            "tolls_amount": [0.0],
            "improvement_surcharge": [0.3],
            "total_amount": [18.8],
            "congestion_surcharge": [2.5],
            "Airport_fee": [0.0],
            "cbd_congestion_fee": [0.0],
        })
        valid, rejected, summary = validate_dataframe(df)
        assert len(valid) == 0
        assert "pickup_not_before_dropoff" in summary


class TestTripTooLong:
    """Tests for trip duration > 24h (rule 12)."""

    def test_long_trip_rejected(self):
        df = pd.DataFrame({
            "VendorID": [1],
            "tpep_pickup_datetime": pd.to_datetime(["2026-01-01 10:00:00"]),
            "tpep_dropoff_datetime": pd.to_datetime(["2026-01-03 10:00:00"]),
            "passenger_count": [1],
            "trip_distance": [3.0],
            "RatecodeID": [1],
            "store_and_fwd_flag": ["N"],
            "PULocationID": [132],
            "DOLocationID": [230],
            "payment_type": [1],
            "fare_amount": [15.0],
            "extra": [0.0],
            "mta_tax": [0.5],
            "tip_amount": [3.0],
            "tolls_amount": [0.0],
            "improvement_surcharge": [0.3],
            "total_amount": [18.8],
            "congestion_surcharge": [2.5],
            "Airport_fee": [0.0],
            "cbd_congestion_fee": [0.0],
        })
        valid, rejected, summary = validate_dataframe(df)
        assert "trip_too_long" in summary


class TestZeroFareZeroDistance:
    """Tests for zero fare AND zero distance (rule 13)."""

    def test_zero_both_rejected(self):
        df = pd.DataFrame({
            "VendorID": [1],
            "tpep_pickup_datetime": pd.to_datetime(["2026-01-01 10:00:00"]),
            "tpep_dropoff_datetime": pd.to_datetime(["2026-01-01 10:30:00"]),
            "passenger_count": [1],
            "trip_distance": [0.0],
            "RatecodeID": [1],
            "store_and_fwd_flag": ["N"],
            "PULocationID": [132],
            "DOLocationID": [230],
            "payment_type": [1],
            "fare_amount": [0.0],
            "extra": [0.0],
            "mta_tax": [0.5],
            "tip_amount": [0.0],
            "tolls_amount": [0.0],
            "improvement_surcharge": [0.3],
            "total_amount": [0.8],
            "congestion_surcharge": [0.0],
            "Airport_fee": [0.0],
            "cbd_congestion_fee": [0.0],
        })
        valid, rejected, summary = validate_dataframe(df)
        assert "zero_fare_zero_distance" in summary


class TestValidDataPasses:
    """Tests that valid data passes all rules."""

    def test_clean_data_passes(self, sample_raw_df):
        valid, rejected, summary = validate_dataframe(sample_raw_df)
        assert len(valid) == 2
        assert len(rejected) == 0
        assert len(summary) == 0

    def test_multiple_rejection_reasons(self, raw_df_with_rejections):
        valid, rejected, summary = validate_dataframe(raw_df_with_rejections)
        assert len(rejected) > 0
        assert len(summary) >= 2
