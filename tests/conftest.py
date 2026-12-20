import io
import pandas as pd
import pytest

from app import create_app
from app.extensions import db
from app.models import User


@pytest.fixture
def app(tmp_path):
    app = create_app("testing")
    app.config.update(
        UPLOAD_FOLDER=tmp_path / "uploads",
        PROCESSED_FOLDER=tmp_path / "processed",
        REPORTS_FOLDER=tmp_path / "reports",
        CHARTS_FOLDER=tmp_path / "charts",
        LOGS_FOLDER=tmp_path / "logs",
    )
    for key in ("UPLOAD_FOLDER", "PROCESSED_FOLDER", "REPORTS_FOLDER", "CHARTS_FOLDER", "LOGS_FOLDER"):
        app.config[key].mkdir(parents=True, exist_ok=True)

    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def user(app):
    u = User(email="alice@example.com", full_name="Alice Tester")
    u.set_password("Password123!")
    db.session.add(u)
    db.session.commit()
    return u


@pytest.fixture
def second_user(app):
    u = User(email="bob@example.com", full_name="Bob Tester")
    u.set_password("Password123!")
    db.session.add(u)
    db.session.commit()
    return u


@pytest.fixture
def auth_client(client, user):
    client.post("/login", data={"email": "alice@example.com", "password": "Password123!"}, follow_redirects=True)
    return client


@pytest.fixture
def sample_sales_df():
    return pd.DataFrame(
        {
            "Date": ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04"],
            "Department": ["Electronics", "Clothing", "Electronics", "Home"],
            "Sales": [1500.0, 800.0, 2200.0, 950.0],
            "Units": [10, 15, 14, 8],
        }
    )


@pytest.fixture
def sample_csv_bytes(sample_sales_df):
    return io.BytesIO(sample_sales_df.to_csv(index=False).encode("utf-8"))
