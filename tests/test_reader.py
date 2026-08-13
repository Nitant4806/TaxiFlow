"""Tests for src/ingestion/reader.py — parquet reading."""

import pandas as pd
import pytest

from src.ingestion.reader import read_parquet


class TestReadParquet:
    """Tests for read_parquet function."""

    def test_reads_existing_file(self, tmp_path):
        df = pd.DataFrame({"col1": [1, 2], "col2": ["a", "b"]})
        path = tmp_path / "test.parquet"
        df.to_parquet(path, index=False)

        result = read_parquet(str(path))
        assert len(result) == 2
        assert list(result.columns) == ["col1", "col2"]

    def test_file_not_found_raises(self):
        with pytest.raises(FileNotFoundError, match="not found"):
            read_parquet("/nonexistent/path/data.parquet")

    def test_empty_file_raises(self, tmp_path):
        df = pd.DataFrame()
        path = tmp_path / "empty.parquet"
        df.to_parquet(path, index=False)

        with pytest.raises(ValueError, match="empty"):
            read_parquet(str(path))

    def test_read_sample_data(self):
        result = read_parquet("data/raw/yellow_tripdata_2026-01.parquet")
        assert len(result) > 0
        assert "VendorID" in result.columns
        assert "fare_amount" in result.columns
