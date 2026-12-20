from pathlib import Path
import pandas as pd
import requests

from app.utils.logger import get_logger
from app.utils.validators import is_valid_http_url

logger = get_logger("data_collection")


class DataCollectionError(Exception):
    """Raised when collecting data from a file or API fails."""


def collect_from_csv(file_path: str | Path) -> pd.DataFrame:
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise DataCollectionError("CSV file not found.")
    if path.stat().st_size == 0:
        raise DataCollectionError("The uploaded CSV file is empty.")

    encodings = ["utf-8", "utf-8-sig", "latin-1", "cp1252"]
    last_error = None
    for enc in encodings:
        try:
            df = pd.read_csv(path, encoding=enc)
            if df.empty and len(df.columns) == 0:
                raise DataCollectionError("CSV file contains no columns or data.")
            if len(df) == 0:
                raise DataCollectionError("CSV file contains headers but no data rows.")
            logger.info("Loaded CSV '%s' (%d rows, %d cols) with encoding=%s", path.name, len(df), len(df.columns), enc)
            return df
        except UnicodeDecodeError as exc:
            last_error = exc
            continue
        except pd.errors.EmptyDataError as exc:
            raise DataCollectionError("CSV file is empty or has no parseable columns.") from exc
        except pd.errors.ParserError as exc:
            raise DataCollectionError(f"Malformed CSV format: {exc}") from exc

    raise DataCollectionError(f"Unable to decode CSV file with supported encodings: {last_error}")


def get_excel_sheet_names(file_path: str | Path) -> list[str]:
    path = Path(file_path)
    if not path.exists():
        raise DataCollectionError("Excel file not found.")
    try:
        with pd.ExcelFile(path, engine="openpyxl") as xl:
            return list(xl.sheet_names)
    except Exception as exc:
        raise DataCollectionError(f"Unable to read Excel workbook: {exc}") from exc


def collect_from_excel(file_path: str | Path, sheet_name: str | None = None) -> tuple[pd.DataFrame, str]:
    path = Path(file_path)
    if not path.exists() or not path.is_file():
        raise DataCollectionError("Excel file not found.")
    if path.stat().st_size == 0:
        raise DataCollectionError("The uploaded Excel file is empty.")

    try:
        with pd.ExcelFile(path, engine="openpyxl") as xl:
            sheets = xl.sheet_names
            if not sheets:
                raise DataCollectionError("Excel workbook contains no worksheets.")
            target_sheet = sheet_name if sheet_name in sheets else sheets[0]
            if sheet_name and sheet_name not in sheets:
                raise DataCollectionError(
                    f"Worksheet '{sheet_name}' not found. Available sheets: {', '.join(sheets)}"
                )
            df = pd.read_excel(xl, sheet_name=target_sheet)
    except DataCollectionError:
        raise
    except Exception as exc:
        raise DataCollectionError(f"Failed to read Excel file: {exc}") from exc

    if df.empty:
        raise DataCollectionError(f"Worksheet '{target_sheet}' contains no data.")

    logger.info(
        "Loaded Excel '%s' [sheet=%s] (%d rows, %d cols)",
        path.name,
        target_sheet,
        len(df),
        len(df.columns),
    )
    return df, target_sheet


def collect_from_api(
    url: str,
    headers: dict[str, str] | None = None,
    timeout: int = 15,
) -> pd.DataFrame:
    if not is_valid_http_url(url):
        raise DataCollectionError("Invalid API URL. Must start with http:// or https://.")

    try:
        response = requests.get(url.strip(), headers=headers or {}, timeout=timeout)
        response.raise_for_status()
    except requests.exceptions.Timeout as exc:
        raise DataCollectionError(f"API request timed out after {timeout}s.") from exc
    except requests.exceptions.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "unknown"
        raise DataCollectionError(f"API returned HTTP error {status}.") from exc
    except requests.exceptions.RequestException as exc:
        raise DataCollectionError(f"API request failed: {exc}") from exc

    try:
        payload = response.json()
    except ValueError as exc:
        raise DataCollectionError("API response is not valid JSON.") from exc

    records = None
    if isinstance(payload, list):
        records = payload
    elif isinstance(payload, dict):
        for key in ("data", "results", "items", "records", "rows"):
            if isinstance(payload.get(key), list):
                records = payload[key]
                break
        if records is None and payload:
            records = [payload]

    if not records:
        raise DataCollectionError("API JSON response contained no tabular records.")

    df = pd.json_normalize(records)
    if df.empty:
        raise DataCollectionError("Parsed API dataset is empty.")

    logger.info("Fetched API data from '%s' (%d rows, %d cols)", url, len(df), len(df.columns))
    return df
