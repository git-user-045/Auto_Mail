from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required

from app.models import Report, ReportExecution
from app.utils.helpers import safe_json_loads

history_bp = Blueprint("history", __name__, url_prefix="/history")


@history_bp.route("", methods=["GET"])
@login_required
def index():
    page = request.args.get("page", 1, type=int)
    status_filter = (request.args.get("status") or "").strip()
    trigger_filter = (request.args.get("trigger_type") or "").strip()
    search = (request.args.get("q") or "").strip()

    query = ReportExecution.query.filter_by(user_id=current_user.id)
    if status_filter:
        query = query.filter(ReportExecution.status == status_filter)
    if trigger_filter:
        query = query.filter(ReportExecution.trigger_type == trigger_filter)
    if search:
        query = query.join(Report).filter(Report.title.ilike(f"%{search}%"))

    pagination = query.order_by(ReportExecution.started_at.desc()).paginate(
        page=page, per_page=15, error_out=False
    )
    return render_template(
        "history.html",
        pagination=pagination,
        executions=pagination.items,
        status_filter=status_filter,
        trigger_filter=trigger_filter,
        search=search,
    )


@history_bp.route("/<int:exec_id>", methods=["GET"])
@login_required
def detail(exec_id: int):
    ex = ReportExecution.query.filter_by(id=exec_id, user_id=current_user.id).first_or_404()
    return jsonify(
        {
            "id": ex.id,
            "report_title": ex.report.title if ex.report else "Deleted Report",
            "trigger_type": ex.trigger_type,
            "status": ex.status,
            "email_status": ex.email_status,
            "pdf_filename": ex.pdf_filename,
            "recipients": safe_json_loads(ex.recipients_json, default=[]),
            "error_message": ex.error_message,
            "started_at": ex.started_at.isoformat() if ex.started_at else None,
            "completed_at": ex.completed_at.isoformat() if ex.completed_at else None,
        }
    )
