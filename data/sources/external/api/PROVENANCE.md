# Ayurvedic Pharmacopoeia of India (API), Part I, Volumes I–V: single-drug monographs

- **Publisher:** Government of India, Ministry of Health and Family Welfare, Department of AYUSH (now Ministry of AYUSH; Pharmacopoeia Commission for Indian Medicine & Homoeopathy).
- **Downloaded:** 10–11 Dec 2026, from the e-book mirror of the Department of Dravyagunavignana, Government Ayurveda College, Thiruvananthapuram:
  https://dravyagunatvpm.wordpress.com/e-ayupharmacopoeia-of-india/
  The official PCIM&H publications page (https://pcimh.gov.in/ayurvedapharmacopoeialpublication) returned HTTP 404 on 10 Dec 2026.
  The clinical lead sent the mirror links on 10 Dec 2026.
- **Licence:** the mirror page states no licence. The PDFs carry no copyright statement in their text layer (checked by search). Reuse here is limited to short factual fields per monograph, with the volume and number cited on every card.
- **What is kept:** for each monograph, the following fields:
  - name and part used
  - botanical name and family
  - first sentence (the definition)
  - Sanskrit synonyms
  - Properties and Action (rasa, guṇa, vīrya, vipāka, karma)
  - Important formulations
  - Therapeutic uses
  - Dose
  - Constituents
- **What is dropped:** pharmacognosy (macroscopy, microscopy), identity/purity limits, assay methods, TLC and vernacular names. The vernacular names were left out because the two-column layout mixes the languages.
- **How it was made:**
  1. Text was extracted with `pdftotext -layout`.
  2. `scripts/parse_api_monographs.py` fixed the legacy font encoding of volumes I–V (for example ¡ → ā, À → ṣ, á → Ś) and split the text at the monograph headings.
- **Result:** 361 monographs, all with Properties and Action, and 356 with a botanical name.
- **Not yet included:**
  - Volume VI (different font encoding)
  - Volume VII (minerals and metals)
  - Volumes VIII–IX (not on the mirror)
  - The Ayurvedic Formulary of India

| File | SHA-256 |
|---|---|
| api-vol-1-monographs1.pdf | e203193db35f5add0c74df282ceb173fa44eb51fb2c9eb5cfb3817280ad5a5cd |
| api-vol-2-monographs1.pdf | b42b259bab7a94769666c3c8dd086c32fd516e523f7e4bba7fbc0dae23060a6f |
| api-vol-3-monographs.pdf | 912830493fa9cb4d9227f5d735be4f5412e5cda0f639cdd8bd41a777bd5954a2 |
| api-vol-4-monographs.pdf | e16d6b74833083f12a3e12f82d9afa01028821eb8e7e8fb33e1f9f65dfbc6ddb |
| api-vol-5-monographs.pdf | 5a38d8a0ec5794d4b3bffb09e0026fb226b0f2dfd5a21ee8ce704c685037f871 |

## Ayurvedic Formulary of India (added 11 Dec 2026)

- Files: `afi-part-i_part_a_formulations1.pdf`, `afi_part_ii_formulations.pdf` from the same mirror (dravyagunatvpm.wordpress.com); no licence stated there either.
- Parsed with `scripts/parse_afi_formulations.py` into `afi_part1-2_formulations.json`: 634 formulations (Part I and Part II) with name, synonym, classical reference, ingredients (name, part used, quantity), dose, anupāna and important therapeutic uses.
- Not kept: the Sanskrit verses (legacy-font Devanagari that does not decode), method of preparation, description and identity tests.
- Known gap: some ingredient rows are lost or merged where the PDF prints them in two columns; the card says so and points to the formulary for the exact recipe.
- Shown only when the question names a formulation (any spelling).
- SHA-256 1a8eb551798994c1f204ff3f110b4d7092d59c5c9d321e087fe0be08e84adfb2 *C:/Users/raiab/AppData/Local/Temp/claude/0dc7dd1472e8ddc8/6666f2a8-c1eb-4dbd-bbe7-c43483e62b3e/scratchpad/apidl/afi-part-i_part_a_formulations1.pdf
- SHA-256 476d6bf4259857373c355c698645e266039b13d7cfc76880b23ea60e5967ad7f *C:/Users/raiab/AppData/Local/Temp/claude/0dc7dd1472e8ddc8/6666f2a8-c1eb-4dbd-bbe7-c43483e62b3e/scratchpad/apidl/afi_part_ii_formulations.pdf
