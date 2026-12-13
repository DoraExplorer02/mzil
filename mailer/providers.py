"""Connectors that actually deliver mail. Each takes an Email and returns a SendResult."""
from __future__ import annotations

import json
import smtplib
import ssl
import urllib.error
import urllib.request
from email.message import EmailMessage
from email.utils import make_msgid

from .models import Email, SendResult


class Provider:
    name = "base"

    def send(self, email: Email) -> SendResult:
        raise NotImplementedError


class ConsoleProvider(Provider):
    """Prints emails instead of sending them. Safe default for testing."""

    name = "console"

    def send(self, email: Email) -> SendResult:
        print("=" * 60)
        print(f"From:    {email.sender}")
        print(f"To:      {', '.join(email.to)}")
        if email.cc:
            print(f"Cc:      {', '.join(email.cc)}")
        print(f"Subject: {email.subject}")
        print("-" * 60)
        print(email.text or email.html)
        for a in email.attachments:
            print(f"[attachment] {a.filename} ({len(a.content)} bytes)")
        print("=" * 60)
        return SendResult(True, self.name, message_id="console")


class SMTPProvider(Provider):
    """Works with Gmail, Outlook / Microsoft 365, Zoho, Amazon SES SMTP, Mailgun SMTP, etc."""

    name = "smtp"

    def __init__(self, host: str, port: int, username: str | None, password: str | None,
                 use_ssl: bool = False, timeout: int = 30):
        self.host, self.port = host, port
        self.username, self.password = username, password
        self.use_ssl, self.timeout = use_ssl, timeout

    def _build(self, email: Email) -> EmailMessage:
        msg = EmailMessage()
        msg["From"] = email.sender
        msg["To"] = ", ".join(email.to)
        if email.cc:
            msg["Cc"] = ", ".join(email.cc)
        if email.reply_to:
            msg["Reply-To"] = email.reply_to
        msg["Subject"] = email.subject
        msg["Message-ID"] = make_msgid()
        msg.set_content(email.text or "This email requires an HTML-capable client.")
        if email.html:
            msg.add_alternative(email.html, subtype="html")
        for a in email.attachments:
            maintype, _, subtype = a.mime_type.partition("/")
            msg.add_attachment(a.content, maintype=maintype, subtype=subtype or "octet-stream",
                               filename=a.filename)
        return msg

    def send(self, email: Email) -> SendResult:
        msg = self._build(email)
        ctx = ssl.create_default_context()
        try:
            if self.use_ssl:
                server = smtplib.SMTP_SSL(self.host, self.port, timeout=self.timeout, context=ctx)
            else:
                server = smtplib.SMTP(self.host, self.port, timeout=self.timeout)
                server.starttls(context=ctx)
            with server:
                if self.username:
                    server.login(self.username, self.password or "")
                server.send_message(msg, to_addrs=[*email.to, *email.cc, *email.bcc])
            return SendResult(True, self.name, message_id=msg["Message-ID"])
        except (smtplib.SMTPException, OSError) as e:
            return SendResult(False, self.name, error=str(e))


def _post_json(url: str, payload: dict, headers: dict) -> tuple[int, dict, dict]:
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode() or "{}"
            return resp.status, json.loads(body), dict(resp.headers)
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode()}, dict(e.headers)


class SendGridProvider(Provider):
    name = "sendgrid"

    def __init__(self, api_key: str):
        self.api_key = api_key

    def send(self, email: Email) -> SendResult:
        personalization: dict = {"to": [{"email": a} for a in email.to]}
        if email.cc:
            personalization["cc"] = [{"email": a} for a in email.cc]
        if email.bcc:
            personalization["bcc"] = [{"email": a} for a in email.bcc]
        content = []
        if email.text:
            content.append({"type": "text/plain", "value": email.text})
        if email.html:
            content.append({"type": "text/html", "value": email.html})
        payload: dict = {
            "personalizations": [personalization],
            "from": {"email": email.sender},
            "subject": email.subject,
            "content": content,
        }
        if email.reply_to:
            payload["reply_to"] = {"email": email.reply_to}
        if email.attachments:
            payload["attachments"] = [
                {"content": a.b64, "filename": a.filename, "type": a.mime_type}
                for a in email.attachments
            ]
        status, body, headers = _post_json("https://api.sendgrid.com/v3/mail/send", payload,
                                           {"Authorization": f"Bearer {self.api_key}"})
        if status in (200, 202):
            return SendResult(True, self.name, message_id=headers.get("X-Message-Id"))
        return SendResult(False, self.name, error=f"HTTP {status}: {body}")


class ResendProvider(Provider):
    name = "resend"

    def __init__(self, api_key: str):
        self.api_key = api_key

    def send(self, email: Email) -> SendResult:
        payload: dict = {"from": email.sender, "to": email.to, "subject": email.subject}
        if email.text:
            payload["text"] = email.text
        if email.html:
            payload["html"] = email.html
        if email.cc:
            payload["cc"] = email.cc
        if email.bcc:
            payload["bcc"] = email.bcc
        if email.reply_to:
            payload["reply_to"] = email.reply_to
        if email.attachments:
            payload["attachments"] = [{"filename": a.filename, "content": a.b64}
                                      for a in email.attachments]
        status, body, _ = _post_json("https://api.resend.com/emails", payload,
                                     {"Authorization": f"Bearer {self.api_key}"})
        if status in (200, 201):
            return SendResult(True, self.name, message_id=body.get("id"))
        return SendResult(False, self.name, error=f"HTTP {status}: {body}")
