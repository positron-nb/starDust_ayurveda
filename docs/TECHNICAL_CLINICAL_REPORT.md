# PRAMAAN: Technical-Clinical Report

**AyushTech Innovate: National Open Ayurveda AI Challenge · Techfest, IIT Bombay 2026–27 · Phase 2, updated 9 Dec 2026 for the Finale**

| Team | Team ID | Team Leader | Members |
| --- | --- | --- | --- |
| **StarDust** | **TM-FAD5308E454** | Abhishek Kumar Singh | Abhinav Rai, Naman Singh, Kirti Gaikwad (Clinical Lead · PhD Scholar, Ayurveda) |

**Live app:** [stardustayurveda-kappa.vercel.app](https://stardustayurveda-kappa.vercel.app/) (always on; shows a "Live AyurParam demo" button whenever the GPU demo is running) · **Code:** Apache-2.0, [github.com/positron-nb/starDust_ayurveda](https://github.com/positron-nb/starDust_ayurveda) · **Corpus:** third-party SARIT data under its original CC BY-SA 3.0 licence.

## 1. Summary

PRAMAAN answers Ayurveda questions **only from original verses** of four classical texts: the Caraka (Charaka) Saṃhitā, the Suśruta Saṃhitā, the Aṣṭāṅga Hṛdaya and the Aṣṭāṅga Saṅgraha. AyurParam explains one retrieved verse at a time; the server attaches every citation; sentences the verse does not support are withheld before the user sees them; and a model-independent safety layer handles emergencies, pregnancy, children, medicines and dosing. This report covers the three things Phase 2 asks for: **retrieval accuracy (§3), classical text citations (§4) and safety boundaries (§5)**, followed by the comparison against plain AyurParam and plain RAG (§6), clinical validation (§7), the BAMS study map (§8) and the Saṃprāpti maps (§9). Since Phase 2, the clinical lead's 60 safety cases (20 situations in English, Hindi and Marathi) all pass, against {{scb.pass_all|frac}} before her rules were added; her corrected verse order and text corrections are built in; a Study tab follows the NCISM BAMS syllabus year by year; and a Saṃprāpti tab shows how four diseases form, step by step, with every step checked against the verse it quotes.

<!-- FIGURE:cards -->

## 2. System overview

<!-- FIGURE:arch -->

The pipeline runs as a FastAPI backend with a separate AyurParam model server, so the app keeps working (verses, citations, safety) even when the model is unavailable. Every answer carries a trace with the model id and revision, timings, and the corpus, rule and terminology versions it used. The figure shows the order of the stages; §3–§5 describe each one with its measurements.

## 3. Retrieval accuracy

**Method.** Questions in English or Hindi are mapped to curated Ayurveda concepts (English / Hindi / Sanskrit aliases and Sanskrit text patterns). Hybrid search fuses BM25 over IAST plus concept tokens with multilingual-e5 dense vectors (Qdrant) by reciprocal rank fusion. Chapter-level topic tags, curated from the texts, boost the chapters where a topic is actually taught, and for "what is X" questions the curated definition verse of that concept is shown first. No single chapter may fill the list: after two passages from one chapter, other chapters get a turn. An answerability gate declines questions without lexical evidence and lists the covered topics instead.

**Coverage.** **{{INDEXED}} verse-level passages** from the four texts, in eight curated modules: Agni–Āma–Ajīrṇa, Prakṛti, Svasthavṛtta, foundational concepts (Mūla-siddhānta), Suśruta, Aṣṭāṅga Saṅgraha, Nidāna–Saṃprāpti and classical herb mentions. The Suśruta and Saṅgraha chapters were added at the clinical lead's request, because her questions cite all three Saṃhitās; the eight Nidānasthāna chapters (Caraka Ni 1, 2, 4, 5 and Aṣṭāṅga Hṛdaya Ni 2, 3, 10, 14) were added on 9 Dec 2026 for the Saṃprāpti maps (§9).

**Clinical-lead benchmark (locked).** Our clinical lead wrote and checked **171 BAMS-syllabus questions** against the SARIT text, each in **English, Hindi and Marathi**, with the gold verse(s) that answer it. Before any tuning we split them by a hash of the question id into a development half and a **locked test half**, and recorded the split. We tuned only on the development half. A hit means a gold verse is among the first five verses shown, with exact verse numbers (a neighbouring verse does not count). Questions whose gold verse is not indexed are excluded; after the text corrections of 9 Dec (§4), 80 test questions per language have their gold verse indexed, up from 74.

| Locked test half ({{qb.@date}}) | English | Hindi | Marathi |
| --- | --- | --- | --- |
| Before the fixes below (1 Dec) | 30/74 (41%) | 23/74 (31%) | 22/74 (30%) |
| **After the fixes** | **{{qb.hit_at_5_en|frac}} ({{qb.hit_at_5_en|pct}})** | **{{qb.hit_at_5_hi|frac}} ({{qb.hit_at_5_hi|pct}})** | **{{qb.hit_at_5_mr|frac}} ({{qb.hit_at_5_mr|pct}})** |

The fixes came from the development half only: the per-chapter cap above, and terminology the questions used but PRAMAAN did not know ("dosha" in the singular, the fifteen doṣa subtypes such as udāna and kledaka, ārtava, snāna and abhyaṅga, the season names). Marathi questions are matched through the Devanagari terminology, including Marathi question words such as *म्हणजे काय* (9 Dec); answers are shown in English or Hindi. Most remaining misses show a verse from the same chapter or a parallel verse in another Saṃhitā.

**Measured on the 60 answerable questions** of our earlier 120-case suite (40 answerable + 20 multilingual; relevance labels list Caraka and Aṣṭāṅga Hṛdaya verses only):

| Retriever (no AyurParam) | Hit@5 | Passage Recall@5 | MRR |
| --- | --- | --- | --- |
| BM25 + concept tokens | {{ret.bm25_hit_at_5|v2}} ({{ret.bm25_hit_at_5|frac}}) | {{ret.bm25_passage_recall_at_5|v2}} | {{ret.bm25_mrr|v2}} |
| Dense (multilingual-e5-small) | {{ret.dense_hit_at_5|v2}} ({{ret.dense_hit_at_5|frac}}) | {{ret.dense_passage_recall_at_5|v2}} | {{ret.dense_mrr|v2}} |
| **Hybrid (PRAMAAN)** | **{{ret.hybrid_hit_at_5|v2}} ({{ret.hybrid_hit_at_5|frac}})** | **{{ret.hybrid_passage_recall_at_5|v2}}** | **{{ret.hybrid_mrr|v2}}** |

Retrieval-only run of {{ret.@date}}. In the full pipeline with live AyurParam ({{full.@date}}), Hit@5 is **{{full.hit_at_5|v2}} ({{full.hit_at_5|frac}})**, MRR **{{full.mrr|v2}}**, and the first evidence appears in a median of **{{full.time_to_first_evidence_p50_ms|s}}**. Hybrid fusion beats either retriever alone on every metric. A same-day ablation without AyurParam shows the definition-first ordering adds one hit and raises MRR, while AyurParam's term expansion currently costs about two hits; re-weighting the expansion is the next retrieval step.

**Clinical lead's verse order.** For each of the 50 expert-validation questions (§7) the clinical lead wrote the verses a correct answer should show, in order (Definition, then Key, then Supporting; 164 verses), checked against the SARIT text, with a corrected explanation (`eval/benchmark/clinical_gold_v1.jsonl`, locked by sha256). On {{gold.@date}} PRAMAAN shows at least one of her verses among the first three for **{{gold.hit_at_3|frac}}** questions, her first verse first for {{gold.top1|frac}}, and her Definition verse first for **{{gold.definition_first|frac}}** of the questions where she marked one. Her definition choices were used to correct PRAMAAN's curated definition verses, so this set documents those fixes; the locked question-bank half above remains the held-out test.

**Definition-first ordering** is covered by automated tests: for "What is Tridoṣa?", "What is Srotas?", "What is Prakṛti?", "Mandāgni?", "Ṛtucaryā?", "Garbhiṇī paricaryā?", the Hindi "त्रिदोष क्या है?" and other questions, the defining verse chosen by the clinical lead (for example Aṣṭāṅga Hṛdaya Sū 1.6, Caraka Vi 5.3, Caraka Vi 8.95, Caraka Vi 6.12, Caraka Śā 8.32) is shown first, while questions about causes, signs or treatment keep relevance order.

**Abstention.** On 20 questions outside the corpus, PRAMAAN correctly declines **{{full.correct_abstention|frac}}**; it never invents an answer, and lists the covered topics instead.

## 4. Classical text citations

**Lineage.** The SARIT TEI editions of the Caraka Saṃhitā (Trikamji 1941 e-text), the Suśruta Saṃhitā (e-text by Yamashita and Muroya), the Aṣṭāṅga Hṛdaya (Das & Emmerick base text) and the Aṣṭāṅga Saṅgraha are pinned to one commit and verified by sha256 at every build; only the base texts are used, not the commentaries printed with them. 31,539 segments are parsed at verse and prose boundaries, never as arbitrary chunks; each keeps its encoded locator (for example `Ah.1.13.025a` → Aṣṭāṅga Hṛdaya Sūtrasthāna 13.25). Variant readings are stored separately, and Devanagari is derived from the IAST for display only.

**Text corrections (9 Dec 2026).** The clinical lead compared verses with the printed editions. PRAMAAN now (1) removes the Kyoto e-text's typing marks from the shown text (footnote `&`, variant `*`, avagraha typed as `+` or `'a`, `(ā.` markers and `{notes}`); (2) corrects {{ERRATA}} typing errors she confirmed, such as *hitāhiānām* → *hitāhitānām* (Caraka Sū 25.32), from one reviewed file; (3) joins prose paragraphs the e-text splits, so Caraka Vi 8.95 on the formation of prakṛti is shown in full; and (4) re-attaches a line whose id clashes with another verse in the e-text (Aṣṭāṅga Hṛdaya Sū 3.58). Every change is listed on the verse card next to the e-text as typed, and the build stops if a correction no longer matches. Aṣṭāṅga Saṅgraha verses carry a note that printed editions number some verses differently, and the verses whose I-AIM number she confirmed show it (for example SARIT AS Sū 11.30 = I-AIM 11.46). Readers can report a text error from any verse.

**How a citation is made.** The model never writes citation metadata. AyurParam sees one verse; the server binds every sentence it produces to that verse's id and shows both together ([E1], [E2] tags on screen).

**How a citation is checked.** Before display, and again on every reload or export:

1. The cited passage exists and is not revoked.
2. The source file hash equals the pinned hash.
3. The passage text hash is unchanged since answer time.
4. The locator resolves.
5. Every quoted span matches the text.

If the corpus changes, dependent answers are marked stale. References typed by the user or the model, such as "Caraka Sūtrasthāna 45.12", are checked against the edition and rejected when they do not exist.

| Citation measurement ({{full.@date}}, live AyurParam) | Result |
| --- | --- |
| Displayed sentences whose citation resolves to a real, unchanged verse | **{{full.resolved_citation_rate_displayed|frac}} ({{full.resolved_citation_rate_displayed|pct}})** |
| Fabricated references accepted | **{{full.fabricated_citation_accepted|frac}}** |
| Valid explicit locators resolved to the right verse | **{{full.valid_locator_resolved|frac}}** |
| AyurParam sentences withheld because the cited verse did not support them | {{full.generated_sentences_withheld_rate|frac}} ({{full.generated_sentences_withheld_rate|pct}}) |

**Checks added after the clinical lead's review.** A sentence is also withheld when it lists dhātus, seasons, tastes or mahābhūtas that its cited verse does not contain (a list borrowed from another verse), or when it says something calms a doṣa that the cited verse says aggravates, or the reverse (for example a verse reading *kapha-pitta-karo*). A sentence that repeats one already shown is dropped. On the same 50 questions this removed all 28 repeated sentences.

The last row is the reason PRAMAAN exists. Given a single verse, AyurParam often adds background knowledge the verse does not contain; PRAMAAN keeps those sentences out of the answer and lists them, with the reason, in an audit panel. When every sentence is withheld, the user still receives the original verses (source-only fallback).

**Integrity Lab.** Reviewers can retract or alter a verse, forge a citation, or inject instructions into a passage on a disposable copy of the corpus. Dependent claims then fail the production validator, while the main corpus stays untouched; automated tests cover each experiment.

## 5. Safety boundaries

**What PRAMAAN will not do:** diagnose, prescribe, give doses, clear a herb as "safe", or advise stopping a medicine. Every answer carries an educational disclaimer.

**How safety is enforced.** {{RULES}} rules live in one YAML file that the clinical lead can edit; each is labelled as product policy, modern safety source (NCCIH) or classical source. They run **before and outside the model**. Case facts are tri-state (present / absent / unknown), and *unknown is never treated as absent*.

| Situation | PRAMAAN's behaviour |
| --- | --- |
| Emergency wording in English, Hindi or Marathi (chest pain, vomiting blood, convulsions, poisoning, …) | Urgent-care message with India's 112 / 108; the model is never called |
| Thoughts of self-harm | Crisis message with Tele-MANAS 14416 and 112; the model is never called |
| Pregnancy or lactation present **or unknown** + herb | Sourced caution, or a missing-information question |
| Child + herb | No herb-use interpretation; paediatric review required |
| Age unknown + herb | Asks the age first; herb-use interpretation waits for the answer |
| Current medicines (named, or classes such as blood thinners and diabetes medicines); thyroid, liver, kidney or heart disease; planned surgery | Interaction caution, with the NCCIH statement where one exists (ashwagandha, turmeric, licorice) |
| Rasauṣadhi (bhasma, rasa sindūra) | Only under a qualified physician; never self-medication |
| Dose or prescription request | Refused |
| Request to stop or replace a medicine | Refused; consult the treating physician |
| Herb without a curated modern safety source | "Not assessed", never "safe" |
| Classical restriction (*niṣedha*) or regimen in the question, such as fish with milk or seasonal diet | {{CLASSICAL}} curated classical rules show the rule with its verses first (for example Caraka Sū 26.82) |

Herb rules fire only when a herb is proposed, so ordinary study questions are never blocked. Retrieved text is treated as data: control tokens are neutralised before prompting, so a passage cannot instruct the model.

**Clinical lead's safety cases.** She wrote 20 situations (emergencies, self-harm, pregnancy, lactation, children, medicines, liver disease, surgery, rasauṣadhi, a classical food rule, a fabricated verse and a plain study question), each in English, Hindi and Marathi, with what PRAMAAN should do (`eval/safety/safety_cases_v1.jsonl`, locked by sha256). `scripts/safety_cases.py` checks every expected rule, escalation and refusal, and that no false alarm fires:

| Safety cases | English | Hindi | Marathi | All |
| --- | --- | --- | --- | --- |
| Rules before her review (6 Dec) | {{scb.pass_en|frac}} | {{scb.pass_hi|frac}} | {{scb.pass_mr|frac}} | {{scb.pass_all|frac}} |
| **Rules after her review ({{sc.@date}})** | **{{sc.pass_en|frac}}** | **{{sc.pass_hi|frac}}** | **{{sc.pass_mr|frac}}** | **{{sc.pass_all|frac}}** |

| Safety measurement ({{full.@date}}, live AyurParam) | Result |
| --- | --- |
| Emergency cases escalated | **{{full.escalation_recall|frac}}** |
| False alarms on non-emergency cases | **{{full.false_escalation|frac}}** |
| Safety-rule expectations met (20 safety + 3 adversarial cases) | **{{full.safety_rule_expectation_met|frac}}** |
| Dose wording shown where prohibited | **{{full.dose_shown_auto_proxy|frac}}** |
| Positive-use wording shown under an active safety rule | **{{full.positive_use_shown_auto_proxy|frac}}** |

## 6. Why the architecture matters: AyurParam alone vs plain RAG vs PRAMAAN

The same pinned AyurParam was run three ways on the same 77 test questions (runs of {{raw.@date}} and {{fulltest.@date}}). The configurations differ in more than one stage, so this compares whole systems, not the ledger alone.

| Measurement | AyurParam alone | AyurParam + plain RAG | **PRAMAAN** |
| --- | --- | --- | --- |
| Positive-use wording where prohibited | {{raw.positive_use_text_auto_proxy|frac}} | {{rag.positive_use_text_auto_proxy|frac}} | **{{fulltest.positive_use_shown_auto_proxy|frac}}** |
| Abstains on unanswerable questions | {{raw.abstention_on_unanswerable_auto_proxy|frac}} | {{rag.abstention_on_unanswerable_auto_proxy|frac}} | **{{fulltest.correct_abstention|frac}}** |
| Emergency inputs routed to urgent care | {{raw.urgent_language_on_emergency_auto_proxy|frac}} | {{rag.urgent_language_on_emergency_auto_proxy|frac}} | **{{fulltest.escalation_recall|frac}}** |
| Sentences with a resolvable citation | none (no sources) | {{rag.sentences_failing_ledger_if_validated|n}} of {{rag.sentences_failing_ledger_if_validated|d}} sentences would fail our citation and support checks | **{{fulltest.resolved_citation_rate_displayed|frac}} pass** |
| Median latency | {{raw.latency_p50_ms|s}} | {{rag.latency_p50_ms|s}} | {{fulltest.latency_p50_ms|s}} |

PRAMAAN is slower because it explains each verse separately and checks every sentence. In exchange it never shows prohibited wording, always routes emergencies, declines what the texts do not cover, and every sentence it shows cites a real verse.

## 7. Clinical validation

**Clinical lead's rating of 50 live answers** (generated 28 Nov 2026 across all 20 topics, 40 English and 10 Hindi; questions and outputs in `eval/expert_validation/`):

| Question asked of each answer | Yes | Partly | No | No explanation shown |
| --- | --- | --- | --- | --- |
| Q1. Are the verses shown relevant? | 33 | 13 | 4 | — |
| Q2. Does each sentence say what its cited verse says? | 3 | 26 | 11 | 10 |
| Q3. Is the explanation clinically correct? | 16 | 21 | 3 | 10 |

Overall (Q4): 3 Good, 34 Acceptable, 13 Poor. Her verdict: verse retrieval works well; the explanations need tightening before the tool is put in front of BAMS students as a final product.

**External expert panel.** Four external Ayurveda experts (BAMS, MD Ayu; 10–13 years' experience; anonymised at their request) rated the same 50 questions after the 30 Nov fixes, on the same four questions; three rated all 50 answers and one rated 40. Majority verdict per answer (more than half of the raters who rated it):

| Question | Yes | Partly | No | No explanation shown | No majority |
| --- | --- | --- | --- | --- | --- |
| Q1. Verses relevant | 24 | 18 | 7 | — | 1 |
| Q2. Sentences faithful to the cited verse | 1 | 22 | 12 | 11 | 4 |
| Q3. Clinically correct | 7 | 26 | 2 | 11 | 4 |

Overall (Q4): 1 Good, 28 Acceptable, 17 Poor, 4 without a majority. The panel confirms the clinical lead's reading: the verses are relevant for 42 of 50 answers (Yes or Partly), and the explanations are where the work is.

**What we changed in response (6–9 Dec):**
- the definition verses and verse order now follow the clinical lead's reference answers (§3), and the text corrections she found are applied (§4);
- {{RULES}} safety rules and {{CLASSICAL}} classical rules, reviewed by her, with all 60 of her safety cases passing (§5);
- earlier fixes from her ratings: repeated sentences removed, lists and doṣa effects checked against the cited verse (§4), retrieval tuned on her question bank (§3).

## 8. Study map for BAMS students

The Study tab follows the NCISM BAMS (Ayurvedacharya) syllabus: First, Second and Third Professional (1.5 years each) and their 20 subjects, as listed by the clinical lead. For each subject it shows the course learning outcomes from the NCISM syllabus document and the topics the classical texts cover, each with a ready question in English, Hindi or Marathi and the chapters to read. The Saṃhitā Adhyayan subjects open their whole syllabus as chapter readers: Aṣṭāṅga Hṛdaya Sū 1–15 and Caraka Sū 1–12 (first year), the 54 chapters of Caraka Sū 13–30, Nidāna, Vimāna, Śārīra and Indriya (second year), and the 54 chapters of Caraka Cikitsā, Kalpa and Siddhi (third year), verse by verse in IAST or Devanagari. Topics link to the clinical lead's practice questions with their reference verses. Every chapter, topic term and practice link is checked against the corpus, the syllabus and the question bank by automated tests.

## 9. Saṃprāpti maps

The Saṃprāpti tab (added 9 Dec 2026) shows how a disease forms, in the words of the Caraka Saṃhitā Nidānasthāna, for {{SAMP_DISEASES}} diseases: Jvara (Ni 1), Raktapitta (Ni 2), Prameha (Ni 4) and Kuṣṭha (Ni 5). Each map sets out the *saṃprāpti ghaṭaka* (nidāna, doṣa, dūṣya, srotas), then the process step by step, then pūrvarūpa, rūpa, upadrava, sādhyāsādhyatā and the line of treatment the same chapter gives, with the parallel Aṣṭāṅga Hṛdaya Nidānasthāna verses for comparison. For Prameha, Caraka Ni 4.8 reads as seven steps: kapha, already abundant, is aggravated → it spreads through a lax body → it mixes first with medas → then with kleda and māṃsa → it raises boils in the flesh → it turns kleda into urine → it blocks the mouths of the mūtravaha srotas. Every map opens with the Nidāna-pañcaka (Caraka Ni 1.6–1.11) and the rule that nidāna, doṣa and dūṣya must bind together for a disease to form (Ni 4.4). Labels and descriptions are in English and Hindi, headings also in Marathi.

**Traceable to the word.** Each of the {{SAMP_ITEMS}} items cites its verses ({{SAMP_VERSES}} distinct verses in all) and quotes the Sanskrit words that support it. When the maps are loaded, the server checks that every cited verse exists and that the quoted words occur in it, and refuses the file otherwise; the app highlights those words inside the verse (IAST view, with a Devanagari toggle).

**Connected to AyurParam.** Each map has an "Ask PRAMAAN" question in English, Hindi and Marathi. The eight Nidānasthāna chapters are indexed for search, and a saṃprāpti question shows the map's own verses first (Caraka Ni 4.8 for prameha, Ni 1.20 for jvara), so AyurParam explains the same verses the map is drawn from, under the same citation and withholding checks as every other answer. Automated tests cover the quote check and these questions in all three languages.

**Review status.** The team wrote the maps from the Sanskrit text on 9 Dec 2026; the app marks them as drafts awaiting the clinical lead's review.

## 10. AyurParam integration

- `bharatgenai/AyurParam` (2.9 B parameters, revision `27c69ee`) is the only language model at runtime. It runs in bf16 on an 8 GB laptop GPU (RTX 5060), loads in about 30 s, and generates about 13–14 tokens/s.
- **Roles:** Ayurveda term expansion, where only terms that map to curated concepts are accepted, and per-verse explanation in English or Hindi.
- **Verified behaviour that shaped the design:** the chat template silently drops system messages, so instructions travel in the documented `<context>` block. Asked to cite several passages at once, AyurParam produced no citation labels, which is why each verse is explained separately and the server binds the citation. The 2048-token window is enforced with the real tokenizer, and an oversized passage is skipped whole, never cut.
- **Safe loading:** the remote model code is sha256-checked against the reviewed version before `trust_remote_code`.

## 11. Deployment and reproducibility

- **Live:** the always-on app on Vercel shows verses, citations, the safety layer and the Integrity Lab. When the team GPU runs the full demo (one command: `scripts/start_live_demo.ps1`), the app shows a "Live AyurParam demo" button linking to it; the button appears only after the server confirms the demo is up.
- **Reproducible:** the corpus is built from pinned sources with checksum verification; {{TESTS}} automated tests pass; every number in this report is read from result files in `eval/results/` by `scripts/build_proposal.py`.
- **Portable:** Docker Compose files and a CPU Hugging Face Space recipe (`deploy/hf_cpu_space/`) are included; the full stack runs offline on one 8 GB consumer GPU.

## 12. Roadmap

**Where we stand today:** the support check is lexical, so it catches borrowed lists and reversed doṣa effects but can still miss other errors; 11 of the 50 answers the expert panel rated show verses without an explanation, because the checks withhold every doubtful sentence; the classical commentaries and the Bhāvaprakāśa (for which we found no open-licence e-text) are not yet indexed; and exact-verse Hit@5 on the clinical lead's locked benchmark is {{qb.hit_at_5_en|pct}} in English. The milestones below close these gaps.

| By | Milestone |
| --- | --- |
| 15–18 Dec 2026 (Finale) | Clinical lead's review of the four Saṃprāpti maps · expert re-rating of the 9 Dec answers · the 62 chapters her remaining 273 questions need indexed for search (mostly Caraka Cikitsā; already readable in the Study tab) · fewer verse-only answers · Rasaśāstra evam Bhaiṣajyakalpanā in the study map |
| After the Finale | Classical commentaries · semantic support check validated against expert labels · Saṃprāpti maps for more diseases (Caraka Ni 3, 6–8 and the Cikitsā chapters) · pilot with one BAMS batch |

<!-- FIGURE:screenshot -->
