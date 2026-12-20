from zoneinfo import available_timezones
from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.routes.schedules import COMMON_TIMEZONES
from app.services.email_service import resolve_smtp_config, test_smtp_connection

settings_bp = Blueprint("settings", __name__, url_prefix="/settings")


@settings_bp.route("", methods=["GET", "POST"])
@login_required
def index():
    if request.method == "POST":
        action = request.form.get("action", "profile")
        if action == "profile":
            full_name = (request.form.get("full_name") or "").strip()
            tz = (request.form.get("timezone") or "UTC").strip()
            default_title = (request.form.get("default_report_title") or "").strip()

            if full_name:
                current_user.full_name = full_name
            if tz in available_timezones():
                current_user.timezone = tz
            if default_title:
                current_user.default_report_title = default_title
            db.session.commit()
            flash("Profile and report defaults updated.", "success")

        elif action == "smtp":
            current_user.smtp_host = (request.form.get("smtp_host") or "").strip()
            current_user.smtp_port = request.form.get("smtp_port", type=int) or 587
            current_user.smtp_use_tls = bool(request.form.get("smtp_use_tls"))
            current_user.smtp_username = (request.form.get("smtp_username") or "").strip()
            current_user.smtp_sender_name = (
                request.form.get("smtp_sender_name") or "Automated Email Reporter"
            ).strip()
            current_user.smtp_sender_email = (request.form.get("smtp_sender_email") or "").strip()
            db.session.commit()
            flash("SMTP settings saved. Note: SMTP password is read securely from environment variables.", "success")

        elif action == "password":
            curr_pw = request.form.get("current_password") or ""
            new_pw = request.form.get("new_password") or ""
            confirm_pw = request.form.get("confirm_password") or ""
            if not current_user.check_password(curr_pw):
                flash("Current password is incorrect.", "danger")
            elif len(new_pw) < 8:
                flash("New password must be at least 8 characters.", "danger")
            elif new_pw != confirm_pw:
                flash("New passwords do not match.", "danger")
            else:
                current_user.set_password(new_pw)
                db.session.commit()
                flash("Password updated successfully.", "success")

        return redirect(url_for("settings.index"))

    smtp_password_configured = bool(current_app.config.get("SMTP_PASSWORD"))
    return render_template(
        "settings.html",
        timezones=COMMON_TIMEZONES,
        smtp_password_configured=smtp_password_configured,
    )


@settings_bp.route("/test-smtp", methods=["POST"])
@login_required
def test_smtp():
    cfg = resolve_smtp_config(user=current_user, app_config=current_app.config)
    ok, message = test_smtp_connection(cfg)
    return jsonify({"ok": ok, "message": message}), (200 if ok else 400)
