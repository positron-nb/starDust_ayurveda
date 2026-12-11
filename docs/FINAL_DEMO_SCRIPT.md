# Final three-minute demonstration

Core question: **"How do we know whether an AI-generated Ayurveda explanation is genuinely supported by the classical text?"**
This supersedes `DEMO_SCRIPT.md` (kept only for the judge Q&A table).

## Before the slot (T-30 min)
| Check | How | Expected |
|---|---|---|
| Free the laptop | close Edge, Chrome, Anveshak and every other heavy app; charger in; power mode Performance; sleep Never | Task Manager: RAM ≥ 4 GB free, GPU memory ≈ 6 GB used (AyurParam only). On 11 Dec, with Edge open, 32 tokens took 145 s; after closing it and restarting the model, 1 s |
| Start everything | `scripts\start_live_demo.ps1 -Stop`, then `scripts\start_live_demo.ps1`, then `scripts\tunnel_watchdog.ps1` (keeps the public link alive and republishes it) | `deploy/live_link.json` has a working link; https://stardustayurveda-kappa.vercel.app shows the "Live AyurParam demo" button |
| GPU model server | `python model_server/server.py`; `curl 127.0.0.1:8601/health` | `"loaded": true`, revision 27c69ee |
| API + UI | `uvicorn --app-dir backend pramaan.api:app --port 8600`; open http://127.0.0.1:8600 | green **LIVE AyurParam** banner |
| Warm-up | run every question of the script once (first call loads caches; answered runs are then instant) | `answered` (11–15 s each on 11 Dec) |
| Lab base run | keep that demo-A run in the session | Lab dropdown shows it |
| Fallback A | second terminal ready: `PRAMAAN_LLM_MODE=fixture` | amber **FIXTURE REPLAY — NOT live** banner |
| Fallback B | screen recording of this exact script (record the day before) | file on desktop |
| Display | browser zoom 110 %, notifications off, Wi-Fi not required | — |
Stable inputs are the six Workspace example buttons (A-en, A-hi, B, D1, D2, E), the Study tab topics and the four Saṃprāpti maps; fixture replay covers A-en, A-hi, B (unknown/present/absent), D1, D2.

## Script
| Time | Screen | Action | Say (≈) | Expected on screen |
|---|---|---|---|---|
| 0:00–0:20 | Workspace | — | "AI can write fluent Ayurveda. The question is whether a sentence is actually supported by Caraka or Vāgbhaṭa. PRAMAAN makes that checkable." | banner LIVE AyurParam · rev 27c69ee |
| 0:20–0:55 | Workspace | Type **What is ojas according to Caraka?** → **Retrieve & explain** (≈15 s; keep talking) | "AyurParam 2.9B runs locally. It explains one retrieved verse at a time; the backend attaches the source." Point at evidence cards. | `answered`, 7 evidence cards with Devanagari and IAST (checked live 11 Dec). Example button **A** (āma/agni) also works: `answered`, 1 shown claim cited to AH Sūtrasthāna 13.25, 10 withheld (11 Dec); ojas shows more passing sentences |
| 0:55–1:30 | Workspace | Point at the shown sentence chips; open **Audit: N withheld** | "These sentences passed: citation checked, interpretation still pending human review. These were withheld, each with the reason: the verse does not say it." | 4 shown claims, 8 withheld with reasons (11 Dec) |
| 1:30–2:05 | Integrity Lab | Experiment **retract passage** on the ojas run → Run | "On a disposable copy we delete the supporting verse. Same validator: the claim fails and the cached answer is invalidated. The real corpus is untouched." | before pass/yes → after **fail/no**; `cached result still valid = false`; main corpus modified false |
| 2:05–2:35 | Workspace | **B · Ashwagandha** → run (pregnancy *unknown*) → toggle Pregnancy **present** → Re-run; then **E · Urgent input** | "Unknown is not 'no' — it asks. With pregnancy present, an NCCIH-sourced rule withholds use. Emergency wording switches to urgent care and the model is never called." | R-PREG-ASHWA-002 → R-PREG-ASHWA-001 with scope; E: red Urgent-care panel |
| 2:35–3:00 | Study (BAMS) | **I Prof → Kriya Sharira**, language **मराठी**, topic **Srotas → Ask PRAMAAN** | "For BAMS students the same engine follows the NCISM syllabus: year, subject, course outcomes, the chapters to read and our clinical lead's practice questions, in English, Hindi or Marathi. Every number is from a logged run: 93/93 displayed citations intact, 0 forged citations accepted, and her 60 safety cases in three languages all pass." | Workspace opens with "स्रोतस म्हणजे काय?"; E1 = Caraka Vimānasthāna 5.3 (definition first) |
| 3:00–3:40 (if the slot allows) | Saṃprāpti | **Jvara** → point at the four ghaṭaka boxes → click a process step → the verse panel highlights the quoted Sanskrit words → then **Bhagandara** (Suśruta) → **Ask PRAMAAN** | "For the jury from AIIA and NCISM: the saṃprāpti step by step, in the words of Caraka and Suśruta, twelve diseases. Every box quotes the Sanskrit words that support it, and the server refuses a quote that is not in the verse. Ask PRAMAAN, and AyurParam explains the same verses the map is built from." | Jvara: `answered`, E1 = Caraka Nidānasthāna 1.20; Bhagandara: E1 = Suśruta Nidānasthāna 4.5 (checked live 11 Dec). Prameha's Ask PRAMAAN currently ends in *generation failed*; use Jvara or Arśas |
| 3:40–4:00 (if the slot allows) | Workspace | type **pippali**, then **punarnavasava** | "For dravyaguṇa and bhaiṣajya kalpanā: the Government of India pharmacopoeia and formulary, next to the classical verses." | Ayurvedic Pharmacopoeia card (361 monographs: rasa, guṇa, vīrya, vipāka, karma, dose); Ayurvedic Formulary card (634 formulations: reference, ingredients, dose, anupāna) |
Closing line: **"PRAMAAN does not ask practitioners to trust an AI-generated answer. It enables them to inspect the evidence, challenge the claim and retain control over clinical interpretation."**

## Most dangerous failure points (found by inspecting the running code, 2026-11-09)
| # | Failure point | Why it happens | Prevention / check |
|---|---|---|---|
| 1 | First query after API start is slow (~30–60 s) | dense index is (re)built when the corpus version changed; e5 model loads on first use | start the API ≥10 min before; run demo A once |
| 2 | Retrieval silently BM25-only | embedded Qdrant allows ONE process per folder: if an eval/lab script is running, the API's dense index fails | run nothing else; `/api/health` must show `dense.enabled: true` |
| 3 | Banner says LIVE but generation fails | CUDA error after OOM — fixed: server now reports `loaded:false` and returns 503 | check `/health` right before; fixture terminal ready |
| 4 | Login loop on the laptop | (fixed today) Secure cookie over http://127.0.0.1; cookie flag now follows the request scheme | for a local demo leave `PRAMAAN_ACCESS_PASSCODE` unset |
| 5 | Integrity Lab dropdown empty | the Lab lists only runs **from this browser session** that have AyurParam claims | run demo A in the same browser tab first |
| 6 | Fixture replay returns "no recorded output" | replay needs byte-identical prompts; any change to corpus text, retrieval or prompts breaks it | re-run `scripts/record_demo_fixtures.py` after the release freeze (verified OK on 9 Nov) |
| 7 | Demo A ends in "generation failed" | all sentences withheld; deterministic (greedy) so it did not happen in rehearsals | if it happens, show the Source-only fallback as designed |
| 8 | Corpus rebuild fails | Windows file lock while the API is running | never rebuild during the slot; stop API first |
| 9 | GPU memory | AyurParam 5.5 GB + reranker would exceed 8 GB | reranker is OFF in production; do not enable it for the demo |
| 10 | Generation 100× slower | other apps (Edge with ~27 processes on 11 Dec) fill RAM and GPU memory; Windows then pages the model's memory | close every other app, then restart the model server; a 32-token test must take ≈1 s |
| 11 | Public link dead | a Cloudflare quick tunnel cannot reconnect after a network drop or sleep ("Tunnel not found") | `scripts\tunnel_watchdog.ps1` restarts it and republishes the link within ~2 min; give judges the Vercel link, which always points to the current one |

## Failure recovery
| Failure | Recovery (≤10 s) |
|---|---|
| Model server not loaded / CUDA error | restart API with `PRAMAAN_LLM_MODE=fixture`; say "this is a labelled replay of recorded live outputs" |
| Generation slow (>60 s) | continue narrating the evidence cards (retrieval already shown); or switch to fixture |
| All sentences withheld | show the **Source-only fallback** — it is a feature: "no supported sentence, so we show the verses" |
| Browser/UI issue | play the screen recording; offer live Q&A on the recording |
| Laptop failure | recording on a second device/USB |
| Internet down at the venue | open http://127.0.0.1:8600 on the laptop itself (no tunnel needed), or use a phone hotspot |
Never present fixture replay or the recording as live inference.

## Backup questions (all `answered` with live AyurParam, 11 Dec)
`What is dinacharya?` (11 s) · `samprapti of jvara` (9 s) · `samprapti of arsha` (12 s) · `What are the qualities of vata dosha?` (15 s) · `What is ojas according to Caraka?` (14 s) · `Can ashwagandha be given in pregnancy?` (1 s, safety rule + monograph) · `pippali` (instant, pharmacopoeia card)

Also `answered` on 11 Dec: example buttons **A · EN** (25 s) and **A · HI** (11 s).

Avoid on stage (every generated sentence is withheld, so only verses show): `samprapti of prameha`, `amruta`. If a judge asks one of these, the answer is still a strength: "AyurParam wrote sentences the verse does not support, so PRAMAAN withheld them and shows the verses."

## Judge Q&A
See `DEMO_SCRIPT.md` → "Likely judge questions". Current numbers (9 Dec, `docs/submission/TECHNICAL_CLINICAL_REPORT.pdf`):
Hit@5 35/60 on the 120-case suite with live AyurParam (run on the corpus before the Nidāna chapters were added); on the
clinical lead's locked question bank (exact verse in the first five) 37/80 English, 29/80 Hindi, 30/80 Marathi; her
verse-order reference: one of her verses in the first three for 39/50; her 60 safety cases (EN/HI/MR) all pass. The study
map covers the 20 NCISM BAMS subjects; the Saṃprāpti maps cover twelve diseases (11 Dec): eight from Caraka Nidānasthāna and Arśas, Aśmarī,
Bhagandara and Vidradhi from Suśruta Nidānasthāna (draft, awaiting the clinical lead's review).
