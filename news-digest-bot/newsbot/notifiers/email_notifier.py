from __future__ import annotations

import smtplib
from email.message import EmailMessage

from newsbot.config import Settings
from newsbot.notifiers.base import BaseNotifier


class EmailNotifier(BaseNotifier):
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _build_message(self, subject: str, text_body: str, html_body: str | None = None) -> EmailMessage:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self.settings.email_from
        msg["To"] = ", ".join(self.settings.email_to)
        msg.set_content(text_body)
        if html_body:
            msg.add_alternative(html_body, subtype="html")
        return msg

    def send(self, subject: str, text_body: str, html_body: str | None = None) -> None:
        msg = self._build_message(subject, text_body, html_body)

        with smtplib.SMTP(self.settings.smtp_host, self.settings.smtp_port, timeout=30) as server:
            if self.settings.smtp_use_tls:
                server.starttls()
            server.login(self.settings.smtp_username, self.settings.smtp_password)
            server.send_message(msg)
