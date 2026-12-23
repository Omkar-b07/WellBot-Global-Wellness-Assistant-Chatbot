"""Validate WellBot Rasa block examples and bilingual knowledge keys. No application DB."""
import argparse
import csv
import difflib
import json
import re

from dataset import BASE, BOT, CSV, LABELS, norm, validate

TYPES = {"condition", "duration", "location", "severity"}
INTENTS = set(LABELS.values())


def sections(path):
    section = None
    for n, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.rstrip()
        if not line or line.startswith("#") or line.startswith(("version:", "nlu:")):
            continue
        key = re.fullmatch(r"- (intent|lookup|synonym): (.+)", line)
        if key:
            section = (*key.groups(), [])
            yield section
        elif line.strip().startswith("- ") and section:
            section[2].append((n, line.strip()[2:]))
        elif line.strip() != "examples: |":
            raise ValueError(f"Unrecognized training syntax {path.name} line {n}")


def inspect(folder=BOT, csv_file=CSV, lexicon=None):
    issues, keys, aliases, pairs = [], set(), {}, {}
    if lexicon is None:
        lexicon = json.loads((BOT / "actions/aliases.json").read_text(encoding="utf8"))
    # Validate English synonyms independently of the NLU file as well.
    reference = {"diarahea": "diarrhea", "diarrhoea": "diarrhea", "hydrated": "hydration",
                 "object in my eye": "object in eye", "stres": "stress", "influenza": "flu",
                 "common cold": "cold"}
    for key, terms in lexicon.items():
        for term in terms:
            if term.lower() in reference:
                issues.append(f"Duplicate or ambiguous reference alias {term}")
            reference[term.lower()] = key
    with csv_file.open(encoding="utf-8-sig", newline="") as stream:
        for n, row in enumerate(csv.DictReader(stream), 2):
            key = tuple((row.get(s) or "").lower().strip() for s in ("intent", "entity"))
            if key in keys:
                issues.append(f"CSV {n}: duplicate key {key}")
            if not all(key) or key[0] not in INTENTS or not key[0].startswith("ask_"):
                issues.append(f"CSV {n}: invalid key {key}")
            for lang in ("en", "hi"):
                if not (row.get("response_" + lang) or "").strip():
                    issues.append(f"CSV {n}: missing {lang} response")
            keys.add(key)
    topics = {e for _, e in keys}
    for key in sorted(set(lexicon) - topics):
        issues.append(f"Reference alias target missing from knowledge base: {key}")
    files = {lang: list(sections(folder / "data" / part / "nlu.yml")) for lang, part in [("en", ""), ("hi", "hi")]}
    for lang, blocks in files.items():
        synonyms = set()
        for kind, target, examples in blocks:
            if kind != "synonym":
                continue
            if target in synonyms or target not in topics:
                issues.append(f"{lang}: duplicate or unknown synonym target {target}")
            synonyms.add(target)
            for n, value in examples:
                alias = value.lower()
                if (aliases.get(alias, target) != target or reference.get(alias, target) != target
                        or (alias in topics and alias != target) or (lang == "hi" and alias not in reference)):
                    issues.append(f"{lang} {n}: review synonym {alias} → {target}")
                aliases[alias] = target
    domain = (folder / "domain.yml").read_text(encoding="utf8")
    supported = set(re.findall(r"^  - (\w+)\s*$", domain.split("entities:")[0], re.M))
    for lang, blocks in files.items():
        seen, required = set(), set()
        for kind, name, examples in blocks:
            for n, line in examples:
                at = f"{lang} {n}"
                if kind == "lookup":
                    if aliases.get(line.lower(), line.lower()) not in topics:
                        issues.append(f"{at}: unsupported lookup {line}")
                if kind != "intent":
                    continue
                plain = re.sub(r"\[([^\]]+)\]\(\w+\)", r"\1", line)
                if norm(plain) in seen:
                    issues.append(f"{at}: repeated utterance")
                seen.add(norm(plain))
                if name not in supported or name not in INTENTS:
                    issues.append(f"{at}: unsupported intent {name}")
                if "[" in plain or "]" in plain:
                    issues.append(f"{at}: invalid annotation")
                for raw, entity in re.findall(r"\[([^\]]+)\]\((\w+)\)", line):
                    if entity not in TYPES:
                        issues.append(f"{at}: unsupported entity type {entity}")
                    if entity != "condition":
                        if raw.lower() in topics or raw.lower() in reference:
                            issues.append(f"{at}: topic tagged as {entity}")
                        continue
                    key = aliases.get(raw.lower(), raw.lower())
                    if key not in topics:
                        near = difflib.get_close_matches(key, sorted(topics | (set(reference) - {key})), n=1, cutoff=.76)
                        issues.append(f"{at}: unsupported entity {raw}" + (f" (possible typo of {near[0]})" if near else ""))
                    if name.startswith("ask_"):
                        required.add((name, key))
        pairs[lang] = dict(matches=len(required & keys), distinct=len(required),
                           missing=sorted(f"{k}/{v}" for k,v in required-keys))
        for gap in pairs[lang]["missing"]:
            issues.append(f"{lang}: missing answer for {gap}")
    return pairs, issues


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    pairs, issues = inspect(BASE / "baseline" if args.baseline else BOT)
    # A removed knowledge key can invalidate a frozen label. Still publish the gap report.
    try:
        validate()
    except AssertionError as exc:
        issues.append(f"Evaluation data check failed: {exc}")
    name = "baseline" if args.baseline else "updated"
    report = [f"# Knowledge coverage — {name}", "", "Distinct annotated question intent/topic pairs with exact matches.", ""]
    for lang, data in pairs.items():
        report.append(f"- {lang} {data['matches']}/{data['distinct']}")
    report += ["", "## Findings", ""] + (["- " + x for x in issues] or ["No unresolved structural findings."])
    out = BASE / "results" / f"coverage-{name}.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(report)+"\n", encoding="utf8")
    print(name, {k:(v["matches"],v["distinct"]) for k,v in pairs.items()},len(issues),"findings")
    if issues and not args.baseline:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
