import html
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from pathlib import Path
from typing import Any

from flask import current_app
from app.utils.logger import get_logger
from app.utils.validators import is_valid_email

logger = get_logger("email_service")


class EmailDeliveryError(Exception):
    """Raised when SMTP submission fails."""


@dataclass
class SMTPConfig:
    host: str
    port: int
    use_tls: bool
    username: str
    password: str
    sender_name: str
    sender_email: str
    timeout: int = 15


def resolve_smtp_config(user=None, app_config: dict[str, Any] | None = None) -> SMTPConfig:
    cfg = app_config or current_app.config
    host = (getattr(user, "smtp_host", "") or "").strip() or cfg.get("SMTP_HOST", "smtp.gmail.com")
    port = getattr(user, "smtp_port", None) or int(cfg.get("SMTP_PORT", 587))
    use_tls = getattr(user, "smtp_use_tls", None)
    if use_tls is None:
        use_tls = bool(cfg.get("SMTP_USE_TLS", True))
    username = (getattr(user, "smtp_username", "") or "").strip() or cfg.get("SMTP_USERNAME", "")
    password = cfg.get("SMTP_PASSWORD", "")
    sender_name = (getattr(user, "smtp_sender_name", "") or "").strip() or cfg.get(
        "SMTP_SENDER_NAME", "Automated Email Reporter"
    )
    sender_email = (
        (getattr(user, "smtp_sender_email", "") or "").strip()
        or cfg.get("SMTP_SENDER_EMAIL", "")
        or username
    )
    timeout = int(cfg.get("SMTP_TIMEOUT", 15))
    return SMTPConfig(
        host=host,
        port=int(port),
        use_tls=bool(use_tls),
        username=username,
        password=password,
        sender_name=sender_name,
        sender_email=sender_email,
        timeout=timeout,
    )


def compose_report_email(
    smtp_config: SMTPConfig,
    recipients: list[str],
    subject: str,
    report_title: str,
    reporting_period: str,
    executive_summary: str,
    pdf_path: str | Path | None = None,
) -> EmailMessage:
    valid_recipients: list[str] = []
    for r in recipients:
        ok, normalized = is_valid_email(r)
        if ok:
            valid_recipients.append(normalized)
    if not valid_recipients:
        raise EmailDeliveryError("No valid recipient email addresses provided.")

    sender_addr = smtp_config.sender_email or smtp_config.username
    if not sender_addr:
        raise EmailDeliveryError("Sender email address is not configured.")

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{smtp_config.sender_name} <{sender_addr}>"
    msg["To"] = ", ".join(valid_recipients)

    plain_text = (
        f"{report_title}\n"
        f"Reporting Period: {reporting_period}\n\n"
        f"Executive Summary:\n{executive_summary}\n\n"
        f"Please find the full PDF report attached.\n"
        f"— Automated Email Reporter"
    )
    msg.set_content(plain_text)

    safe_title = html.escape(report_title)
    safe_period = html.escape(reporting_period)
    safe_summary = html.escape(executive_summary)
    html_body = f"""<!DOCTYPE html>
<html>
<body style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; color: #1E293B; background: #F8FAFC; padding: 24px;">
  <div style="max-width: 600px; margin: 0 auto; background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; overflow: hidden;">
    <div style="background: #4F46E5; color: #FFFFFF; padding: 20px 24px;">
      <div style="font-size: 12px; text-transform: uppercase; letter-spacing: 0.08em; opacity: 0.85;">Automated Email Reporter</div>
      <h1 style="margin: 6px 0 0; font-size: 20px;">{safe_title}</h1>
    </div>
    <div style="padding: 24px;">
      <p style="margin: 0 0 12px; font-size: 13px; color: #64748B;"><strong>Reporting Period:</strong> {safe_period}</p>
      <h2 style="font-size: 15px; color: #0F172A; margin: 16px 0 8px;">Executive Summary</h2>
      <p style="font-size: 14px; line-height: 1.6; color: #334155; margin: 0 0 16px;">{safe_summary}</p>
      <div style="background: #F1F5F9; padding: 12px 16px; border-radius: 6px; font-size: 13px; color: #475569;">
        The complete PDF report with charts and tables is attached to this email.
      </div>
    </div>
  </div>
</body>
</html>"""
    msg.add_alternative(html_body, subtype="html")

    if pdf_path:
        path = Path(pdf_path)
        if not path.exists():
            raise EmailDeliveryError(f"PDF attachment not found: {path.name}")
        with open(path, "rb") as f:
            msg.add_attachment(
                f.read(),
                maintype="application",
                subtype="pdf",
                filename=path.name,
            )

    return msg


def send_email(smtp_config: SMTPConfig, message: EmailMessage) -> dict[str, Any]:
    """Submit an email via SMTP. Distinguishes SMTP submission from inbox delivery."""
    if not smtp_config.host:
        raise EmailDeliveryError("SMTP host is not configured.")
    if not smtp_config.username or not smtp_config.password:
        raise EmailDeliveryError("SMTP username or password is not configured in environment.")

    try:
        with smtplib.SMTP(smtp_config.host, smtp_config.port, timeout=smtp_config.timeout) as server:
            server.ehlo()
            if smtp_config.use_tls:
                server.starttls()
                server.ehlo()
            server.login(smtp_config.username, smtp_config.password)
            refused = server.send_message(message)

        if refused:
            logger.warning("SMTP accepted message with some refused recipients: %s", list(refused.keys()))
            return {
                "status": "partial",
                "detail": f"Submitted to SMTP server, but {len(refused)} recipient(s) refused.",
                "refused": list(refused.keys()),
            }

        logger.info("Email submitted to SMTP server %s:%s", smtp_config.host, smtp_config.port)
        return {
            "status": "submitted",
            "detail": "Message accepted by SMTP server for delivery.",
            "refused": [],
        }
    except smtplib.SMTPAuthenticationError as exc:
        logger.error("SMTP authentication failed for host %s", smtp_config.host)
        raise EmailDeliveryError("SMTP authentication failed. Check username/app password.") from exc
    except (smtplib.SMTPException, TimeoutError, OSError) as exc:
        logger.error("SMTP submission error: %s", exc)
        raise EmailDeliveryError(f"SMTP error: {exc}") from exc


def test_smtp_connection(smtp_config: SMTPConfig) -> tuple[bool, str]:
    """Verify SMTP connectivity and authentication without sending an email."""
    if not smtp_config.host:
        return False, "SMTP host is required."
    if not smtp_config.username or not smtp_config.password:
        return False, "SMTP username and SMTP_PASSWORD (in .env) are required."

    try:
        with smtplib.SMTP(smtp_config.host, smtp_config.port, timeout=smtp_config.timeout) as server:
            server.ehlo()
            if smtp_config.use_tls:
                server.starttls()
                server.ehlo()
            server.login(smtp_config.username, smtp_config.password)
        return True, f"Successfully authenticated with {smtp_config.host}:{smtp_config.port}."
    except smtplib.SMTPAuthenticationError:
        return False, "SMTP authentication failed. Verify your username and app password."
    except Exception as exc:
        return False, f"Connection failed: {exc}"
