"""Bounded dialogue routing. Text answers come from one exact knowledge key."""
from .followup import (COMMAND, EXTRA_DETAIL, RESET, asks_cause, bounded, changes_subject, corrected_topic,
                       detail_request, refers, residual)
from .language import (ALIASES, BARE_REPORT, BLOCK, CLINICAL_REQUEST, TOPIC,
                       condition_keys, normalize, unknown_subject)

from sqlalchemy import text

CATEGORIES = {
    "ask_symptom": ("symptoms", "लक्षण"),
    "ask_prevention": ("prevention", "बचाव"),
    "ask_first_aid": ("first aid", "प्राथमिक उपचार"),
    "ask_wellness_tip": ("wellness tips", "सुझाव"),
}
QUESTIONS = set(CATEGORIES)
# Only an explicit, short category selection can inherit a clarification topic.
SELECTIONS = {label: key for key, labels in CATEGORIES.items() for label in labels}
SELECTIONS.update({"symptom": "ask_symptom", "lakshan": "ask_symptom", "bachav": "ask_prevention",
                   "रोकथाम": "ask_prevention", "tips": "ask_wellness_tip", "sujhav": "ask_wellness_tip"})
SYSTEM = {
    "reset": ("Context cleared. What would you like to discuss?", "नई बातचीत शुरू हुई। आप किस बारे में पूछना चाहते हैं?"),
    "more": ("I don't have additional information on that aspect.", "इस पहलू पर मेरे पास और जानकारी नहीं है।"),
    "cause": ("I don't have information about causes for that topic.", "मेरे पास इस विषय के कारणों की जानकारी नहीं है।"),
    "greet": ("Hello! I can look up general wellness information. What topic would you like?",
              "नमस्ते! मैं सामान्य स्वास्थ्य जानकारी खोजने में मदद कर सकता हूँ। आप किस विषय के बारे में जानना चाहते हैं?"),
    "goodbye": ("Goodbye! Take care.", "अलविदा! अपना ध्यान रखें।"),
    "clarify": ("What would you like help with? You can ask about a habit or name a condition.",
                "आप किस बारे में पूछना चाहते हैं? किसी आदत या स्वास्थ्य समस्या का नाम बताइए।"),
    "multiple": ("Let's take one topic at a time. Which one would you like to discuss first?",
                 "एक बार में एक विषय लेते हैं। पहले किस बारे में बात करें?"),
    "missing": ("Which condition or topic do you mean?", "आप किस स्थिति या विषय के बारे में पूछ रहे हैं?"),
    "unsupported": ("I don't have an answer for that request. I can help with general wellness questions.",
                    "मेरे पास इस सवाल का जवाब नहीं है। आप सेहत से जुड़ी सामान्य जानकारी पूछ सकते हैं।"),
    "clinical": ("I can't diagnose a condition or recommend medication or a dose. Please ask a qualified clinician.",
                 "मैं बीमारी का निदान नहीं कर सकता और न ही दवा या खुराक बता सकता हूँ। कृपया डॉक्टर से सलाह लें।"),
    "awaiting_review": ("I found a matching entry, but it still needs review before I can share it.",
                        "इस सवाल का जवाब मिला है, लेकिन समीक्षा पूरी होने के बाद ही मैं इसे साझा कर सकता हूँ।"),
    "failure": ("The knowledge service is unavailable. Please try again.",
                "जानकारी सेवा उपलब्ध नहीं है। कृपया फिर से कोशिश करें।"),
}

def previous(events):
    # Use only the immediately preceding bot turn, before this UserUttered.
    now = None
    for event in reversed(events):
        kind = event.get("event")
        if kind in ("restart", "session_started"):
            return {}
        if kind == "user":
            if now is not None:
                return {}
            now = event.get("timestamp", 0)
        if kind == "bot" and now is not None:
            if not 0 <= now - event.get("timestamp", 0) <= 300:
                return {}
            return ((event.get("data") or {}).get("custom") or {}).get("wellbot", {})
    return {}


def system(name, lang, intent, **extra):
    # Keep the existing event contract. Never attach an unpublished answer or its ID.
    kind = {"missing": "clarify", "multiple": "clarify", "clinical": "unsupported",
            "reset": "greet", "cause": "unsupported", "more": "clarify",
            "awaiting_review": "unsupported"}.get(name, name)
    return SYSTEM[name][lang == "hi"], {"intent": intent, "kind": kind, **extra}


def withheld(row, lang, intent):
    if row and row["review_status"] in {"unreviewed", "pending"}:
        # Category only. The private tracker can remember the user's own topic locally.
        return system("awaiting_review", lang, intent, pending=row["intent"])
    return system("unsupported", lang, intent)


def clarify_category(topic, categories, lang, intent):
    # Only show a known catalog topic and fixed labels, never raw extracted text.
    if topic not in ALIASES or not categories:
        return system("unsupported", lang, intent)
    labels = [names[lang == "hi"] for key, names in CATEGORIES.items() if key in categories]
    if lang == "hi":
        name = (ALIASES[topic] or [topic])[0]
        prompt = (f"{name} के बारे में क्या जानना चाहते हैं? इनमें से एक विकल्प लिखें — {', '.join(labels)}।"
                  if len(labels) > 1 else f"{name} के बारे में {labels[0]} जानना चाहते हैं? ‘{labels[0]}’ लिखें।")
    else:
        prompt = (f"What would you like to know about {topic}? Reply with one option — {', '.join(labels)}."
                  if len(labels) > 1 else f"I can cover {labels[0]} for {topic}. Reply “{labels[0]}” to continue.")
    return prompt, {"kind": "clarify", "intent": intent, "topic": topic}


def categories_for(conn, topic):
    rows = conn.execute(text("SELECT intent FROM health_knowledge WHERE entity=:e"), {"e": topic})
    return {row[0] for row in rows} & QUESTIONS


def requested_selection(raw):
    # Limit standalone replies to a category plus polite filler.
    words = raw.split()
    while words and words[-1] in {"please", "pls", "plz", "जी", "बताओ", "बताइए"}:
        words.pop()
    return SELECTIONS.get(" ".join(words))


def additional(conn, prior, lang, intent):
    topic = prior["topic"]
    category = prior.get("pending")
    available = categories_for(conn, topic)
    if category not in available:
        return clarify_category(topic, available, lang, intent)
    # Never invent a second paragraph or disclose a withheld answer.
    reply, meta = system("more", lang, intent, topic=topic, pending=category)
    labels = [pair[lang == "hi"] for key, pair in CATEGORIES.items()
              if key != category and key in available]
    if labels:
        reply += (" आप यह भी पूछ सकते हैं — " if lang == "hi" else " You can also ask about ") + ", ".join(labels) + "."
    else:
        reply += " कोई दूसरा विषय पूछें।" if lang == "hi" else " You can ask about another topic."
    return reply, meta


def reply_language(message):
    """Use the saved reply preference independently of the input language."""
    return "hi" if (message.get("metadata") or {}).get("user_language") == "hi" else "en"


def resolve(conn, message, events):
    intent = (message.get("intent") or {}).get("name", "nlu_fallback")
    lang = reply_language(message)
    raw = normalize(message.get("text") or "")
    if BLOCK.search(raw):
        return system("clinical" if CLINICAL_REQUEST.search(raw) else "unsupported", lang, intent)
    if RESET.fullmatch(raw) and raw not in {"new", "start", "forget"}:
        return system("reset", lang, intent)
    prior = previous(events)
    old = prior.get("topic")
    known = old in ALIASES
    topics, cues = condition_keys(message)
    correction = None
    if len(topics) > 1:
        correction = corrected_topic(raw, old)
        if not correction:
            return system("multiple", lang, intent)
        topics = {correction}
    topic = next(iter(topics), None)
    if asks_cause(raw, cues) and (known or topic or refers(raw)):
        return system("cause", lang, intent)
    if len(cues) > 1:
        focus = topic or (old if known and bounded(raw) and refers(raw) else None)
        if focus:
            return clarify_category(focus, categories_for(conn, focus), lang, intent)
        return system("clarify", lang, intent)

    selection = requested_selection(raw)
    query = next(iter(cues), None) or selection
    pending = prior.get("pending")
    narrow = bounded(raw)
    # Only a bounded reference, direct choice or active slot can outvote an
    # uncertain classifier. Never guess a new condition from a pronoun.
    reference = not topic and narrow and (
        refers(raw) or selection or len(raw.split()) <= 3 or (query and COMMAND.search(raw)))
    filling = (not known and prior.get("kind") == "clarify" and pending in QUESTIONS
               and topic and narrow)
    switch = correction or (known and topic and narrow and (changes_subject(raw) or not residual(raw)))
    if (known and narrow and query == pending and query in QUESTIONS
            and (not topic or topic == old) and EXTRA_DETAIL.search(raw)):
        return additional(conn, prior, lang, intent)
    if not topic and narrow and not query and detail_request(raw):
        if known:
            return additional(conn, prior, lang, intent)
        return system("missing", lang, intent)
    if known and not topic and narrow and not query and refers(raw):
        return clarify_category(old, categories_for(conn, old), lang, intent)
    if not topic and query and narrow:
        if known and reference:
            topic = old
        else:
            return system("missing", lang, intent, pending=query)
    elif not topic and known and refers(raw) and not narrow:
        return system("unsupported", lang, intent)
    if intent in ("out_of_scope", "nlu_fallback") and not (
            (known and reference and query) or filling or switch):
        if topic and intent == "nlu_fallback" and not cues:
            return clarify_category(topic, categories_for(conn, topic), lang, intent)
        return system("unsupported", lang, intent)
    if intent in ("greet", "goodbye") and not topic and not selection:
        return system(intent, lang, intent)

    if not topic:
        if unknown_subject(message, raw):
            return system("unsupported", lang, intent)
        pending = query or intent
        if pending in QUESTIONS:
            return system("missing", lang, intent, pending=pending)
        return system("clarify", lang, intent)

    if topic not in ALIASES:
        return system("unsupported", lang, intent)
    categories = categories_for(conn, topic)
    if not categories:
        return system("unsupported", lang, intent)
    if not query:
        if pending in QUESTIONS and (filling or (switch and old != topic)):
            query = pending
        elif known and old == topic and narrow and detail_request(raw):
            return additional(conn, prior, lang, intent)
        elif len(categories) > 1 and BARE_REPORT.fullmatch(TOPIC.sub("SUBJECT", raw)):
            return clarify_category(topic, categories, lang, intent)
        elif intent == "inform" and categories == {"ask_wellness_tip"}:
            query = "ask_wellness_tip"
        elif intent == "ask_first_aid" and categories == {"ask_wellness_tip"}:
            # Preserve the legacy habit request rule only for vague wording.
            query = "ask_wellness_tip"
        elif intent in QUESTIONS:
            query = intent
        else:
            return clarify_category(topic, categories, lang, intent)

    row = conn.execute(text("SELECT * FROM health_knowledge "
                            "WHERE intent=:i AND entity=:e"), {"i": query, "e": topic}).mappings().first()
    if row and row["response_" + lang]:
        return row["response_" + lang], dict(intent=intent, kind="knowledge", knowledge_id=row["id"], topic=row["entity"])
    return system("unsupported", lang, intent)
