import pandas as pd
import time

from src.cleaning.cleaner import clean_dataset
from src.config.settings import settings
from src.reporting.report_writer import (
    display_quality_report,
    save_quality_report,
)
from src.reporting.quality_report import generate_quality_report
from src.utils.logger import logger
from src.validation.validator import validate_req_col

start_time = time.perf_counter()
def main():

    logger.info("Pipeline Started")

    # Read dataset
    df = pd.read_parquet(settings.RAW_DATA_PATH)

    # Validate
    validate_req_col(df)

    # Clean
    clean_df, rejected_df = clean_dataset(df)

    # Generate report
    report = generate_quality_report(
        df,
        clean_df,
        rejected_df,
    )

    # Save report
    display_quality_report(report)
    save_quality_report(report)

    
    execution_time = time.perf_counter() - start_time

    logger.info(f"Execution Time: {execution_time:.2f} seconds")
    logger.info("Pipeline Finished Successfully")


if __name__ == "__main__":
    main()