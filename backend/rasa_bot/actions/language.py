"""Lightweight multilingual lexical features shared by dialogue and indexing."""
import json
import re
import unicodedata
from pathlib import Path

SPELLINGS = {
    "neend": "nind neendd neendh niind nindd", "pani": "paani paaniii panee",
    "kaise": "kese kaiseee kesein kaisey kaisein keseh", "karu": "kru karun karoon karoo krun",
    "karna": "krna", "kare": "kre karein karey", "batao": "btao bataao bta",
    "nahi": "nhi nai nahin", "tanav": "tanaav tanao", "aahar": "aahaar ahar",
    "zukam": "jukam jukaam zukaam", "bukhar": "bukhaar bukar", "kabz": "kabj",
    "lakshan": "lakshann lakshana lakshn lakshaan", "bachav": "bachaav bachao",
    "protein": "protien protiens proteins", "stress": "stres", "sharab": "sharaab", "safai": "safaai",
    # Only explicit spelling families. Edit distance can turn an unrelated word into an illness.
    "fiber": "fibre", "symptoms": "symtoms symptons symptms symtom",
    "prevention": "prevension preventon", "migraine": "migrane migraines",
    "headache": "headaches headach", "uti": "utis", "flu": "flue",
    "cold": "colds", "sprain": "sprains", "scrape": "scrapes", "cut": "cuts",
    "carbohydrates": "carbs carbohydrate", "vitamins": "vitamin",
    "sardi": "sardee srdi", "chahiye": "chaiye chahie chahiyeh",
    "abhi": "abi abhee", "pehle": "pahle pehlay", "turant": "turanth",
    "नींद": "नीन्द निंद निन्द", "बुखार": "बुख़ार", "चाहिए": "चाहिये",
    "लक्षण": "लछण लक्ष्ण लक्षणों", "फ्लू": "फ्लु फ़्लू", "जुकाम": "ज़ुकाम जुखाम",
    "कब्ज": "कब्ज़", "कैसे": "कैसै", "ठीक": "ठिक",
}
FORMS = {unicodedata.normalize("NFKC", v): k for k, group in SPELLINGS.items() for v in group.split()}
ROMAN = frozenset("meri mera mujhe raat ko kaise karu kare karna liye chahiye hai hain hoga kya "
                   "kitna kitne peena batao bataiye bta nahi kam se ka ki ke aur mein abhi "
                   "isse uski iska kis turant pehle madad samjhao lag lakshan bachav hai ji sujhav "
                   "neend pani tanav bukhar aahar zukam kasrat namaste alvida".split())


def normalize(value):
    plain = unicodedata.normalize("NFKC", value).casefold()
    # Hindi sentence punctuation is inside the Devanagari block.
    plain = re.sub(r"[।॥\u200b]", " ", plain).replace("\u200c", "").replace("\u200d", "")
    words = re.findall(r"[\w\u0900-\u097f]+(?:-[\w\u0900-\u097f]+)*", plain)
    return " ".join(FORMS.get(word, word) for word in words)


def detect(value):
    plain = normalize(value)
    if re.search(r"[\u0900-\u097f]", plain):
        return "mix" if re.search("[a-z]", plain) else "hi"
    return "mix" if ROMAN.intersection(plain.split()) else "en"


ALIASES = json.loads(Path(__file__).with_name("aliases.json").read_text(encoding="utf8"))
EXTRA = {
    "sleep": ["neend", "सोने", "sleeping", "sona"], "stress": ["tanav", "tension"],
    "hydration": ["pani", "water", "drink water", "hydrated", "पानी"],
    "dehydration": ["pani ki kami", "पानी की कमी"], "diet": ["aahar", "khanpan", "khan paan"],
    "exercise": ["kasrat", "vyayam", "workout", "workouts", "कसरत"],
    "hygiene": ["saaf safai", "safai", "साफ सफाई", "साफ़ सफ़ाई", "सफ़ाई"],
    "nutrition": ["poshan"], "anxiety": ["chinta"], "insomnia": ["anidra"],
    "mental health": ["mansik swasthya", "mansik sehat", "मानसिक सेहत", "mental wellbeing"],
    "meditation": ["dhyan", "dhyaan", "meditate"],
    "smoking": ["cigarette", "dhumrapan"], "alcohol": ["sharab"], "yoga": ["yog"],
    "cold": ["common cold", "sardi", "zukam"], "flu": ["influenza"], "fever": ["bukhar"],
    "diarrhea": ["diarahea", "diarrhoea", "dast"], "diabetes": ["madhumeh"],
    "stomach ache": ["pet dard"], "headache": ["sirdard", "sir dard", "sar dard"],
    "back pain": ["kamar dard", "peeth dard"], "heart disease": ["dil ki bimari"],
    "constipation": ["kabz"], "depression": ["avsaad"],
    "hypertension": ["high bp", "high blood pressure", "हाई ब्लड प्रेशर", "बढ़ा हुआ रक्तचाप"],
    "sprain": ["moch"], "scrape": ["kharoch"],
    "nosebleed": ["nakseer", "naak se khoon", "nak se khun", "नाक से खून", "नाक से ख़ून",
                  "nose bleed", "nosebleeds", "bloody nose"],
    "seizure": ["daura", "seizures"], "uti": ["urinary tract infection", "urinary tract infections"],
    "screen time": ["screentime", "स्क्रीन का समय"], "work-life balance": ["work life balance"],
    "insect bite": ["bug bite", "insect bites", "bug bites"], "pink eye": ["conjunctivitis"],
    "bee sting": ["madhumakhi ke dank", "bee stings", "मधुमक्खी के डंक"],
    "minor burn": ["minor burns", "small burn", "हल्का जलना"],
    "covid-19": ["covid", "covid 19", "कोविड"], "seasonal allergies": ["seasonal allergy"],
    "cardio exercise": ["cardio"], "healthy fats": ["healthy fat"],
    "object in eye": ["object in my eye"],
}
LEXICON = {normalize(term): key for key, aliases in ALIASES.items()
           for term in [key, *aliases, *EXTRA.get(key, [])]}
TOPIC = re.compile(r"(?<!\S)(?:" + "|".join(map(re.escape, sorted(LEXICON, key=len, reverse=True))) + r")(?!\S)")
REFERENCE = re.compile(
    r"\b(it|its|that|this|those|them|isse|usse|iski|iska|uski|isko|uska|iske|uske)\b"
    r"|इससे|इसका|इसकी|उससे|उसकी|इसमें|उसका|उसके|इसके|उसमें")
SWITCH = re.compile(r"\b(what about|how about|and for|aur|ke baare? mei?n?)\b|के बारे में|^और ")
BARE_REPORT = re.compile(
    r"(?:(?:(?:i|my \w+|he|she|we|they) (?:have|has|got|caught|am having|has got|ve got|m having) "
    r"(?:a |the )?)|(?:mujhe|mere ko|मुझे|मुझको) )?SUBJECT(?: (?:hai|h|है|हैं))?")
CLINICAL_REQUEST = re.compile(
    r"\b(doses?|dosages?|prescri\w*|diagnos\w*|medicines?|medications?|antibiotics?|tablets?|pills?|"
    r"dawa\w*|dava\w*|meds?|mg|insulin|goli|khurak|injections?)\b"
    r"|दवा|दवाई|निदान|खुराक|गोली|डोज|प्रिस्क्रिप्शन")
BLOCK = re.compile(
    CLINICAL_REQUEST.pattern +
    r"|\b(yellow fever|hay fever|cold sores?|cold war|flu shots?|chimney|boiler|water (?:pump|bill)|"
    r"sleep mode|stress test|weather|mausam|bitcoin|tickets?|recipe|forecast|stock market|cricket)\b|मौसम")
CUES = {
    "ask_symptom": re.compile(
        r"\b(symptoms?|signs?|lakshan|nishani\w*|peh?cha+\w*|recognise|recognize|identify|feel[s]? like|"
        r"look[s]? like|how (?:can|do|would) (?:i|you|we) (?:tell|know)|kaise pata|pata kaise)\b"
        r"|लक्षण|संकेत|पहचान|कैसे (?:पता|जान|समझ)|पता कैसे|निशानी|कैसा महसूस"),
    "ask_prevention": re.compile(
        r"\b(prevent\w*|avoid|precautions?|bach(?:av|na|ne|o|u|un|a|ao|ein|e|ana|ane)|roktham|roka|risk|"
        r"from (?:spreading|catching|happening)|stop (?:the )?spread|lower (?:my |the )?chances)\b"
        r"|रोकथाम|बचाव|बचने|बचूँ|बचूं|बचें|बचना|बचा जाए|रोकें|फैलने से|सावधानी|जोखिम|खतरा|ख़तरा"),
    "ask_first_aid": re.compile(
        r"\b(first[ -]aid|immediate\w*|right away|straight away|turant|prathmik \w+|pehli madad|"
        r"what (?:should|can|do) (?:i|we) do (?:first|now)|(?:abhi|filhaal|pehle) kya (?:kar\w*|kare)|"
        r"kya (?:karu|kare) abhi)\b|प्राथमिक (?:उपचार|इलाज)|तुरंत|फ[़]?ौरन|अभी.{0,22}क्या कर|"
        r"क्या कर.{0,15}अभी|पहले क्या कर|फिलहाल.{0,20}क्या कर"),
    "ask_wellness_tip": re.compile(
        r"\b(tips?|routine|habits?|improve|better|sujhav|lifestyle|sudhar\w*|behtar|"
        r"kam (?:kaise )?(?:kar|kr)\w*|kitna|kitne|kitni|benefits?|manage|sources? of)\b"
        r"|सुझाव|बेहतर|सुधार|सुधर|आदत|दिनचर्या|फायदा|कम कैसे|घटाने|मिलता है|ख्याल|ख़याल"),
}


def evidence(raw):
    topics = {LEXICON[m.group()] for m in TOPIC.finditer(raw)}
    if len(topics) > 1 and re.search(r"\bcut (down|back|out|my|the|our)\b", raw):
        topics.discard("cut")
    if "insomnia" in topics and re.search("सोने (से|का|के|की)", raw) and not re.search(
            r"नींद|neend|\bsleep\b", raw):
        topics.discard("sleep")
    if len(topics) > 1 and re.search("ध्यान (दें|देना|रख)", raw):
        topics.discard("meditation")
    cues = {name for name, pattern in CUES.items() if pattern.search(raw)}
    if topics & {"cut", "scrape", "minor burn", "insect bite", "bee sting"} and re.search(
            r"\b(clean|bandage|rinse|dress|care for)\b|साफ कैसे", raw):
        cues.add("ask_first_aid")
    if len(cues) > 1:
        cues.discard("ask_wellness_tip")
    return topics, cues


def condition_keys(message):
    """Normalize model spans against known topics, ignoring stray DIET tokens.

    An explicit alias takes precedence over partial spans (e.g. water inside
    dehydration). Never pass a free-form entity through to the tracker.
    """
    raw = normalize(message.get("text") or "")
    topics, cues = evidence(raw)
    if not topics:
        for entity in message.get("entities", []):
            if entity.get("entity") != "condition":
                continue
            value = normalize(str(entity.get("value") or ""))
            key = LEXICON.get(value)
            mapped = "EntitySynonymMapper" in (entity.get("processors") or [])
            if key and (mapped or f" {value} " in f" {raw} "):
                topics.add(key)
    return topics, cues


# A common DIET error is labelling a conjunction, pronoun or adverb as a
# condition. Ignore these for references and for a pending-category prompt.
FILLER = frozenset((
    "and or also then please exactly too what how do i can would should watch for look out the "
    "tell me more about first aid symptoms signs prevention tips that this it its us them "
    "aur bhi toh to ab abhi kya kaise kare karu karna hai hain h ji batao bataiye chahiye "
    "uske uski iska iske isse bachav lakshan "
    "के का में से और मैं क्या है हो लक्षण इसकी इसका इससे बचाव कैसे बताओ संकेत"
).split())


def unknown_subject(message, raw):
    complement = re.search(r"\b(?:of|for|about) (?:a |an |the )?(\w+)", raw)
    if complement and complement[1] not in FILLER:
        return True
    for entity in message.get("entities", []):
        if entity.get("entity") == "condition":
            value = normalize(str(entity.get("value") or ""))
            if set(value.split()) - FILLER and not REFERENCE.fullmatch(value):
                return True
    return False
