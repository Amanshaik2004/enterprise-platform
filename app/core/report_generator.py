from __future__ import annotations

import csv
import logging
import os
import shutil
from datetime import datetime, timedelta
from typing import Any

logger = logging.getLogger(__name__)


def generate_csv(data: list[dict[str, Any]], columns: list[str], filepath: str) -> str:
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(data)
    logger.info("CSV report generated at %s", filepath)
    return filepath


def generate_xlsx(data: list[dict[str, Any]], columns: list[str], filepath: str) -> str:
    try:
        import openpyxl
        from openpyxl.utils import get_column_letter
    except ImportError:
        logger.warning("openpyxl not available, falling back to CSV")
        return generate_csv(data, columns, filepath.replace(".xlsx", ".csv"))

    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Report"

    for col_idx, col_name in enumerate(columns, 1):
        cell = sheet.cell(row=1, column=col_idx)
        cell.value = col_name
        cell.font = openpyxl.styles.Font(bold=True)

    for row_idx, row_data in enumerate(data, 2):
        for col_idx, col_name in enumerate(columns, 1):
            cell = sheet.cell(row=row_idx, column=col_idx)
            cell.value = row_data.get(col_name, "")

    workbook.save(filepath)
    logger.info("XLSX report generated at %s", filepath)
    return filepath


def generate_pdf(data: list[dict[str, Any]], columns: list[str], filepath: str) -> str:
    logger.warning("PDF generation is a placeholder. Falling back to CSV.")
    return generate_csv(data, columns, filepath.replace(".pdf", ".csv"))


def cleanup_old_reports(days: int = 7) -> int:
    report_dir = "/tmp/reports"
    if not os.path.exists(report_dir):
        return 0

    cutoff = datetime.utcnow() - timedelta(days=days)
    removed = 0

    for filename in os.listdir(report_dir):
        filepath = os.path.join(report_dir, filename)
        if os.path.isfile(filepath):
            mtime = datetime.fromtimestamp(os.path.getmtime(filepath))
            if mtime < cutoff:
                os.remove(filepath)
                removed += 1

    logger.info("Cleaned up %d old report files", removed)
    return removed
