from unittest.mock import patch
from apscheduler.schedulers.background import BackgroundScheduler

from app.extensions import db
from app.models import DataSource, Report, Schedule
from app.scheduler.jobs import _build_cron_trigger, remove_schedule_job, sync_schedule_job


def test_cron_trigger_frequencies():
    daily = Schedule(name="D", frequency="daily", run_time="08:30", timezone="UTC")
    weekly = Schedule(name="W", frequency="weekly", run_time="09:00", day_of_week=1, timezone="UTC")
    monthly = Schedule(name="M", frequency="monthly", run_time="10:15", day_of_month=15, timezone="UTC")

    assert _build_cron_trigger(daily) is not None
    assert _build_cron_trigger(weekly) is not None
    assert _build_cron_trigger(monthly) is not None


def test_sync_schedule_prevents_duplicate_jobs(app, user):
    sched_engine = BackgroundScheduler(timezone="UTC")
    sched_engine.start()
    try:
        ds = DataSource(user_id=user.id, name="Test DS", source_type="csv", row_count=5, column_count=2)
        db.session.add(ds)
        db.session.flush()
        rep = Report(user_id=user.id, data_source_id=ds.id, title="Sched Report")
        db.session.add(rep)
        db.session.flush()
        s = Schedule(
            user_id=user.id,
            report_id=rep.id,
            name="Daily Digest",
            frequency="daily",
            run_time="07:00",
            timezone="UTC",
            is_active=True,
        )
        db.session.add(s)
        db.session.commit()

        with patch("app.scheduler.jobs.get_scheduler", return_value=sched_engine):
            sync_schedule_job(s)
            sync_schedule_job(s)  # Calling twice must not create duplicate jobs
            jobs = sched_engine.get_jobs()
            assert len(jobs) == 1
            assert jobs[0].id == f"report_schedule_{s.id}"

            # Pause removes job
            s.is_active = False
            sync_schedule_job(s)
            assert len(sched_engine.get_jobs()) == 0

            # Reactivate and remove
            s.is_active = True
            sync_schedule_job(s)
            assert len(sched_engine.get_jobs()) == 1
            remove_schedule_job(s)
            assert len(sched_engine.get_jobs()) == 0
    finally:
        sched_engine.shutdown(wait=False)
