import json
import uuid
from datetime import datetime, timezone
from pathlib import Path


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def generate_unique_filename(prefix: str, extension: str) -> str:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    short_id = uuid.uuid4().hex[:8]
    ext = extension.lstrip(".")
    return f"{prefix}_{timestamp}_{short_id}.{ext}"


def safe_json_loads(raw: str | None, default=None):
    if not raw:
        return default if default is not None else {}
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return default if default is not None else {}


def ensure_directories(app) -> None:
    for key in (
        "UPLOAD_FOLDER",
        "PROCESSED_FOLDER",
        "REPORTS_FOLDER",
        "CHARTS_FOLDER",
        "LOGS_FOLDER",
    ):
        path = Path(app.config[key])
        path.mkdir(parents=True, exist_ok=True)
