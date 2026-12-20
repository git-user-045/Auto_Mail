import re
from pathlib import Path
from email_validator import EmailNotValidError, validate_email as _validate_email

ALLOWED_EXTENSIONS = {"csv", "xlsx"}


def is_valid_email(email: str) -> tuple[bool, str]:
    """Validate an email address syntax and normalize it."""
    if not email or not isinstance(email, str):
        return False, "Email address is required."
    try:
        info = _validate_email(email.strip(), check_deliverability=False)
        return True, info.normalized
    except EmailNotValidError as exc:
        return False, str(exc)


def is_allowed_file(filename: str, allowed: set[str] | None = None) -> bool:
    allowed_set = allowed or ALLOWED_EXTENSIONS
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in allowed_set


def safe_resolve_path(base_dir: str | Path, target_path: str | Path) -> Path:
    """Prevent path traversal by ensuring target_path resolves within base_dir."""
    base = Path(base_dir).resolve()
    target = Path(target_path).resolve()
    if target != base and base not in target.parents:
        raise ValueError("Invalid file path: path traversal detected.")
    return target


def is_valid_http_url(url: str) -> bool:
    if not url or not isinstance(url, str):
        return False
    pattern = re.compile(r"^https?://[^\s/$.?#].[^\s]*$", re.IGNORECASE)
    return bool(pattern.match(url.strip()))
