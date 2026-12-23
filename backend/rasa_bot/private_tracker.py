"""One rolling summary per opaque login/thread pair. No transcript."""
import asyncio
import json
import re
from rasa.core.tracker_store import InMemoryTrackerStore
from actions.followup import corrected_topic
from actions.language import ALIASES, condition_keys, normalize

TTL = 300
LOGOUT = re.compile(r"([a-f0-9]{64})\.logout")


def compact_context(meta, events):
    """Keep only a known topic and category. Never persist raw spans, scores or answer IDs."""
    kind = meta.get("kind")
    if kind not in ("knowledge", "clarify", "unsupported"):
        return {}
    summary = {"kind": kind}
    if meta.get("topic") in ALIASES:
        summary["topic"] = meta["topic"]
    category = meta.get("pending")
    if category not in {"ask_symptom", "ask_first_aid", "ask_prevention", "ask_wellness_tip"}:
        return summary
    summary["pending"] = category
    if summary["kind"] != "unsupported":
        return summary
    # Only a review notice carries a category in the unsupported branch.
    # Reconstruct the user's topic inside Rasa. No blocked row data is needed.
    current = None
    for event in reversed(events):
        if event["event"] in ("restart", "session_started"):
            break
        if event["event"] == "user":
            if current is not None:
                break
            current = event
            topics, _ = condition_keys({"text": event.get("text"), "entities":
                                        (event.get("parse_data") or {}).get("entities", [])})
            if len(topics) == 1:
                summary["topic"] = topics.pop()
                break
        elif current and event["event"] == "bot":
            prior = ((event.get("data") or {}).get("custom") or {}).get("wellbot", {})
            if prior.get("topic") in ALIASES and 0 <= current["timestamp"] - event["timestamp"] <= TTL:
                if topics:
                    corrected = corrected_topic(normalize(current.get("text") or ""), prior["topic"])
                    if corrected:
                        summary["topic"] = corrected
                else:
                    summary["topic"] = prior["topic"]
            break
    return summary


class PrivateTrackerStore(InMemoryTrackerStore):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.saved = {}
        self.closed = {}

    def discard(self, sender):
        timer = self.saved.pop(sender, None)
        if timer:
            timer.cancel()
        self.store.pop(sender, None)

    def close_login(self, scope):
        # A concurrent turn may finish after logout. Block its late save.
        if scope not in self.closed:
            loop = asyncio.get_running_loop()
            self.closed[scope] = loop.call_later(TTL, self.closed.pop, scope, None)
        for sender in list(self.saved):
            if sender.startswith(scope + "."):
                self.discard(sender)

    async def _retrieve(self, sender_id, fetch_all_sessions=False):
        command = LOGOUT.fullmatch(sender_id)
        if command:
            self.close_login(command[1])
            return None
        timer = self.saved.get(sender_id)
        if timer and timer.when() < asyncio.get_running_loop().time():
            self.discard(sender_id)
        return await super()._retrieve(sender_id, fetch_all_sessions)

    async def save(self, tracker):
        sender = tracker.sender_id
        self.discard(sender)
        if sender.partition(".")[0] in self.closed or LOGOUT.fullmatch(sender):
            return
        # RulePolicy only needs the previous action. Retain the previous bot's
        # structured topic/pending intent for resolve(), never the raw user event.
        dialogue = tracker.as_dialogue().as_dict()
        keep = []
        for event in reversed(dialogue["events"]):
            kind = event["event"]
            if kind in ("session_started", "restart", "user"):
                break
            if kind == "action" and event.get("name") == "action_listen":
                keep.append(dict(event=kind, timestamp=event["timestamp"], name="action_listen"))
            if kind == "bot":
                meta = ((event.get("data") or {}).get("custom") or {}).get("wellbot", {})
                summary = compact_context(meta, dialogue["events"])
                if not (summary.get("topic") or summary.get("pending")):
                    return
                keep.append(dict(event="bot", timestamp=event["timestamp"], text=None,
                                 data={"custom": {"wellbot": summary}}))
                break
        if not any(e["event"] == "bot" for e in keep):
            return
        dialogue["events"] = list(reversed(keep))
        self.store[sender] = json.dumps(dialogue)
        self.saved[sender] = asyncio.get_running_loop().call_later(TTL, self.discard, sender)
