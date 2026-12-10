"""Parse API Part I Vol 1-5 monographs (pdftotext -layout output) into JSON. Usage: parse_api.py <txtdir> <out.json>"""
import sys, re, io, json, glob, os, unicodedata
E1 = {'¡':'ā','¢':'ī','£':'ū','¤':'ṛ','¸':'ṇ','À':'ṣ','¿':'ś','¶':'ṭ','·':'ḍ','Æ':'ṃ','á':'Ś','Ë':'Ā','Ì':'Ī',
      'µ':'ñ','´':'ṅ','Û':'Ṇ','â':'Ṣ','Í':'Ū','Ú':'Ḍ','Ù':'Ṭ','×':'Ṅ','ê':'Ṃ','Å':'ḥ','Î':'Ṛ','Ø':'Ñ'}
def dec(t):
    for k, v in E1.items(): t = t.replace(k, v)
    return unicodedata.normalize('NFC', t)
START = re.compile(r'^\s*(\d{1,3})\.\s+(\S[^\n]*?)\s{2,}([A-ZĀĪŪṚṆṢŚṬḌṂÑṄ][A-ZĀĪŪṚṆṢŚṬḌṂÑṄ \-]+\s*\([^)]*\))\s*$', re.M)
HEADS = ['SYNONYMS','DESCRIPTION','IDENTITY, PURITY AND STRENGTH','ASSAY','CONSTITUENTS','PROPERTIES AND ACTION',
         'IMPORTANT FORMULATIONS','THERAPEUTIC USES','DOSE','T.L.C.','THIN LAYER']
def field(body, head, stop_heads):
    m = re.search(r'^\s*' + re.escape(head) + r'\s*[-–:]?\s*', body, re.M)
    if not m: return ''
    rest = body[m.end():]
    ends = [mm.start() for h in stop_heads if h != head for mm in [re.search(r'^\s*' + re.escape(h), rest, re.M)] if mm]
    return rest[:min(ends)] if ends else rest
def clean(s):
    s = re.sub(r'^\s*\d{1,4}\s*$', '', s, flags=re.M)   # page numbers
    return re.sub(r'\s+', ' ', s).strip(' .')
out = []
for f in sorted(glob.glob(os.path.join(sys.argv[1], 'api-vol-[1-5]-*.txt'))):
    vol = int(re.search(r'vol-(\d)', f).group(1))
    t = dec(io.open(f, encoding='utf-8').read()).replace('\f', '\n')
    ms = list(START.finditer(t))
    for i, m in enumerate(ms):
        body = t[m.end(): ms[i+1].start() if i+1 < len(ms) else len(t)]
        body = re.split(r'^\s*APPENDI(?:X|CES)\b', body, flags=re.M)[0]
        first = clean(body.split('SYNONYMS')[0])
        bot = re.search(r'([A-Z][a-z]+ [a-z][a-z\-]+(?:[^()]|\([^()]{0,30}\)){0,80}?)\s*\((?:Fam|Family)[.,]?\s*([A-Za-z]+)', first)
        syn = field(body, 'SYNONYMS', HEADS)
        langs = {}
        for lm in re.finditer(r'^\s*(Sanskrit|Assamese|English|Hindi|Marathi|Gujrati|Bengali|Tamil|Telugu|Kannada|Malayalam|Oriya|Punjabi|Urdu|Kashmiri)[ \t]*:[ \t]*(.*)$', syn, re.M):
            v = lm.group(2).strip(' -.')
            if v and set(v) - set('-—– '): langs[lm.group(1)] = v
        sk = clean(re.split(r'^\s*Sanskrit', syn, flags=re.M)[0])
        pa = field(body, 'PROPERTIES AND ACTION', HEADS)
        props = {}
        for k in ['Rasa','Guṇa','Vīrya','Vipāka','Karma']:
            pm = re.search(r'^\s*' + k + r'\s*:\s*(.*?)(?=^\s*(?:Rasa|Guṇa|Vīrya|Vipāka|Karma)\s*:|\Z)', pa, re.M | re.S)
            if pm: props[k] = clean(pm.group(1))
        rec = {
            'id': f"API-I-{vol}-{int(m.group(1)):03d}", 'volume': vol, 'number': int(m.group(1)),
            'name': clean(m.group(2)), 'title': clean(m.group(3)),
            'botanical': re.sub(r'^.*\b(?:of|from)\s+', '', clean(bot.group(1))) if bot else '', 'family': bot.group(2) if bot else '',
            'definition': first[:400],
            'synonyms_sanskrit': sk, 'properties': props,
            'formulations': clean(field(body, 'IMPORTANT FORMULATIONS', HEADS)),
            'therapeutic_uses': clean(field(body, 'THERAPEUTIC USES', HEADS)),
            'dose': clean(field(body, 'DOSE', HEADS))[:200],
            'constituents': clean(field(body, 'CONSTITUENTS', HEADS))[:300],
        }
        out.append(rec)
io.open(sys.argv[2], 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1))
print(len(out), 'monographs;', sum(1 for r in out if r['properties']), 'with properties;', sum(1 for r in out if r['dose']), 'with dose;', sum(1 for r in out if r['botanical']), 'with botanical')
