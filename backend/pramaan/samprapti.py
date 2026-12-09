"""Saṃprāpti (pathogenesis) maps from data/curated/samprapti.yaml, resolved and checked against the corpus.

Every item cites verse ids and carries `q`, a short IAST phrase that must occur in one of its cited verses.
A missing verse or a phrase that is not in the text is an error, so a map can never cite a verse that does
not say what the item claims (at the level of the quoted words)."""
from __future__ import annotations

import yaml

from .config import settings
from .corpus.store import CorpusStore
from .curriculum import chapter_info

SAMPRAPTI_FILE = "samprapti.yaml"


class SampraptiError(ValueError):
    pass


def _item(store: CorpusStore, it: dict, verses: dict, where: str) -> dict:
    ids = it.get("verses") or []
    if not ids:
        raise SampraptiError(f"{where}: no verses")
    found = None
    for pid in ids:
        if pid not in verses:
            p = store.get(pid)
            if p is None:
                raise SampraptiError(f"{where}: verse {pid} is not in the corpus")
            verses[pid] = {"id": pid, "label": f"{p.work}, {p.verse_label}", "text_iast": p.text_iast,
                           "text_deva": p.text_deva}
        if found is None and it["q"] in verses[pid]["text_iast"]:
            found = pid
    if found is None:
        raise SampraptiError(f"{where}: phrase {it['q']!r} is not in {', '.join(ids)}")
    return {"en": it["en"], "hi": it.get("hi", ""), "verses": ids, "q": it["q"], "q_verse": found}


def load_samprapti(store: CorpusStore) -> dict:
    d = yaml.safe_load((settings.data_dir / "curated" / SAMPRAPTI_FILE).read_text(encoding="utf-8"))
    verses: dict[str, dict] = {}
    stage_ids = [s["id"] for s in d["stages"]]
    framework = [_item(store, it, verses, f"framework[{i}]") for i, it in enumerate(d.get("framework", []))]
    diseases = []
    for dz in d["diseases"]:
        unknown = set(dz["stages"]) - set(stage_ids)
        if unknown:
            raise SampraptiError(f"{dz['id']}: unknown stages {sorted(unknown)}")
        stages = {sid: [_item(store, it, verses, f"{dz['id']}.{sid}[{i}]") for i, it in enumerate(dz["stages"].get(sid, []))]
                  for sid in stage_ids}
        diseases.append({
            "id": dz["id"], "name": dz["name"], "summary": dz["summary"], "ask": dz["ask"],
            "chapter": chapter_info(store, dz["chapter"]),
            "stages": stages,
            "compare": [_item(store, it, verses, f"{dz['id']}.compare[{i}]") for i, it in enumerate(dz.get("compare", []))],
        })
    return {"version": d["version"], "status": d["status"], "status_note": d["status_note"], "stages": d["stages"],
            "framework": framework, "diseases": diseases, "verses": verses}
