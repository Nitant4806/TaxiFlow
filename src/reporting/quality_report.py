def generate_quality_report(
    original_df,
    clean_df,
    rejected_df,
):
    total_records = len(original_df)
    clean_records = len(clean_df)
    rejected_records = len(rejected_df)

    success_rate = (
        (clean_records / total_records) * 100
        if total_records > 0
        else 0
    )

    report = {
        "total_records": total_records,
        "clean_records": clean_records,
        "rejected_records": rejected_records,
        "success_rate": round(success_rate, 2),
    }

    return report