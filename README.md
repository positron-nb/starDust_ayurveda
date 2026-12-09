# PRAMAAN — Ayurveda Evidence & Safety Workbench

**प्रमाण** (*pramāṇa*, "means of valid knowledge"). A study and clinician-support workbench for the
**AyushTech Innovate: National Open Ayurveda AI Challenge** (Techfest IIT Bombay 2026–27).

PRAMAAN helps an Ayurveda student or Vaidya examine a classical-text question or an educational case
while keeping five things visibly separate:

1. facts the user supplied (tri-state: present / absent / **unknown**),
2. original Sanskrit passages with edition-specific locators (Caraka, Suśruta, Aṣṭāṅga Hṛdaya, Aṣṭāṅga Saṅgraha — SARIT TEI),
3. AyurParam's draft explanations, each bound to the one passage it was generated from,
4. evidence that is supporting, context-limiting, missing or insufficient,
5. a separately-sourced safety review and questions needing human judgment.

It is **not** a diagnosis, prescribing, dosing or safety-clearance tool.

## Phase 2 submission (team StarDust, TM-FAD5308E454)
| Deliverable | Link |
|---|---|
| Live hosted app (always on) | https://stardustayurveda-kappa.vercel.app/ — verses, citations, safety layer, Integrity Lab; shows a **"Live AyurParam demo"** button whenever the team GPU demo is running |
| Technical-clinical report | [docs/submission/TECHNICAL_CLINICAL_REPORT.pdf](docs/submission/TECHNICAL_CLINICAL_REPORT.pdf) (source: [docs/TECHNICAL_CLINICAL_REPORT.md](docs/TECHNICAL_CLINICAL_REPORT.md)) |
| Open-source repository | this repository, Apache-2.0 |

Start the full live AyurParam demo on the team machine with one command (`-Stop` to stop):
```
powershell -ExecutionPolicy Bypass -File scripts\start_live_demo.ps1
```

## What is real in this repository
- **Live AyurParam** (`bharatgenai/AyurParam` @ `27c69ee`, 2.9B) running on a local GPU through a
  separate model server; used for query/concept expansion and per-passage explanations. Verified by
  `model_server/smoke_test.py` (results in `eval/results/smoke_*.json`).
- **Real classical sources**: 31,539 TEI segments parsed from pinned, checksum-verified SARIT files of four
  texts; 2,968 verse-level passages indexed in curated modules, with the clinical lead's definition verse shown
  first for "what is X" questions. E-text typing marks are cleaned for display and 13 confirmed typing errors
  corrected (`data/curated/errata.yaml`); every change is listed on the verse and the e-text as typed is kept.
- **BAMS study map** (`data/curated/curriculum.yaml`, Study tab): NCISM I/II/III Professional subjects with
  their course outcomes, chapter readers for the Saṃhitā Adhyayan syllabi, topic questions in English / Hindi /
  Marathi and the clinical lead's practice questions.
- **Saṃprāpti maps** (`data/curated/samprapti.yaml`, Saṃprāpti tab): how Jvara, Raktapitta, Prameha and Kuṣṭha
  form, from Caraka Nidānasthāna 1, 2, 4, 5 with the Aṣṭāṅga Hṛdaya parallels: nidāna → doṣa → dūṣya → srotas,
  the process step by step, pūrvarūpa, rūpa, upadrava, prognosis. Every item quotes the Sanskrit words that support
  it, and the loader refuses any quote that is not in the cited verse. Draft, awaiting the clinical lead's review.
- **Evidence ledger**: every displayed generated sentence carries server-built citations, citation-integrity
  checks, an automatic (heuristic) support assessment and a pending review status; failing sentences
  are withheld and listed with reasons.
- **Safety policy outside the model**: 24 structured rules reviewed by the clinical lead
  (`data/rules/safety_rules.yaml`), urgent-care (112 / 108) and crisis (Tele-MANAS 14416) templates in
  English / Hindi / Marathi, NCCIH-sourced cautions for aśvagandhā, turmeric and licorice, "not assessed" for
  unsupported interactions, and 15 verse-cited classical rules (`data/curated/classical_rules.yaml`).
- **Evidence Integrity Lab**: fault injection (retraction, text tampering, irrelevant swap, forged
  citations, prompt injection) on disposable snapshots using the production validator.
- **Evaluation**: 120 synthetic candidate cases (unreviewed), dev/test split, three configurations,
  all numbers from actual runs in `eval/results/`.

## Quick start
See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for full native (Windows-friendly) and Docker instructions.
```
uv venv .venv --python 3.12 && .venv\Scripts\activate
uv pip install torch==2.7.1 --index-url https://download.pytorch.org/whl/cu128
uv pip install -r backend/requirements.lock.txt
cd backend && python -m pramaan.corpus.build && python -m pytest -q && cd ..
cd frontend && npm ci && npm run build && cd ..
python model_server/server.py          # AyurParam on :8601 (needs weights in models/AyurParam)
python -m uvicorn --app-dir backend pramaan.api:app --port 8600   # open http://127.0.0.1:8600
```

## Repository map
| Path | Contents |
|---|---|
| `backend/pramaan/` | corpus ingestion (`corpus/`), retrieval, safety, ledger, LLM adapters, pipeline, API, Integrity Lab, export, evaluation |
| `model_server/` | AyurParam inference service, smoke test, prompt probes |
| `frontend/` | React + TypeScript + Tailwind workbench (Workspace, Source Explorer, Integrity Lab, Evaluation & Review) |
| `data/` | source manifest + pinned raw TEI, curated module selection, draft glosses, terminology, safety rules |
| `eval/` | case generator, 120 cases, frozen test-split hash, results |
| `docs/` | proposal, technical & impact report, clinical review checklist, demo script, deployment, competition checklist |

## Licences
Code: Apache-2.0 (`LICENSE`). Classical text and derived corpus: CC BY-SA 3.0 (`DATA_NOTICE.md`).
Third-party components: `THIRD_PARTY_NOTICES.md`. No institutional affiliation or endorsement is implied.

## Documentation
| Topic | Document |
|---|---|
| Current architecture and feature status (from code) | [docs/REPOSITORY_AUDIT.md](docs/REPOSITORY_AUDIT.md) |
| Phase 1 proposal | [docs/PHASE1_PROPOSAL.md](docs/PHASE1_PROPOSAL.md) · PDF: [docs/submission/PHASE1_PROPOSAL.pdf](docs/submission/PHASE1_PROPOSAL.pdf) (rebuild: `python scripts/build_proposal.py`) |
| User guide for testers (Hinglish) | [docs/PRAMAAN_Project_Guide.pdf](docs/PRAMAAN_Project_Guide.pdf) · Study tab add-on: [docs/STUDY_TAB_GUIDE.md](docs/STUDY_TAB_GUIDE.md) |
| **Phase 2 technical-clinical report** | [docs/TECHNICAL_CLINICAL_REPORT.md](docs/TECHNICAL_CLINICAL_REPORT.md) · PDF: [docs/submission/TECHNICAL_CLINICAL_REPORT.pdf](docs/submission/TECHNICAL_CLINICAL_REPORT.pdf) (rebuild: `python scripts/build_proposal.py --src docs/TECHNICAL_CLINICAL_REPORT.md --name TECHNICAL_CLINICAL_REPORT`) |
| Expert validation (50 live answers: clinical lead + four anonymised external experts) | `eval/expert_validation/`, `scripts/expert_validation.py`, `scripts/expert_panel.py`, blank reviewer workbooks in `docs/review/` |
| Earlier technical & impact report (v0.1, 7 Nov) | [docs/TECHNICAL_IMPACT_REPORT.md](docs/TECHNICAL_IMPACT_REPORT.md) |
| Latest evaluation & regression | [docs/evaluation_report.md](docs/evaluation_report.md) |
| Retrieval failures / experiments | [docs/RETRIEVAL_FAILURE_ANALYSIS.md](docs/RETRIEVAL_FAILURE_ANALYSIS.md), [docs/RETRIEVAL_EXPERIMENTS.md](docs/RETRIEVAL_EXPERIMENTS.md) |
| Hindi / Hinglish | [docs/INDIC_LANGUAGE_EVALUATION.md](docs/INDIC_LANGUAGE_EVALUATION.md) |
| Clinical safety & human review | [docs/CLINICAL_REVIEW_CHECKLIST.md](docs/CLINICAL_REVIEW_CHECKLIST.md), [docs/CLAIM_AUDIT_REVIEW_GUIDE.md](docs/CLAIM_AUDIT_REVIEW_GUIDE.md), `data/rules/safety_rules.yaml` |
| Dataset lineage & licences | [DATA_NOTICE.md](DATA_NOTICE.md), `data/sources/manifest.json`, [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) |
| Deployment / demo hosting / Docker / ZeroGPU | [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md), [docs/DEMO_HOSTING.md](docs/DEMO_HOSTING.md), [docs/DOCKER_VALIDATION.md](docs/DOCKER_VALIDATION.md), [docs/ZEROGPU_COMPATIBILITY_REPORT.md](docs/ZEROGPU_COMPATIBILITY_REPORT.md) |
| Usability pilot | [docs/USABILITY_STUDY_PROTOCOL.md](docs/USABILITY_STUDY_PROTOCOL.md) |
| Finale demo / roadmap / competition | [docs/FINAL_DEMO_SCRIPT.md](docs/FINAL_DEMO_SCRIPT.md), [docs/EXECUTION_ROADMAP.md](docs/EXECUTION_ROADMAP.md), [docs/COMPETITION_CHECKLIST.md](docs/COMPETITION_CHECKLIST.md) |

## Testing
`cd backend && python -m pytest -q` (104 tests; no GPU needed). Live evaluation: `python -m pramaan.eval.run full --split all`
with the model server running. Clinical lead's benchmarks (no GPU): `python scripts/question_bank_benchmark.py run test`,
`python scripts/safety_cases.py run`, `python scripts/clinical_gold_benchmark.py run`. Retrieval experiments: `python -m pramaan.eval.retrieval_lab experiments`.

## Status (9 Dec 2026)
Four classical texts (Caraka, Suśruta, Aṣṭāṅga Hṛdaya, Aṣṭāṅga Saṅgraha), 2,968 indexed passages, corpus
`corpus-8cf8c8d89e44e810` (adds eight Nidānasthāna chapters for the Saṃprāpti maps). Full evaluation with live AyurParam
on the previous corpus `corpus-9c47ee6527bcc9d8` (`eval/results/eval_full_pramaan_all_20261209_005947.json`, 120 cases): displayed claims with a resolvable citation 93/93, fabricated citations accepted 0/4, emergency escalation 6/6
with 0/114 false alarms, safety-rule expectations 23/23. Clinical lead's safety cases (`eval/safety/`, 20 situations ×
EN/HI/MR): 60/60 (`eval/results/eval_safety_cases_20261209_112408.json`). Her locked question bank (`eval/benchmark/`,
171 questions): exact-verse Hit@5 on the locked test half 37/80 EN, 29/80 HI, 30/80 MR
(`eval/results/eval_question_bank_test_20261209_112229.json`). Her verse-order reference for the 50 validation questions:
one of her verses in the first three for 39/50 (`eval/results/eval_clinical_gold_20261209_112440.json`). Clinical-lead and
expert-panel ratings are in §7 of the technical-clinical report. Educational tool only: not a diagnosis, prescription or
safety clearance.
