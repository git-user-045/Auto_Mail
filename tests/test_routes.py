import io
from app.extensions import db
from app.models import DataSource, Recipient, Report, ReportExecution


def test_end_to_end_upload_report_pdf_and_history(auth_client, sample_csv_bytes):
    # 1. Upload CSV
    res = auth_client.post(
        "/data-sources/upload",
        data={"name": "Q1 Sales", "file": (sample_csv_bytes, "q1_sales.csv")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Q1 Sales" in res.data
    ds = DataSource.query.filter_by(name="Q1 Sales").first()
    assert ds is not None
    assert ds.row_count == 4

    # 2. Preview endpoint
    prev = auth_client.get(f"/data-sources/{ds.id}/preview")
    assert prev.status_code == 200
    assert prev.get_json()["row_count"] == 4

    # 3. Add recipient
    rec_res = auth_client.post(
        "/recipients/create",
        data={"name": "Exec Team", "email": "exec@example.com", "department": "Leadership"},
        follow_redirects=True,
    )
    assert rec_res.status_code == 200
    assert b"Exec Team" in rec_res.data

    # 4. Create report configuration
    rep_res = auth_client.post(
        "/reports/create",
        data={
            "title": "Q1 Executive PDF",
            "data_source_id": ds.id,
            "reporting_period": "Q1 2026",
            "chart_types": ["bar", "pie", "line"],
            "include_tables": "1",
        },
        follow_redirects=True,
    )
    assert rep_res.status_code == 200
    rep = Report.query.filter_by(title="Q1 Executive PDF").first()
    assert rep is not None

    # 5. Generate PDF (via JSON API)
    gen_res = auth_client.post(
        f"/reports/{rep.id}/generate",
        json={"send_email": False},
        headers={"Accept": "application/json"},
    )
    assert gen_res.status_code == 200
    payload = gen_res.get_json()
    assert payload["status"] == "success"
    assert payload["pdf_filename"].endswith(".pdf")

    # 6. Download PDF
    dl_res = auth_client.get(payload["download_url"])
    assert dl_res.status_code == 200
    assert dl_res.data.startswith(b"%PDF")

    # 7. Check history page
    hist_res = auth_client.get("/history")
    assert hist_res.status_code == 200
    assert b"Q1 Executive PDF" in hist_res.data


def test_cross_user_isolation(client, user, second_user):
    # Create data source owned by second_user
    ds_bob = DataSource(user_id=second_user.id, name="Bob Secret", source_type="csv", row_count=1, column_count=1)
    db.session.add(ds_bob)
    db.session.commit()

    # Log in as alice (user)
    client.post("/login", data={"email": "alice@example.com", "password": "Password123!"})
    res = client.get(f"/data-sources/{ds_bob.id}/preview")
    assert res.status_code == 404

    res_del = client.post(f"/data-sources/{ds_bob.id}/delete")
    assert res_del.status_code == 404


def test_invalid_file_extension_rejected(auth_client):
    res = auth_client.post(
        "/data-sources/upload",
        data={"name": "Bad File", "file": (io.BytesIO(b"hello"), "malware.exe")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Unsupported file type" in res.data
