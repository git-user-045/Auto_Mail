import os
from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge

from app.config import get_config
from app.extensions import csrf, db, login_manager, migrate
from app.scheduler import init_scheduler
from app.utils.helpers import ensure_directories, safe_json_loads
from app.utils.logger import setup_logging


def create_app(env_name: str | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(get_config(env_name))

    ensure_directories(app)
    logger = setup_logging(app)

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Template helpers
    app.jinja_env.filters["from_json"] = lambda s: safe_json_loads(s, default=[])

    # Register blueprints
    from app.routes.auth import auth_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.data_sources import data_sources_bp
    from app.routes.history import history_bp
    from app.routes.recipients import recipients_bp
    from app.routes.reports import reports_bp
    from app.routes.schedules import schedules_bp
    from app.routes.settings import settings_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(data_sources_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(recipients_bp)
    app.register_blueprint(schedules_bp)
    app.register_blueprint(history_bp)
    app.register_blueprint(settings_bp)

    # Create tables if not present (safe for SQLite dev & tests; use migrations in prod)
    with app.app_context():
        from app import models  # noqa: F401
        db.create_all()

    # Start scheduler safely (avoid double start in Flask debug reloader)
    is_reloader_child = os.environ.get("WERKZEUG_RUN_MAIN") == "true"
    if not app.debug or is_reloader_child:
        init_scheduler(app)

    # Error handlers
    @app.errorhandler(404)
    def not_found(error):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Resource not found."}), 404
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(error):
        logger.exception("Unhandled server error: %s", error)
        if request.path.startswith("/api/"):
            return jsonify({"error": "Internal server error."}), 500
        return render_template("errors/500.html"), 500

    @app.errorhandler(RequestEntityTooLarge)
    def file_too_large(error):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Uploaded file exceeds maximum allowed size."}), 413
        return render_template("errors/413.html"), 413

    logger.info("Automated Email Reporter initialized (env=%s)", env_name or os.getenv("FLASK_ENV", "development"))
    return app
