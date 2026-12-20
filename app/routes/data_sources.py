import json
from pathlib import Path
import pandas as pd
from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import DataSource
from app.services.data_cleaning import clean_dataframe
from app.services.data_collection import (
    DataCollectionError,
    collect_from_api,
    collect_from_csv,
    collect_from_excel,
)
from app.services.data_validation import validate_dataframe
from app.utils.helpers import generate_unique_filename, safe_json_loads
from app.utils.logger import get_logger
from app.utils.validators import is_allowed_file, safe_resolve_path

data_sources_bp = Blueprint("data_sources", __name__, url_prefix="/data-sources")
logger = get_logger("routes.data_sources")


@data_sources_bp.route("", methods=["GET"])
@login_required
def index():
    sources = (
        DataSource.query.filter_by(user_id=current_user.id)
        .order_by(DataSource.created_at.desc())
        .all()
    )
    return render_template("data_sources.html", sources=sources)


@data_sources_bp.route("/upload", methods=["POST"])
@login_required
def upload():
    file = request.files.get("file")
    name = (request.form.get("name") or "").strip()
    sheet_name = (request.form.get("sheet_name") or "").strip() or None

    if not file or not file.filename:
        flash("Please select a CSV or Excel (.xlsx) file to upload.", "danger")
        return redirect(url_for("data_sources.index"))

    orig_filename = secure_filename(file.filename)
    if not is_allowed_file(orig_filename, current_app.config["ALLOWED_EXTENSIONS"]):
        flash("Unsupported file type. Only .csv and .xlsx files are allowed.", "danger")
        return redirect(url_for("data_sources.index"))

    ext = orig_filename.rsplit(".", 1)[1].lower()
    unique_name = generate_unique_filename("upload", ext)
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)
    saved_path = upload_dir / unique_name
    file.save(saved_path)

    try:
        if ext == "csv":
            raw_df = collect_from_csv(saved_path)
            source_type = "csv"
            used_sheet = None
        else:
            raw_df, used_sheet = collect_from_excel(saved_path, sheet_name=sheet_name)
            source_type = "excel"

        validation_report = validate_dataframe(raw_df)
        cleaned_df, cleaning_summary = clean_dataframe(raw_df)

        processed_dir = Path(current_app.config["PROCESSED_FOLDER"])
        processed_dir.mkdir(parents=True, exist_ok=True)
        processed_path = processed_dir / generate_unique_filename("cleaned", "csv")
        cleaned_df.to_csv(processed_path, index=False)

        ds = DataSource(
            user_id=current_user.id,
            name=name or orig_filename.rsplit(".", 1)[0],
            source_type=source_type,
            original_filename=orig_filename,
            file_path=str(saved_path),
            processed_file_path=str(processed_path),
            sheet_name=used_sheet,
            row_count=int(len(cleaned_df)),
            column_count=int(len(cleaned_df.columns)),
            columns_json=json.dumps([str(c) for c in cleaned_df.columns]),
            validation_status=validation_report["status"],
            validation_report_json=json.dumps(validation_report),
            cleaning_summary_json=json.dumps(cleaning_summary),
        )
        db.session.add(ds)
        db.session.commit()
        logger.info("User %d uploaded %s dataset '%s'", current_user.id, source_type, ds.name)
        flash(f"Dataset '{ds.name}' uploaded and processed ({ds.row_count} rows).", "success")
    except DataCollectionError as exc:
        saved_path.unlink(missing_ok=True)
        flash(str(exc), "danger")
    except Exception as exc:
        saved_path.unlink(missing_ok=True)
        logger.exception("Dataset upload failed: %s", exc)
        flash("Failed to process uploaded file. Please verify its format.", "danger")

    return redirect(url_for("data_sources.index"))


@data_sources_bp.route("/api-import", methods=["POST"])
@login_required
def api_import():
    name = (request.form.get("name") or "").strip()
    api_url = (request.form.get("api_url") or "").strip()
    header_key = (request.form.get("header_key") or "").strip()
    header_val = (request.form.get("header_value") or "").strip()

    headers = {header_key: header_val} if header_key and header_val else None

    try:
        raw_df = collect_from_api(api_url, headers=headers)
        validation_report = validate_dataframe(raw_df)
        cleaned_df, cleaning_summary = clean_dataframe(raw_df)

        processed_dir = Path(current_app.config["PROCESSED_FOLDER"])
        processed_dir.mkdir(parents=True, exist_ok=True)
        processed_path = processed_dir / generate_unique_filename("api_cleaned", "csv")
        cleaned_df.to_csv(processed_path, index=False)

        ds = DataSource(
            user_id=current_user.id,
            name=name or "API Dataset",
            source_type="api",
            api_url=api_url,
            processed_file_path=str(processed_path),
            row_count=int(len(cleaned_df)),
            column_count=int(len(cleaned_df.columns)),
            columns_json=json.dumps([str(c) for c in cleaned_df.columns]),
            validation_status=validation_report["status"],
            validation_report_json=json.dumps(validation_report),
            cleaning_summary_json=json.dumps(cleaning_summary),
        )
        db.session.add(ds)
        db.session.commit()
        flash(f"API dataset '{ds.name}' fetched and processed ({ds.row_count} rows).", "success")
    except DataCollectionError as exc:
        flash(str(exc), "danger")
    except Exception as exc:
        logger.exception("API import failed: %s", exc)
        flash("Failed to import data from API.", "danger")

    return redirect(url_for("data_sources.index"))


@data_sources_bp.route("/<int:source_id>/preview", methods=["GET"])
@login_required
def preview(source_id: int):
    ds = DataSource.query.filter_by(id=source_id, user_id=current_user.id).first_or_404()
    rows = []
    columns = safe_json_loads(ds.columns_json, default=[])

    if ds.processed_file_path and Path(ds.processed_file_path).exists():
        df = pd.read_csv(ds.processed_file_path).head(25)
        columns = [str(c) for c in df.columns]
        rows = [[str(v) for v in r] for r in df.values.tolist()]

    return jsonify(
        {
            "id": ds.id,
            "name": ds.name,
            "source_type": ds.source_type,
            "row_count": ds.row_count,
            "column_count": ds.column_count,
            "columns": columns,
            "rows": rows,
            "validation": safe_json_loads(ds.validation_report_json, default={}),
            "cleaning": safe_json_loads(ds.cleaning_summary_json, default={}),
        }
    )


@data_sources_bp.route("/<int:source_id>/delete", methods=["POST"])
@login_required
def delete(source_id: int):
    ds = DataSource.query.filter_by(id=source_id, user_id=current_user.id).first_or_404()
    for path_str, base_key in (
        (ds.file_path, "UPLOAD_FOLDER"),
        (ds.processed_file_path, "PROCESSED_FOLDER"),
    ):
        if path_str:
            try:
                safe_p = safe_resolve_path(current_app.config[base_key], path_str)
                safe_p.unlink(missing_ok=True)
            except ValueError:
                pass
    db.session.delete(ds)
    db.session.commit()
    flash(f"Dataset '{ds.name}' deleted.", "info")
    return redirect(url_for("data_sources.index"))
