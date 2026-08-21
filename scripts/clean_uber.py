"""Clean Uber dataset using AI-generated config."""
import pandas as pd
from src.ai.schema_detector import detect_schema, apply_config

df = pd.read_csv("data/raw/uber_trips_dataset_50k.csv")
config = detect_schema(df)
cleaned = apply_config(df, config)
cleaned.to_parquet("data/processed/clean_uber.parquet", index=False)
print(f"Saved: {len(cleaned):,} rows, {len(cleaned.columns)} columns")
