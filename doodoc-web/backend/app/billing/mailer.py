"""Outbound email over SMTP, so any provider works (for example Azure Communication Services SMTP).

Configured only through the environment: SMTP_HOST, SMTP_PORT (default 587, STARTTLS), SMTP_USER, SMTP_PASSWORD, SMTP_FROM.
SMTP_STARTTLS=0 turns STARTTLS off (only for the local mail sink in scripts/mail_sink.py; never in production).
Without SMTP_HOST and SMTP_FROM there is no mailer and features that need email stay switched off.
"""
import os
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage


@dataclass(frozen=True)
class SmtpMailer:
    host: str
    port: int
    user: str
    password: str
    sender: str
    starttls: bool = True

    def send(self, to: str, subject: str, body: str) -> None:
        msg = EmailMessage()  # rejects header injection (newlines) in To/Subject
        msg["From"], msg["To"], msg["Subject"] = self.sender, to, subject
        msg.set_content(body)
        with smtplib.SMTP(self.host, self.port, timeout=10) as s:
            if self.starttls:
                s.starttls(context=ssl.create_default_context())
            if self.user:
                s.login(self.user, self.password)
            s.send_message(msg)


def load_mailer() -> SmtpMailer | None:
    host, sender = os.environ.get("SMTP_HOST", ""), os.environ.get("SMTP_FROM", "")
    if not host or not sender:
        return None
    try:
        port = int(os.environ.get("SMTP_PORT", "587"))
    except ValueError:
        return None
    return SmtpMailer(host, port, os.environ.get("SMTP_USER", ""), os.environ.get("SMTP_PASSWORD", ""), sender,
                      starttls=os.environ.get("SMTP_STARTTLS", "1") != "0")
