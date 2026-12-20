# System Architecture — Automated Email Reporter

## 1. Overview
Automated Email Reporter is structured as a modular monolith using Flask, SQLAlchemy, Pandas, Matplotlib, ReportLab, and APScheduler. Business logic is decoupled into independent service modules so both manual dashboard actions and scheduled background jobs execute the exact same pipeline.

## 2. Data & Execution Pipeline
```
Data Source (CSV / Excel / REST API)
   │
   ▼
data_collection.py  ──► Encoding fallback, sheet selection, HTTP timeout & JSON validation
   │
   ▼
data_validation.py  ──► Null checks, duplicate detection, schema inspection
   │
   ▼
data_cleaning.py    ──► Whitespace trimming, currency/date normalization, documented imputation
   │
   ▼
data_analysis.py    ──► Sales & generic KPIs, category breakdowns, time-series trends
   │
   ▼
chart_generator.py  ──► Matplotlib PNGs (Bar, Pie, Line)
   │
   ▼
pdf_generator.py    ──► ReportLab multi-section PDF with headers, footers & pagination
   │
   ▼
email_service.py    ──► SMTP + STARTTLS submission with HTML/plain-text & PDF attachment
   │
   ▼
ReportExecution & ApplicationLog (PostgreSQL / SQLite)
```

## 3. Production Process Separation
In production (`docker-compose.yml`), web traffic and scheduling are separated:
- **`web` service** (Gunicorn, `SCHEDULER_ENABLED=false`): Serves HTTP requests and writes schedule changes to the shared PostgreSQL database.
- **`scheduler` service** (`python scheduler_worker.py`, `SCHEDULER_ENABLED=true`): Runs a single `BackgroundScheduler` backed by `SQLAlchemyJobStore` so jobs never execute multiple times across web workers.
- Both containers share the PostgreSQL database and persistent Docker volumes (`app_data`, `app_logs`).
