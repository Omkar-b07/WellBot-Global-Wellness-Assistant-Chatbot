"""Bounded grammar for dialogue acts which are not intents in the trained model."""
import re

from .language import FILLER, LEXICON, REFERENCE, SWITCH, TOPIC, normalize

RESET = re.compile(
    r"(?:(?:please|pls|ab|कृपया) )?(?:(?:reset|clear|restart|forget|new|start)"
    r"(?: the| this| our| a)?(?: chat| conversation| context| everything| over| again| fresh)?"
    r"|(?:chat|conversation|baatcheet) (?:reset|restart|clear)(?: kar)?(?: do| dena| karo)?"
    r"|(?:नई|नयी) (?:बातचीत|चैट)(?: शुरू)?(?: करो| करें)?"
    r"|(?:चैट |बातचीत |सब )?(?:रीसेट|रिसेट|फिर से शुरू|दोबारा शुरू|भूल)(?: कर)?(?: दो| करो| करें| जाओ)?)"
    r"(?: please| pls| now| जी)?")
CAUSE = re.compile(r"\b(?:causes?|caused|causing|reasons?|why|wajah|karan|kyun|kyu)\b"
                   r"|कारण|क्यों|वजह")
DETAIL = re.compile(
    r"\b(?:more|details?|elaborate|expand|further|explain|tell|ba?are|samjha\w*|aur bata\w*)\b"
    r"|बारे|विस्तार|और बता|जानकारी|समझा")
EXTRA_DETAIL = re.compile(
    r"\b(?:more|additional|further|details?|elaborate|expand|zyada)\b|विस्तार|ज़्यादा|अधिक")
CORRECTION = re.compile(r"\b(?:meant|mean|actually|rather|instead|correction|matlab|nahi)\b"
                        r"|मतलब|नहीं|असल में|मेरा कहना")
LINK = re.compile(r"^(?:and|also|then|now|aur|ab|or|और|अब|फिर)(?: |$)")
# Every word outside a recognized subject must be accounted for before allowing
# ellipsis. A new noun must never be ignored just because DIET missed its span.
GRAMMAR = FILLER | frozenset("""
a an is are was be does did if my we you your he she him her his they which common usual
typical early warning could may might will should there any give share can list please pls
plz in to too at on now from want know learn need like by get getting for show watch look
out notice experience see some with general usually help helps about exactly instead actually
sorry no mean meant correction rather other again only else different next time same as
before after then one bit little such detail details further expand explain elaborate
additional information hear symptom sign recognise recognize identify tell prevent
preventing prevented avoid avoidance reduce risk precautions precaution spreading spread
catching chance chances wellness tip routines habits habit care immediate right away
first-aid regarding ye woh wo usse uska usko iski isko ise use usme isme usmein ismein us ke
ki ka ko se me mein liye mai main ham hum mujhe mera meri matlab nahi haan na toh ya agar
abhi aur bhi hi ab zara thoda fir phir bta batana do bata bataye bataiye batayen batao
samjhao samjha samjhaoge dijiye chahie chahiye hone ho hota hoti hote sakta sakte sakti hu
hai hoga tha pehchan bachna bachne bachun bachu bache bachao roktham nishani nishan pata
sujhav kis konse kaun kaise kab karna karu kare kar karen bare baare daily routine ये वह
इसका इसके इससे इसे इसमें उसकी उसके उससे उसमें उसको उस इस यह वे या अगर तो भी ही ना फिर अब अभी
जरा ज़रा थोड़ा कृपया जी मुझे हम आप मेरा मेरी बारे लिए पर को की कि हैं हूँ था होती होता होते
होगा सकती सकते सकता चाहिए क्या क्यों कैसे कौन कौनसे से आम और बताना बताओ बताइए बताएं बताएँ
बता दो दीजिए कर करूँ करूं करें करना करे मिल जानना चाहता चाहती पता पहचान दिखते दिखें प्राथमिक
उपचार इलाज रोकथाम बचना बचें बचने बचूं बचूँ सावधानी लक्षणों निशानी बेहतर सुझाव आदतें रोज
दिनचर्या विस्तार जानकारी समझाओ मतलब नहीं nishaniyan rokna रोकना बचाए बचाएं जानें उनको पहले
हो बताइये पूछ कुछ ज्यादा तरीका पहचानें करता पास अलावा खास बतायें कब रोकें बचा जाए उसने talk
talking well previous batayein symptoms more tackle मैं
""".split())
# Closed grammatical classes. Keep new nouns outside this list, even if the
# classifier missed their spans. All additions still consume the word budget.
MODIFIERS = """
myself yourself ourselves yourselves themselves have has having been am were
way ways steps lower lowering easily generally often safely straight immediately
koi kuch tareeka tarika tarike tareeke  turant sahi theek
doge denge dengi dena dijie batayenge batayengi hoga hogi rahenge rahega
तरीके तरीकों उपाय रोज़ कैसी कैसा कैसे हों होगा होगी होंगे ठीक सही रहेगा रहेगी
बताएंगे देंगे देना सकते खुद स्वयं अपने अपनी तुरंत फौरन जोखिम खतरा फैलने
""".split()
GRAMMAR = frozenset(normalize(w) for w in (*GRAMMAR, *MODIFIERS))

# A polite command with a single category can select a menu item even
# without a pronoun. The caller also requires a known topic and bounded text.
COMMAND = re.compile(r"^(?:(?:please|pls|plz|कृपया) )?(?:list|show|give|share|बताओ|बताइए) "
                     r"| (?:बताओ|बताइए|बताएं|बताएँ|batao|bataiye)(?: जी| please)?$")
BACKGROUND = re.compile(r"(?:^| )(?:ki wajah se|के कारण|की वजह से) ")
QUESTION = re.compile(r"(?:^| )(?:kis|kiski|kya|क्या|किस|किसकी)(?: |$)")


def asks_cause(raw, cues):
    """Distinguish 'because of X, habit tips?' from a causal question."""
    if not CAUSE.search(raw):
        return False
    phrase = BACKGROUND.search(raw)
    if not phrase or cues != {"ask_wellness_tip"}:
        return True
    before, after = raw[:phrase.start()], raw[phrase.end():]
    return bool(not before or QUESTION.search(before) or CAUSE.search(before + " " + after)
                or not TOPIC.search(after))


def residual(raw):
    return TOPIC.sub("", raw).split()


def bounded(raw):
    words = residual(raw)
    return len(words) <= 17 and all(w in GRAMMAR for w in words)


def refers(raw):
    return bool(REFERENCE.search(raw) or LINK.search(raw)
                or re.search(r"\b(?:usme|isme|usmein|ismein|ise|use)\b|इसे|उसको", raw))


def changes_subject(raw):
    return bool(SWITCH.search(raw) or CORRECTION.search(raw) or LINK.search(raw)
                or re.search(r"(?:^| )(?:for|instead of|about) |के लिए", raw))


def corrected_topic(raw, old):
    """Only resolve two explicit subjects if one negates the known subject."""
    hits = list(TOPIC.finditer(raw))
    if not old or len(hits) != 2 or not bounded(raw.replace("not ", "")):
        return None
    for i, hit in enumerate(hits):
        if LEXICON[hit.group()] != old:
            continue
        before = raw[:hit.start()].strip().split()
        after = raw[hit.end():].strip().split()
        if before[-1:] == ['not'] or (after and after[0] in {'नहीं','nahi'}):
            return LEXICON[hits[1-i].group()]
    return None


def detail_request(raw):
    return bool(DETAIL.search(raw) or raw.startswith("और "))
