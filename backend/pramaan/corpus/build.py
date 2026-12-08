"""Build the PRAMAAN corpus from pinned sources.

    python -m pramaan.corpus.build            # verify checksums, parse TEI, write corpus.sqlite
    python -m pramaan.corpus.build --fetch    # also download missing raw files (allowlisted URLs)

Only URLs listed in data/sources/manifest.json under an allowlisted host are fetched, and every
file must match its pinned sha256.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

import yaml

from ..config import REPO_ROOT, settings
from ..schemas import Gloss, Passage, Variant
from ..terms import iast_to_deva, load_terminology
from .store import CorpusStore, sha256_file, sha256_text
from .tei import STHANA_NAMES, WORK_NAMES, display_text, parse_tei

ALLOWED_HOSTS = {"raw.githubusercontent.com"}
FILLER_RE = re.compile(r"^(?:bhavat[iy] cātra|bhavanti cātra|tatra ślok\S*|\(absence\?\)|iti ha smāha bhagavān\S*)\W*$")


def load_manifest() -> dict:
    return json.loads((settings.data_dir / "sources" / "manifest.json").read_text(encoding="utf-8"))


def fetch(src: dict, dest: Path) -> None:
    url = src["download_url"]
    host = urlparse(url).hostname
    if host not in ALLOWED_HOSTS or urlparse(url).scheme != "https":
        raise SystemExit(f"Refusing to fetch non-allowlisted URL: {url}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:  # noqa: S310 (allowlisted)
        f.write(r.read())
    tmp.replace(dest)


def verify(src: dict, path: Path) -> str:
    actual = sha256_file(path)
    if actual != src["sha256"]:
        raise SystemExit(f"Checksum mismatch for {src['source_id']}: expected {src['sha256']}, got {actual}")
    return actual


def build(out: Path, do_fetch: bool = False) -> dict:
    manifest = load_manifest()
    terms = load_terminology()
    modules = yaml.safe_load((settings.data_dir / "curated" / "modules.yaml").read_text(encoding="utf-8"))
    gl = yaml.safe_load((settings.data_dir / "curated" / "glosses_draft.yaml").read_text(encoding="utf-8"))
    errata = yaml.safe_load((settings.data_dir / "curated" / "errata.yaml").read_text(encoding="utf-8"))
    errata_by_pid: dict[str, list[dict]] = {}
    for e in errata["entries"]:
        errata_by_pid.setdefault(e["passage"], []).append(e)
    errata_used = 0
    numbering = yaml.safe_load((settings.data_dir / "curated" / "numbering.yaml").read_text(encoding="utf-8"))
    numbers_by_pid: dict[str, list[str]] = {}
    for e in numbering["entries"]:
        numbers_by_pid.setdefault(e["passage"], []).append(f"{e['number']} in the {e['edition']} edition ({numbering['source']})")
    numbering_used: set[str] = set()

    if out.exists():
        out.unlink()
    out.parent.mkdir(parents=True, exist_ok=True)
    store = CorpusStore(out)
    store.put_meta("manifest_version", manifest["manifest_version"])
    store.put_meta("terms_version", terms.version)
    store.put_meta("modules_version", modules["version"])
    store.put_meta("errata_version", errata["version"])
    store.put_meta("numbering_version", numbering["version"])
    store.put_meta("topic_concepts", json.dumps(sorted({c for m in modules["modules"] for ch in m.get("chapters", []) for c in ch.get("concepts", [])})))

    chapter_prefixes: dict[str, list[tuple[str, str, tuple | None]]] = {}
    chapter_topics: dict[str, list[tuple[str, tuple | None, list[str]]]] = {}
    herb_filters: dict[str, list[tuple[str, str]]] = {}
    chapter_display: dict[str, str] = {}
    for m in modules["modules"]:
        for ch in m.get("chapters", []):
            rng = tuple(ch["verses"]) if ch.get("verses") else None  # optional [from, to] by leading verse number
            chapter_prefixes.setdefault(ch["source_id"], []).append((ch["prefix"], m["module_id"], rng))
            if ch.get("concepts"):
                chapter_topics.setdefault(ch["source_id"], []).append((ch["prefix"], rng, list(ch["concepts"])))
            chapter_display[ch["prefix"].rstrip(".")] = ch["name"]
        for tf in m.get("term_filter", []):
            herb_filters.setdefault(tf["source_id"], []).append((tf["concept"], m["module_id"]))

    stats = {}
    for src in manifest["sources"]:
        if src["kind"] != "classical_text":
            store.put_source(src, None)
            continue
        path = REPO_ROOT / src["local_path"]
        if not path.exists():
            if not do_fetch:
                raise SystemExit(f"Missing {path}. Run with --fetch.")
            fetch(src, path)
        file_hash = verify(src, path)
        store.put_source(src, file_hash)
        segs, chapter_names = parse_tei(path)
        n_idx = 0
        for pos, s in enumerate(segs):
            tags = terms.tag_passage(s.text)
            def _in_range(rng):
                if not rng:
                    return True
                m_ = re.match(r"\d+", s.verse)
                return bool(m_) and rng[0] <= int(m_.group(0)) <= rng[1]
            mods = [mid for (pref, mid, rng) in chapter_prefixes.get(src["source_id"], [])
                    if s.passage_id.startswith(pref) and _in_range(rng)]
            mods = list(dict.fromkeys(mods))
            topic_tags = [c for (pref, rng, cs) in chapter_topics.get(src["source_id"], [])
                          if s.passage_id.startswith(pref) and _in_range(rng) for c in cs]
            for concept, mid in herb_filters.get(src["source_id"], []):
                if concept in tags and mid not in mods:
                    mods.append(mid)
            ch_key = f"{s.work_code}.{s.sthana_no}.{s.chapter_no}"
            shown, fixes = display_text(s.work_code, s.text)
            fixes = list(s.notes) + fixes
            for e in errata_by_pid.get(s.passage_id, []):
                if e["find"] not in shown:
                    raise SystemExit(f"errata entry not found in {s.passage_id}: {e['find']!r}")
                shown = shown.replace(e["find"], e["replace"])
                fixes.append(f"{e['type']}: {e['find']} → {e['replace']} ({errata['source']})")
                errata_used += 1
            sthana = STHANA_NAMES[s.work_code].get(s.sthana_no, f"Sthāna {s.sthana_no}")
            p = Passage(
                passage_id=s.passage_id,
                source_id=src["source_id"],
                work=WORK_NAMES[s.work_code],
                sthana=sthana,
                sthana_no=s.sthana_no,
                chapter_no=s.chapter_no,
                chapter_name=chapter_display.get(ch_key) or chapter_names.get(ch_key) or f"{WORK_NAMES[s.work_code]}, {sthana} {s.chapter_no}",
                verse_label=f"{sthana} {s.chapter_no}.{s.verse}",
                xml_ids=s.xml_ids,
                segment_type=s.segment_type,
                text_iast=shown,
                text_deva=iast_to_deva(shown),
                text_hash=sha256_text(shown),
                text_etext=s.text if shown != s.text else "",
                corrections=fixes,
                edition_numbers=numbers_by_pid.get(s.passage_id, []),
                variants=[Variant(locator=a, text=b) for a, b in s.variants],
                modules=mods,
                concepts=sorted(set(tags.keys()) | set(topic_tags)),
                position=pos,
            )
            if s.passage_id in numbers_by_pid:
                numbering_used.add(s.passage_id)
            # editorial connectives ("bhavati cātra", "tatra ślokāḥ") carry no content but, being
            # very short, would win BM25 length normalisation; kept in the store, never retrieved.
            indexed = bool(mods) and not FILLER_RE.match(s.text.strip())
            n_idx += indexed
            store.put_passage(p, indexed)
        stats[src["source_id"]] = {"segments": len(segs), "indexed": n_idx}

    if errata_used != len(errata["entries"]):
        raise SystemExit(f"{len(errata['entries']) - errata_used} errata entries matched no passage")
    stats["errata_applied"] = errata_used
    missing = set(numbers_by_pid) - numbering_used
    if missing:
        raise SystemExit(f"numbering entries for passages not in the corpus: {sorted(missing)}")
    stats["edition_numbers"] = len(numbering_used)
    for pid, text in (gl.get("glosses") or {}).items():
        store.put_gloss(pid, Gloss(lang="en", text=text, author=gl["author"], method=gl["method"],
                                   review_status=gl["review_status"]))
    store.commit()
    cv = store.compute_corpus_version()
    store.put_meta("corpus_version", cv)
    store.commit()
    stats["corpus_version"] = cv
    return stats


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--out", default=str(settings.corpus_db))
    a = ap.parse_args(argv)
    stats = build(Path(a.out), a.fetch)
    sys.stdout.write(json.dumps(stats, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
