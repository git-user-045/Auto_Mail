# Automated Email Reporter

A full-stack, production-ready Python & Flask web application for automating business data collection, validation, cleaning, statistical analysis, PDF report generation, SMTP email delivery, and recurring scheduling.

---

## 1. Project Overview
Automated Email Reporter eliminates repetitive manual reporting workflows. Users can upload CSV/Excel files or connect JSON REST APIs, automatically clean and analyze the data, generate branded multi-page PDF reports with Matplotlib charts, and submit them to multiple email recipients on demand or on a recurring schedule.

## 2. Problem Statement
Business teams spend hours every week exporting spreadsheets, cleaning data, building charts, formatting PDFs, and emailing stakeholders. Manual workflows are error-prone, inconsistent, and difficult to audit.

## 3. Project Objectives
- **Data Collection**: Support CSV, Excel (`.xlsx`), and external REST API ingestion.
- **Data Processing**: Validate, clean, and normalize tabular datasets with transparent, documented rules.
- **Data Analysis & Visualization**: Compute real KPIs and generate Bar, Pie, and Line charts dynamically.
- **PDF Generation**: Build structured, paginated PDFs using ReportLab.
- **Email Automation**: Submit PDF reports over configurable TLS SMTP servers with HTML and plain-text bodies.
- **Automated Scheduling**: Run Daily, Weekly, and Monthly jobs via APScheduler with persistent job storage.
- **Management Dashboard**: Provide a responsive Bootstrap 5 SaaS interface with multi-user isolation.

## 4. Main Features
- Secure user registration, login, password hashing, CSRF protection, and per-user data isolation.
- Drag-free CSV/Excel upload (with encoding fallback and worksheet selection) and REST API JSON import.
- Automated duplicate removal, missing-value imputation, currency/date normalization, and data preview modal.
- Sales-aware and generic tabular analysis engine with data-grounded executive summaries.
- Dynamic Matplotlib charts embedded into ReportLab PDFs with headers, footers, and page numbers.
- Configurable SMTP delivery with HTML/plain-text templates, PDF attachments, and connection testing.
- Recurring Daily, Weekly, and Monthly schedules with pause/resume and duplicate-job prevention.
- Filterable, paginated Execution History with error diagnostics and PDF downloads.

## 5. Technology Stack
- **Backend**: Python 3.13, Flask 3.1, Flask-SQLAlchemy, Flask-Migrate, Flask-Login, Flask-WTF
- **Data & Visualization**: Pandas, NumPy, OpenPyXL, Requests, Matplotlib, ReportLab
- **Scheduling**: APScheduler (`SQLAlchemyJobStore`)
- **Frontend**: HTML5, CSS3, JavaScript, Bootstrap 5, Chart.js, Jinja2
- **Database**: SQLite (development) / PostgreSQL (production)
- **Testing & Deployment**: Pytest, Gunicorn, Docker, Docker Compose

## 6. System Architecture
See [docs/architecture.md](docs/architecture.md) for the full pipeline diagram and multi-worker scheduler architecture.

## 7. Folder Structure
```text
Auto_Mail/
├── app/
│   ├── __init__.py          # Flask app factory & error handlers
│   ├── config.py            # Dev / Testing / Production configs
│   ├── extensions.py        # SQLAlchemy, Migrate, LoginManager, CSRF
│   ├── models.py            # ORM models (User, DataSource, Report, etc.)
│   ├── routes/              # Blueprints (auth, dashboard, data_sources, reports, recipients, schedules, history, settings)
│   ├── services/            # Business logic (collection, validation, cleaning, analysis, charts, pdf, email, report_service)
│   ├── scheduler/           # APScheduler setup & CronTrigger job sync
│   ├── utils/               # Rotating logger, validators, helpers
│   ├── templates/           # Responsive Jinja2 templates
│   └── static/              # Custom CSS & JS
├── data/                    # Sample dataset & runtime uploads/processed/reports/charts
├── docs/                    # Architecture, User Guide, Sample PDF
├── logs/                    # Rotating application logs
├── tests/                   # Pytest unit & integration tests
├── .env.example             # Environment variable template
├── Dockerfile               # Production container image
├── docker-compose.yml       # PostgreSQL + Gunicorn Web + Dedicated Scheduler
├── requirements.txt         # Pinned Python dependencies
├── run.py                   # Local development entrypoint
├── wsgi.py                  # Gunicorn WSGI entrypoint
└── scheduler_worker.py      # Dedicated production scheduler process
```

## 8. Database Design
7 relational models defined in `app/models.py`:
- `users`: Account credentials, timezone, default report title, non-secret SMTP settings.
- `data_sources`: Uploaded/API datasets, file paths, validation & cleaning JSON metadata.
- `recipients`: Saved email contacts scoped per user.
- `reports`: Report configurations linked to a data source.
- `schedules`: Recurring cron configurations (`daily`, `weekly`, `monthly`) and `apscheduler_job_id`.
- `report_executions`: Audit trail of every manual/scheduled run, PDF path, and email status.
- `application_logs`: Persistent execution/event logs.

## 9. Installation Instructions (Local)
```bash
git clone <your-repo-url>
cd Auto_Mail
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# macOS/Linux:
# source venv/bin/activate
pip install -r requirements.txt
```

## 10. Environment Configuration
Copy `.env.example` to `.env` and update values:
```bash
cp .env.example .env
```
Set a strong `SECRET_KEY` and, if sending emails, set `SMTP_USERNAME` and `SMTP_PASSWORD` (never commit `.env`).

## 11. Running the Application
```bash
python run.py
```
Visit `http://localhost:5000` in your browser. Health check is available at `GET /health`.

## 12. Email Configuration (Gmail SMTP Example)
1. Enable 2-Step Verification on your Google Account and generate an **App Password**.
2. Set `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USE_TLS=true`, `SMTP_USERNAME=you@gmail.com`, and `SMTP_PASSWORD=<app-password>` in `.env`.
3. In the app's **Settings** page, click **Test SMTP Connection** to verify authentication.
*(Note: Successful SMTP submission confirms the mail server accepted the message; inbox delivery depends on downstream mail providers.)*

## 13. Scheduling Instructions
- In local development (`python run.py`), APScheduler starts automatically once (avoiding Flask debug reloader duplicates).
- In production (`docker-compose.yml` or Gunicorn), set `SCHEDULER_ENABLED=false` on web workers and run `python scheduler_worker.py` as a single dedicated process.

## 14. Testing Instructions
```bash
python -m pytest -v
```
All 23 unit and integration tests run against an in-memory SQLite database with mocked SMTP and HTTP calls.

## 15. Docker & Production Deployment
```bash
docker compose up --build -d
```
This starts:
- `db` (PostgreSQL 16 with persistent volume)
- `web` (Gunicorn on port `8000` with `SCHEDULER_ENABLED=false`)
- `scheduler` (`python scheduler_worker.py` with `SCHEDULER_ENABLED=true`)

## 16. Limitations
- SMTP credentials are configured globally via environment variables rather than per-user encrypted secrets in the database.
- Live email delivery and cloud deployment require external SMTP credentials and hosting access.

## 17. Future Enhancements
- OAuth2 / Microsoft Graph & Gmail API integrations.
- Asynchronous task queue (e.g., Celery/RQ) for very large multi-million-row datasets.
- Custom PDF branding logo uploads and interactive report builder.
