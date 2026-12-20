from apscheduler.triggers.cron import CronTrigger

from app.extensions import db
from app.models import Schedule, utc_now
from app.scheduler import _flask_app, get_scheduler
from app.services.report_service import execute_report
from app.utils.helpers import safe_json_loads
from app.utils.logger import get_logger

logger = get_logger("scheduler.jobs")


def run_scheduled_report(schedule_id: int) -> None:
    """APScheduler job entrypoint — delegates to unified report_service."""
    if _flask_app is None:
        logger.error("Flask app reference missing in scheduler job for schedule %d", schedule_id)
        return

    with _flask_app.app_context():
        schedule = db.session.get(Schedule, schedule_id)
        if not schedule or not schedule.is_active:
            logger.info("Skipping inactive or missing schedule #%d", schedule_id)
            return

        recipient_ids = safe_json_loads(schedule.recipient_ids_json, default=[])
        logger.info("Executing scheduled report for schedule #%d ('%s')", schedule.id, schedule.name)
        execute_report(
            report_id=schedule.report_id,
            user_id=schedule.user_id,
            recipient_ids=recipient_ids,
            trigger_type="scheduled",
            schedule_id=schedule.id,
            send_email_flag=bool(recipient_ids),
        )
        schedule.last_run_at = utc_now()
        sched = get_scheduler()
        if sched and schedule.apscheduler_job_id:
            job = sched.get_job(schedule.apscheduler_job_id)
            if job:
                schedule.next_run_at = job.next_run_time
        db.session.commit()


def _build_cron_trigger(schedule: Schedule) -> CronTrigger:
    hour, minute = (int(p) for p in schedule.run_time.split(":"))
    tz = schedule.timezone or "UTC"
    if schedule.frequency == "daily":
        return CronTrigger(hour=hour, minute=minute, timezone=tz)
    if schedule.frequency == "weekly":
        dow = schedule.day_of_week if schedule.day_of_week is not None else 0
        return CronTrigger(day_of_week=dow, hour=hour, minute=minute, timezone=tz)
    if schedule.frequency == "monthly":
        dom = schedule.day_of_month if schedule.day_of_month is not None else 1
        return CronTrigger(day=dom, hour=hour, minute=minute, timezone=tz)
    raise ValueError(f"Unsupported frequency: {schedule.frequency}")


def sync_schedule_job(schedule: Schedule) -> None:
    """Create, update, or pause an APScheduler job without creating duplicates."""
    job_id = f"report_schedule_{schedule.id}"
    schedule.apscheduler_job_id = job_id

    sched = get_scheduler()
    if sched is None:
        return

    if not schedule.is_active:
        if sched.get_job(job_id):
            sched.remove_job(job_id)
        schedule.next_run_at = None
        return

    trigger = _build_cron_trigger(schedule)
    job = sched.add_job(
        func=run_scheduled_report,
        trigger=trigger,
        args=[schedule.id],
        id=job_id,
        name=schedule.name,
        replace_existing=True,
    )
    schedule.next_run_at = job.next_run_time
    logger.info("Synced job '%s' (next_run=%s)", job_id, schedule.next_run_at)


def remove_schedule_job(schedule: Schedule) -> None:
    sched = get_scheduler()
    job_id = schedule.apscheduler_job_id or f"report_schedule_{schedule.id}"
    if sched is not None and sched.get_job(job_id):
        sched.remove_job(job_id)
        logger.info("Removed job '%s'", job_id)
