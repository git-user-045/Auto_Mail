from unittest.mock import MagicMock, patch
import pandas as pd
import pytest
import requests

from app.services.data_collection import (
    DataCollectionError,
    collect_from_api,
    collect_from_csv,
    collect_from_excel,
)


def test_collect_from_csv_success(tmp_path):
    csv_file = tmp_path / "sales.csv"
    csv_file.write_text("Date,Department,Sales\n2026-01-01,Tech,1000\n", encoding="utf-8")
    df = collect_from_csv(csv_file)
    assert len(df) == 1
    assert list(df.columns) == ["Date", "Department", "Sales"]


def test_collect_from_csv_latin1(tmp_path):
    csv_file = tmp_path / "latin1.csv"
    csv_file.write_bytes("City,Sales\nSão Paulo,500\n".encode("latin-1"))
    df = collect_from_csv(csv_file)
    assert len(df) == 1


def test_collect_from_csv_empty_raises(tmp_path):
    empty_file = tmp_path / "empty.csv"
    empty_file.write_text("", encoding="utf-8")
    with pytest.raises(DataCollectionError, match="empty"):
        collect_from_csv(empty_file)


def test_collect_from_excel_success_and_missing_sheet(tmp_path):
    xlsx_file = tmp_path / "report.xlsx"
    df_in = pd.DataFrame({"Department": ["Sales"], "Amount": [250]})
    with pd.ExcelWriter(xlsx_file, engine="openpyxl") as writer:
        df_in.to_excel(writer, sheet_name="Q1", index=False)

    df_out, sheet = collect_from_excel(xlsx_file, sheet_name="Q1")
    assert sheet == "Q1"
    assert len(df_out) == 1

    with pytest.raises(DataCollectionError, match="not found"):
        collect_from_excel(xlsx_file, sheet_name="NonExistent")


def test_collect_from_api_success():
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"data": [{"id": 1, "sales": 400}, {"id": 2, "sales": 600}]}
    mock_resp.raise_for_status.return_value = None

    with patch("app.services.data_collection.requests.get", return_value=mock_resp):
        df = collect_from_api("https://api.example.com/sales")
        assert len(df) == 2
        assert "sales" in df.columns


def test_collect_from_api_timeout_and_invalid_json():
    with patch("app.services.data_collection.requests.get", side_effect=requests.exceptions.Timeout):
        with pytest.raises(DataCollectionError, match="timed out"):
            collect_from_api("https://api.example.com/sales")

    bad_resp = MagicMock()
    bad_resp.raise_for_status.return_value = None
    bad_resp.json.side_effect = ValueError("No JSON")
    with patch("app.services.data_collection.requests.get", return_value=bad_resp):
        with pytest.raises(DataCollectionError, match="not valid JSON"):
            collect_from_api("https://api.example.com/sales")
