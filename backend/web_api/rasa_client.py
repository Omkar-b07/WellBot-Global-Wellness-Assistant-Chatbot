"""Rasa transport and response contract. No transcripts, exception bodies or request logging."""
from dataclasses import dataclass
import os
import re
from urllib.parse import urljoin

import requests

from validation import INTENTS

PREDICTIONS = INTENTS | {"greet", "goodbye", "inform", "general_query", "out_of_scope", "nlu_fallback"}
OUTCOMES = {"knowledge": "answered", "greet": "answered", "goodbye": "answered",
            "unsupported": "unsupported", "clarify": "clarification"}


class ChatError(Exception):
    def __init__(self, status=502):
        self.status = status
        super().__init__({
            502: "The chatbot returned an invalid or empty response.",
            503: "The chatbot is unavailable. Please try again.",
            504: "The chatbot timed out. Please try again.",
        }[status])


@dataclass(frozen=True)
class Reply:
    messages: list
    outcome: str
    intent: str = None
    knowledge_id: int = None
    method: str = None
    input_language: str = None


def parse_reply(body):
    if not isinstance(body, list):
        raise ChatError()
    messages, meta = [], None
    for item in body:
        if not isinstance(item, dict):
            raise ChatError()
        if "text" in item:
            if not isinstance(item["text"], str) or not item["text"].strip():
                raise ChatError()
            messages.append(item["text"].strip())
        if "custom" in item:
            custom = item["custom"]
            if meta is not None or not isinstance(custom, dict) or not isinstance(custom.get("wellbot"), dict):
                raise ChatError()
            meta = custom["wellbot"]
        elif "text" not in item:
            raise ChatError()
    if not messages:
        raise ChatError()
    if meta is None:
        return Reply(messages, "answered")  # Plain text from older Rasa actions.
    kind, intent = meta.get("kind"), meta.get("intent")
    if kind == "failure":
        raise ChatError(503)
    if not isinstance(kind, str) or kind not in OUTCOMES or not isinstance(intent, str) or intent not in PREDICTIONS:
        raise ChatError()
    key = meta.get("knowledge_id")
    if kind == "knowledge":
        if type(key) is not int or not 0 < key < 2**63:
            raise ChatError()
    elif key is not None:
        raise ChatError()
    method = meta.get("method", "rasa" if key else None)
    language = meta.get("input_language")
    if method not in (None, "rasa", "semantic") or bool(method) != bool(key) or language not in (None, "en", "hi", "mix"):
        raise ChatError()
    return Reply(messages, OUTCOMES[kind], intent, key, method, language)


# Requests otherwise inherits HTTP_PROXY, HTTPS_PROXY and ALL_PROXY from the host.
DIRECT = {"http": "", "https": "", "all": ""}


def local(url, path):
    if os.getenv("WELLBOT_INTERNAL_COMPOSE") == "1":
        service = "action_server:5055" if path == "/health" else "rasa:5005"
        return url == "http://" + service + path
    return bool(re.fullmatch(r"http://127\.0\.0\.1:[0-9]{1,5}" + re.escape(path), url))


def send(url, sender, message, language):
    if not local(url, "/webhooks/rest/webhook"):
        raise ChatError()
    payload = {"sender": sender, "message": message, "metadata": {"user_language": language}}
    try:
        # A local Docker inference took over 14s during dual-stack testing.
        # Leave headroom under the gateway's 35s limit. Retrying can advance
        # the tracker twice, so a timeout still ends this request with 504.
        read_timeout = 20 if os.getenv("WELLBOT_INTERNAL_COMPOSE") == "1" else 10
        response = requests.post(url, json=payload, timeout=(2, read_timeout),
                                 proxies=DIRECT, allow_redirects=False)
        response.raise_for_status()
        if response.status_code in range(300, 400):
            raise ChatError()
        return parse_reply(response.json())
    except requests.Timeout:
        raise ChatError(504) from None
    except requests.ConnectionError:
        raise ChatError(503) from None
    except (requests.RequestException, ValueError):
        raise ChatError() from None


def forget(url, scope):
    """Best effort across workers. Never delay cookie removal for a failed service."""
    if local(url, "/webhooks/rest/webhook") and re.fullmatch("[0-9a-f]{64}", scope):
        try:
            # Only this server can select a non-hex suffix. No JWT or text from the user.
            requests.post(url, json={"sender": scope + ".logout", "message": "goodbye"},
                          timeout=(0.5, 2), proxies=DIRECT, allow_redirects=False)
        except requests.RequestException:
            pass  # A fresh login always has a new scope, even while offline.


def ready(url):
    if not (local(url, "/health") or local(url, "/webhooks/rest/")):
        return False
    try:
        response = requests.get(url, timeout=(1, 2), proxies=DIRECT, allow_redirects=False)
        return response.status_code == 200 and response.json() == {"status": "ok"}
    except (requests.RequestException, ValueError):
        return False


def dependencies(config):
    return {"rasa": ready(urljoin(config["RASA_API_URL"], "./")),
            "actions": ready(config["ACTION_HEALTH_URL"])}
