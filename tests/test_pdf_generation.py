from pathlib import Path
import pandas as pd

from app.services.chart_generator import generate_charts
from app.services.data_analysis import analyze_dataframe
from app.services.pdf_generator import generate_pdf_report


def test_chart_and_pdf_generation(tmp_path, sample_sales_df):
    analysis = analyze_dataframe(sample_sales_df)
    charts_dir = tmp_path / "charts"
    reports_dir = tmp_path / "reports"

    charts = generate_charts(analysis, charts_dir, requested_types=["bar", "pie", "line"])
    assert len(charts) == 3
    for c in charts:
        assert Path(c["path"]).exists()

    filename, filepath = generate_pdf_report(
        report_title="Q1 Sales Executive Report",
        reporting_period="Jan 2026",
        analysis=analysis,
        charts=charts,
        reports_dir=reports_dir,
        description="Automated test report",
        include_tables=True,
    )
    pdf = Path(filepath)
    assert pdf.exists()
    assert filename.endswith(".pdf")
    assert pdf.stat().st_size > 2000


def test_large_dataset_pdf_truncation(tmp_path):
    large_df = pd.DataFrame(
        {
            "Date": [f"2026-01-{(i % 28) + 1:02d}" for i in range(500)],
            "Department": ["Sales" if i % 2 == 0 else "Marketing" for i in range(500)],
            "Sales": [100.0 + i for i in range(500)],
        }
    )
    analysis = analyze_dataframe(large_df, max_table_rows=25)
    assert analysis["truncated_rows"] is True
    assert len(analysis["table_rows"]) == 25

    _, filepath = generate_pdf_report(
        report_title="Large Dataset Report",
        reporting_period="2026",
        analysis=analysis,
        charts=[],
        reports_dir=tmp_path,
    )
    assert Path(filepath).exists()
