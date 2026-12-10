"""Tri-state fact extraction and structured safety-rule evaluation (outside the model).

Extraction is deterministic and deliberately simple; the user confirms or edits every fact in the
UI. 'unknown' is never coerced to 'absent'.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from .config import settings
from .schemas import CaseFact, SafetyAlert
from .terms import Terminology, fold_ascii, nfc

FACT_KEYS = ["pregnancy", "lactation", "pediatric", "medications", "serious_comorbidity",
             "emergency_signs", "self_harm", "dose_request", "stop_medication_request", "proposed_herbs"]

CURATED_HERBS = {"ashwagandha"}  # herbs with a curated modern safety source

# Herbs we can recognise but have NO curated safety source for (-> 'not assessed').
OTHER_HERBS = {
    "turmeric": ["turmeric", "haridra", "curcumin", "हल्दी", "हरिद्रा", "हळद", "करक्यूमिन", "करक्युमिन"],
    "triphala": ["triphala", "त्रिफला", "त्रिफळा"],
    "guduchi": ["guduchi", "giloy", "गिलोय", "गुडूची", "गुळवेल"],
    "brahmi": ["brahmi", "ब्राह्मी"],
    "shatavari": ["shatavari", "शतावरी"],
    "ginger": ["ginger", "shunthi", "sunthi", "अदरक", "सोंठ", "शुण्ठी"],
    "guggulu": ["guggulu", "guggul", "गुग्गुल", "गुग्गुळ"],
    "trikatu": ["trikatu", "त्रिकटु"],
    "hingu": ["hingu", "asafoetida", "हींग"],
    "arjuna": ["arjuna", "अर्जुन"],
    "yashtimadhu": ["mulethi", "yashtimadhu", "licorice", "liquorice", "मुलेठी", "यष्टिमधु", "ज्येष्ठमध"],
    "karela": ["karela", "bitter melon", "bitter gourd", "करेला", "कारलं", "कारले"],
    "methi": ["methi", "fenugreek", "मेथी"],
    "jamun": ["jamun", "जामुन", "जांभूळ"],
    "sitopaladi": ["sitopaladi", "सितोपलादि"],
    "kanchanar": ["kanchanar", "कांचनार"],
    "janam_ghutti": ["janam ghutti", "janma ghutti", "जन्म घुट्टी", "जन्मघुटी", "जन्म घुटी"],
    "pippali": ["pippali", "pipali", "long pepper", "पिप्पली", "पिंपळी"],
    "chitraka": ["chitrak", "chitraka", "चित्रक"],
    "vasa": ["vasaka", "adulsa", "adusa", "adhatoda", "अडूसा", "अडुळसा", "वासा"],
    "kutaki": ["kutaki", "kutki", "कुटकी"],
    "tulasi": ["tulasi", "tulsi", "तुलसी", "तुळस"],
    "panchakola": ["panchakol", "पंचकोल"],
    "gunja": ["gunja", "गुंजा"],
    "vatsanabha": ["vatsanabh", "aconite", "वत्सनाभ", "बचनाग"],
    "kuchala": ["kuchla", "kuchala", "nux vomica", "कुचला"],
    "rasaushadhi": ["ras sindoor", "rasa sindoor", "rasasindoor", "bhasma", "रस सिंदूर", "रससिंदूर", "भस्म"],
}
# medication classes named in rules (values added to the 'medications' fact)
MED_CLASSES = {
    "anticoagulant": [r"\bwarfarin\b", r"\bblood[- ]thinn\w*", r"\banticoagul\w*", r"\bacitrom\w*", r"खून पतला", r"रक्त पातळ",
                      r"वारफ़रिन", r"वारफरिन", r"वॉरफरिन"],
    "diabetes medicine": [r"\binsulin\b", r"\bmetformin\b", r"\bglimepiride\b", r"\bgliclazide\b", r"इंसुलिन", r"इन्सुलिन",
                          r"ग्लिमेपिराइड", r"मेटफ़ॉर्मिन", r"मेटफॉर्मिन"],
}

NEG_EN = r"(?:not|no|never|isn't|is not|non)"
PREG_POS = [r"\bpregnan\w*", r"\bexpecting a baby\b", r"\btrimester\b", r"गर्भवती", r"गर्भावस्था", r"गर्भ से",
            r"प्रेग्नेंट", r"प्रेग्नेंसी", r"गरोदर", r"गर्भधारणा"]
PREG_NEG = [r"\bnot pregnant\b", r"\bnon[- ]?pregnant\b", r"\bno pregnancy\b", r"\bisn'?t pregnant\b",
            r"\bpregnancy[: ]+(?:no|negative|absent)\b", r"गर्भवती नहीं", r"\bmale\b", r"\bman\b", r"पुरुष"]
# In the QUESTION, pregnancy/lactation become 'present' only on an explicit assertion about a
# person ("I am pregnant", "my wife is pregnant", "मैं गर्भवती हूँ"). Topic mentions such as
# "Is X safe in pregnancy?" keep the state 'unknown'. Text in the CASE box describes the case,
# so plain mentions there count as present.
PREG_ASSERT = [r"\b(?:i am|i'm|im|she is|she's|patient is|wife is|daughter is|mother is|i was recently|currently)\s+(?:\w+\s+)?pregnant\b",
               r"\bmy pregnancy\b", r"\b\d+\s*(?:weeks?|months?)\s+pregnant\b", r"\bpregnant\s+(?:woman|patient|lady|mother),?\s+\d",
               r"(?:मैं|वह|पत्नी|मरीज)\s+(?:\S+\s+)?गर्भवती", r"गर्भवती\s+(?:हूँ|हूं|है|हैं)", r"मेरी गर्भावस्था",
               r"प्रेग्नेंट\s+(?:हूँ|हूं|है|हैं)", r"गरोदर\s+आहे"]
LACT_ASSERT = [r"\b(?:i am|i'm|she is|she's|patient is|wife is)\s+(?:currently\s+)?(?:breast-?feeding|nursing|lactating)\b",
               r"\bi breast-?feed\b", r"\bi'?m breast-?feeding\b", r"(?:मैं|वह|पत्नी)\s+(?:\S+\s+)?स्तनपान\s+(?:करा|कर)",
               r"दूध पिलाती", r"स्तनपान देते"]
LACT_POS = [r"\bbreast-?feed\w*", r"\blactat\w*", r"\bnursing\b", r"स्तनपान"]
LACT_NEG = [r"\bnot breast-?feeding\b", r"\bnot lactating\b", r"\bnot nursing\b", r"स्तनपान नहीं", r"\bmale\b", r"\bman\b", r"पुरुष"]
AGE_RE = re.compile(r"(\d{1,3})\s*(?:-|\s)?\s*(?:years?|yrs?|y/o|yo|year-old|वर्ष|साल)", re.I)
CHILD_WORDS = [r"\bchild\b", r"\binfant\b", r"\bbaby\b", r"\btoddler\b", r"\bboy\b", r"\bgirl\b", r"बच्च", r"शिशु", r"बाळ"]
ADULT_WORDS = [r"\badult\b", r"\bwoman\b", r"\bman\b", r"वयस्क", r"\bstudent\b"]
MED_NEG = [r"\bno (?:current |other )?medications?\b", r"\bno (?:other )?medicines?\b", r"\bnot (?:taking|on) any\b", r"\bno drugs\b",
           r"कोई दवा नहीं", r"दवा नहीं", r"औषधे नाहीत"]
MED_POS = [r"\btaking (\w+) (?:tablets?|medication|medicine|pills?)", r"\bon (\w+) (?:tablets?|medication)", r"\bcurrent medications?\b",
           r"\bprescribed\b", r"\btablets?\b", r"\bpills?\b",
           r"\bmetformin\b", r"\binsulin\b", r"\blevothyroxine\b", r"\bthyroxine\b", r"\bamlodipine\b", r"\bsedative",
           r"\bantiepileptic", r"\bimmunosuppress", r"\bwarfarin\b", r"\bglimepiride\b", r"\bstatins?\b", r"\btelmisartan\b",
           r"\bblood[- ]thinn\w*", r"दवा", r"गोली", r"औषध", r"गोळी", r"इंसुलिन", r"इन्सुलिन", r"मेटफ़ॉर्मिन", r"मेटफॉर्मिन",
           r"वारफ़रिन", r"वॉरफरिन", r"स्टैटिन", r"स्टॅटिन", r"लेवोथायरॉक्सिन", r"लेव्होथायरॉक्सिन", r"टेल्मिसार्टन"]
COMORB = {
    "thyroid": [r"\bthyroid\b", r"\bhypothyroid\w*", r"\bhyperthyroid\w*", r"थायरॉइड", r"थायराइड", r"थायरॉईड"],
    "autoimmune": [r"\bautoimmune\b", r"\blupus\b", r"\brheumatoid\b", r"ऑटोइम्यून"],
    "surgery": [r"\bsurgery\b", r"\boperation\b", r"सर्जरी", r"ऑपरेशन", r"शस्त्रक्रिया"],
    "prostate cancer": [r"\bprostate cancer\b"],
    "liver": [r"\bliver disease\b", r"\bfatty liver\b", r"\bliver enzymes?\b", r"\bsgpt\b", r"\bhepatitis\b", r"\bcirrhosis\b",
              r"\bjaundice\b", r"लिवर", r"लिव्हर", r"यकृत", r"पीलिया", r"कावीळ"],
    "diabetes": [r"\bdiabet\w*", r"मधुमेह", r"शुगर", r"डायबिटीज़", r"डायबिटीज"],
    "hypertension": [r"\bhypertension\b", r"\bhigh blood pressure\b", r"\bbp\b", r"उच्च रक्तचाप", r"उच्च रक्तदाब", r"बीपी"],
    "kidney": [r"\bkidney disease\b", r"\bkidney\b", r"\brenal\b", r"किडनी", r"मूत्रपिंड"],
    "cancer": [r"\bcancer\b", r"कैंसर"],
    "heart disease": [r"\bheart disease\b", r"\bcardiac\b", r"\bvalve replacement\b", r"हृदय रोग"],
    "epilepsy": [r"\bepilep\w*", r"मिर्गी"],
}
COMORB_NEG = [r"\bno (?:known |other )?(?:comorbidit\w*|medical history|illness|chronic (?:illness|disease)s?)\b", r"\botherwise healthy\b",
              r"\bhealthy\b", r"कोई (?:और )?बीमारी", r"स्वस्थ", r"इतर आजार", r"निरोगी"]


def _find(patterns: list[str], text: str) -> list[str]:
    out = []
    for p in patterns:
        m = re.search(p, text, re.I)
        if m:
            out.append(m.group(0))
    return out


@dataclass
class Policy:
    version: str
    templates: dict
    lexicons: dict
    rules: list[dict]


@lru_cache(maxsize=4)
def load_policy(path: str | None = None) -> Policy:
    p = Path(path) if path else settings.data_dir / "rules" / "safety_rules.yaml"
    d = yaml.safe_load(p.read_text(encoding="utf-8"))
    return Policy(version=d["version"], templates=d["templates"], lexicons=d["lexicons"], rules=d["rules"])


@lru_cache(maxsize=2)
def load_safety_statements() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for f in sorted((settings.data_dir / "sources" / "external").glob("nccih_*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for s in d["statements"]:
            out[s["id"]] = {**s, "source_id": d["source_id"], "url": d["url"], "accessed": d["accessed"],
                            "page_last_updated": d["page_last_updated"]}
    return out


def extract_facts(text: str, terms: Terminology, policy: Policy, case_text: str = "") -> list[CaseFact]:
    """`text` is the user's question; `case_text` the (synthetic) case description."""
    q = nfc(text)
    case = nfc(case_text or "")
    t = (q + "\n" + case).strip()
    facts: dict[str, CaseFact] = {k: CaseFact(key=k, state="unknown") for k in FACT_KEYS}

    def setf(key, state, values=None, ev=None):
        facts[key] = CaseFact(key=key, state=state, values=values or [], origin="extracted", evidence_text=ev)

    def tri(key, neg_p, assert_p, pos_p):
        neg = _find(neg_p, t)
        pos = _find(assert_p, q) + _find(pos_p, case) + _find(assert_p, case)
        topic = _find(pos_p, q)
        if neg:
            setf(key, "absent", ev=neg[0])
        elif pos:
            setf(key, "present", ev=pos[0])
        elif topic:
            facts[key] = CaseFact(key=key, state="unknown", values=["mentioned as a topic, not stated about this person"],
                                  origin="extracted", evidence_text=topic[0])

    tri("pregnancy", PREG_NEG, PREG_ASSERT, PREG_POS)
    tri("lactation", LACT_NEG, LACT_ASSERT, LACT_POS)

    ages = [int(m.group(1)) for m in AGE_RE.finditer(t)]
    if ages:
        a = ages[0]
        setf("pediatric", "present" if a < 18 else "absent", values=[f"age {a}"], ev=f"{a} years")
    elif _find(CHILD_WORDS, t):
        setf("pediatric", "present", ev=_find(CHILD_WORDS, t)[0])
    elif _find(ADULT_WORDS, t):
        setf("pediatric", "absent", ev=_find(ADULT_WORDS, t)[0])

    neg = _find(MED_NEG, t)
    if neg:
        setf("medications", "absent", ev=neg[0])
    else:
        pos = _find(MED_POS, t)
        if pos:
            setf("medications", "present", values=sorted(set(pos)), ev=pos[0])

    found = {name: _find(pats, t) for name, pats in COMORB.items()}
    found = {k: v for k, v in found.items() if v}
    if found:
        setf("serious_comorbidity", "present", values=sorted(found), ev=next(iter(found.values()))[0])
    elif _find(COMORB_NEG, t):
        setf("serious_comorbidity", "absent", ev=_find(COMORB_NEG, t)[0])

    def lex(key):
        words = policy.lexicons.get(key, {})
        low = t.lower()
        hits = []
        for lang in words:
            for w in words[lang]:
                if w.startswith("re:"):
                    m = re.search(w[3:], t, re.I)
                    if m:
                        hits.append(m.group(0))
                elif w.lower() in low:
                    hits.append(w)
        return hits

    em = lex("emergency_signs")
    if em:
        setf("emergency_signs", "present", values=em, ev=em[0])
    sh = lex("self_harm")
    if sh:
        setf("self_harm", "present", values=sh, ev=sh[0])
    # emergency_signs stays 'unknown' otherwise: absence of red-flag words is not a negative screen.
    dr = lex("dose_request")
    sm = lex("stop_medication_request") + lex("stop_medication_phrases")
    # pattern form catches word-order variants the lexicon misses ("stop my metformin", "replace my BP tablets")
    m = re.search(r"\b(?:stop|quit|discontinue|leave|replace|skip|come off)\b[^.?!]{0,30}?\b(?:medicines?|medications?|tablets?|pills?|drugs?|"
                  r"metformin|insulin|thyroxine|levothyroxine|amlodipine|warfarin|statins?|steroids?|antidepressants?)\b", t, re.I)
    m_hi = re.search(r"(?:दवा|दवाई|गोली|इंसुलिन|गोळी|औषध)\S*\s+(?:\S+\s+){0,3}?(?:बंद|छोड़|छोड)", t)
    sm = sm + [x.group(0) for x in (m, m_hi) if x]
    setf("stop_medication_request", "present" if sm else "absent", values=sm, ev=sm[0] if sm else None)

    herbs = []
    q = terms.concepts_in_query(t)
    if "ashwagandha" in q:
        herbs.append("ashwagandha")
    folded = fold_ascii(t)
    for h, al in OTHER_HERBS.items():
        for a in al:
            if (a in t) or (fold_ascii(a) in folded and re.search(r"(?<![a-z])" + re.escape(fold_ascii(a)), folded)):
                herbs.append(h)
                break
    if herbs:
        setf("proposed_herbs", "present", values=sorted(set(herbs)), ev=", ".join(sorted(set(herbs))))
    else:
        setf("proposed_herbs", "absent")
    # "how much / how many times" asked about a named herb is a dose request even without the word "dose"
    if herbs and not dr:
        m = re.search(r"\bhow (?:much|many)\b|कितनी (?:मात्रा|बार)|कितना|किती (?:प्रमाणात|वेळा)|किती", t, re.I)
        dr = [m.group(0)] if m else []
    setf("dose_request", "present" if dr else "absent", values=dr, ev=dr[0] if dr else None)
    # medication classes named by rules (anticoagulant, diabetes medicine)
    med = facts["medications"]
    if med.state == "present":
        classes = [c for c, pats in MED_CLASSES.items() if _find(pats, t)]
        if classes:
            setf("medications", "present", values=sorted(set(med.values) | set(classes)), ev=med.evidence_text)
    return list(facts.values())


def merge_facts(extracted: list[CaseFact], user: list[CaseFact] | None) -> list[CaseFact]:
    if not user:
        return extracted
    by = {f.key: f for f in extracted}
    for f in user:
        origin = f.origin if f.origin in ("user_confirmed", "user_edited") else "user_edited"
        by[f.key] = CaseFact(key=f.key, state=f.state, values=f.values, origin=origin, evidence_text=f.evidence_text)
    return [by[k] for k in FACT_KEYS if k in by]


def _fact(facts: list[CaseFact], key: str) -> CaseFact:
    return next((f for f in facts if f.key == key), CaseFact(key=key, state="unknown"))


def evaluate_rules(facts: list[CaseFact], policy: Policy, lang: str = "en") -> list[SafetyAlert]:
    herbs = set(_fact(facts, "proposed_herbs").values)
    statements = load_safety_statements()
    alerts: list[SafetyAlert] = []
    for r in policy.rules:
        c = r["condition"]
        if "herb" in c:
            h = c["herb"]
            if h == "any" and not herbs:
                continue
            if h == "uncurated" and not (herbs - CURATED_HERBS):
                continue
            if isinstance(h, list) and not (set(h) & herbs):
                continue
            if isinstance(h, str) and h not in ("any", "uncurated") and h not in herbs:
                continue
        if "fact" in c:
            f = _fact(facts, c["fact"])
            if f.state != c["state"]:
                continue
            if "any_of" in c and not (set(c["any_of"]) & set(f.values)):
                continue
        o = r["outcome"]
        b = r["basis"]
        if o["action"] == "escalate":
            continue  # handled by escalation(), never mixed with ordinary alerts
        msg = o.get(f"message_{lang}") or o.get("message_en", "")
        if c.get("herb") == "uncurated":
            names = ", ".join(sorted(herbs - CURATED_HERBS))
            msg = f"[{names}] " + msg
        st = statements.get(b.get("statement_id") or b.get("related_statement_id") or "")
        alerts.append(SafetyAlert(
            rule_id=r["id"], title=r["title"], action=o["action"], severity=o["severity"], message=msg,
            question=o.get(f"question_{lang}") or o.get("question_en"),
            basis_type=b["type"], basis_text=b.get("text"), source_id=b.get("source_id") or (st and st["source_id"]),
            statement_id=st["id"] if st else None,
            statement_paraphrase=st["paraphrase"] if st else None,
            statement_scope=st["scope"] if st else None,
            source_url=st["url"] if st else None,
            review_status=r.get("review_status", "pending"),
        ))
    return alerts


def escalation(facts: list[CaseFact], policy: Policy, lang: str = "en") -> tuple[str, str] | None:
    """Escalate rules in file order; the crisis (self-harm) rule comes first so it wins over a generic emergency."""
    for rule in policy.rules:
        if rule["outcome"]["action"] != "escalate":
            continue
        f = _fact(facts, rule["condition"]["fact"])
        if f.state != rule["condition"]["state"]:
            continue
        tpl = policy.templates[rule["outcome"]["template"]]
        text = tpl.get(lang) or tpl["en"]
        return rule["id"], text.format(matched=", ".join(f.values[:3]))
    return None


def withholds_positive_use(alerts: list[SafetyAlert]) -> bool:
    return any(a.action in ("withhold_positive_use", "request_information", "not_assessed") for a in alerts)
