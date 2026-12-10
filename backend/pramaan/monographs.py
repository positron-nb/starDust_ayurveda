"""Ayurvedic Pharmacopoeia of India (API) Part I single-drug monographs, parsed from the government PDFs
(see data/sources/external/api/PROVENANCE.md). Shown as reference cards next to classical evidence:
a monograph is found by a herb concept in the question or by the drug's API name."""
from __future__ import annotations

import json
import re
from functools import lru_cache

from .config import settings
from .terms import fold_ascii, nfc

SOURCE = "Ayurvedic Pharmacopoeia of India, Part I (Govt. of India, Dept. of AYUSH)"

# herb concept -> botanical names whose API monographs belong to it (curated; genus+species prefix match)
CONCEPT_BOTANICAL: dict[str, list[str]] = {
    "ashwagandha": ["Withania somnifera"],
    "guduchi": ["Tinospora cordifolia"],
    "pippali": ["Piper longum"],
    "vasa": ["Adhatoda"],
    "kutaki": ["Picrorhiza kurroa"],
    "tulasi": ["Ocimum sanctum"],
    "chitraka": ["Plumbago zeylanica"],
    "gunja": ["Abrus precatorius"],
    "vatsanabha": ["Aconitum chasmanthum"],
    "shatavari": ["Asparagus r"],
    "trikatu": ["Zingiber officinale", "Piper nigrum", "Piper longum"],
    "panchakola": ["Piper longum", "Piper retrofractum", "Plumbago zeylanica", "Zingiber officinale"],
}


def _key(s: str) -> str:
    """Loose romanisation key so 'guduchi', 'guḍūcī' and 'GUḌŪCĪ' meet: fold diacritics, ch→c, sh→s, w→v, no doubles."""
    s = fold_ascii(nfc(s)).lower()
    s = s.replace("ch", "c").replace("sh", "s").replace("w", "v").replace("ee", "i").replace("oo", "u")
    return re.sub(r"(.)\1+", r"\1", s)


@lru_cache(maxsize=1)
def monographs_version() -> str:
    """Content hash of the monograph file; part of the run cache key so cached runs pick up new cards."""
    import hashlib
    d = settings.data_dir / "sources" / "external" / "api"
    h = hashlib.sha256()
    for name in ("api_part1_vol1-5.json", "afi_part1-2_formulations.json"):
        if (d / name).exists():
            h.update((d / name).read_bytes())
    return h.hexdigest()[:12]


@lru_cache(maxsize=1)
def load_monographs() -> list[dict]:
    p = settings.data_dir / "sources" / "external" / "api" / "api_part1_vol1-5.json"
    if not p.exists():
        return []
    out = json.loads(p.read_text(encoding="utf-8"))
    for m in out:
        m["source"] = SOURCE
        m["citation"] = f"API Part I, Vol. {['I', 'II', 'III', 'IV', 'V'][m['volume'] - 1]}, monograph {m['number']}"
        m["_key"] = _key(m["title"].split("(")[0].strip())
    return out


def find_monographs(query: str, concept_ids, limit: int = 6) -> list[dict]:
    mons = load_monographs()
    if not mons:
        return []
    picked: list[dict] = []
    for cid in concept_ids:
        for bot in CONCEPT_BOTANICAL.get(cid, []):
            picked += [m for m in mons if m["botanical"].startswith(bot)]
    words = {_key(w) for w in re.findall(r"[^\W\d_]+", nfc(query)) if len(w) >= 4}
    words |= {_key(a + b) for a, b in zip(re.findall(r"[^\W\d_]+", nfc(query)), re.findall(r"[^\W\d_]+", nfc(query))[1:])}
    picked += [m for m in mons if m["_key"] in words]
    names = words | {_key(c) for c in concept_ids}
    picked.sort(key=lambda m: m["_key"] not in names)  # the drug itself (pippalī fruit) before its relatives (pippalīmūla)
    seen, res = set(), []
    for m in picked:
        if m["id"] not in seen:
            seen.add(m["id"])
            res.append({k: v for k, v in m.items() if not k.startswith("_")})
    return res[:limit]


AFI_SOURCE = "Ayurvedic Formulary of India (Govt. of India, Dept. of AYUSH)"


def _wkey(s: str) -> str:
    """Name key that ignores word breaks and short-a spelling ('kvath churna' = 'Kvātha Cūrṇa', 'chyawanprash' = 'Cyavanaprāśa')."""
    return re.sub(r"(.)\1+", r"\1", "".join(_key(w) for w in re.findall(r"[^\W\d_]+", nfc(s))).replace("a", ""))


@lru_cache(maxsize=1)
def load_formulations() -> list[dict]:
    p = settings.data_dir / "sources" / "external" / "api" / "afi_part1-2_formulations.json"
    if not p.exists():
        return []
    out = json.loads(p.read_text(encoding="utf-8"))
    for f in out:
        f["source"] = AFI_SOURCE
        f["citation"] = f"AFI Part {f['part']}, {f['chapter']}:{f['number']}"
        f["_key"] = _wkey(f["name"])
    return out


def find_formulations(query: str, limit: int = 4) -> list[dict]:
    """A formulation is shown only when the question names it (any spelling, 1-4 consecutive words)."""
    forms = load_formulations()
    ws = re.findall(r"[^\W\d_]+", nfc(query))
    grams = {_wkey(" ".join(ws[i:i + n])) for n in range(1, 5) for i in range(len(ws) - n + 1)}
    grams = {g for g in grams if len(g) >= 5}
    res, seen = [], set()
    for f in forms:
        if f["_key"] in grams and f["id"] not in seen:  # same name in Part I and II = two recipes, show both
            seen.add(f["id"])
            res.append({k: v for k, v in f.items() if not k.startswith("_")})
    return res[:limit]
