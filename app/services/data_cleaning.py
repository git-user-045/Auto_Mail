from typing import Any
import numpy as np
import pandas as pd

DATE_COLUMN_HINTS = ("date", "time", "created", "updated", "timestamp", "day", "month")


def clean_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean a DataFrame using documented, reproducible rules."""
    if df is None or df.empty:
        return df.copy() if df is not None else pd.DataFrame(), {
            "initial_rows": 0,
            "final_rows": 0,
            "empty_rows_removed": 0,
            "duplicates_removed": 0,
            "rules_applied": ["No cleaning applied: dataset is empty."],
        }

    cleaned = df.copy()
    initial_rows = int(len(cleaned))
    rules_applied: list[str] = []

    # 1. Normalize column names (strip whitespace)
    cleaned.columns = [str(c).strip() for c in cleaned.columns]
    rules_applied.append("Trimmed leading/trailing whitespace from column headers.")

    # 2. Strip whitespace from string/object cells and convert empty strings to NaN
    for col in cleaned.select_dtypes(include=["object", "string"]).columns:
        cleaned[col] = cleaned[col].apply(
            lambda x: x.strip() if isinstance(x, str) else x
        )
        cleaned[col] = cleaned[col].replace({"": np.nan, "N/A": np.nan, "null": np.nan, "NULL": np.nan})

    # 3. Drop completely empty rows
    before_empty = len(cleaned)
    cleaned = cleaned.dropna(how="all")
    empty_rows_removed = int(before_empty - len(cleaned))
    if empty_rows_removed > 0:
        rules_applied.append(f"Removed {empty_rows_removed} completely empty row(s).")

    # 4. Drop exact duplicate rows
    before_dup = len(cleaned)
    cleaned = cleaned.drop_duplicates()
    duplicates_removed = int(before_dup - len(cleaned))
    if duplicates_removed > 0:
        rules_applied.append(f"Removed {duplicates_removed} exact duplicate row(s).")

    # 5. Coerce currency/numeric-like object columns & normalize date columns
    for col in cleaned.columns:
        series = cleaned[col]
        if pd.api.types.is_numeric_dtype(series):
            continue

        non_null = series.dropna()
        if non_null.empty:
            continue

        col_lower = col.lower()
        # Try date parsing for columns with date-related names
        if any(hint in col_lower for hint in DATE_COLUMN_HINTS):
            parsed_dates = pd.to_datetime(non_null, errors="coerce", format="mixed")
            if parsed_dates.notna().mean() >= 0.7:
                cleaned[col] = pd.to_datetime(series, errors="coerce", format="mixed").dt.strftime("%Y-%m-%d")
                rules_applied.append(f"Normalized date column '{col}' to YYYY-MM-DD format.")
                continue

        # Try numeric coercion (strip $, commas, %)
        as_str = non_null.astype(str).str.replace(r"[$,%\s]", "", regex=True)
        parsed_num = pd.to_numeric(as_str, errors="coerce")
        if parsed_num.notna().mean() >= 0.8:
            cleaned[col] = pd.to_numeric(
                series.astype(str).str.replace(r"[$,%\s]", "", regex=True),
                errors="coerce",
            )
            rules_applied.append(f"Converted numeric-formatted column '{col}' to numeric type.")

    # 6. Documented missing value handling
    filled_numeric = []
    filled_categorical = []
    for col in cleaned.columns:
        missing = int(cleaned[col].isna().sum())
        if missing == 0:
            continue
        if pd.api.types.is_numeric_dtype(cleaned[col]):
            median_val = cleaned[col].median()
            fill_val = 0 if pd.isna(median_val) else float(median_val)
            cleaned[col] = cleaned[col].fillna(fill_val)
            filled_numeric.append(f"{col} (filled {missing} with median {fill_val:.2f})")
        else:
            cleaned[col] = cleaned[col].fillna("Unknown")
            filled_categorical.append(f"{col} (filled {missing} with 'Unknown')")

    if filled_numeric:
        rules_applied.append("Imputed missing numeric values: " + "; ".join(filled_numeric))
    if filled_categorical:
        rules_applied.append("Filled missing categorical values: " + "; ".join(filled_categorical))

    cleaned = cleaned.reset_index(drop=True)
    summary = {
        "initial_rows": initial_rows,
        "final_rows": int(len(cleaned)),
        "empty_rows_removed": empty_rows_removed,
        "duplicates_removed": duplicates_removed,
        "rules_applied": rules_applied,
    }
    return cleaned, summary
