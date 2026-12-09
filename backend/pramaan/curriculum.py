"""NCISM BAMS study map (data/curated/curriculum.yaml) resolved against the corpus store and the question bank."""
from __future__ import annotations

import json
import re
from functools import lru_cache

import yaml

from .config import REPO_ROOT, settings
from .corpus.store import CorpusStore

WORKS = {"Ca": "sarit-caraka", "Ah": "sarit-ah", "Su": "sarit-susruta", "As": "sarit-as"}
QUESTION_BANK = REPO_ROOT / "eval" / "benchmark" / "question_bank_v1.jsonl"


def chapter_info(store: CorpusStore, key: str) -> dict | None:
    ps = store.chapter(WORKS.get(key.split(".")[0], ""), key + ".", limit=1)
    return {"key": key, "name": ps[0].chapter_name, "first": ps[0].passage_id} if ps else None


@lru_cache(maxsize=1)
def _bank() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    if not QUESTION_BANK.exists():
        return out
    for line in QUESTION_BANK.read_text(encoding="utf-8").splitlines():
        if line.strip():
            x = json.loads(line)
            out.setdefault(x["topic"], []).append({"qid": x["qid"], "q": x["q"], "reference": x.get("gold_citation", ""),
                                                   "reference_ids": x.get("gold", [])})
    return out


def syllabus_pdf(code: str) -> str:
    """URL of the subject's NCISM syllabus PDF, served from frontend/public/syllabus/."""
    return "/syllabus/" + re.sub(r"[^A-Za-z0-9-]", "-", code) + ".pdf"


def load_curriculum(store: CorpusStore) -> dict:
    d = yaml.safe_load((settings.data_dir / "curated" / "curriculum.yaml").read_text(encoding="utf-8"))
    bank = _bank()
    years = [{**y, "subjects": []} for y in d["years"]]
    by_year = {y["id"]: y for y in years}
    for s in d["subjects"]:
        readings = []
        for r in s.get("readings", []):
            chs = [chapter_info(store, f"{r['prefix']}.{i}") for i in range(r["from"], r["to"] + 1)]
            readings.append({"title": r["title"], "chapters": [c for c in chs if c]})
        topics = []
        for t in s.get("topics", []):
            seen, practice = set(), []
            for name in t.get("practice", []):
                for q in bank.get(name, []):
                    if q["qid"] not in seen:
                        seen.add(q["qid"])
                        practice.append({**q, "bank_topic": name})
            topics.append({"title": t["title"], "query": {k: t[k] for k in ("en", "hi", "mr") if t.get(k)},
                           "chapters": [c for c in (chapter_info(store, k) for k in t.get("chapters", [])) if c],
                           "practice": practice})
        by_year[s["year"]]["subjects"].append({"code": s["code"], "name": s["name"], "syllabus": s.get("syllabus"),
                                               "syllabus_label": s.get("syllabus_label", "NCISM UG syllabus document"),
                                               "pdf": syllabus_pdf(s["code"]) if s.get("syllabus") else None,
                                               "outcomes": s.get("outcomes", []), "modules": s.get("modules", []),
                                               "readings": readings, "topics": topics})
    return {"version": d["version"], "years": years}
