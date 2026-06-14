"""Envio de e-mails transacionais simples."""

from email.message import EmailMessage
import json
import smtplib
import ssl
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.core.config import settings


BREVO_SEND_EMAIL_URL = "https://api.brevo.com/v3/smtp/email"


def _log_email_dev(to_email: str, subject: str, body: str) -> None:
    print(
        "[email-dev] Provedor de e-mail nao configurado. "
        f"Para: {to_email} | Assunto: {subject} | Corpo: {body}"
    )


def _send_email_brevo(to_email: str, subject: str, body: str) -> bool:
    """Envia e-mail pela API HTTPS da Brevo."""

    if not settings.brevo_api_key or not settings.email_from:
        _log_email_dev(to_email, subject, body)
        return False

    payload = {
        "sender": {
            "name": settings.email_from_name,
            "email": settings.email_from,
        },
        "to": [{"email": to_email}],
        "subject": subject,
        "textContent": body,
    }

    request = Request(
        BREVO_SEND_EMAIL_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "accept": "application/json",
            "api-key": settings.brevo_api_key,
            "content-type": "application/json",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=10) as response:
            return 200 <= response.status < 300
    except HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Brevo retornou HTTP {exc.code}: {error_body}"
        ) from exc
    except URLError as exc:
        raise RuntimeError(f"Falha de rede ao chamar Brevo: {exc.reason}") from exc


def _send_email_smtp(to_email: str, subject: str, body: str) -> bool:
    """
    Envia um e-mail via SMTP.

    Retorna False quando SMTP nao esta configurado; nesse caso, o conteudo e
    impresso no console para facilitar o desenvolvimento local.
    """

    if not settings.smtp_host or not settings.email_from:
        _log_email_dev(to_email, subject, body)
        return False

    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(body)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
        if settings.smtp_use_tls:
            smtp.starttls(context=ssl.create_default_context())

        if settings.smtp_username and settings.smtp_password:
            smtp.login(settings.smtp_username, settings.smtp_password)

        smtp.send_message(message)

    return True


def send_email(to_email: str, subject: str, body: str) -> bool:
    """Envia e-mail usando o provedor configurado."""

    if settings.email_provider == "brevo":
        return _send_email_brevo(to_email, subject, body)

    return _send_email_smtp(to_email, subject, body)
