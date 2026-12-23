"""Parse aligned, labeled synthetic evaluation messages and check split integrity."""
import csv
import hashlib
import json
import re
import unicodedata
from pathlib import Path

BASE = Path(__file__).resolve().parent
BOT = BASE.parent / "backend/rasa_bot"
CSV = BOT.parent / "web_api/health_knowledge.csv"
LABELS = dict(s="ask_symptom", a="ask_first_aid", w="ask_wellness_tip", p="ask_prevention",
              i="inform", g="greet", b="goodbye", u="out_of_scope", q="general_query")


def norm(text):
    return "".join(c for c in unicodedata.normalize("NFC", text.lower())
                   if unicodedata.category(c)[0] in "LMN")


def training_texts(directory):
    for path in directory.glob("data/**/nlu.yml"):
        examples = False
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("- "):
                examples = line.startswith("- intent:")
            elif examples and line.strip().startswith("- "):
                yield re.sub(r"\[([^\]]+)\](?:\(\w+\)|\{.*?\})", r"\1", line.strip()[2:])


def spans(markup):
    text, entities = "", []
    for part in re.split(r"(\[[^\]]+\])", markup):
        if part.startswith("["):
            word, _, kind = part[1:-1].partition(":")
            entities.append((kind or "condition", len(text), len(text) + len(word)))
            text += word
        else:
            text += part
    return text, entities


def cases(split):
    lines = (BASE / f"data/{split}.txt").read_text(encoding="utf8").splitlines()
    for lang, col in [("en", 1), ("hi", 2)]:
        for num, line in enumerate(lines, 1):
            fields = line.split("|")
            label, *parts = fields[0].split()
            context = [parts.pop()] if re.fullmatch(r"[sawp][0-9]+", parts[-1]) else []
            entity = " ".join(parts)
            text, tags = spans(fields[col])
            previous = None
            if context:
                prev = int(context[0][1:])
                assert 0 < prev < num
                previous = spans(lines[prev-1].split("|")[col])[0]
            key = LABELS[context[0][0] if context else label]
            if entity != "-":
                expected = key + "/" + entity
            else:
                expected = {"g": "greet", "b": "goodbye", "u": "unsupported"}.get(label, "clarify")
            yield dict(id=f"{split}-{lang}-{num:03}", language=lang, intent=LABELS[label],
                       entities=tags, expected=expected, message=text, previous=previous)


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate():
    frozen = json.loads((BASE / "data/sha256.json").read_text())
    with CSV.open(encoding="utf-8-sig", newline="") as file:
        keys = {row["intent"] + "/" + row["entity"] for row in csv.DictReader(file)}
    seen = {norm(s) for folder in (BASE / "baseline", BOT) for s in training_texts(folder)}
    for split in ("dev", "test"):
        assert checksum(BASE / f"data/{split}.txt") == frozen[split], "Evaluation set changed"
        for case in cases(split):
            text = norm(case["message"])
            assert text and text not in seen, f"Duplicate in {case['id']}"
            seen.add(text)
            if "/" in case["expected"]:
                assert case["expected"] in keys, case["id"]


if __name__ == "__main__":
    validate()
    print("Frozen evaluation sets verified: no normalized overlap, supported answer keys checked.")
