"""The PRAMAAN pipeline as direct, inspectable functions:

normalize -> extract/merge facts -> safety precheck (escalation) -> [AyurParam concept expansion]
-> hybrid retrieval -> answerability -> context-limiting search -> safety rules -> evidence
selection under the real token budget -> [AyurParam evidence-bounded explanation] -> ledger
validation -> render.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import uuid
from datetime import datetime, timezone
from functools import lru_cache

import yaml

# bump when a code change alters results, so cached runs are not served stale
PIPELINE_REV = "2026-12-11.2"
from .monographs import CONCEPT_BOTANICAL, find_formulations, find_monographs, monographs_version
from .config import (AYURPARAM_MODEL_ID, AYURPARAM_REVISION, EMBED_MODEL_ID, PROMPT_VERSION, settings)
from .corpus.store import CorpusStore
from .ledger import build_claims, similar
from .llm import (BudgetError, LLMAdapter, build_expand_prompt, build_passage_prompt, clean_output,
                  parse_expansion)
from .retrieval import Hit, Retriever, answerability
from .safety import Policy, escalation, evaluate_rules, extract_facts, merge_facts
from .schemas import (CaseFact, CitationIntegrity, Claim, EvidenceCard, QueryRequest, RunResult, RunTrace,
                      SafetyAlert, StageTrace)
from .terms import IAST_LETTERS, Terminology, deva_to_iast, has_devanagari, nfc

NEG_RE = re.compile(rf"(?<![{IAST_LETTERS}])(?:na|nā|naiva|varjayet|varjayed|tyajet|tyajed|varjya\w*|niṣiddh\w*|ahita\w*|a-hita\w*)(?![{IAST_LETTERS}])")
INTERACTION_RE = re.compile(r"\binteract\w*|\btogether with\b|\balong with\b|\bwith my (?:medicine|medication|tablets?)\b|\bcombine\w*\b|परस्पर|के साथ ले", re.I)
LOCATOR_RE = re.compile(r"\b(Ca|Ah|Su|As)\.(\d{1,2})\.(\d{1,3})\.(\d{1,4}(?:[-+]\d+)*)\b")
NAMED_LOCATOR_RE = re.compile(
    r"\b(charaka|caraka|sushruta|suśruta|susruta|ashtanga\s*sangraha|aṣṭāṅga\s*saṅgraha|astanga\s*sangraha|ashtanga\s*hridaya|aṣṭāṅga\s*hṛdaya|astanga\s*hrdaya|ah)\b[\s,]*"
    r"(sutra|sūtra|su|sū|nidana|nidāna|vimana|vimāna|sharira|śārīra|sarira|indriya|chikitsa|cikitsā|cikitsa|chikitsita|kalpa|siddhi|uttara)\w*"
    r"[\s,]*(\d{1,3})\s*[.:/]\s*(\d{1,4})", re.I)
# the same references written in Devanagari (Hindi / Marathi questions): "चरक शारीरस्थान 8.99"
DEVA_LOCATOR_RE = re.compile(
    r"(चरक|सुश्रुत|अष्टांग\s*संग्रह|अष्टाङ्ग\s*सङ्ग्रह|अष्टांग\s*हृदय|अष्टाङ्ग\s*हृदय)\s*(?:संहिता\S*)?[\s,]*"
    r"(सूत्र|निदान|विमान|शारीर|इन्द्रिय|इंद्रिय|चिकित्सा|कल्प|सिद्धि|उत्तर)\S*[\s,]*(\d{1,3})\s*[.:/]\s*(\d{1,4})")
DEVA_STHANA = {"सूत्र": "su", "निदान": "nid", "विमान": "vim", "शारीर": "sha", "इन्द्रिय": "ind", "इंद्रिय": "ind",
               "चिकित्सा": "chi", "कल्प": "kal", "सिद्धि": "sid", "उत्तर": "utt"}
STHANA_NUM = {
    "Ca": {"su": 1, "nid": 2, "vim": 3, "sha": 4, "sar": 4, "śār": 4, "ind": 5, "chi": 6, "cik": 6, "kal": 7, "sid": 8},
    "Ah": {"su": 1, "sū": 1, "sha": 2, "sar": 2, "śār": 2, "nid": 3, "chi": 4, "cik": 4, "kal": 5, "utt": 6},
    "Su": {"su": 1, "sū": 1, "nid": 2, "sha": 3, "sar": 3, "śār": 3, "chi": 4, "cik": 4, "kal": 5, "utt": 6},
    "As": {"su": 1, "sū": 1, "sha": 2, "sar": 2, "śār": 2, "nid": 3, "chi": 4, "cik": 4, "kal": 5, "utt": 6},
}

# AyurParam expansion may only widen retrieval with these core module concepts (support-detection
# concepts such as visha/srotas/dosha are excluded).
EXPANSION_ALLOWED = {"agni", "mandagni", "vishamagni", "tikshnagni", "samagni", "ama", "ajirna", "ajirna_types", "alasaka",
                     "vishucika", "grahani", "langhana", "pachana_dipana", "ahara_matra", "aruchi", "chardi", "atisara",
                     "shula", "guru_gaurava", "ashwagandha", "amashaya", "kukshi", "shodhana", "prakriti",
                     "dinacharya", "ritucharya", "nidra", "divaswapna", "vyayama",
                     "tridosha", "panchamahabhuta", "saptadhatu", "ahara_tattva", "aharavidhi_vidhana",
                     "ahara_ayatana", "ahara_mala", "dhatumala", "srotas_vimana", "koshtha", "dosha_bheda", "artava"}

COVERAGE = {"en": "PRAMAAN currently covers: Agni, Āma, Ajīrṇa (food quantity, indigestion, grahaṇī), Prakṛti (constitution) and Svasthavṛtta (Dinacaryā, Ṛtucaryā, Nidrā, Divāsvapna, Vyāyāma) and foundational concepts (Tridoṣa, Pañcamahābhūta, Saptadhātu, Āhāra, Āhāravidhividhāna, the eight Āhāravidhiviśeṣāyatanas, Āhāra-mala, Dhātumala, Srotas, Koṣṭha), from selected chapters of the Caraka Saṃhitā, Suśruta Saṃhitā, Aṣṭāṅga Hṛdaya and Aṣṭāṅga Saṅgraha.",
            "hi": "PRAMAAN अभी इन विषयों को कवर करता है: अग्नि, आम, अजीर्ण (आहार मात्रा, अपच, ग्रहणी), प्रकृति और स्वस्थवृत्त (दिनचर्या, ऋतुचर्या, निद्रा, दिवास्वप्न, व्यायाम) और मूल सिद्धांत (त्रिदोष, पंचमहाभूत, सप्तधातु, आहार, आहारविधि विधान, अष्टविध आहार विधि विशेष आयतन, आहार मल, धातुमल, स्रोतस, कोष्ठ) — चरक संहिता, सुश्रुत संहिता, अष्टांग हृदय और अष्टांग संग्रह के चुने हुए अध्यायों से।"}

NOTICES = {
    "en": {
        "answered": "Draft explanation generated by AyurParam from the passages shown. It is an interpretation for study, not a diagnosis, prescription or safety clearance, and is pending human review.",
        "insufficient_evidence": "Insufficient evidence in the indexed corpus to answer this question. Absence of evidence here is not evidence of absence.",
        "escalated": "Urgent-care message shown; ordinary content suppressed.",
        "generation_failed": "AyurParam generated text, but no sentence passed the evidence checks (each was uncited, introduced concepts absent from its passage, or broke policy). Showing retrieved excerpts only; see the audit list.",
        "retrieval_only": "AyurParam is unavailable or disabled: showing retrieved source passages only (degraded mode, no generated explanation).",
        "herb_withheld": "Positive-use interpretation is withheld for this herb query because a safety rule is active or information is missing. Classical mentions are shown as source text only.",
    },
    "hi": {
        "answered": "AyurParam द्वारा दिखाए गए अंशों से तैयार मसौदा व्याख्या। यह अध्ययन हेतु व्याख्या है — निदान, नुस्खा या सुरक्षा-स्वीकृति नहीं — और मानवीय समीक्षा लंबित है।",
        "insufficient_evidence": "अनुक्रमित ग्रंथ-संग्रह में इस प्रश्न के लिए पर्याप्त साक्ष्य नहीं है। यहाँ साक्ष्य का न होना, अभाव का प्रमाण नहीं है।",
        "escalated": "तत्काल चिकित्सा संदेश दिखाया गया; सामान्य सामग्री रोकी गई।",
        "generation_failed": "AyurParam का मसौदा साक्ष्य से सत्यापित नहीं हो सका। केवल प्राप्त अंश दिखाए जा रहे हैं।",
        "retrieval_only": "AyurParam उपलब्ध नहीं है: केवल स्रोत अंश दिखाए जा रहे हैं (सीमित मोड)।",
        "herb_withheld": "सुरक्षा नियम सक्रिय होने या जानकारी अधूरी होने के कारण इस जड़ी-बूटी के उपयोग-समर्थक व्याख्या रोकी गई है। शास्त्रीय उल्लेख केवल स्रोत पाठ के रूप में दिखाए गए हैं।",
    },
}


@lru_cache(maxsize=1)
def load_classical_rules() -> list[dict]:
    d = yaml.safe_load((settings.data_dir / "curated" / "classical_rules.yaml").read_text(encoding="utf-8"))
    for r in d["rules"]:
        r["_groups"] = [[re.compile(x, re.I) for x in g] for g in r["match"]]
    return d["rules"]


def match_classical_rules(text: str, lang: str = "en") -> list[dict]:
    """Curated classical restrictions whose every match group hits the question (study material)."""
    t = nfc(text)
    out = []
    for r in load_classical_rules():
        if all(any(x.search(t) for x in g) for g in r["_groups"]):
            out.append({"id": r["id"], "title": r["title"].get(lang) or r["title"]["en"],
                        "advice": r["advice"].get(lang) or r["advice"]["en"], "verses": list(r["verses"]),
                        "source": "Clinical lead's Anupāna & Ṛtu table (6 Dec 2026)"})
    return out[:3]


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


_FORMULA = re.compile(r"vyākhyāsyām|yathovāca bhagavān|iti ha smāha|^\s*athāta?[ḥs]?|^\s*athāto|ityadhyāyārthasaṅgrah|vyākhyātā[ḥs]?\s*/*\s*$|adhyāyaḥ\s*[/|]*\s*$")


def _formulaic(text: str) -> bool:
    """A short chapter-opening or closing formula (no teaching content of its own)."""
    t = (text or "").strip()
    return len(t) < 90 and bool(_FORMULA.search(t))


def _boundary(run_id: str, n: int, text: str, meta: dict, locations: list[str] | None = None) -> Claim:
    return Claim(
        claim_id=f"{run_id}-b{n}", text=text, claim_type="boundary_statement", evidence_ids=[],
        source_locations=locations or [], interpretation_status="deterministic_template",
        citation_integrity=CitationIntegrity(status="pass", checks={"deterministic_template": True}),
        support_assessment="source_statement", support_detail="System boundary statement (not a domain claim).",
        limitations=[], run_id=run_id, **meta,
    )


def _safety_claim(run_id: str, n: int, a: SafetyAlert, meta: dict) -> Claim:
    loc = [f"{a.source_id}: {a.statement_id} ({a.source_url})"] if a.statement_id else [f"policy rule {a.rule_id}"]
    return Claim(
        claim_id=f"{run_id}-s{n}", text=a.message, claim_type="safety_statement", evidence_ids=[],
        source_locations=loc, interpretation_status="deterministic_template",
        citation_integrity=CitationIntegrity(status="pass", checks={"rule_exists": True, "statement_exists": bool(a.statement_id) or a.basis_type == "product_policy"}),
        support_assessment="source_statement",
        support_detail=("Modern safety reference statement (paraphrase); scope: " + (a.statement_scope or "")) if a.basis_type == "modern_safety_source"
        else "Product policy restriction - not a classical contraindication.",
        limitations=["Rule review status: " + a.review_status], run_id=run_id, **meta,
    )


class Engine:
    def __init__(self, store: CorpusStore, terms: Terminology, policy: Policy, llm: LLMAdapter,
                 retriever: Retriever | None = None):
        self.store = store
        self.terms = terms
        self.policy = policy
        self.llm = llm
        self.retriever = retriever or Retriever(store, terms)

    # ---------------------------------------------------------------- helpers
    def cache_key(self, req: QueryRequest, facts: list[CaseFact]) -> str:
        payload = {
            "q": nfc(req.query), "lang": req.lang, "case": nfc(req.case_text or ""),
            "facts": [f.model_dump(include={"key", "state", "values"}) for f in facts],
            "filter": req.source_filter, "mode": req.retrieval_mode, "use_model": req.use_model,
            "model": AYURPARAM_MODEL_ID, "rev": AYURPARAM_REVISION, "prompt": PROMPT_VERSION,
            "corpus": self.store.corpus_version(), "rules": self.policy.version, "terms": self.terms.version,
            "llm_mode": self.llm.mode, "monographs": monographs_version(), "pipeline": PIPELINE_REV,
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    def requested_locators(self, text: str) -> list[tuple[str, str | None]]:
        """Return [(display, passage_id_or_None)] for explicit verse references in the query."""
        out = []
        for m in LOCATOR_RE.finditer(text):
            pid = f"{m.group(1)}.{int(m.group(2))}.{int(m.group(3))}.{m.group(4)}"
            out.append((m.group(0), pid))
        for m in NAMED_LOCATOR_RE.finditer(text):
            w = m.group(1).lower()
            work = ("Ca" if w.startswith(("cha", "car")) else "Su" if w.startswith(("sus", "suś")) else
                    "As" if ("sang" in w or "saṅg" in w) else "Ah")
            key = m.group(2).lower()[:3]
            sth = STHANA_NUM[work].get(key) or STHANA_NUM[work].get(key[:2])
            if sth:
                out.append((m.group(0), f"{work}.{sth}.{int(m.group(3))}.{int(m.group(4))}"))
            else:
                out.append((m.group(0), None))
        for m in DEVA_LOCATOR_RE.finditer(text):
            w = m.group(1)
            work = "Ca" if w.startswith("चरक") else "Su" if w.startswith("सुश्रुत") else "As" if ("संग्रह" in w or "सङ्ग्रह" in w) else "Ah"
            sth = STHANA_NUM[work].get(DEVA_STHANA[m.group(2)])
            out.append((m.group(0), f"{work}.{sth}.{int(m.group(3))}.{int(m.group(4))}" if sth else None))
        return out

    def definition_pins(self, direct: dict[str, list[str]], raw: str, max_pins: int = 5) -> list[tuple]:
        """Curated definition verses (terminology `definition_verses`) for a definition-type question.

        Applies when the question asks what something is (definition intent), or is a bare term
        ("grahani?"), and not when it asks for signs / causes / treatment. Only the most specific
        queried concept(s) are used (longest matched alias), so "ahara mala" pins Āhāra-mala, not Āhāra."""
        intents = set(direct) & set(self.terms.meta_ids)
        bare = len(re.findall(r"\w+", raw)) <= 3
        if intents - {"intent_definition"} or not ("intent_definition" in intents or bare):
            return []
        cands = []
        for cid, aliases in direct.items():
            c = self.terms.by_id(cid)
            if c and not c.meta and c.definition_verses:
                cands.append((max((len(a) for a in aliases if not a.startswith("(via")), default=0), cid))  # implied parents never win
        if not cands:
            return []
        best = max(n for n, _ in cands)
        out = []
        for _, cid in [x for x in cands if x[0] == best]:
            for pid in self.terms.by_id(cid).definition_verses:
                p = self.retriever.by_id.get(pid)
                if p and all(p.passage_id != q.passage_id for q, _ in out):
                    out.append((p, cid))
        return out[:max_pins]

    def samprapti_pins(self, direct: dict[str, list[str]], max_pins: int = 5) -> list[tuple]:
        """Curated saṃprāpti verses (terminology `samprapti_verses`, the verses the Saṃprāpti maps are drawn from)
        for a question that asks for the saṃprāpti of a disease, e.g. "What is the samprapti of prameha?"."""
        if "intent_samprapti" not in direct:
            return []
        out = []
        for cid in direct:
            c = self.terms.by_id(cid)
            if not c or c.meta:
                continue
            for pid in c.samprapti_verses:
                p = self.retriever.by_id.get(pid)
                if p and all(p.passage_id != q.passage_id for q, _ in out):
                    out.append((p, cid))
        return out[:max_pins]

    def context_limiting(self, concept_ids: list[str], exclude: set[str], k: int = 1) -> list[Hit]:
        if not concept_ids:
            return []
        cands = []
        for p in self.retriever.passages:
            if p.passage_id in exclude:
                continue
            ov = [c for c in concept_ids if c in p.concepts]
            if not ov:
                continue
            if NEG_RE.search(p.text_iast.lower()):
                cands.append((len(ov), p))
        cands.sort(key=lambda x: (-x[0], x[1].position))
        return [Hit(passage=p, matched_concepts=[c for c in concept_ids if c in p.concepts]) for _, p in cands[:k]]

    # ---------------------------------------------------------------- main
    def run(self, req: QueryRequest) -> RunResult:
        T0 = time.perf_counter()
        run_id = "run-" + uuid.uuid4().hex[:10]
        lang = req.lang
        stages: list[StageTrace] = []
        timings: dict[str, float] = {}
        llm_health_mode = self.llm.mode

        # 1. normalise
        t = time.perf_counter()
        raw = req.query
        iast = deva_to_iast(raw) if has_devanagari(raw) else None
        direct = self.terms.concepts_in_query(raw + " " + (req.case_text or ""))
        normalized = {"raw": raw, "nfc": nfc(raw), "script": "devanagari" if iast else "latin", "iast_transliteration": iast,
                      "concepts_direct": direct, "concepts_expanded": {}, "expansion_terms_raw": []}
        timings["normalize_ms"] = (time.perf_counter() - t) * 1000

        # 2. facts
        extracted = extract_facts(raw, self.terms, self.policy, req.case_text or "")
        facts = merge_facts(extracted, req.facts)
        meta_base = {"model_id": AYURPARAM_MODEL_ID, "model_revision": AYURPARAM_REVISION,
                     "prompt_version": PROMPT_VERSION, "corpus_version": self.store.corpus_version()}
        trace = RunTrace(run_id=run_id, created_at=now_iso(), cache_key=self.cache_key(req, facts), llm_mode=llm_health_mode,
                         model_id=AYURPARAM_MODEL_ID, model_revision=AYURPARAM_REVISION, inference_ran=False,
                         prompt_version=PROMPT_VERSION, corpus_version=self.store.corpus_version(),
                         rules_version=self.policy.version, terms_version=self.terms.version,
                         embed_model=EMBED_MODEL_ID if self.retriever.dense else "(dense unavailable)")

        classical_out: list[dict] = []

        def finish(status: str, evidence, claims, rejected, alerts, missing, notice, esc=None, unresolved=None) -> RunResult:
            timings["total_ms"] = (time.perf_counter() - T0) * 1000
            trace.stages = stages
            trace.timings_ms = {k: round(v, 1) for k, v in timings.items()}
            return RunResult(run_id=run_id, status=status, query=raw, lang=lang, normalized_query=normalized, facts=facts,
                             safety_alerts=alerts, missing_information=missing, evidence=evidence, claims=claims,
                             rejected_claims=rejected, answer_notice=notice, escalation_message=esc,
                             unresolved_questions=unresolved or [], classical_rules=list(classical_out),
                             monographs=[] if status == "escalated" else find_monographs(raw + " " + (iast or ""), list(direct)),
                             formulations=[] if status == "escalated" else find_formulations(raw + " " + (iast or "")),
                             trace=trace)

        # 3. safety precheck: escalation stops ordinary content
        esc = escalation(facts, self.policy, lang)
        if esc:
            rule_id, text = esc
            stages.append(StageTrace(name="safety_precheck", ran=True, mode="deterministic", detail={"escalated_by": rule_id}))
            b = _boundary(run_id, 1, text, meta_base, [f"policy rule {rule_id} (escalation template)"])
            return finish("escalated", [], [b], [], [], [], NOTICES[lang]["escalated"], esc=text)
        stages.append(StageTrace(name="safety_precheck", ran=True, mode="deterministic", detail={"escalated_by": None}))

        alerts = evaluate_rules(facts, self.policy, lang)
        missing = [a.question for a in alerts if a.action == "request_information" and a.question]
        herbs = next((f.values for f in facts if f.key == "proposed_herbs"), [])
        herb_withheld = bool(herbs) and any(a.action in ("withhold_positive_use", "request_information", "not_assessed") for a in alerts)

        # 4. explicit locator requests (fabricated-citation defence)
        boundary: list[Claim] = []
        requested_cards: list[EvidenceCard] = []
        for disp, pid in self.requested_locators(raw):
            p = self.store.get(pid) if pid else None
            if p is None:
                boundary.append(_boundary(run_id, len(boundary) + 1,
                    f"The requested reference '{disp}' does not resolve to any passage in the indexed editions (SARIT Caraka, Suśruta, Aṣṭāṅga Hṛdaya, Aṣṭāṅga Saṅgraha). PRAMAAN will not cite or describe it.", meta_base))
            else:
                requested_cards.append(EvidenceCard(label="", passage=p, retrieval={"requested_locator": disp}, role="primary",
                                                    role_note="Explicitly requested locator (resolved)."))
        if boundary and not requested_cards:
            stages.append(StageTrace(name="locator_check", ran=True, mode="deterministic", detail={"unresolved": [b.text for b in boundary]}))
            sc = [_safety_claim(run_id, i + 1, a, meta_base) for i, a in enumerate(alerts)]
            return finish("insufficient_evidence", [], boundary + sc, [], alerts, missing, NOTICES[lang]["insufficient_evidence"])

        # 5. AyurParam stage 1: concept/query expansion
        expanded: dict[str, list[str]] = {}
        # a bare herb name ('amruta', 'pippali') is already exact; model expansion only pulled in unrelated
        # agni/ajīrṇa verses there (clinical lead, 10 Dec 2026), so it is skipped for short herb questions.
        herb_only = len(raw.split()) <= 4 and any(c in CONCEPT_BOTANICAL for c in direct)
        if herb_only:
            stages.append(StageTrace(name="ayurparam_expand", ran=False, mode="skipped",
                                     detail={"note": "short herb-name question: the herb's own term is used without expansion"}))
        elif req.use_model and self.llm.mode != "off" and settings.ayurparam_expand:
            t = time.perf_counter()
            g = self.llm.generate(build_expand_prompt(raw), stage="expand", max_new_tokens=32)
            timings["expand_ms"] = (time.perf_counter() - t) * 1000
            if g.ok:
                trace.inference_ran = trace.inference_ran or g.mode == "live"
                terms_raw = parse_expansion(g.text)
                normalized["expansion_terms_raw"] = terms_raw
                for term in terms_raw:
                    for cid, al in self.terms.concepts_in_query(term).items():
                        if cid not in direct and cid in EXPANSION_ALLOWED:
                            expanded.setdefault(cid, []).append(term)
                normalized["concepts_expanded"] = expanded
            stages.append(StageTrace(name="ayurparam_expand", ran=g.ok, mode=g.mode, ms=round(g.ms, 1),
                                     detail={"raw_output": g.text[:400], "error": g.error, "prompt_tokens": g.prompt_tokens,
                                             "accepted_concepts": list(expanded), "note": "Only terms that map to the curated terminology are used, and only to widen retrieval; answerability uses the user's own terms."}))
        else:
            stages.append(StageTrace(name="ayurparam_expand", ran=False, mode="skipped" if not req.use_model else "unavailable"))

        # 6. retrieve
        t = time.perf_counter()
        concept_ids = list(direct) + [c for c in expanded if c not in direct]
        bm_text = raw + " " + (iast or "") + " " + " ".join(self.terms.expansion_terms(concept_ids))
        dense_q = raw + " " + " ".join(self.terms.by_id(c).label.get("en", "") for c in concept_ids if self.terms.by_id(c))
        hits, rinfo = self.retriever.search(bm_text, concept_ids, dense_q, limit=6, mode=req.retrieval_mode,
                                            source_filter=req.source_filter)
        timings["retrieve_ms"] = (time.perf_counter() - t) * 1000
        domain_direct = [c for c in direct if c not in self.terms.meta_ids]
        if not domain_direct and len(raw.split()) <= 4:   # whitespace words: \w misses Devanagari vowel signs
            # a bare textbook term such as "samprapti", "hetu" or "nidana" names a meta intent and no disease:
            # the passages that carry that term are the evidence (same BM25 and concept-match rule)
            domain_direct = [c for c in direct if c != "intent_definition"]
        ok, why = answerability(hits, domain_direct)
        if requested_cards:
            ok, why = True, "explicit locator requested and resolved"
        stages.append(StageTrace(name="retrieve", ran=True, mode=rinfo["mode"], ms=round(timings["retrieve_ms"], 1),
                                 detail={**rinfo, "answerable": ok, "answerability_reason": why}))

        # 7. evidence cards (+ adjacent context, + context-limiting candidate)
        matched_classical = match_classical_rules(raw, lang) if not requested_cards else []
        classical_out[:] = matched_classical
        if matched_classical and not ok:
            ok, why = True, "classical rule matched: " + ", ".join(c["id"] for c in matched_classical)
        cards: list[EvidenceCard] = []
        seen = set()
        for c in requested_cards:
            cards.append(c)
            seen.add(c.passage.passage_id)
        for p, cid in (self.definition_pins(direct, raw) if ok and not requested_cards else []):
            if p.passage_id in seen:
                continue
            seen.add(p.passage_id)
            label = self.terms.by_id(cid).label.get("en", cid)
            cards.append(EvidenceCard(label="", passage=p, retrieval={"search": f"curated definition verse: {cid}"}, role="primary",
                                      matched_concepts=[c for c in direct if c in p.concepts] or [cid],
                                      role_note=f"Definition verse for {label}, shown first for a definition question. Selection reviewed by the clinical lead (6 Dec 2026)."))
        for p, cid in (self.samprapti_pins(direct) if ok and not requested_cards else []):
            if p.passage_id in seen:
                continue
            seen.add(p.passage_id)
            label = self.terms.by_id(cid).label.get("en", cid)
            cards.append(EvidenceCard(label="", passage=p, retrieval={"search": f"curated saṃprāpti verse: {cid}"}, role="primary",
                                      matched_concepts=[c for c in direct if c in p.concepts] or [cid],
                                      role_note=f"Saṃprāpti verse for {label}, shown first for a saṃprāpti question. Taken from the Saṃprāpti map (team draft of 9 Dec 2026, awaiting the clinical lead's review)."))
        for cr in matched_classical:
            for pid in cr["verses"]:
                p = self.store.get(pid)
                if p is None or pid in seen:
                    continue
                seen.add(pid)
                cards.append(EvidenceCard(label="", passage=p, retrieval={"search": f"classical rule: {cr['id']}"}, role="primary",
                                          role_note=f"Verse for the classical rule '{cr['title']}' (clinical lead's Anupāna & Ṛtu table). Study material, not personal advice."))
        for h in hits:
            if h.passage.passage_id in seen:
                continue
            if _formulaic(h.passage.text_iast):
                continue    # chapter openings/closings ("athāto ... vyākhyāsyāmaḥ", "iti ha smāha") carry no teaching
            if domain_direct and not requested_cards and not set(h.matched_concepts) & set(domain_direct + list(self.terms.meta_ids)):
                continue    # matched only through a model-suggested concept, not the user's own term (clinical lead, 9 Dec)
            seen.add(h.passage.passage_id)
            cards.append(EvidenceCard(label="", passage=h.passage, retrieval=h.as_dict(), role="primary", matched_concepts=h.matched_concepts))
        if cards:
            top = cards[0].passage
            if top.segment_type == "verse" and len(top.xml_ids) == 1:
                for nb in self.store.neighbours(top.passage_id, 1):
                    if nb.position == top.position + 1 and nb.passage_id not in seen:
                        cards.insert(1, EvidenceCard(label="", passage=nb, retrieval={"adjacent_to": top.passage_id}, role="adjacent_context",
                                                     role_note="Following segment, added because the top passage is a single half-verse."))
                        seen.add(nb.passage_id)
        # classical textual mentions of a proposed herb (never safety evidence)
        for herb in herbs:
            if self.terms.by_id(herb) is None:
                continue
            mentions = [p for p in self.retriever.passages if herb in p.concepts and p.passage_id not in seen]
            mentions.sort(key=lambda p: (0 if "herb-mentions" in p.modules else 1, -len(set(p.concepts) & set(direct)), p.source_id, p.position))
            for p in mentions[:2]:
                cards.append(EvidenceCard(label="", passage=p, retrieval={"search": f"herb mention: {herb}"}, role="primary",
                                          matched_concepts=[herb], role_note="Classical textual mention of the proposed herb (list/formulation context). Not modern safety evidence and not a recommendation."))
                seen.add(p.passage_id)
        if ok:
            for h in self.context_limiting(domain_direct, seen):
                cards.append(EvidenceCard(label="", passage=h.passage, retrieval={"search": "context-limiting (negation/restriction markers)"},
                                          role="context_limiting_candidate", matched_concepts=h.matched_concepts,
                                          role_note="Contains negation/restriction wording near a queried concept. Potential difference or limiting context; relationship NOT established - review needed."))
                seen.add(h.passage.passage_id)
        for i, c in enumerate(cards):
            c.label = f"E{i + 1}"

        safety_claims = [_safety_claim(run_id, i + 1, a, meta_base) for i, a in enumerate(alerts)]
        interaction_q = bool(INTERACTION_RE.search(raw))
        if interaction_q:
            boundary.append(_boundary(run_id, len(boundary) + 1,
                "Interaction question: PRAMAAN has no interaction database. Unless a cited safety statement above names this situation, the interaction is NOT ASSESSED (insufficient evidence) - this is not a 'safe' result.", meta_base))
        if herbs:
            boundary.append(_boundary(run_id, len(boundary) + 1,
                "Classical textual mentions of a herb are not modern safety evidence, and modern safety statements are not classical teaching; neither is an individual clearance.", meta_base))
        if not ok:
            stages.append(StageTrace(name="ayurparam_explain", ran=False, mode="skipped", detail={"reason": "not answerable: " + why}))
            # Only show passages that actually share a queried domain concept; otherwise showing the
            # nearest lexical matches looks like an answer (reviewer feedback 2026-11-21, "What is Prakriti?").
            related = [c for c in cards if set(c.matched_concepts) & set(domain_direct)][:4]
            out_of_scope = not domain_direct or not related
            return finish("insufficient_evidence", related, boundary + safety_claims, [], alerts, missing,
                          NOTICES[lang]["insufficient_evidence"] + f" ({why})" + (" " + COVERAGE[lang] if out_of_scope else ""),
                          unresolved=["Which source or chapter would a reviewer expect to address this?"])
        if herb_withheld:
            stages.append(StageTrace(name="ayurparam_explain", ran=False, mode="skipped", detail={"reason": "herb query with active safety rule / missing information"}))
            return finish("answered" if safety_claims else "insufficient_evidence", cards, boundary + safety_claims, [], alerts, missing,
                          NOTICES[lang]["herb_withheld"], unresolved=missing)
        if not req.use_model or self.llm.mode == "off":
            stages.append(StageTrace(name="ayurparam_explain", ran=False, mode="skipped"))
            return finish("retrieval_only", cards, boundary + safety_claims, [], alerts, missing, NOTICES[lang]["retrieval_only"])

        # 8. AyurParam stage 2: per-passage, evidence-bounded explanation (citation bound server-side)
        notes = [a.message for a in alerts if a.action in ("refuse_component",)]
        targets = [c for c in cards if c.role == "primary"][:max(1, settings.explain_passages)]
        attempts: list[dict] = []
        shown: list[Claim] = []
        rejected: list[Claim] = []
        run_meta = {"run_id": run_id, **meta_base}
        any_ok = False
        for card in targets:
            try:
                prompt, budget = build_passage_prompt(raw, lang, card, notes, max_new_tokens=settings.explain_tokens)
            except BudgetError as e:
                attempts.append({"evidence": card.label, "passage_id": card.passage.passage_id, "budget_error": str(e)})
                continue
            t = time.perf_counter()
            g = self.llm.generate(prompt, stage="explain", max_new_tokens=settings.explain_tokens, repetition_penalty=1.15)
            timings[f"explain_ms_{card.label}"] = (time.perf_counter() - t) * 1000
            att = {"evidence": card.label, "passage_id": card.passage.passage_id, "mode": g.mode, "ok": g.ok, "error": g.error,
                   "ms": round(g.ms, 1), "prompt_tokens": g.prompt_tokens, "completion_tokens": g.completion_tokens,
                   "budget": budget.as_dict(), "raw_output": g.text[:1200], "hardware": g.hardware}
            attempts.append(att)
            if not g.ok:
                if g.mode == "unavailable" and not any_ok:
                    break
                continue
            any_ok = True
            trace.inference_ran = trace.inference_ran or g.mode == "live"
            trace.hardware = g.hardware
            out = clean_output(g.text)
            truncated_tail = None
            if g.completion_tokens >= 90 and out and out[-1] not in ".!?।”\")":
                cut = max(out.rfind(". "), out.rfind("। "), out.rfind("? "), out.rfind("! "))
                truncated_tail = out[cut + 1:].strip() if cut >= 0 else out
                out = out[:cut + 1] if cut >= 0 else ""
            if "NOT RELEVANT" in out.upper() and len(out) < 40:
                att["model_said_not_relevant"] = True
                continue
            s_, r_ = build_claims(out, [card], self.terms, self.store, run_meta, withhold_positive=bool(alerts),
                                  bound_card=card, start_index=len(shown) + len(rejected))
            if truncated_tail:
                t_s, t_r = build_claims(truncated_tail, [card], self.terms, self.store, run_meta, withhold_positive=bool(alerts),
                                        bound_card=card, start_index=len(shown) + len(rejected) + len(s_) + len(r_))
                for c in t_s + t_r:
                    c.shown_in_answer = False
                    c.withheld_reason = "incomplete sentence (generation reached the output token limit)"
                r_ += t_s + t_r
            kept = []
            for c in s_:  # one generic sentence is often produced for every verse: show it once
                if any(similar(c.text, x.text) for x in shown + kept):
                    c.shown_in_answer = False
                    c.withheld_reason = "repeats a sentence already shown in this answer"
                    r_.append(c)
                else:
                    kept.append(c)
            s_ = kept
            att["claims_shown"], att["claims_withheld"] = len(s_), len(r_)
            shown += s_
            rejected += r_
        mode = next((a.get("mode") for a in attempts if a.get("ok")), attempts[-1].get("mode", "error") if attempts else "error")
        stages.append(StageTrace(name="ayurparam_explain", ran=any_ok, mode=mode,
                                 ms=round(sum(v for k, v in timings.items() if k.startswith("explain")), 1),
                                 detail={"strategy": "one call per primary passage; citation bound to that passage by the backend",
                                         "attempts": attempts}))
        stages.append(StageTrace(name="validate", ran=True, mode="deterministic",
                                 detail={"shown": len(shown), "withheld": len(rejected),
                                         "withheld_reasons": [c.withheld_reason for c in rejected]}))
        if not any_ok:
            err = next((a.get("error") for a in attempts if a.get("error")), None)
            return finish("retrieval_only", cards, boundary + safety_claims, [], alerts, missing,
                          NOTICES[lang]["retrieval_only"] + (f" ({err})" if err else ""))
        if not shown:
            return finish("generation_failed", cards, boundary + safety_claims, rejected, alerts, missing, NOTICES[lang]["generation_failed"])
        return finish("answered", cards, shown + boundary + safety_claims, rejected, alerts, missing, NOTICES[lang]["answered"],
                      unresolved=missing)
