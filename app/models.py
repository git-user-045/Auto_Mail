from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, login_manager


def utc_now():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    # User Preferences & Non-Secret Email Settings
    timezone = db.Column(db.String(64), default="UTC", nullable=False)
    default_report_title = db.Column(
        db.String(200), default="Automated Business Report", nullable=False
    )
    smtp_host = db.Column(db.String(255), default="", nullable=False)
    smtp_port = db.Column(db.Integer, default=587, nullable=False)
    smtp_use_tls = db.Column(db.Boolean, default=True, nullable=False)
    smtp_username = db.Column(db.String(255), default="", nullable=False)
    smtp_sender_name = db.Column(db.String(120), default="Automated Email Reporter", nullable=False)
    smtp_sender_email = db.Column(db.String(255), default="", nullable=False)

    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = db.Column(
        db.DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    data_sources = db.relationship(
        "DataSource", backref="owner", lazy="dynamic", cascade="all, delete-orphan"
    )
    recipients = db.relationship(
        "Recipient", backref="owner", lazy="dynamic", cascade="all, delete-orphan"
    )
    reports = db.relationship(
        "Report", backref="owner", lazy="dynamic", cascade="all, delete-orphan"
    )
    schedules = db.relationship(
        "Schedule", backref="owner", lazy="dynamic", cascade="all, delete-orphan"
    )
    executions = db.relationship(
        "ReportExecution", backref="owner", lazy="dynamic", cascade="all, delete-orphan"
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def __repr__(self) -> str:
        return f"<User {self.email}>"


@login_manager.user_loader
def load_user(user_id: str):
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


class DataSource(db.Model):
    __tablename__ = "data_sources"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(db.String(200), nullable=False)
    source_type = db.Column(db.String(20), nullable=False)  # csv, excel, api
    original_filename = db.Column(db.String(255), nullable=True)
    file_path = db.Column(db.String(500), nullable=True)
    processed_file_path = db.Column(db.String(500), nullable=True)
    sheet_name = db.Column(db.String(120), nullable=True)
    api_url = db.Column(db.String(500), nullable=True)

    row_count = db.Column(db.Integer, default=0, nullable=False)
    column_count = db.Column(db.Integer, default=0, nullable=False)
    columns_json = db.Column(db.Text, default="[]", nullable=False)
    validation_status = db.Column(db.String(20), default="valid", nullable=False)
    validation_report_json = db.Column(db.Text, default="{}", nullable=False)
    cleaning_summary_json = db.Column(db.Text, default="{}", nullable=False)

    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = db.Column(
        db.DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    reports = db.relationship(
        "Report", backref="data_source", lazy="dynamic", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<DataSource {self.name} ({self.source_type})>"


class Recipient(db.Model):
    __tablename__ = "recipients"
    __table_args__ = (
        db.UniqueConstraint("user_id", "email", name="uq_recipient_user_email"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), nullable=False)
    department = db.Column(db.String(120), default="", nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)

    def __repr__(self) -> str:
        return f"<Recipient {self.email}>"


class Report(db.Model):
    __tablename__ = "reports"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    data_source_id = db.Column(
        db.Integer, db.ForeignKey("data_sources.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="", nullable=False)
    reporting_period = db.Column(db.String(100), default="All Available Data", nullable=False)
    chart_types_json = db.Column(db.Text, default='["bar", "pie", "line"]', nullable=False)
    include_tables = db.Column(db.Boolean, default=True, nullable=False)

    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = db.Column(
        db.DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    schedules = db.relationship(
        "Schedule", backref="report", lazy="dynamic", cascade="all, delete-orphan"
    )
    executions = db.relationship(
        "ReportExecution", backref="report", lazy="dynamic", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Report {self.title}>"


class Schedule(db.Model):
    __tablename__ = "schedules"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    report_id = db.Column(
        db.Integer, db.ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(db.String(200), nullable=False)
    frequency = db.Column(db.String(20), nullable=False)  # daily, weekly, monthly
    run_time = db.Column(db.String(5), default="08:00", nullable=False)  # HH:MM
    day_of_week = db.Column(db.Integer, nullable=True)  # 0=Mon..6=Sun
    day_of_month = db.Column(db.Integer, nullable=True)  # 1..28
    timezone = db.Column(db.String(64), default="UTC", nullable=False)
    recipient_ids_json = db.Column(db.Text, default="[]", nullable=False)

    is_active = db.Column(db.Boolean, default=True, nullable=False)
    apscheduler_job_id = db.Column(db.String(120), unique=True, nullable=True)
    next_run_at = db.Column(db.DateTime(timezone=True), nullable=True)
    last_run_at = db.Column(db.DateTime(timezone=True), nullable=True)

    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = db.Column(
        db.DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    executions = db.relationship(
        "ReportExecution", backref="schedule", lazy="dynamic"
    )

    def __repr__(self) -> str:
        return f"<Schedule {self.name} ({self.frequency})>"


class ReportExecution(db.Model):
    __tablename__ = "report_executions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    report_id = db.Column(
        db.Integer, db.ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    schedule_id = db.Column(
        db.Integer, db.ForeignKey("schedules.id", ondelete="SET NULL"), nullable=True
    )
    trigger_type = db.Column(db.String(20), default="manual", nullable=False)  # manual, scheduled
    status = db.Column(
        db.String(30), default="pending", nullable=False
    )  # pending, success, partial_failure, failed

    pdf_filename = db.Column(db.String(255), nullable=True)
    pdf_path = db.Column(db.String(500), nullable=True)
    recipients_json = db.Column(db.Text, default="[]", nullable=False)
    email_status = db.Column(
        db.String(30), default="not_sent", nullable=False
    )  # not_sent, submitted, failed
    error_message = db.Column(db.Text, nullable=True)

    started_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    def __repr__(self) -> str:
        return f"<ReportExecution #{self.id} {self.status}>"


class ApplicationLog(db.Model):
    __tablename__ = "application_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    level = db.Column(db.String(20), nullable=False)
    module = db.Column(db.String(100), nullable=False)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False, index=True)
