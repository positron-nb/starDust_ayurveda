"""Secure TEI XML parsing for SARIT editions.

* External entities, DTD loading and network access are disabled.
* Base text excludes <label> (locator echoes) and <note> (variant readings / editorial notes);
  notes are kept separately as variants.
* Locators come from the encoded xml:id attributes. No verse or page number is invented.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from lxml import etree

TEI_NS = "http://www.tei-c.org/ns/1.0"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
T = "{%s}" % TEI_NS

STHANA_NAMES = {
    "Ca": {1: "Sūtrasthāna", 2: "Nidānasthāna", 3: "Vimānasthāna", 4: "Śārīrasthāna",
           5: "Indriyasthāna", 6: "Cikitsāsthāna", 7: "Kalpasthāna", 8: "Siddhisthāna"},
    "Ah": {1: "Sūtrasthāna", 2: "Śārīrasthāna", 3: "Nidānasthāna", 4: "Cikitsitasthāna",
           5: "Kalpasiddhisthāna", 6: "Uttarasthāna"},
    "Su": {1: "Sūtrasthāna", 2: "Nidānasthāna", 3: "Śārīrasthāna", 4: "Cikitsāsthāna",
           5: "Kalpasthāna", 6: "Uttaratantra"},
    "As": {1: "Sūtrasthāna", 2: "Śārīrasthāna", 3: "Nidānasthāna", 4: "Cikitsitasthāna",
           5: "Kalpasthāna", 6: "Uttarasthāna"},
}
WORK_NAMES = {"Ca": "Caraka Saṃhitā", "Ah": "Aṣṭāṅga Hṛdaya", "Su": "Suśruta Saṃhitā", "As": "Aṣṭāṅga Saṅgraha"}

ID_RE = re.compile(r"^(Ca|Ah|Su)\.(\d+)\.(\d+)\.(.+)$")
# Aṣṭāṅgasaṅgraha encodes the sthāna by name: AS.Sū.1.2, AS.Śā.8.3, AS.ni.4.1, AS.Utt.50.211
AS_ID_RE = re.compile(r"^AS\.(Sū|Śā|ni|Ci|Ka|Utt)\.(\d+)\.(.+)$")
AS_STHANA = {"Sū": 1, "Śā": 2, "ni": 3, "Ci": 4, "Ka": 5, "Utt": 6}


def secure_parser() -> etree.XMLParser:
    return etree.XMLParser(
        resolve_entities=False, no_network=True, load_dtd=False, dtd_validation=False,
        huge_tree=True, remove_comments=True,
    )


def verse_key(rest: str) -> str:
    """'001a' -> '1'; '3ab' -> '3'; '027and1a' -> '27+1'; '016.1and1a' -> '16-1+1'; '9' -> '9'."""
    r = re.sub(r"(?<=\d)[a-f]{1,2}$", "", rest)
    parts = r.split(".")
    out = []
    for p in parts:
        p = p.replace("and", "+")
        p = re.sub(r"\b0+(\d)", r"\1", p)
        out.append(p)
    return "-".join(out)


def parse_xml_id(xml_id: str):
    m = ID_RE.match(xml_id)
    if m:
        work, sth, ch, rest = m.groups()
        return work, int(sth), int(ch), verse_key(rest)
    m = AS_ID_RE.match(xml_id)
    if m:
        sth, ch, rest = m.groups()
        return "As", AS_STHANA[sth], int(ch), verse_key(rest)
    return None


def _text_without(el, skip_tags: set[str]) -> str:
    """Concatenate text of el, skipping subtrees in skip_tags but keeping their tails."""
    parts: list[str] = []

    def walk(e):
        if e.text:
            parts.append(e.text)
        for child in e:
            if isinstance(child.tag, str) and (etree.QName(child).localname in skip_tags or _is_footnote_marker(child)):
                pass
            else:
                walk(child)
            if child.tail:
                parts.append(child.tail)

    walk(el)
    return "".join(parts)


def _is_footnote_marker(el) -> bool:
    """Suśruta e-text: <ref rend="superscript footnote marker">†</ref> marks a footnote, not base text."""
    return etree.QName(el).localname == "ref" and "footnote" in (el.get("rend") or "")


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


@dataclass
class RawSegment:
    passage_id: str
    work_code: str
    sthana_no: int
    chapter_no: int
    verse: str
    xml_ids: list[str]
    segment_type: str
    text: str
    variants: list[tuple[str, str]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _segment_from(el, kind: str) -> RawSegment | None:
    if kind == "verse":
        lines = [l for l in el.iter(T + "l")] if etree.QName(el).localname == "lg" else [el]
    else:
        lines = [el]
    ids, texts, variants = [], [], []
    for l in lines:
        xid = l.get(XML_ID)
        if xid:
            ids.append(xid)
        texts.append(_clean(_text_without(l, {"label", "note"})))
        for n in l.iter(T + "note"):
            vt = _clean("".join(n.itertext()))
            if vt:
                variants.append((xid or "", vt))
    if not ids:
        return None
    parsed = parse_xml_id(ids[0])
    if not parsed:
        return None
    work, sth, ch, verse = parsed
    return RawSegment(
        passage_id=f"{work}.{sth}.{ch}.{verse}", work_code=work, sthana_no=sth, chapter_no=ch,
        verse=verse, xml_ids=ids, segment_type=kind, text=" ".join(t for t in texts if t),
        variants=variants,
    )


def parse_tei(path: Path) -> tuple[list[RawSegment], dict[str, str]]:
    """Return ordered segments (consecutive pieces with the same verse id merged) and
    chapter-name map {"Ca.3.2": "trividhakukṣīya..."} derived from colophon trailers."""
    tree = etree.parse(str(path), secure_parser())
    body = tree.getroot().find(f".//{T}body")
    segs: list[RawSegment] = []
    seen: dict[str, RawSegment] = {}
    prose_open = False  # last segment is a numbered prose paragraph that later unnumbered <p> continue
    for el in body.iter(T + "lg", T + "p", T + "l", T + "ab"):
        name = etree.QName(el).localname
        if name == "l" and etree.QName(el.getparent()).localname == "lg":
            continue
        if name in ("p", "ab") and el.get(XML_ID) is None:
            # Aṣṭāṅgasaṅgraha puts the second half of a verse in an unnumbered <p> right after the
            # numbered one; Caraka continues a numbered prose paragraph in unnumbered <p> (e.g. the
            # prakṛti definition Ca.3.8.95). Both belong to the numbered segment before them.
            if name == "p" and segs and (segs[-1].work_code == "As" or (segs[-1].work_code == "Ca" and prose_open)):
                extra = _clean(_text_without(el, {"label", "note"}))
                if extra:
                    segs[-1].text = f"{segs[-1].text} {extra}".strip()
            continue
        seg = _segment_from(el, "prose" if name in ("p", "ab") else "verse")
        if seg is None:
            continue
        prose_open = seg.segment_type == "prose"
        if seg.passage_id in seen and segs[-1].passage_id != seg.passage_id:
            # id clash in the e-text (Ah.1.3.002 is reused for the second half of 3.58): the line
            # belongs to the verse it follows, not to the earlier verse with the same id.
            prev = segs[-1]
            prev.text = f"{prev.text} {seg.text}".strip()
            prev.xml_ids += seg.xml_ids
            prev.notes.append(f"e-text id clash: line {seg.xml_ids[0]} belongs to this verse")
            continue
        seen[seg.passage_id] = seg
        if segs and segs[-1].passage_id == seg.passage_id:
            prev = segs[-1]
            prev.xml_ids += seg.xml_ids
            prev.text = f"{prev.text} {seg.text}".strip()
            prev.variants += seg.variants
        else:
            segs.append(seg)

    chapter_names: dict[str, str] = {}
    for div in body.iter(T + "div"):
        first = next((e.get(XML_ID) for e in div.iter() if e.get(XML_ID)), None)
        if not first:
            continue
        p = parse_xml_id(first)
        if not p:
            continue
        key = f"{p[0]}.{p[1]}.{p[2]}"
        tr = div.find(T + "trailer")
        if tr is not None and key not in chapter_names:
            txt = _clean("".join(tr.itertext()))
            m = re.search(r"(\S+)\s+nām(?:a|ā)", txt)
            if m:
                chapter_names[key] = m.group(1)
    return segs, chapter_names


# ---------------------------------------------------------------------------------------------
# Display form of the e-text. The SARIT files carry encoding conventions and editorial marks that
# are not part of the verse a reader expects (clinical lead's text review, 6 Dec 2026). The e-text
# is kept unchanged in Passage.text_etext; every rule applied is listed in Passage.corrections.

_RULES: list[tuple[str, re.Pattern, str, str]] = [
    # (works, pattern, replacement, note)
    ("Ca Su", re.compile(r"\{[^{}]*\}"), "", "editorial note in braces removed"),
    ("Ca", re.compile(r"\(ā\.[^\s)]*\)?\s?"), "", "editorial marker '(ā.' removed"),
    ("Su", re.compile(r"\[[^\[\]]*(?:pā\+|pāṭh)[^\[\]]*\]"), "", "variant reading in brackets removed"),
    ("Ca Su As", re.compile(r"([oe])\+"), r"\1 +", ""),
    ("Ca Su As", re.compile(r"(\+\+?)&?[aā]"), None, "e-text avagraha mark '+' shown as '"),
    ("Ca", re.compile(r"(?<=[\s(-])'a(?=[^\W\d_])"), "'", "avagraha written 'a in the e-text shown as '"),
    ("Ca", re.compile(r"[&*]"), "", "footnote (&) and variant (*) markers removed"),
]


def display_text(work: str, text: str) -> tuple[str, list[str]]:
    notes: list[str] = []
    for works, pat, repl, note in _RULES:
        if work not in works.split():
            continue
        if repl is None:
            new = pat.sub(lambda m: "'" * len(m.group(1)), text)
        else:
            new = pat.sub(repl, text)
        if new != text and note and note not in notes:
            notes.append(note)
        text = new
    return _clean(text), notes
