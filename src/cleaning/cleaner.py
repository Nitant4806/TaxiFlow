import pandas as pd


def clean_dataset(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Separate valid and invalid taxi records.

    Returns:
        clean_df: Valid records
        rejected_df: Invalid records
    """

    # Create a working copy (immutable pipeline)
    working_df = df.copy()

    # Create validation masks
    negative_fare_mask = working_df["fare_amount"] < 0
    negative_distance_mask = working_df["trip_distance"] < 0

    # Combine all invalid conditions
    invalid_mask = (
        negative_fare_mask
        | negative_distance_mask
    )

    # Split the dataframe
    rejected_df = working_df[invalid_mask].copy()
    clean_df = working_df[~invalid_mask].copy()

    return clean_df, rejected_df