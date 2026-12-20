from typing import Any
import pandas as pd

SALES_COL_CANDIDATES = ("sales", "revenue", "amount", "total", "price", "income", "profit", "value")
CATEGORY_COL_CANDIDATES = ("department", "category", "region", "product", "segment", "team", "channel", "type")
DATE_COL_CANDIDATES = ("date", "order_date", "created_at", "timestamp", "month", "day")


def _find_matching_column(columns: list[str], candidates: tuple[str, ...]) -> str | None:
    lower_map = {c.lower(): c for c in columns}
    for cand in candidates:
        if cand in lower_map:
            return lower_map[cand]
    for cand in candidates:
        for col_lower, orig in lower_map.items():
            if cand in col_lower:
                return orig
    return None


def analyze_dataframe(df: pd.DataFrame, max_table_rows: int = 50) -> dict[str, Any]:
    """Analyze a cleaned DataFrame and compute KPIs, summaries, and chart datasets."""
    if df is None or df.empty:
        return {
            "is_sales_dataset": False,
            "total_records": 0,
            "total_columns": 0,
            "kpis": [{"label": "Total Records", "value": "0"}],
            "executive_summary": "The dataset contains no records to analyze.",
            "numeric_summary": [],
            "category_breakdown": None,
            "trend_data": None,
            "table_columns": [],
            "table_rows": [],
            "truncated_rows": False,
        }

    cols = list(df.columns)
    total_records = int(len(df))
    total_columns = int(len(cols))

    numeric_cols = [c for c in cols if pd.api.types.is_numeric_dtype(df[c])]
    categorical_cols = [
        c for c in cols
        if not pd.api.types.is_numeric_dtype(df[c]) and df[c].nunique(dropna=True) <= 50
    ]

    sales_col = _find_matching_column(numeric_cols, SALES_COL_CANDIDATES)
    is_sales = sales_col is not None
    primary_metric_col = sales_col or (numeric_cols[0] if numeric_cols else None)

    category_col = _find_matching_column(categorical_cols, CATEGORY_COL_CANDIDATES)
    if not category_col and categorical_cols:
        # Pick a categorical column that isn't a date column
        non_date_cats = [c for c in categorical_cols if not any(d in c.lower() for d in DATE_COL_CANDIDATES)]
        category_col = non_date_cats[0] if non_date_cats else categorical_cols[0]

    date_col = _find_matching_column(cols, DATE_COL_CANDIDATES)

    # Compute KPIs
    kpis: list[dict[str, str]] = [{"label": "Total Records", "value": f"{total_records:,}"}]

    metric_total = metric_avg = metric_max = metric_min = None
    if primary_metric_col:
        series = df[primary_metric_col].dropna()
        if not series.empty:
            metric_total = float(series.sum())
            metric_avg = float(series.mean())
            metric_max = float(series.max())
            metric_min = float(series.min())
            prefix = "Sales" if is_sales else primary_metric_col
            kpis.extend(
                [
                    {"label": f"Total {prefix}", "value": f"{metric_total:,.2f}"},
                    {"label": f"Average {prefix}", "value": f"{metric_avg:,.2f}"},
                    {"label": f"Highest {prefix}", "value": f"{metric_max:,.2f}"},
                    {"label": f"Lowest {prefix}", "value": f"{metric_min:,.2f}"},
                ]
            )
    else:
        kpis.append({"label": "Total Columns", "value": str(total_columns)})

    # Numeric summary table
    numeric_summary: list[dict[str, Any]] = []
    for ncol in numeric_cols[:8]:
        s = df[ncol].dropna()
        if s.empty:
            continue
        numeric_summary.append(
            {
                "column": ncol,
                "count": int(s.count()),
                "sum": round(float(s.sum()), 2),
                "mean": round(float(s.mean()), 2),
                "min": round(float(s.min()), 2),
                "max": round(float(s.max()), 2),
            }
        )

    # Category breakdown for bar & pie charts
    category_breakdown: dict[str, Any] | None = None
    if category_col:
        if primary_metric_col:
            grouped = (
                df.groupby(category_col, dropna=False)[primary_metric_col]
                .sum()
                .sort_values(ascending=False)
                .head(10)
            )
            category_breakdown = {
                "category_column": category_col,
                "metric_column": primary_metric_col,
                "labels": [str(k) for k in grouped.index.tolist()],
                "values": [round(float(v), 2) for v in grouped.values.tolist()],
            }
        else:
            counts = df[category_col].value_counts().head(10)
            category_breakdown = {
                "category_column": category_col,
                "metric_column": "Record Count",
                "labels": [str(k) for k in counts.index.tolist()],
                "values": [int(v) for v in counts.values.tolist()],
            }

    # Date-wise trend for line chart
    trend_data: dict[str, Any] | None = None
    if date_col and primary_metric_col:
        temp = df[[date_col, primary_metric_col]].dropna().copy()
        if not temp.empty:
            grouped_trend = (
                temp.groupby(date_col)[primary_metric_col]
                .sum()
                .sort_index()
                .tail(30)
            )
            if len(grouped_trend) >= 2:
                trend_data = {
                    "date_column": date_col,
                    "metric_column": primary_metric_col,
                    "labels": [str(k) for k in grouped_trend.index.tolist()],
                    "values": [round(float(v), 2) for v in grouped_trend.values.tolist()],
                }

    # Executive summary grounded strictly in computed metrics
    summary_parts = [
        f"This report analyzes {total_records:,} cleaned record(s) across {total_columns} column(s)."
    ]
    if primary_metric_col and metric_total is not None:
        summary_parts.append(
            f"The primary metric '{primary_metric_col}' totals {metric_total:,.2f} "
            f"with an average of {metric_avg:,.2f} (ranging from {metric_min:,.2f} to {metric_max:,.2f})."
        )
    if category_breakdown and category_breakdown["labels"]:
        top_cat = category_breakdown["labels"][0]
        top_val = category_breakdown["values"][0]
        summary_parts.append(
            f"By '{category_breakdown['category_column']}', the leading segment is '{top_cat}' "
            f"at {top_val:,.2f} ({category_breakdown['metric_column']})."
        )
    if trend_data and len(trend_data["values"]) >= 2:
        first_v, last_v = trend_data["values"][0], trend_data["values"][-1]
        direction = "increased" if last_v > first_v else ("decreased" if last_v < first_v else "remained flat")
        summary_parts.append(
            f"Across {len(trend_data['labels'])} recorded periods in '{trend_data['date_column']}', "
            f"'{trend_data['metric_column']}' {direction} from {first_v:,.2f} to {last_v:,.2f}."
        )

    # Preview table (bounded for PDF safety)
    preview_cols = cols[:8]
    preview_df = df[preview_cols].head(max_table_rows)
    table_rows = [[str(val) for val in row] for row in preview_df.values.tolist()]

    return {
        "is_sales_dataset": is_sales,
        "total_records": total_records,
        "total_columns": total_columns,
        "primary_metric_column": primary_metric_col,
        "kpis": kpis,
        "executive_summary": " ".join(summary_parts),
        "numeric_summary": numeric_summary,
        "category_breakdown": category_breakdown,
        "trend_data": trend_data,
        "table_columns": [str(c) for c in preview_cols],
        "table_rows": table_rows,
        "truncated_rows": total_records > max_table_rows,
    }
