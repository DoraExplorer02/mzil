from __future__ import annotations

import os
from pathlib import Path

from .providers import (ConsoleProvider, Provider, ResendProvider, SendGridProvider,
                        SMTPProvider)


def load_env(path: str | Path = ".env") -> None:
    """Minimal .env loader; real environment variables win over the file."""
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _require(key: str) -> str:
    value = os.environ.get(key)
    if not value:
        raise RuntimeError(f"Missing required setting {key} (set it in .env)")
    return value


def provider_from_env() -> Provider:
    kind = os.environ.get("MAIL_PROVIDER", "console").lower()
    if kind == "console":
        return ConsoleProvider()
    if kind == "smtp":
        return SMTPProvider(
            host=_require("SMTP_HOST"),
            port=int(os.environ.get("SMTP_PORT", "587")),
            username=os.environ.get("SMTP_USERNAME"),
            password=os.environ.get("SMTP_PASSWORD"),
            use_ssl=os.environ.get("SMTP_SSL", "false").lower() == "true",
        )
    if kind == "sendgrid":
        return SendGridProvider(_require("SENDGRID_API_KEY"))
    if kind == "resend":
        return ResendProvider(_require("RESEND_API_KEY"))
    raise RuntimeError(f"Unknown MAIL_PROVIDER {kind!r} (use console, smtp, sendgrid or resend)")
