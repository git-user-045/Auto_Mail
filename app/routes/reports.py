import json
from pathlib import Path
from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import current_user, login_required

from app.extensions import db
from app.models import DataSource, Recipient, Report, ReportExecution
from app.services.report_service import execute_report
from app.utils.validators import safe_resolve_path

reports_bp = Blueprint("reports", __name__, url_prefix="/reports")


@reports_bp.route("", methods=["GET"])
@login_required
def index():
    reports = (
        Report.query.filter_by(user_id=current_user.id)
        .order_by(Report.created_at.desc())
        .all()
    )
    sources = (
        DataSource.query.filter_by(user_id=current_user.id)
        .order_by(DataSource.created_at.desc())
        .all()
    )
    recipients = (
        Recipient.query.filter_by(user_id=current_user.id, is_active=True)
        .order_by(Recipient.name.asc())
        .all()
    )
    recent_executions = (
        ReportExecution.query.filter_by(user_id=current_user.id)
        .order_by(ReportExecution.started_at.desc())
        .limit(10)
        .all()
    )
    return render_template(
        "reports.html",
        reports=reports,
        sources=sources,
        recipients=recipients,
        recent_executions=recent_executions,
    )


@reports_bp.route("/create", methods=["POST"])
@login_required
def create():
    title = (request.form.get("title") or "").strip()
    data_source_id = request.form.get("data_source_id", type=int)
    reporting_period = (request.form.get("reporting_period") or "All Available Data").strip()
    description = (request.form.get("description") or "").strip()
    chart_types = request.form.getlist("chart_types") or ["bar", "pie", "line"]
    include_tables = bool(request.form.get("include_tables"))

    if not title:
        flash("Report title is required.", "danger")
        return redirect(url_for("reports.index"))

    source = DataSource.query.filter_by(id=data_source_id, user_id=current_user.id).first()
    if not source:
        flash("Selected data source was not found.", "danger")
        return redirect(url_for("reports.index"))

    report = Report(
        user_id=current_user.id,
        data_source_id=source.id,
        title=title,
        description=description,
        reporting_period=reporting_period,
        chart_types_json=json.dumps(chart_types),
        include_tables=include_tables,
    )
    db.session.add(report)
    db.session.commit()
    flash(f"Report configuration '{report.title}' created.", "success")
    return redirect(url_for("reports.index"))


@reports_bp.route("/<int:report_id>/generate", methods=["POST"])
@login_required
def generate(report_id: int):
    is_json = request.is_json or "application/json" in request.headers.get("Accept", "")
    if request.is_json:
        payload = request.get_json(silent=True) or {}
        recipient_ids = [int(x) for x in payload.get("recipient_ids", [])]
        send_email_flag = bool(payload.get("send_email", False))
        custom_subject = payload.get("subject")
    else:
        recipient_ids = [int(x) for x in request.form.getlist("recipient_ids") if x.isdigit()]
        send_email_flag = bool(request.form.get("send_email")) and bool(recipient_ids)
        custom_subject = (request.form.get("subject") or "").strip() or None

    try:
        execution = execute_report(
            report_id=report_id,
            user_id=current_user.id,
            recipient_ids=recipient_ids,
            trigger_type="manual",
            send_email_flag=send_email_flag,
            custom_subject=custom_subject,
        )
    except ValueError as exc:
        if is_json:
            return jsonify({"error": str(exc)}), 404
        flash(str(exc), "danger")
        return redirect(url_for("reports.index"))

    if is_json:
        return jsonify(
            {
                "execution_id": execution.id,
                "status": execution.status,
                "email_status": execution.email_status,
                "pdf_filename": execution.pdf_filename,
                "error_message": execution.error_message,
                "download_url": (
                    url_for("reports.download_pdf", exec_id=execution.id)
                    if execution.pdf_filename
                    else None
                ),
            }
        ), (200 if execution.status != "failed" else 500)

    if execution.status == "success":
        msg = "Report PDF generated successfully."
        if execution.email_status == "submitted":
            msg += " Email submitted to SMTP server."
        flash(msg, "success")
    elif execution.status == "partial_failure":
        flash(f"PDF generated, but email submission failed: {execution.error_message}", "warning")
    else:
        flash(f"Report generation failed: {execution.error_message}", "danger")

    return redirect(url_for("reports.index"))


@reports_bp.route("/executions/<int:exec_id>/download", methods=["GET"])
@login_required
def download_pdf(exec_id: int):
    execution = ReportExecution.query.filter_by(
        id=exec_id, user_id=current_user.id
    ).first_or_404()
    if not execution.pdf_path:
        flash("No PDF file is available for this execution.", "warning")
        return redirect(url_for("history.index"))

    try:
        safe_path = safe_resolve_path(current_app.config["REPORTS_FOLDER"], execution.pdf_path)
    except ValueError:
        flash("Invalid report file path.", "danger")
        return redirect(url_for("history.index"))

    if not Path(safe_path).exists():
        flash("Report PDF file no longer exists on disk.", "warning")
        return redirect(url_for("history.index"))

    return send_file(safe_path, as_attachment=True, download_name=execution.pdf_filename)


@reports_bp.route("/<int:report_id>/delete", methods=["POST"])
@login_required
def delete(report_id: int):
    report = Report.query.filter_by(id=report_id, user_id=current_user.id).first_or_404()
    db.session.delete(report)
    db.session.commit()
    flash(f"Report '{report.title}' deleted.", "info")
    return redirect(url_for("reports.index"))
