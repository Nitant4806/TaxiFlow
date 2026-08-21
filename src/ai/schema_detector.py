"""AI-powered schema detector — auto-generates pipeline config for any dataset.

Uses Google Gemini REST API (free) to analyze a DataFrame sample and produce
validation rules, column mappings, and cleaning strategies.

Usage:
    from src.ai.schema_detector import detect_schema
    config = detect_schema(df)
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pandas as pd
import requests
import yaml

from src.config.settings import settings
from src.utils.logger import logger

GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash:generateContent"
MAX_RETRIES = 3


def _call_gemini(prompt: str) -> str:
    """Call Gemini REST API with retry + exponential backoff."""
    import random

    api_key = settings.GOOGLE_API_KEY
    if not api_key:
        raise ValueError(
            "GOOGLE_API_KEY not set. Get free key at: "
            "https://aistudio.google.com/apikey"
        )

    url = f"{GEMINI_API_URL}?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "maxOutputTokens": 4096,
        },
    }

    for attempt in range(MAX_RETRIES):
        try:
            response = requests.post(url, json=payload, timeout=60)

            if response.status_code == 503:
                wait = (2 ** attempt) + random.uniform(0, 1)
                logger.warning(f"Gemini unavailable (503). Retry {attempt + 1}/{MAX_RETRIES} in {wait:.1f}s...")
                time.sleep(wait)
                continue

            response.raise_for_status()
            data = response.json()
            return data["candidates"][0]["content"]["parts"][0]["text"]

        except requests.exceptions.Timeout:
            wait = (2 ** attempt) + random.uniform(0, 1)
            logger.warning(f"Gemini timeout. Retry {attempt + 1}/{MAX_RETRIES} in {wait:.1f}s...")
            time.sleep(wait)
            continue

    raise RuntimeError("Gemini API unavailable after 3 attempts. Try again later.")


def _build_prompt(df: pd.DataFrame) -> str:
    """Build prompt with column stats + small sample (not full dataset)."""
    # Only send 10 representative rows
    sample = df.head(10).to_string()

    stats = []
    for col in df.columns:
        dtype = str(df[col].dtype)
        null_pct = round(df[col].isna().mean() * 100, 1)
        nunique = df[col].nunique()
        # Add sample values for text columns
        if df[col].dtype == "object":
            top_vals = df[col].dropna().head(3).tolist()
            stats.append(f"  {col}: dtype={dtype}, nulls={null_pct}%, unique={nunique}, sample={top_vals}")
        else:
            stats.append(f"  {col}: dtype={dtype}, nulls={null_pct}%, unique={nunique}")

    stats_str = "\n".join(stats)

    return f"""Analyze this dataset and generate a pipeline config in JSON format.

DATASET SAMPLE (first 5 rows):
{sample}

COLUMN STATISTICS:
{stats_str}

Total rows: {len(df):,}

Generate a JSON config with these exact fields:
{{
  "source_name": "descriptive name for this dataset",
  "columns": {{
    "pickup_datetime": "column name for pickup/start time (or null)",
    "dropoff_datetime": "column name for dropoff/end time (or null)",
    "fare": "column name for fare/price (or null)",
    "distance": "column name for distance (or null)",
    "passenger_count": "column name for passenger count (or null)",
    "payment_type": "column name for payment type (or null)",
    "location_id": "column name for location/zone (or null)"
  }},
  "drop_columns": ["list of columns to drop (IDs, coordinates, raw strings)"],
  "validations": [
    {{
      "column": "column_name",
      "rule": "range",
      "min": 0,
      "max": 500,
      "reject_reason": "descriptive_reason"
    }}
  ],
  "null_strategies": {{
    "column_name": "fill_value or 'mean' or 'median' or 'mode'"
  }},
  "date_columns": ["columns to parse as datetime"],
  "int_columns": ["columns to cast as integer"],
  "float_columns": ["columns to cast as float"]
}}

Rules:
- Only include columns that ACTUALLY EXIST in the dataset
- Min/max should be reasonable for the data type
- null_strategies: use 0 for numeric, 'Unknown' for categorical
- Return ONLY valid JSON, no markdown, no explanation
"""


def detect_schema(df: pd.DataFrame, save_path: str | None = None) -> dict:
    """Analyze DataFrame with AI and generate pipeline config."""
    logger.info(f"AI analyzing schema for {len(df):,} rows, {len(df.columns)} columns")

    prompt = _build_prompt(df)
    raw_text = _call_gemini(prompt).strip()

    # Extract JSON from response
    if "```json" in raw_text:
        raw_text = raw_text.split("```json")[1].split("```")[0].strip()
    elif "```" in raw_text:
        raw_text = raw_text.split("```")[1].split("```")[0].strip()

    config = json.loads(raw_text)
    config["_source_rows"] = len(df)
    config["_source_columns"] = list(df.columns)

    logger.info(f"AI detected: {config.get('source_name', 'unknown')}")
    logger.info(f"  Columns mapped: {len([v for v in config.get('columns', {}).values() if v])}")
    logger.info(f"  Validations: {len(config.get('validations', []))}")
    logger.info(f"  Drop columns: {len(config.get('drop_columns', []))}")

    if save_path is None:
        save_path = "src/ai/generated_config.yaml"

    Path(save_path).parent.mkdir(parents=True, exist_ok=True)
    with open(save_path, "w", encoding="utf-8") as f:
        yaml.dump(config, f, default_flow_style=False, allow_unicode=True)
    logger.info(f"Config saved to {save_path}")

    return config


def apply_config(df: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Apply AI-generated config to clean the DataFrame."""
    working = df.copy()

    # 1. Drop columns
    drop_cols = config.get("drop_columns", [])
    existing_drops = [c for c in drop_cols if c in working.columns]
    if existing_drops:
        working = working.drop(columns=existing_drops)
        logger.info(f"Dropped {len(existing_drops)} columns")

    # 2. Parse dates
    for col in config.get("date_columns", []):
        if col in working.columns:
            working[col] = pd.to_datetime(working[col], errors="coerce")

    # 3. Cast types
    for col in config.get("int_columns", []):
        if col in working.columns:
            working[col] = pd.to_numeric(working[col], errors="coerce").astype("Int64")

    for col in config.get("float_columns", []):
        if col in working.columns:
            working[col] = pd.to_numeric(working[col], errors="coerce")

    # 4. Handle nulls
    null_strategies = config.get("null_strategies", {})
    for col, strategy in null_strategies.items():
        if col in working.columns:
            mask = working[col].isna()
            if mask.any():
                if strategy == "mean":
                    working.loc[mask, col] = working[col].mean()
                elif strategy == "median":
                    working.loc[mask, col] = working[col].median()
                elif strategy == "mode":
                    working.loc[mask, col] = working[col].mode().iloc[0]
                else:
                    working.loc[mask, col] = strategy
                logger.info(f"Filled {mask.sum():,} nulls in '{col}' with {strategy}")

    # 5. Log validation warnings
    validations = config.get("validations", [])
    for v in validations:
        col = v.get("column")
        if col and col in working.columns and v.get("rule") == "range":
            vmin = v.get("min")
            vmax = v.get("max")
            if vmin is not None:
                below = (working[col] < vmin).sum()
                if below > 0:
                    logger.warning(f"Validation: {below:,} rows below {vmin} in '{col}'")
            if vmax is not None:
                above = (working[col] > vmax).sum()
                if above > 0:
                    logger.warning(f"Validation: {above:,} rows above {vmax} in '{col}'")

    logger.info(f"Applied config — {len(working.columns)} columns, {len(working):,} rows")
    return working


# ── CLI ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python -m src.ai.schema_detector <parquet_or_csv_file>")
        sys.exit(1)

    path = sys.argv[1]
    logger.info(f"Reading: {path}")

    if path.endswith(".csv"):
        df = pd.read_csv(path)
    else:
        df = pd.read_parquet(path)

    config = detect_schema(df)
    cleaned = apply_config(df, config)

    print(f"\nOriginal: {len(df):,} rows, {len(df.columns)} columns")
    print(f"Cleaned:  {len(cleaned):,} rows, {len(cleaned.columns)} columns")
    print(f"\nConfig saved to: src/ai/generated_config.yaml")
