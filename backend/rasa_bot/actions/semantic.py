"""Local supervised concept embeddings. No networking, external model loader or pickle."""
from collections import Counter, defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile

from sqlalchemy import text

from .dialogue import withheld
from .language import BLOCK, TOPIC, evidence, normalize

VERSION = "wellbot-concepts-1"
MODEL = Path(__file__).resolve().parents[1] / "models" / "concepts-v1.json"
MIN_SCORE = .80
MIN_GAP = .12


def unit(vector):
    norm = math.sqrt(sum(v*v for v in vector.values()))
    return {k: v / norm for k, v in vector.items()} if norm else {}


def features(raw):
    # Mask known entities so class words generalise across unrelated topics.
    words = TOPIC.sub(" ", raw).split()
    return set(words) | {" ".join(pair) for pair in zip(words, words[1:])}


def fit(examples):
    """Learn word/bigram to class projections from the training split only."""
    counts = defaultdict(Counter)
    totals = Counter()
    for intent, topic, sentence in examples:
        totals[intent] += 1
        for term in features(normalize(sentence)):
            counts[term][intent] += 1
    weights = {}
    for term, labels in counts.items():
        # Positive association above the class prior, shrunk for rare terms.
        n = sum(labels.values())
        for intent, count in labels.items():
            ratio = count * sum(totals.values()) / (n * totals[intent])
            if ratio > 1.25:
                weights.setdefault(term, {})[intent] = math.log(ratio) * count / (count + 2)
    return {"version": VERSION, "weights": weights, "examples": examples}


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def persist(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf8", dir=path.parent, delete=False) as stream:
        json.dump(data, stream, ensure_ascii=False, sort_keys=True)
    os.replace(stream.name, path)


def embed(model, sentence, label=None):
    raw = normalize(sentence)
    topics, cues = evidence(raw)
    category = Counter()
    for term in sorted(features(raw)):
        category.update(model["weights"].get(term, {}))
    category = unit(category)
    for key in cues:
        category[key] = category.get(key, 0) + 3
    if label:
        intent, topic = label
        topics = {topic}
        category[intent] = category.get(intent, 0) + 3
    return unit({**unit(category), **{"topic:" + t: 1.4 for t in topics}})


class LocalIndex:
    """Version the on-disk vectors by model, keys and content/review revision."""
    def __init__(self, model_path=MODEL, cache=None):
        self.path = Path(model_path)
        self.cache = Path(cache) if cache else self.path.with_suffix(".index.json")
        self.version = None
        self.stamp = None

    def refresh(self, rows):
        stat = self.path.stat()
        stamp = (stat.st_size, stat.st_mtime_ns)
        if stamp != self.stamp:
            model = json.loads(self.path.read_text(encoding="utf8"))
            if model["version"] != VERSION or not model["weights"] or not model["examples"]:
                raise ValueError("Invalid embedding model")
            fingerprint = digest([model, Path(__file__).with_name("language.py").read_text(encoding="utf8")])
            self.model, self.model_id, self.stamp = model, fingerprint, stamp
        keys = sorted((r["intent"], r["entity"], r["id"], r.get("content_version", 0),
                       r.get("review_status")) for r in rows if r["entity"] != "default")
        version = digest([VERSION, self.model_id, keys])
        if self.version == version:
            return
        try:
            data = json.loads(self.cache.read_text(encoding="utf8"))
            if data["version"] == version and data["checksum"] == digest(data["vectors"]):
                self.vectors, self.version = data["vectors"], version
                return
        except (OSError, ValueError, KeyError, TypeError):
            pass
        examples = defaultdict(list)
        for intent, topic, sentence in self.model["examples"]:
            examples[intent, topic].append(sentence)
        vectors = {}
        for intent, topic, *_ in keys:
            label = (intent, topic)
            vectors[intent + "/" + topic] = [
                embed(self.model, sentence, label) for sentence in ["", *examples[label]]]
        persist(self.cache, dict(version=version, vectors=vectors, checksum=digest(vectors)))
        self.vectors, self.version = vectors, version

    def search(self, sentence, k=3):
        query = embed(self.model, sentence)
        if not query or k < 1:
            return []
        def cosine(vector):
            return sum(query.get(key, 0) * value for key, value in vector.items())
        # Max over prototypes within a key, so near-identical examples cannot fill top-k.
        scores = [(key, max(map(cosine, vectors))) for key, vectors in self.vectors.items()]
        return sorted(scores, key=lambda pair: (-pair[1], pair[0]))[:k]


def accept(sentence, ranking, intent=None, minimum=MIN_SCORE, gap=MIN_GAP):
    raw = normalize(sentence)
    topics, cues = evidence(raw)
    if not ranking or BLOCK.search(raw) or len(topics) != 1 or len(cues) > 1:
        return None
    key, score = ranking[0]
    category, topic = key.split("/", 1)
    if not math.isfinite(score) or score < minimum or (len(ranking) > 1 and score - ranking[1][1] < gap):
        return None
    if topic not in topics or (cues and category not in cues):
        return None
    # Never infer symptom vs prevention vs immediate care from similarity alone.
    if not cues and category != "ask_wellness_tip":
        return None
    if intent and intent.startswith("ask_") and intent != category:
        return None
    if intent in {"out_of_scope", "greet", "goodbye"}:
        return None
    if intent and not cues and not intent.startswith("ask_"):
        return None
    return key


def retrieve(conn, index, sentence, intent, language, preview=False):
    # Include distractors before applying the review gate to avoid promoting a weak runner-up.
    rows = conn.execute(text("SELECT * FROM health_knowledge ORDER BY id")).mappings().all()
    index.refresh(rows)
    ranking = index.search(sentence)
    key = accept(sentence, ranking, intent)
    if not key:
        return None, ranking
    row = next(r for r in rows if r["intent"] + "/" + r["entity"] == key)
    if not row["response_" + language]:
        return None, ranking
    if not (preview or reviewed(row)):
        return withheld(row, language, intent), ranking
    return (row["response_" + language], dict(kind="knowledge", intent=intent, topic=row["entity"],
            knowledge_id=row["id"], method="semantic", pending=row["intent"])), ranking


def reviewed(row):
    from datetime import date
    from urllib.parse import urlsplit
    try:
        url = urlsplit(row.get("source_url") or "")
        return bool(row.get("review_status") == "reviewed" and (row.get("source_title") or "").strip()
                    and row.get("editor_key") and row.get("reviewer_key")
                    and row["editor_key"] != row["reviewer_key"]
                    and url.scheme in {"http", "https"} and url.hostname and url.username is None
                    and date.fromisoformat(str(row.get("reviewed_at"))[:10]) <= date.today())
    except ValueError:
        return False
