"""Clinical-lead question bank → locked retrieval benchmark ("patch test").

    python scripts/question_bank_benchmark.py import <BAMS_Question_Bank_Praman_CHECKED.xlsx>
    python scripts/question_bank_benchmark.py run [dev|test|all]   # retrieval only, no GPU; EN / HI / MR

`import` turns the 'Question Bank' tab (questions authored and checked by our clinical lead) into
eval/benchmark/question_bank_v1.jsonl and records its sha256 in eval/benchmark/QUESTION_BANK_SHA256, so later
tuning cannot silently change the test. `run` asks every question in English, Hindi and Marathi through the
full pipeline without AyurParam (use_model=False) and counts a hit when a gold verse is among the first five
verses shown. Marathi questions are sent with the Hindi UI language (Devanagari); PRAMAAN has no Marathi output.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
BENCH = ROOT / "eval" / "benchmark" / "question_bank_v1.jsonl"
LOCK = ROOT / "eval" / "benchmark" / "QUESTION_BANK_SHA256"

WORK = {"Ca.": "Ca", "A.H.": "Ah", "Su.": "Su", "A.S.": "As"}
STHANA = {
    "Ca": {"Sū": 1, "Ni": 2, "Vi": 3, "Śā": 4, "In": 5, "Ci": 6, "Ka": 7, "Si": 8},
    "Ah": {"Sū": 1, "Śā": 2, "Ni": 3, "Ci": 4, "Ka": 5, "U": 6, "Utt": 6},
    "Su": {"Sū": 1, "Ni": 2, "Śā": 3, "Ci": 4, "Ka": 5, "U": 6, "Utt": 6},
    "As": {"Sū": 1, "Śā": 2, "Ni": 3, "Ci": 4, "Ka": 5, "U": 6, "Utt": 6},
}
CITE_RE = re.compile(r"^(Ca\.|A\.H\.|Su\.|A\.S\.)\s*([A-Za-zŚśāū]+)\.\s*(\d+)\.(\d+)")


def to_passage_id(cite: str) -> str | None:
    m = CITE_RE.match(cite.strip())
    if not m:
        return None
    work = WORK[m.group(1)]
    sth = STHANA[work].get(m.group(2))
    return f"{work}.{sth}.{int(m.group(3))}.{int(m.group(4))}" if sth else None


def do_import(xlsx: str) -> None:
    from openpyxl import load_workbook
    rows = list(load_workbook(xlsx, read_only=True, data_only=True)["Question Bank"].iter_rows(values_only=True))
    head = rows[0]
    out = []
    for r in rows[1:]:
        d = dict(zip(head, r))
        if not d.get("id"):
            continue
        gold = [p for p in (to_passage_id(c) for c in str(d.get("gold_citation") or "").split(";")) if p]
        out.append({"qid": d["id"], "part": d.get("part"), "topic": d.get("topic"),
                    "q": {"en": d.get("question_en"), "hi": d.get("question_hi"), "mr": d.get("question_mr")},
                    "gold_citation": d.get("gold_citation"), "gold": gold,
                    "clinical_lead_decision": d.get("clinical_lead_decision"), "source_file": Path(xlsx).name})
    BENCH.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in out)
    BENCH.write_text(text, encoding="utf-8")
    LOCK.write_text(hashlib.sha256(text.encode("utf-8")).hexdigest() + "\n", encoding="utf-8")
    print(f"{len(out)} questions, {sum(1 for x in out if x['gold'])} with mappable gold verses -> {BENCH}")


def split_of(qid: str) -> str:
    """Fixed by a hash of the id, decided before any tuning: half the bank is for tuning (dev), half is locked (test)."""
    return "dev" if int(hashlib.sha256(qid.encode("utf-8")).hexdigest(), 16) % 2 == 0 else "test"


def is_hit(evidence: list[str], gold: list[str]) -> bool:
    top = evidence[:5]
    return any(e == g or e.startswith(g + "-") or e.startswith(g + "+") for e in top for g in gold)


def do_run(split: str = "all") -> Path:
    from pramaan.config import settings
    from pramaan.corpus.store import CorpusStore
    from pramaan.llm import LLMAdapter
    from pramaan.pipeline import Engine
    from pramaan.retrieval import Retriever
    from pramaan.safety import load_policy
    from pramaan.schemas import QueryRequest
    from pramaan.terms import load_terminology

    text = BENCH.read_text(encoding="utf-8")
    locked = hashlib.sha256(text.encode("utf-8")).hexdigest() == LOCK.read_text().strip()
    qs = [json.loads(line) for line in text.splitlines() if line.strip()]
    qs = [x for x in qs if split == "all" or split_of(x["qid"]) == split]
    store = CorpusStore(settings.corpus_db)
    terms, policy = load_terminology(), load_policy()
    eng = Engine(store, terms, policy, LLMAdapter(), Retriever(store, terms))
    indexed = {p.passage_id for p in eng.retriever.passages}
    per, hits, n = [], Counter(), Counter()
    for x in qs:
        gold = [g for g in x["gold"] if any(i == g or i.startswith(g + "-") or i.startswith(g + "+") for i in indexed)]
        if not gold:
            continue
        rec = {"qid": x["qid"], "gold": gold}
        for lang in ("en", "hi", "mr"):
            q = x["q"].get(lang)
            if not q:
                continue
            r = eng.run(QueryRequest(query=q, lang="en" if lang == "en" else "hi", use_model=False))
            ev = [c.passage.passage_id for c in r.evidence if c.role != "context_limiting_candidate"]
            h = is_hit(ev, gold)
            hits[lang] += h
            n[lang] += 1
            rec[lang] = {"hit": h, "top5": ev[:5], "status": r.status}
        per.append(rec)
    metrics = {f"hit_at_5_{lang}": {"value": round(hits[lang] / n[lang], 4) if n[lang] else None,
                                    "numerator": hits[lang], "denominator": n[lang]} for lang in ("en", "hi", "mr")}
    allh, alln = sum(hits.values()), sum(n.values())
    metrics["hit_at_5_all"] = {"value": round(allh / alln, 4) if alln else None, "numerator": allh, "denominator": alln}
    out = ROOT / "eval" / "results" / f"eval_question_bank_{split}_{dt.datetime.now():%Y%m%d_%H%M%S}.json"
    out.write_text(json.dumps({"created_at": dt.datetime.now(dt.timezone.utc).isoformat(), "benchmark": BENCH.name,
                               "benchmark_locked": locked, "split": split, "corpus_version": store.corpus_version(),
                               "n_questions": len(per), "config": "full pipeline, use_model=False (no AyurParam)",
                               "metrics": metrics, "per_question": per}, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in metrics.items():
        print(f"{k:16} {v['value']}  ({v['numerator']}/{v['denominator']})")
    print(out)
    return out


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "import":
        do_import(sys.argv[2])
    elif len(sys.argv) in (2, 3) and sys.argv[1] == "run":
        do_run(sys.argv[2] if len(sys.argv) == 3 else "all")
    else:
        raise SystemExit(__doc__)
