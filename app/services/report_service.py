import json
from pathlib import Path
import pandas as pd
from flask import current_app

from app.extensions import db
from app.models import ApplicationLog, DataSource, Recipient, Report, ReportExecution, User, utc_now
from app.services.chart_generator import generate_charts
from app.services.data_analysis import analyze_dataframe
from app.services.data_cleaning import clean_dataframe
from app.services.data_collection import collect_from_api, collect_from_csv, collect_from_excel
from app.services.email_service import (
    EmailDeliveryError,
    compose_report_email,
    resolve_smtp_config,
    send_email,
)
from app.services.pdf_generator import generate_pdf_report
from app.utils.helpers import safe_json_loads
from app.utils.logger import get_logger

logger = get_logger("report_service")


def _log_db(user_id: int | None, level: str, module: str, message: str) -> None:
    try:
        entry = ApplicationLog(user_id=user_id, level=level, module=module, message=message[:2000])
        db.session.add(entry)
        db.session.commit()
    except Exception:
        db.session.rollback()


def _load_dataframe_for_source(source: DataSource) -> pd.DataFrame:
    if source.processed_file_path and Path(source.processed_file_path).exists():
        return pd.read_csv(source.processed_file_path)

    if source.source_type == "csv":
        raw_df = collect_from_csv(source.file_path)
    elif source.source_type == "excel":
        raw_df, _ = collect_from_excel(source.file_path, source.sheet_name)
    elif source.source_type == "api":
        raw_df = collect_from_api(source.api_url)
    else:
        raise ValueError(f"Unsupported data source type: {source.source_type}")

    cleaned_df, _ = clean_dataframe(raw_df)
    return cleaned_df


def execute_report(
    report_id: int,
    user_id: int,
    recipient_ids: list[int] | None = None,
    trigger_type: str = "manual",
    schedule_id: int | None = None,
    send_email_flag: bool = True,
    custom_subject: str | None = None,
) -> ReportExecution:
    """Unified reporting pipeline used by both manual and scheduled runs."""
    report = Report.query.filter_by(id=report_id, user_id=user_id).first()
    if not report:
        raise ValueError("Report not found or access denied.")

    user = db.session.get(User, user_id)
    source = DataSource.query.filter_by(id=report.data_source_id, user_id=user_id).first()
    if not source:
        raise ValueError("Associated data source not found.")

    recipient_emails: list[str] = []
    if recipient_ids:
        recs = Recipient.query.filter(
            Recipient.user_id == user_id,
            Recipient.id.in_(recipient_ids),
            Recipient.is_active.is_(True),
        ).all()
        recipient_emails = [r.email for r in recs]

    execution = ReportExecution(
        user_id=user_id,
        report_id=report.id,
        schedule_id=schedule_id,
        trigger_type=trigger_type,
        status="pending",
        recipients_json=json.dumps(recipient_emails),
        email_status="not_sent",
    )
    db.session.add(execution)
    db.session.commit()

    generated_charts: list[dict[str, str]] = []
    try:
        df = _load_dataframe_for_source(source)
        analysis = analyze_dataframe(df)

        chart_types = safe_json_loads(report.chart_types_json, default=["bar", "pie", "line"])
        generated_charts = generate_charts(
            analysis,
            current_app.config["CHARTS_FOLDER"],
            requested_types=chart_types,
        )

        pdf_filename, pdf_path = generate_pdf_report(
            report_title=report.title,
            reporting_period=report.reporting_period,
            analysis=analysis,
            charts=generated_charts,
            reports_dir=current_app.config["REPORTS_FOLDER"],
            description=report.description,
            include_tables=report.include_tables,
        )
        execution.pdf_filename = pdf_filename
        execution.pdf_path = pdf_path

        if send_email_flag and recipient_emails:
            try:
                smtp_cfg = resolve_smtp_config(user=user, app_config=current_app.config)
                subject = custom_subject or f"{report.title} ({report.reporting_period})"
                msg = compose_report_email(
                    smtp_config=smtp_cfg,
                    recipients=recipient_emails,
                    subject=subject,
                    report_title=report.title,
                    reporting_period=report.reporting_period,
                    executive_summary=analysis["executive_summary"],
                    pdf_path=pdf_path,
                )
                result = send_email(smtp_cfg, msg)
                execution.email_status = "submitted" if result["status"] == "submitted" else "failed"
                execution.status = "success" if result["status"] == "submitted" else "partial_failure"
                if result.get("refused"):
                    execution.error_message = result["detail"]
            except EmailDeliveryError as exc:
                execution.email_status = "failed"
                execution.status = "partial_failure"
                execution.error_message = str(exc)
                logger.error("Email delivery failed for execution #%d: %s", execution.id, exc)
        else:
            execution.status = "success"
            execution.email_status = "not_sent"

        execution.completed_at = utc_now()
        db.session.commit()
        _log_db(
            user_id,
            "INFO" if execution.status == "success" else "WARNING",
            "report_service",
            f"Report '{report.title}' executed ({trigger_type}) -> status={execution.status}, email={execution.email_status}",
        )
        return execution

    except Exception as exc:
        execution.status = "failed"
        execution.error_message = str(exc)
        execution.completed_at = utc_now()
        db.session.commit()
        logger.exception("Report execution #%d failed: %s", execution.id, exc)
        _log_db(user_id, "ERROR", "report_service", f"Report '{report.title}' failed: {exc}")
        return execution
    finally:
        # Clean up temporary chart PNGs after PDF embedding
        for c in generated_charts:
            try:
                Path(c["path"]).unlink(missing_ok=True)
            except OSError:
                pass
