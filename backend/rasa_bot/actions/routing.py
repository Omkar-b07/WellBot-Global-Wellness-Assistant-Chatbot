"""Rasa first. Optional local retrieval can only replace an uncertain response."""
from sqlalchemy import text

from .dialogue import reply_language, resolve, withheld
from .followup import CAUSE
from .language import detect, normalize
from .semantic import retrieve, reviewed


def route(conn, message, events, *, index=None, preview=False, measure=False):
    raw = message.get("text") or ""
    language = reply_language(message)
    answer, meta = resolve(conn, message, events)
    intent = meta["intent"]
    ranking = []
    if meta["kind"] == "knowledge":
        row = conn.execute(text("SELECT * FROM health_knowledge WHERE id=:id"),
                           {"id": meta["knowledge_id"]}).mappings().first()
        if not row or not (preview or reviewed(row)):
            answer, meta = withheld(row, language, intent)
        else:
            meta["method"] = "rasa"
            meta["pending"] = row["intent"]
    elif (index is not None and meta["kind"] in {"unsupported", "clarify"}
          and not meta.get("topic") and not meta.get("pending")
          and not CAUSE.search(normalize(raw))):
        try:
            candidate, ranking = retrieve(conn, index, raw, intent, language, preview)
            if candidate:
                answer, meta = candidate
        except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError, IndexError, RuntimeError, ImportError):
            # Missing/corrupt local assets or unwritable cache. Retain the Rasa decision.
            pass
    if measure and ranking:
        meta["ranked"] = [k for k, _ in ranking]
    meta["input_language"] = detect(raw)
    return answer, meta
