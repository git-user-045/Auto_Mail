from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import db
from app.models import User
from app.utils.logger import get_logger
from app.utils.validators import is_valid_email

auth_bp = Blueprint("auth", __name__)
logger = get_logger("routes.auth")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        remember = bool(request.form.get("remember"))

        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user, remember=remember)
            logger.info("User signed in: %s", user.email)
            next_page = request.args.get("next")
            if next_page and next_page.startswith("/"):
                return redirect(next_page)
            return redirect(url_for("dashboard.index"))

        flash("Invalid email address or password.", "danger")

    return render_template("login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        email_raw = (request.form.get("email") or "").strip()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        if not full_name or len(full_name) < 2:
            flash("Full name must be at least 2 characters.", "danger")
            return render_template("register.html")

        ok, normalized_email = is_valid_email(email_raw)
        if not ok:
            flash(f"Invalid email address: {normalized_email}", "danger")
            return render_template("register.html")

        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "danger")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html")

        if User.query.filter_by(email=normalized_email.lower()).first():
            flash("An account with this email already exists.", "warning")
            return render_template("register.html")

        user = User(full_name=full_name, email=normalized_email.lower())
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        logger.info("New user registered: %s", user.email)

        login_user(user)
        flash("Account created successfully. Welcome to Automated Email Reporter!", "success")
        return redirect(url_for("dashboard.index"))

    return render_template("register.html")


@auth_bp.route("/logout", methods=["POST", "GET"])
@login_required
def logout():
    logger.info("User signed out: %s", current_user.email)
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))
