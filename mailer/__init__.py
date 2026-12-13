from .config import load_env, provider_from_env
from .models import Attachment, Email, SendResult
from .service import MailService


def from_env(env_file: str = ".env") -> MailService:
    load_env(env_file)
    return MailService(provider_from_env())


__all__ = ["Attachment", "Email", "MailService", "SendResult", "from_env"]
