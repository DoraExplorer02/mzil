from __future__ import annotations

import base64
import mimetypes
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Attachment:
    filename: str
    content: bytes
    mime_type: str = "application/octet-stream"

    @classmethod
    def from_path(cls, path: str | Path) -> "Attachment":
        p = Path(path)
        mime, _ = mimetypes.guess_type(p.name)
        return cls(p.name, p.read_bytes(), mime or "application/octet-stream")

    @property
    def b64(self) -> str:
        return base64.b64encode(self.content).decode()


@dataclass
class Email:
    to: list[str]
    subject: str
    text: str | None = None
    html: str | None = None
    sender: str | None = None  # falls back to MAIL_FROM
    cc: list[str] = field(default_factory=list)
    bcc: list[str] = field(default_factory=list)
    reply_to: str | None = None
    attachments: list[Attachment] = field(default_factory=list)

    def validate(self) -> None:
        if not self.to:
            raise ValueError("Email needs at least one recipient")
        if not self.subject:
            raise ValueError("Email needs a subject")
        if not (self.text or self.html):
            raise ValueError("Email needs a text or html body")
        for addr in [*self.to, *self.cc, *self.bcc]:
            if "@" not in addr:
                raise ValueError(f"Invalid email address: {addr!r}")


@dataclass
class SendResult:
    ok: bool
    provider: str
    message_id: str | None = None
    error: str | None = None
