import json
import re
from zoneinfo import available_timezones
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Recipient, Report, Schedule
from app.scheduler.jobs import remove_schedule_job, sync_schedule_job

schedules_bp = Blueprint("schedules", __name__, url_prefix="/schedules")

COMMON_TIMEZONES = [
    "UTC",
    "America/New_York",
    "America/Chicago",
    "America/Denver",
    "America/Los_Angeles",
    "Europe/London",
    "Europe/Berlin",
    "Asia/Kolkata",
    "Asia/Tokyo",
    "Australia/Sydney",
]


def _validate_time(val: str) -> bool:
    return bool(re.match(r"^([01]\d|2[0-3]):[0-5]\d$", val or ""))


@schedules_bp.route("", methods=["GET"])
@login_required
def index():
    schedules = (
        Schedule.query.filter_by(user_id=current_user.id)
        .order_by(Schedule.created_at.desc())
        .all()
    )
    reports = Report.query.filter_by(user_id=current_user.id).order_by(Report.title.asc()).all()
    recipients = Recipient.query.filter_by(user_id=current_user.id, is_active=True).all()
    return render_template(
        "schedules.html",
        schedules=schedules,
        reports=reports,
        recipients=recipients,
        timezones=COMMON_TIMEZONES,
    )


@schedules_bp.route("/create", methods=["POST"])
@login_required
def create():
    name = (request.form.get("name") or "").strip()
    report_id = request.form.get("report_id", type=int)
    frequency = (request.form.get("frequency") or "daily").lower()
    run_time = (request.form.get("run_time") or "08:00").strip()
    day_of_week = request.form.get("day_of_week", type=int)
    day_of_month = request.form.get("day_of_month", type=int)
    tz = (request.form.get("timezone") or current_user.timezone or "UTC").strip()
    recipient_ids = [int(x) for x in request.form.getlist("recipient_ids") if x.isdigit()]
    is_active = bool(request.form.get("is_active", True))

    if not name:
        flash("Schedule name is required.", "danger")
        return redirect(url_for("schedules.index"))
    if frequency not in ("daily", "weekly", "monthly"):
        flash("Invalid schedule frequency.", "danger")
        return redirect(url_for("schedules.index"))
    if not _validate_time(run_time):
        flash("Run time must be in HH:MM (24-hour) format.", "danger")
        return redirect(url_for("schedules.index"))
    if tz not in available_timezones():
        tz = "UTC"

    report = Report.query.filter_by(id=report_id, user_id=current_user.id).first()
    if not report:
        flash("Selected report was not found.", "danger")
        return redirect(url_for("schedules.index"))

    sched = Schedule(
        user_id=current_user.id,
        report_id=report.id,
        name=name,
        frequency=frequency,
        run_time=run_time,
        day_of_week=day_of_week if frequency == "weekly" else None,
        day_of_month=min(max(day_of_month or 1, 1), 28) if frequency == "monthly" else None,
        timezone=tz,
        recipient_ids_json=json.dumps(recipient_ids),
        is_active=is_active,
    )
    db.session.add(sched)
    db.session.flush()
    sync_schedule_job(sched)
    db.session.commit()

    flash(f"Schedule '{sched.name}' created.", "success")
    return redirect(url_for("schedules.index"))


@schedules_bp.route("/<int:sched_id>/toggle", methods=["POST"])
@login_required
def toggle(sched_id: int):
    sched = Schedule.query.filter_by(id=sched_id, user_id=current_user.id).first_or_404()
    sched.is_active = not sched.is_active
    sync_schedule_job(sched)
    db.session.commit()
    state = "activated" if sched.is_active else "paused"
    flash(f"Schedule '{sched.name}' {state}.", "info")
    return redirect(url_for("schedules.index"))


@schedules_bp.route("/<int:sched_id>/update", methods=["POST"])
@login_required
def update(sched_id: int):
    sched = Schedule.query.filter_by(id=sched_id, user_id=current_user.id).first_or_404()
    name = (request.form.get("name") or "").strip()
    frequency = (request.form.get("frequency") or sched.frequency).lower()
    run_time = (request.form.get("run_time") or sched.run_time).strip()
    day_of_week = request.form.get("day_of_week", type=int)
    day_of_month = request.form.get("day_of_month", type=int)
    tz = (request.form.get("timezone") or sched.timezone).strip()
    recipient_ids = [int(x) for x in request.form.getlist("recipient_ids") if x.isdigit()]

    if not name or frequency not in ("daily", "weekly", "monthly") or not _validate_time(run_time):
        flash("Invalid schedule parameters.", "danger")
        return redirect(url_for("schedules.index"))

    sched.name = name
    sched.frequency = frequency
    sched.run_time = run_time
    sched.day_of_week = day_of_week if frequency == "weekly" else None
    sched.day_of_month = min(max(day_of_month or 1, 1), 28) if frequency == "monthly" else None
    sched.timezone = tz if tz in available_timezones() else "UTC"
    sched.recipient_ids_json = json.dumps(recipient_ids)

    sync_schedule_job(sched)
    db.session.commit()
    flash(f"Schedule '{sched.name}' updated.", "success")
    return redirect(url_for("schedules.index"))


@schedules_bp.route("/<int:sched_id>/delete", methods=["POST"])
@login_required
def delete(sched_id: int):
    sched = Schedule.query.filter_by(id=sched_id, user_id=current_user.id).first_or_404()
    remove_schedule_job(sched)
    db.session.delete(sched)
    db.session.commit()
    flash(f"Schedule '{sched.name}' deleted.", "info")
    return redirect(url_for("schedules.index"))
