from datetime import datetime, timedelta, timezone
from flask import Blueprint, jsonify, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy import text

from app.extensions import db
from app.models import DataSource, Recipient, Report, ReportExecution, Schedule

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
def root():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    return redirect(url_for("auth.login"))


def _build_dashboard_metrics(user_id: int) -> dict:
    total_reports_generated = ReportExecution.query.filter_by(user_id=user_id).filter(
        ReportExecution.status.in_(["success", "partial_failure"])
    ).count()
    total_emails_submitted = ReportExecution.query.filter_by(
        user_id=user_id, email_status="submitted"
    ).count()
    active_schedules = Schedule.query.filter_by(user_id=user_id, is_active=True).count()
    total_datasets = DataSource.query.filter_by(user_id=user_id).count()
    total_recipients = Recipient.query.filter_by(user_id=user_id, is_active=True).count()
    total_report_configs = Report.query.filter_by(user_id=user_id).count()

    recent_executions = (
        ReportExecution.query.filter_by(user_id=user_id)
        .order_by(ReportExecution.started_at.desc())
        .limit(6)
        .all()
    )
    recent_failures = (
        ReportExecution.query.filter_by(user_id=user_id)
        .filter(ReportExecution.status.in_(["failed", "partial_failure"]))
        .order_by(ReportExecution.started_at.desc())
        .limit(5)
        .all()
    )

    # 7-day activity chart data
    today = datetime.now(timezone.utc).date()
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    day_labels = [d.strftime("%b %d") for d in days]
    success_counts = {d: 0 for d in days}
    failure_counts = {d: 0 for d in days}

    since_dt = datetime.combine(days[0], datetime.min.time(), tzinfo=timezone.utc)
    week_execs = ReportExecution.query.filter(
        ReportExecution.user_id == user_id,
        ReportExecution.started_at >= since_dt,
    ).all()
    for ex in week_execs:
        d = ex.started_at.date()
        if d in success_counts:
            if ex.status == "success":
                success_counts[d] += 1
            elif ex.status in ("failed", "partial_failure"):
                failure_counts[d] += 1

    return {
        "total_reports_generated": total_reports_generated,
        "total_emails_submitted": total_emails_submitted,
        "active_schedules": active_schedules,
        "total_datasets": total_datasets,
        "total_recipients": total_recipients,
        "total_report_configs": total_report_configs,
        "recent_executions": recent_executions,
        "recent_failures": recent_failures,
        "activity_chart": {
            "labels": day_labels,
            "success": [success_counts[d] for d in days],
            "failures": [failure_counts[d] for d in days],
        },
    }


@dashboard_bp.route("/dashboard")
@login_required
def index():
    metrics = _build_dashboard_metrics(current_user.id)
    return render_template("dashboard.html", metrics=metrics)


@dashboard_bp.route("/api/dashboard/stats")
@login_required
def api_stats():
    metrics = _build_dashboard_metrics(current_user.id)
    return jsonify(
        {
            "total_reports_generated": metrics["total_reports_generated"],
            "total_emails_submitted": metrics["total_emails_submitted"],
            "active_schedules": metrics["active_schedules"],
            "total_datasets": metrics["total_datasets"],
            "activity_chart": metrics["activity_chart"],
        }
    )


@dashboard_bp.route("/health")
def health():
    try:
        db.session.execute(text("SELECT 1"))
        return jsonify({"status": "ok", "database": "ok"}), 200
    except Exception:
        return jsonify({"status": "error", "database": "unavailable"}), 503
