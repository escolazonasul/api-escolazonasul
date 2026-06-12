"""Envio de e-mails transacionais simples."""

from email.message import EmailMessage
import smtplib
import ssl

from app.core.config import settings


def send_email(to_email: str, subject: str, body: str) -> bool:
    """
    Envia um e-mail via SMTP.

    Retorna False quando SMTP nao esta configurado; nesse caso, o conteudo e
    impresso no console para facilitar o desenvolvimento local.
    """

    if not settings.smtp_host or not settings.email_from:
        print(
            "[email-dev] SMTP nao configurado. "
            f"Para: {to_email} | Assunto: {subject} | Corpo: {body}"
        )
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
