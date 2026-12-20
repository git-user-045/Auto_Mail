import numpy as np
import pandas as pd

from app.services.data_analysis import analyze_dataframe
from app.services.data_cleaning import clean_dataframe
from app.services.data_validation import validate_dataframe


def test_validation_and_cleaning_pipeline():
    raw_df = pd.DataFrame(
        {
            " Date ": ["2026-01-01", "2026-01-01", "2026-01-02", None],
            "Department": ["Sales", "Sales", "Marketing", None],
            "Sales": ["$1,000.00", "$1,000.00", "$500.50", None],
        }
    )
    val_report = validate_dataframe(raw_df)
    assert val_report["status"] == "warning"
    assert val_report["duplicate_rows"] == 1

    cleaned_df, summary = clean_dataframe(raw_df)
    assert summary["duplicates_removed"] == 1
    assert summary["empty_rows_removed"] == 1
    assert len(cleaned_df) == 2
    assert pd.api.types.is_numeric_dtype(cleaned_df["Sales"])
    assert cleaned_df["Sales"].sum() == 1500.50


def test_analysis_sales_and_generic_datasets(sample_sales_df):
    sales_analysis = analyze_dataframe(sample_sales_df)
    assert sales_analysis["is_sales_dataset"] is True
    assert sales_analysis["total_records"] == 4
    kpi_labels = [k["label"] for k in sales_analysis["kpis"]]
    assert "Total Sales" in kpi_labels
    assert sales_analysis["category_breakdown"]["labels"][0] == "Electronics"
    assert sales_analysis["trend_data"] is not None

    # Generic non-sales dataset
    generic_df = pd.DataFrame({"Team": ["Alpha", "Beta"], "Tickets": [12, 18]})
    gen_analysis = analyze_dataframe(generic_df)
    assert gen_analysis["is_sales_dataset"] is False
    assert gen_analysis["total_records"] == 2
    assert len(gen_analysis["numeric_summary"]) == 1


def test_analysis_empty_dataframe():
    empty_analysis = analyze_dataframe(pd.DataFrame())
    assert empty_analysis["total_records"] == 0
    assert "no records" in empty_analysis["executive_summary"].lower()
