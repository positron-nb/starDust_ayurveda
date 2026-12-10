"""Parse Ayurvedic Formulary of India Part I and Part II (pdftotext -layout output) into JSON.
Usage: parse_afi_formulations.py <txtdir> <out.json>"""
import sys, re, io, json, os, unicodedata
E1 = {'¡':'ā','¢':'ī','£':'ū','¤':'ṛ','¸':'ṇ','À':'ṣ','¿':'ś','¶':'ṭ','·':'ḍ','Æ':'ṃ','á':'Ś','Ë':'Ā','Ì':'Ī',
      'µ':'ñ','´':'ṅ','Û':'Ṇ','â':'Ṣ','Í':'Ū','Ú':'Ḍ','Ù':'Ṭ','×':'Ṅ','ê':'Ṃ','Å':'ḥ','Î':'Ṛ','Ø':'Ñ'}
FILES = [('I', 'afi-part-i_part_a_formulations1.txt'), ('II', 'afi_part_ii_formulations.txt')]
LAT = 'A-ZĀĪŪṚṆṢŚṬḌṂÑṄ'
HEAD = re.compile(r'^\s*(\d{1,2}) ?: ?(\d{1,3})\s+([' + LAT + r'][' + LAT + r' \-]+[' + LAT + r'])(.*)$', re.M)
def dec(t):
    for k, v in E1.items(): t = t.replace(k, v)
    return unicodedata.normalize('NFC', t)
def clean(s):
    s = re.sub(r'^\s*\d{1,4}\s*$', '', s, flags=re.M)
    return re.sub(r'\s+', ' ', s).strip(' .:')
def latin(line):  # drop the legacy-font Devanagari verse lines (they decode to noise)
    noise = sum('\u00a0' <= c <= '\u00ff' for c in line)
    return noise <= 0.15 * max(1, sum(not c.isspace() for c in line))
def section(body, name, stops):
    m = re.search(r'^\s*' + name + r'\s*:?\s*$', body, re.M) or re.search(r'^\s*' + name + r'\s*:\s*', body, re.M)
    if not m: return ''
    rest = body[m.end():]
    e = re.search(r'^\s*(?:' + '|'.join(s for s in stops if s != name) + r')\b', rest, re.M)
    return clean(rest[:e.start()] if e else rest)
STOPS = ['Dose', 'Anupāna', 'Important Therapeutic Uses', 'Therapeutic Uses', 'Note', 'Method of preparation', 'Precaution', r'\d{1,2} ?: ?\d']
out = []
for part, fn in FILES:
    t = dec(io.open(os.path.join(sys.argv[1], fn), encoding='utf-8').read()).replace('\f', '\n')
    ms = list(HEAD.finditer(t))
    for i, m in enumerate(ms):
        body = t[m.end(): ms[i+1].start() if i+1 < len(ms) else len(t)]
        body = re.split(r'^\s*(?:APPENDI(?:X|CES)|CHAPTER|ABBREVIATIONS)\b', body, flags=re.M)[0]
        syn = re.search(r'\(\s*[Ss]ynonym\s*:?\s*([^)]*)\)?', m.group(4))
        ref = re.search(r'^\s*\(([^()\n]*(?:\([^()\n]*\))?[^()\n]*)\)?\s*$', body[:600], re.M)
        ingredients = []
        for lm in re.finditer(r'^\s*(\d{1,2})\.\s+(.+?)\s*$', body, re.M):
            line = lm.group(2)
            if not latin(line): continue
            name = re.split(r'\s{2,}|\s\(', line)[0].strip()
            pm = re.search(r'\(((?:[A-Z][a-z]{0,4}\.\s*/?\s*)+)\)', line)
            q = re.search(r'(\d[\d.,]*\s*(?:g|mg|kg|ml|l|part|parts|Part|Parts|No\.|Q\.S\.)\b.*)$', line)
            ingredients.append({'name': name, 'part': pm.group(1).strip() if pm else '', 'quantity': q.group(1).strip() if q else ''})
        uses = section(body, 'Important Therapeutic Uses', STOPS) or section(body, 'Therapeutic Uses', STOPS)
        rec = {'id': f'AFI-{part}-{int(m.group(1))}.{int(m.group(2))}', 'part': part, 'chapter': int(m.group(1)), 'number': int(m.group(2)),
               'name': clean(m.group(3)).title(), 'synonym': clean(syn.group(1)) if syn else '',
               'reference': clean(ref.group(1)) if ref else '', 'ingredients': ingredients,
               'dose': section(body, 'Dose', STOPS)[:200], 'anupana': section(body, 'Anupāna', STOPS)[:200],
               'therapeutic_uses': uses[:600]}
        if rec['ingredients'] or rec['therapeutic_uses']: out.append(rec)
io.open(sys.argv[2], 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1))
print(len(out), 'formulations;', sum(1 for r in out if r['therapeutic_uses']), 'with uses;', sum(1 for r in out if r['dose']), 'with dose;', sum(1 for r in out if r['reference']), 'with reference')
