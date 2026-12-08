"""Clinical lead's reference answers for the 50 expert-validation questions → verse-order benchmark.

    python scripts/clinical_gold_benchmark.py import <PRAMAAN_Review_Clinical_Lead_FINAL_v5.xlsx>
    python scripts/clinical_gold_benchmark.py run

On 6 Dec 2026 the clinical lead wrote, for each of the 50 questions in eval/expert_validation/, the verses a
correct answer should show, in order of relevance (Definition first, then Key, then Supporting), each checked
against the SARIT e-text, plus a corrected explanation. `import` stores them in
eval/benchmark/clinical_gold_v1.jsonl (+ sha256). `run` asks the 50 questions through the full pipeline
without AyurParam and reports:
  top1      – the first verse shown is her first verse
  hit@3     – at least one of her verses is among the first three shown
  recall@5  – share of her verses that appear among the first five shown
  def_first – where she marked a Definition verse, the first verse shown is that verse
Her definition-verse choices were also used to correct PRAMAAN's curated definition verses, so this is a
reference set for those fixes, not a held-out test (the locked question-bank test half stays the held-out test).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))
OUT = ROOT / "eval" / "benchmark" / "clinical_gold_v1.jsonl"
LOCK = ROOT / "eval" / "benchmark" / "CLINICAL_GOLD_SHA256"
LINE_RE = re.compile(r"\s*\d+\.\s*(.+?)\s*[–-]\s*(Definition|Key|Supporting)\b\s*(?:\((.*)\))?\s*$")


def do_import(xlsx: str) -> None:
    from openpyxl import load_workbook
    from question_bank_benchmark import to_passage_id
    ws = load_workbook(xlsx, data_only=True)["1 Answers"]
    hdr = [str(c.value or "") for c in ws[1]]
    col = {name: hdr.index(next(h for h in hdr if h.startswith(name))) for name in
           ("ID", "Lang", "Question", "CORRECT VERSE ORDER", "CORRECTED explanation", "What was fixed")}
    rows = []
    for r in ws.iter_rows(min_row=2, values_only=True):
        if not r[col["ID"]]:
            continue
        gold = []
        for line in str(r[col["CORRECT VERSE ORDER"]] or "").splitlines():
            m = LINE_RE.match(line)
            if not m:
                continue
            pid = to_passage_id(m.group(1))
            if pid:
                gold.append({"passage_id": pid, "cite": m.group(1), "role": m.group(2), "note": m.group(3) or ""})
        rows.append({"qid": r[col["ID"]], "lang": str(r[col["Lang"]]).lower(), "question": r[col["Question"]], "gold": gold,
                     "reference_explanation": r[col["CORRECTED explanation"]] or "", "what_was_fixed": r[col["What was fixed"]] or ""})
    text = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows)
    OUT.write_text(text, encoding="utf-8")
    LOCK.write_text(hashlib.sha256(text.encode("utf-8")).hexdigest() + "\n")
    print(f"{len(rows)} questions, {sum(len(x['gold']) for x in rows)} gold verses -> {OUT}")


def same(a: str, b: str) -> bool:
    return a == b or a.startswith(b + "-") or a.startswith(b + "+")


def do_run() -> Path:
    from pramaan.config import settings
    from pramaan.corpus.store import CorpusStore
    from pramaan.llm import LLMAdapter
    from pramaan.pipeline import Engine
    from pramaan.retrieval import Retriever
    from pramaan.safety import load_policy
    from pramaan.schemas import QueryRequest
    from pramaan.terms import load_terminology

    text = OUT.read_text(encoding="utf-8")
    locked = hashlib.sha256(text.encode("utf-8")).hexdigest() == LOCK.read_text().strip()
    rows = [json.loads(line) for line in text.splitlines() if line.strip()]
    store = CorpusStore(settings.corpus_db)
    eng = Engine(store, load_terminology(), load_policy(), LLMAdapter(), Retriever(store, load_terminology()))
    per = []
    for x in rows:
        if not x["gold"]:
            continue
        r = eng.run(QueryRequest(query=x["question"], lang="hi" if x["lang"] == "hi" else "en", use_model=False))
        ev = [c.passage.passage_id for c in r.evidence if c.role != "context_limiting_candidate"]
        g = [y["passage_id"] for y in x["gold"]]
        defs = [y["passage_id"] for y in x["gold"] if y["role"] == "Definition"]
        per.append({"qid": x["qid"], "lang": x["lang"], "shown": ev[:5], "gold": g,
                    "top1": bool(ev) and same(ev[0], g[0]),
                    "hit3": any(same(e, y) for e in ev[:3] for y in g),
                    "recall5": sum(any(same(e, y) for e in ev[:5]) for y in g) / len(g),
                    "def_first": (bool(ev) and any(same(ev[0], d) for d in defs)) if defs else None})
    n = len(per)
    nd = [p for p in per if p["def_first"] is not None]
    metrics = {
        "top1": {"value": round(sum(p["top1"] for p in per) / n, 4), "numerator": sum(p["top1"] for p in per), "denominator": n},
        "hit_at_3": {"value": round(sum(p["hit3"] for p in per) / n, 4), "numerator": sum(p["hit3"] for p in per), "denominator": n},
        "recall_at_5": {"value": round(sum(p["recall5"] for p in per) / n, 4), "denominator": n},
        "definition_first": {"value": round(sum(p["def_first"] for p in nd) / len(nd), 4) if nd else None,
                             "numerator": sum(p["def_first"] for p in nd), "denominator": len(nd)},
    }
    out = ROOT / "eval" / "results" / f"eval_clinical_gold_{dt.datetime.now():%Y%m%d_%H%M%S}.json"
    out.write_text(json.dumps({"created_at": dt.datetime.now(dt.timezone.utc).isoformat(), "benchmark": OUT.name,
                               "benchmark_locked": locked, "corpus_version": store.corpus_version(),
                               "retrieval_mode": "hybrid" if eng.retriever.dense else "bm25 (dense unavailable)",
                               "config": "full pipeline, use_model=False (no AyurParam)", "metrics": metrics,
                               "per_question": per}, ensure_ascii=False, indent=1), encoding="utf-8")
    for k, v in metrics.items():
        print(f"{k:17} {v['value']}  ({v.get('numerator', '')}/{v['denominator']})")
    print(out)
    return out


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "import":
        do_import(sys.argv[2])
    elif len(sys.argv) == 2 and sys.argv[1] == "run":
        do_run()
    else:
        raise SystemExit(__doc__)
