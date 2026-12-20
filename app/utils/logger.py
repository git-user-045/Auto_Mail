import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


def setup_logging(app) -> logging.Logger:
    """Configure rotating file and console logging without exposing secrets."""
    logs_dir = Path(app.config["LOGS_FOLDER"])
    logs_dir.mkdir(parents=True, exist_ok=True)

    log_level_name = app.config.get("LOG_LEVEL", "INFO")
    log_level = getattr(logging, log_level_name, logging.INFO)

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root_logger = logging.getLogger("auto_mail")
    root_logger.setLevel(log_level)

    if not root_logger.handlers:
        file_handler = RotatingFileHandler(
            logs_dir / "app.log",
            maxBytes=5 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setLevel(log_level)
        file_handler.setFormatter(formatter)

        console_handler = logging.StreamHandler()
        console_handler.setLevel(log_level)
        console_handler.setFormatter(formatter)

        root_logger.addHandler(file_handler)
        root_logger.addHandler(console_handler)

    app.logger.handlers = root_logger.handlers
    app.logger.setLevel(log_level)
    return root_logger


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"auto_mail.{name}")
