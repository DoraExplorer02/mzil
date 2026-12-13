from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from string import Template

from .models import Email, SendResult
from .providers import Provider

log = logging.getLogger("mailer")

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"


class MailService:
    def __init__(self, provider: Provider, default_sender: str | None = None,
                 retries: int = 3, backoff: float = 2.0):
        self.provider = provider
        self.default_sender = default_sender or os.environ.get("MAIL_FROM")
        self.retries = retries
        self.backoff = backoff

    def send(self, email: Email) -> SendResult:
        email.sender = email.sender or self.default_sender
        if not email.sender:
            raise ValueError("No sender: pass sender= or set MAIL_FROM")
        email.validate()

        result = SendResult(False, self.provider.name, error="not attempted")
        for attempt in range(1, self.retries + 1):
            result = self.provider.send(email)
            if result.ok:
                log.info("sent %r to %s via %s", email.subject, email.to, result.provider)
                return result
            log.warning("attempt %d/%d failed: %s", attempt, self.retries, result.error)
            if attempt < self.retries:
                time.sleep(self.backoff ** (attempt - 1))
        return result

    def send_template(self, template: str, to: list[str], subject: str,
                      variables: dict | None = None, **kwargs) -> SendResult:
        """Render templates/<template>.txt and/or .html with $placeholders, then send."""
        variables = variables or {}
        text = self._render(f"{template}.txt", variables)
        html = self._render(f"{template}.html", variables)
        if text is None and html is None:
            raise FileNotFoundError(f"No template named {template!r} in {TEMPLATES_DIR}")
        return self.send(Email(to=to, subject=Template(subject).safe_substitute(variables),
                               text=text, html=html, **kwargs))

    def send_bulk(self, template: str, subject: str, recipients: list[dict],
                  delay: float = 0.5) -> list[SendResult]:
        """Each recipient dict needs an 'email' key; all keys are available as $variables."""
        results = []
        for r in recipients:
            results.append(self.send_template(template, [r["email"]], subject, r))
            time.sleep(delay)
        return results

    @staticmethod
    def _render(name: str, variables: dict) -> str | None:
        path = TEMPLATES_DIR / name
        if not path.exists():
            return None
        return Template(path.read_text(encoding="utf-8")).safe_substitute(variables)
