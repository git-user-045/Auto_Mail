from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore

from app.utils.logger import get_logger

logger = get_logger("scheduler")

scheduler: BackgroundScheduler | None = None
_flask_app = None


def get_scheduler() -> BackgroundScheduler | None:
    return scheduler


def init_scheduler(app) -> BackgroundScheduler | None:
    """Initialize APScheduler safely once per process."""
    global scheduler, _flask_app
    _flask_app = app

    if app.config.get("TESTING") or not app.config.get("SCHEDULER_ENABLED", True):
        logger.info("Scheduler disabled by configuration.")
        return None

    if scheduler is not None and scheduler.running:
        return scheduler

    db_uri = app.config["SQLALCHEMY_DATABASE_URI"]
    jobstores = {"default": SQLAlchemyJobStore(url=db_uri)}
    scheduler = BackgroundScheduler(
        jobstores=jobstores,
        timezone=app.config.get("SCHEDULER_TIMEZONE", "UTC"),
        job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 300},
    )
    scheduler.start()
    logger.info("APScheduler started with SQLAlchemyJobStore.")
    return scheduler


def shutdown_scheduler() -> None:
    global scheduler
    if scheduler is not None and scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("APScheduler shut down.")
        scheduler = None
