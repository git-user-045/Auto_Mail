import smtplib
from unittest.mock import MagicMock, patch
import pytest

from app.services import email_service
from app.services.email_service import (
    EmailDeliveryError,
    SMTPConfig,
    compose_report_email,
    send_email,
)


@pytest.fixture
def smtp_cfg():
    return SMTPConfig(
        host="smtp.example.com",
        port=587,
        use_tls=True,
        username="sender@example.com",
        password="app-password",
        sender_name="Reporter",
        sender_email="sender@example.com",
        timeout=10,
    )


def test_compose_email_with_pdf_and_multiple_recipients(tmp_path, smtp_cfg):
    pdf_file = tmp_path / "sample.pdf"
    pdf_file.write_bytes(b"%PDF-1.4 sample content")

    msg = compose_report_email(
        smtp_config=smtp_cfg,
        recipients=["a@example.com", "b@example.com", "invalid-email"],
        subject="Weekly Report",
        report_title="Weekly Sales",
        reporting_period="Week 1",
        executive_summary="Total sales reached $5,450.",
        pdf_path=pdf_file,
    )
    assert "a@example.com" in msg["To"]
    assert "b@example.com" in msg["To"]
    assert "invalid-email" not in msg["To"]
    attachments = list(msg.iter_attachments())
    assert len(attachments) == 1
    assert attachments[0].get_filename() == "sample.pdf"


def test_send_email_mocked_success(tmp_path, smtp_cfg):
    pdf_file = tmp_path / "sample.pdf"
    pdf_file.write_bytes(b"%PDF-1.4 sample")
    msg = compose_report_email(
        smtp_config=smtp_cfg,
        recipients=["a@example.com"],
        subject="Test",
        report_title="Test",
        reporting_period="Q1",
        executive_summary="Summary",
        pdf_path=pdf_file,
    )

    mock_smtp = MagicMock()
    mock_smtp.__enter__.return_value = mock_smtp
    mock_smtp.send_message.return_value = {}

    with patch("app.services.email_service.smtplib.SMTP", return_value=mock_smtp):
        result = send_email(smtp_cfg, msg)
        assert result["status"] == "submitted"
        mock_smtp.starttls.assert_called_once()
        mock_smtp.login.assert_called_once_with("sender@example.com", "app-password")
        mock_smtp.send_message.assert_called_once()


def test_send_email_auth_failure(tmp_path, smtp_cfg):
    msg = compose_report_email(
        smtp_config=smtp_cfg,
        recipients=["a@example.com"],
        subject="Test",
        report_title="Test",
        reporting_period="Q1",
        executive_summary="Summary",
    )
    mock_smtp = MagicMock()
    mock_smtp.__enter__.return_value = mock_smtp
    mock_smtp.login.side_effect = smtplib.SMTPAuthenticationError(535, b"Auth failed")

    with patch("app.services.email_service.smtplib.SMTP", return_value=mock_smtp):
        with pytest.raises(EmailDeliveryError, match="authentication failed"):
            send_email(smtp_cfg, msg)


def test_smtp_connection_check(smtp_cfg):
    mock_smtp = MagicMock()
    mock_smtp.__enter__.return_value = mock_smtp
    with patch("app.services.email_service.smtplib.SMTP", return_value=mock_smtp):
        ok, msg = email_service.test_smtp_connection(smtp_cfg)
        assert ok is True
        assert "Successfully authenticated" in msg
