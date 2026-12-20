# User Guide — Automated Email Reporter

## 1. Getting Started
1. Open the application in your browser and click **Create Account** to register.
2. Sign in to reach the **Dashboard**.

## 2. Uploading or Connecting a Dataset
1. Go to **Data Sources** in the sidebar.
2. Upload a `.csv` or `.xlsx` file (such as `data/sample_sales.csv`), or enter a JSON REST API endpoint URL.
3. Click **Preview** on any dataset to inspect the cleaned rows, validation notes, and cleaning rules applied.

## 3. Adding Recipients
1. Go to **Recipients**.
2. Add one or more recipient names, email addresses, and optional departments.

## 4. Configuring & Generating Reports
1. Go to **Reports**.
2. Create a report configuration by selecting a dataset, reporting period, and chart types (Bar, Pie, Line).
3. Click **Generate / Send** to produce a PDF immediately and optionally submit it via email to selected recipients.
4. Download generated PDFs directly from the **Reports** or **Execution History** pages.

## 5. Automating Schedules
1. Go to **Schedules**.
2. Select a report, frequency (**Daily**, **Weekly**, or **Monthly**), execution time, time zone, and recipients.
3. Use the Pause/Resume button to toggle any schedule without deleting it.

## 6. Configuring SMTP Email
1. Set `SMTP_PASSWORD` in your `.env` file (for Gmail, use a 16-character App Password).
2. Go to **Settings**, enter your SMTP host (`smtp.gmail.com`), port (`587`), username, and sender email, then click **Test SMTP Connection**.
