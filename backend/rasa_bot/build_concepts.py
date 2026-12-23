"""Setup only. Fit the optional local encoder on project NLU files, never user traffic."""
import csv
from pathlib import Path
import re

from actions.language import LEXICON, normalize
from actions.semantic import MODEL, fit, persist

BOT = Path(__file__).resolve().parent


def training():
    with (BOT.parent / "web_api/health_knowledge.csv").open(encoding="utf-8-sig") as f:
        keys = {(r["intent"], r["entity"]) for r in csv.DictReader(f)}
    for path in sorted((BOT / "data").rglob("nlu.yml")):
        intent = None
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("- "):
                intent = line[10:] if line.startswith("- intent: ask_") else None
            elif intent and line.strip().startswith("- "):
                question = line.strip()[2:]
                terms = re.findall(r"\[([^\]]+)\]\(condition\)", question)
                if len(terms) != 1:
                    continue
                topic = LEXICON.get(normalize(terms[0]))
                if (intent, topic) in keys:
                    yield intent, topic, re.sub(r"\[([^\]]+)\]\(\w+\)", r"\1", question)


if __name__ == "__main__":
    examples = list(training())
    if not examples:
        raise RuntimeError("Missing training examples")
    persist(MODEL, fit(examples))
    print(MODEL.name, len(examples), "training questions", len({r[:2] for r in examples}), "keys")
