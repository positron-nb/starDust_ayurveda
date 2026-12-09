# Competition checklist — AyushTech Innovate (Techfest IIT Bombay 2026–27)

Source: the competition brief PDF supplied by the team (5 pages). Re-check the official portal
(techfest.org) and announcement emails before every submission; this file is not authoritative.
**PRAMAAN tooling does not submit anything and must not be used to act as the Team Leader.**

## Key dates (from the brief)
| Date | Event | Status |
|---|---|---|
| 15 Nov 2026 | Registration closes | ☑ Registered: team StarDust, Team ID TM-FAD5308E454 |
| 22 Nov 2026 | Phase 1 proposal deadline | ☑ Final PDF `docs/submission/PHASE1_PROPOSAL.pdf` (built by `scripts/build_proposal.py`) in the team Drive; Team Leader submits via portal |
| 25 Nov 2026 | Phase 1 shortlist announced | ☐ |
| 1 Dec 2026 | Phase 2: repository link + **live hosted app link** + technical-clinical report | ☑ Submitted. Always-on demo on Vercel; full AyurParam demo via Cloudflare tunnel from the team GPU (`scripts/start_live_demo.ps1`); report updated 9 Dec for the Finale |
| 15–18 Dec 2026 | Grand Finale at IIT Bombay | ☐ Demo per `docs/DEMO_SCRIPT.md`, offline replay prepared |

## Team and eligibility (humans only — software cannot satisfy these)
- ☑ 2–4 members (4: Abhishek Kumar Singh — Team Leader, Abhinav Rai, Naman Singh, Kirti Gaikwad).
- ☑ ≥1 actively enrolled BAMS / MD (Ayurveda) / PhD (Ayurveda) student from an NCISM-recognised institution (Kirti Gaikwad).
- ☐ Proof of enrolment (student ID / NCISM institution letter) uploaded at registration.
- ☐ Remaining members from engineering / data science / CS / related disciplines.
- ☑ Team Leader designated: Abhishek Kumar Singh (only he submits via the portal).
- ☐ Clinical/technical queries go to the portal's Doubt section; watch announcements from the address given in the brief.

## Required deliverables (brief §"Scope & Required Deliverables")
| # | Deliverable | Where in this repo | State |
|---|---|---|---|
| 1 | Open-source repo with install + deployment docs | `README.md`, `docs/DEPLOYMENT.md` | Public: https://github.com/positron-nb/starDust_ayurveda (branch `pramaan-prototype`) |
| 2 | Functional application integrating AyurParam | `backend/`, `model_server/`, `frontend/` | Works with live AyurParam on the team GPU (tunnel link on request); always-on demo at https://stardustayurveda-kappa.vercel.app/ |
| 3 | Grounding & safety architecture documentation | `docs/TECHNICAL_IMPACT_REPORT.md` §3–5, `data/rules/safety_rules.yaml` | Written |
| 4 | Technical & impact report | `docs/TECHNICAL_IMPACT_REPORT.md` | Written with measured numbers; clinical review sections pending humans |
| – | Phase 1 proposal | `docs/PHASE1_PROPOSAL.md` → `docs/submission/PHASE1_PROPOSAL.pdf` | Final (team details filled; numbers filled from eval artefacts by `scripts/build_proposal.py`) |
| – | Licence MIT or Apache-2.0 | `LICENSE` (Apache-2.0) | Done for code. Corpus is CC BY-SA 3.0 (separate `DATA_NOTICE.md`) — **ask organisers via Doubt section whether bundling CC BY-SA data is acceptable**, or ship data via the fetch script only |
| – | AyurParam as a core component | `model_server/server.py`, `backend/pramaan/llm.py` | Live inference verified at pinned revision 27c69ee |

## Brief items: state on 9 Dec 2026
- "Hallucination-free": not claimed. PRAMAAN withholds sentences that fail automatic checks and
  measures how often AyurParam adds unsupported content; that is mitigation, not elimination.
- Suśruta Saṃhitā: indexed (with Caraka, Aṣṭāṅga Hṛdaya and Aṣṭāṅga Saṅgraha).
- Anupāna and seasonal restrictions: 15 verse-cited classical rules (`data/curated/classical_rules.yaml`), reviewed by the clinical lead.
- Saṃprāpti (brief: "clinical validity of Samprapti or Dravya references"): Saṃprāpti maps for Jvara, Raktapitta, Prameha and Kuṣṭha from Caraka Nidānasthāna, every item quote-checked against its verse (draft, 9 Dec).
- "Multiple Indian languages": questions in English, Hindi and Marathi; answers in English or Hindi; Sanskrit shown as source text.
- Clinical validity: clinical lead reviewed the safety rules, definition verses and 20 safety cases (60/60 pass); 50 live
  answers rated by her and by four anonymised external experts (technical-clinical report §7).

## Before the Finale (15–18 Dec)
- ☐ Expert-panel agreement statistics (kappa) added to the report once the clinical lead confirms the rating procedure.
- ☐ Rasaśāstra evam Bhaiṣajyakalpanā syllabus for the study map.
- ☐ Expert re-rating of the 9 Dec answers.
- ☐ Clinical lead's review of the four Saṃprāpti maps (`data/curated/samprapti.yaml`; then set `status: reviewed`).
- ☐ Full live-AyurParam evaluation re-run on the current corpus (`corpus-8cf8c8d89e44e810`, with the Nidāna chapters).
- ☐ Demo rehearsal per `docs/FINAL_DEMO_SCRIPT.md`; offline replay fixtures recorded.
