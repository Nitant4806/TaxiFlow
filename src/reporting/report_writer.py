import json
from pathlib import Path


def display_quality_report(report: dict):
    print("\n========== Data Quality Report ==========")
    print(f"Total Records    : {report['total_records']:,}")
    print(f"Clean Records    : {report['clean_records']:,}")
    print(f"Rejected Records : {report['rejected_records']:,}")
    print(f"Success Rate     : {report['success_rate']}%")
    if "rows_loaded" in report:
        print(f"Rows Loaded      : {report['rows_loaded']:,}")

    if "rejection_reasons" in report and report["rejection_reasons"]:
        print("\n---------- Rejection Breakdown ----------")
        total = report["total_records"] or 1
        for reason, count in report["rejection_reasons"].items():
            pct = (count / total) * 100
            print(f"  {reason:<35} {count:>8,}  ({pct:.2f}%)")

    print("=========================================\n")


def save_quality_report(report: dict):
    reports_dir = Path("reports")
    reports_dir.mkdir(exist_ok=True)

    output_file = reports_dir / "quality_report.json"

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)
