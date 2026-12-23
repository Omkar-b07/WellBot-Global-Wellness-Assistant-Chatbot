"""Validation shared by HTTP handlers and administrative commands."""
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

LANGUAGES = {"en", "hi"}
AGE_GROUPS = {"under_18", "18-24", "25-34", "35-44", "45-54", "55+"}
INTENTS = {"ask_symptom", "ask_first_aid", "ask_wellness_tip", "ask_prevention"}


class ValidationError(ValueError):
    pass


def field(data, name, limit, *, optional=False):
    value = data.get(name, "" if optional else None)
    if not isinstance(value, str) or len(value) > limit or "\x00" in value:
        raise ValidationError(f"Invalid {name}.")
    value = value.strip()
    if not value and not optional:
        raise ValidationError(f"Missing {name}.")
    return value


def email_address(value):
    email = field({"email": value}, "email", 120).lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+", email):
        raise ValidationError("Invalid email address.")
    return email


def password_value(value, *, registering=False):
    if not isinstance(value, str) or not value.strip() or "\x00" in value or len(value) > 128:
        raise ValidationError("Invalid password.")
    if registering and len(value) < 8:
        raise ValidationError("Password must be at least 8 characters long.")
    return value


def preferences(data):
    result = {}
    for name, choices in (("preferred_language", LANGUAGES), ("age_group", AGE_GROUPS)):
        if name in data:
            value = data[name]
            if name == "age_group" and value == "":
                result[name] = None
                continue
            if not isinstance(value, str) or value not in choices:
                raise ValidationError(f"Invalid {name}.")
            result[name] = value
    return result


def knowledge_values(data):
    intent = field(data, "intent", 100).lower()
    if intent not in INTENTS:
        raise ValidationError("Unsupported intent.")
    return {
        "intent": intent,
        "entity": field(data, "entity", 100).lower(),
        "response_en": field(data, "response_en", 10000),
        "response_hi": field(data, "response_hi", 10000),
    }


def source_fields(data):
    title = field(data, "source_title", 250, optional=True)
    url = field(data, "source_url", 2048, optional=True)
    if url:
        try:
            parts = urlsplit(url)
            if (parts.scheme not in {"https", "http"} or not parts.hostname or parts.username is not None
                    or any(c.isspace() or ord(c) < 32 for c in url) or "\\" in url or parts.port == 0):
                raise ValueError()
        except ValueError:
            raise ValidationError("Use an HTTP or HTTPS source URL without credentials.") from None
    status = field(data, "review_status", 20, optional=True) or "unreviewed"
    stamp = field(data, "reviewed_at", 10, optional=True)
    reviewed_at = None
    if status == "reviewed":
        if not title or not url:
            raise ValidationError("Reviewed content requires a source title and URL.")
        try:
            reviewed_at = datetime.strptime(stamp, "%Y-%m-%d")
            if reviewed_at.date() > datetime.now(timezone.utc).date():
                raise ValueError()
        except ValueError:
            raise ValidationError("Supply an actual review date through today.") from None
    elif status != "unreviewed" or stamp:
        raise ValidationError("Invalid review status or date.")
    return dict(source_title=title or None, source_url=url or None,
                review_status=status, reviewed_at=reviewed_at)
