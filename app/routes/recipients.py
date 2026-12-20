from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import Recipient
from app.utils.validators import is_valid_email

recipients_bp = Blueprint("recipients", __name__, url_prefix="/recipients")


@recipients_bp.route("", methods=["GET"])
@login_required
def index():
    recipients = (
        Recipient.query.filter_by(user_id=current_user.id)
        .order_by(Recipient.created_at.desc())
        .all()
    )
    return render_template("recipients.html", recipients=recipients)


@recipients_bp.route("/create", methods=["POST"])
@login_required
def create():
    name = (request.form.get("name") or "").strip()
    email_raw = (request.form.get("email") or "").strip()
    department = (request.form.get("department") or "").strip()

    if not name:
        flash("Recipient name is required.", "danger")
        return redirect(url_for("recipients.index"))

    ok, normalized_email = is_valid_email(email_raw)
    if not ok:
        flash(f"Invalid email address: {normalized_email}", "danger")
        return redirect(url_for("recipients.index"))

    existing = Recipient.query.filter_by(
        user_id=current_user.id, email=normalized_email.lower()
    ).first()
    if existing:
        flash("This email address is already in your recipient list.", "warning")
        return redirect(url_for("recipients.index"))

    rec = Recipient(
        user_id=current_user.id,
        name=name,
        email=normalized_email.lower(),
        department=department,
        is_active=True,
    )
    db.session.add(rec)
    db.session.commit()
    flash(f"Recipient '{rec.name}' added.", "success")
    return redirect(url_for("recipients.index"))


@recipients_bp.route("/<int:rec_id>/update", methods=["POST"])
@login_required
def update(rec_id: int):
    rec = Recipient.query.filter_by(id=rec_id, user_id=current_user.id).first_or_404()
    name = (request.form.get("name") or "").strip()
    email_raw = (request.form.get("email") or "").strip()
    department = (request.form.get("department") or "").strip()
    is_active = bool(request.form.get("is_active"))

    if not name:
        flash("Recipient name is required.", "danger")
        return redirect(url_for("recipients.index"))

    ok, normalized_email = is_valid_email(email_raw)
    if not ok:
        flash(f"Invalid email address: {normalized_email}", "danger")
        return redirect(url_for("recipients.index"))

    duplicate = (
        Recipient.query.filter_by(user_id=current_user.id, email=normalized_email.lower())
        .filter(Recipient.id != rec.id)
        .first()
    )
    if duplicate:
        flash("Another recipient already uses that email address.", "warning")
        return redirect(url_for("recipients.index"))

    rec.name = name
    rec.email = normalized_email.lower()
    rec.department = department
    rec.is_active = is_active
    db.session.commit()
    flash(f"Recipient '{rec.name}' updated.", "success")
    return redirect(url_for("recipients.index"))


@recipients_bp.route("/<int:rec_id>/delete", methods=["POST"])
@login_required
def delete(rec_id: int):
    rec = Recipient.query.filter_by(id=rec_id, user_id=current_user.id).first_or_404()
    db.session.delete(rec)
    db.session.commit()
    flash(f"Recipient '{rec.name}' deleted.", "info")
    return redirect(url_for("recipients.index"))
