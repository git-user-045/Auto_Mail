from typing import Any
import pandas as pd


def validate_dataframe(df: pd.DataFrame) -> dict[str, Any]:
    """Inspect a DataFrame and return a structured validation report."""
    if df is None or df.empty or len(df.columns) == 0:
        return {
            "status": "invalid",
            "row_count": 0,
            "column_count": 0,
            "duplicate_rows": 0,
            "total_missing_cells": 0,
            "columns": [],
            "issues": ["Dataset is empty or has no columns."],
        }

    row_count = int(len(df))
    column_count = int(len(df.columns))
    duplicate_rows = int(df.duplicated().sum())
    total_missing_cells = int(df.isna().sum().sum())

    issues: list[str] = []
    status = "valid"

    if duplicate_rows > 0:
        issues.append(f"Found {duplicate_rows} exact duplicate row(s).")
        status = "warning"

    columns_meta: list[dict[str, Any]] = []
    for col in df.columns:
        series = df[col]
        missing_count = int(series.isna().sum())
        missing_pct = round((missing_count / row_count) * 100, 2) if row_count > 0 else 0.0
        if missing_count == row_count:
            issues.append(f"Column '{col}' is completely empty (100% missing).")
            status = "warning"
        elif missing_count > 0:
            issues.append(f"Column '{col}' has {missing_count} missing value(s) ({missing_pct}%).")
            if status == "valid":
                status = "warning"

        sample_vals = [str(v) for v in series.dropna().head(3).tolist()]
        columns_meta.append(
            {
                "name": str(col),
                "dtype": str(series.dtype),
                "missing_count": missing_count,
                "missing_pct": missing_pct,
                "unique_count": int(series.nunique(dropna=True)),
                "sample_values": sample_vals,
            }
        )

    if any(str(c).startswith("Unnamed:") for c in df.columns):
        issues.append("One or more columns have auto-generated 'Unnamed' headers.")
        if status == "valid":
            status = "warning"

    return {
        "status": status,
        "row_count": row_count,
        "column_count": column_count,
        "duplicate_rows": duplicate_rows,
        "total_missing_cells": total_missing_cells,
        "columns": columns_meta,
        "issues": issues,
    }
