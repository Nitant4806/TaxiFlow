import pandas as pd
def validate_req_col(df: pd.DataFrame)->bool:
    required_columns=[ 
        "VendorID",
        "tpep_pickup_datetime",
        "tpep_dropoff_datetime",
        "fare_amount",
        "total_amount"
    ]
    missing_columns=[]
    for col in required_columns:
        if col not in df.columns:
            missing_columns.append(col)

    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    return True