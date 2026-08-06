import json
from pathlib import Path


def display_quality_report(report: dict):
    print("\n========== Data Quality Report ==========")
    print(f"Total Records    : {report['total_records']}")
    print(f"Clean Records    : {report['clean_records']}")
    print(f"Rejected Records : {report['rejected_records']}")
    print(f"Success Rate     : {report['success_rate']}%")
    print("=========================================\n")


def save_quality_report(report: dict):
    reports_dir = Path("reports")
    reports_dir.mkdir(exist_ok=True)

    output_file = reports_dir / "quality_report.json"

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)