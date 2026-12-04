"""Score an expert panel: several raters, each rating the 50 answers (one or more set workbooks per rater).

    python scripts/expert_panel.py "<folder>/Reviewer * Set *.xlsx"

Files are grouped by the reviewer label in the file name ("Reviewer 2 Set A.xlsx" -> R2). Reads tab
'1 Answers' (columns F–I = Q1–Q4) and matches answers by ID. Rater names and details are NOT copied into the
output (the raters declined to be named); only anonymous labels, counts and agreement are written to
eval/results/expert_panel_<date>.json.
"""
from __future__ import annotations

import datetime as dt
import glob
import json
import re
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
QS = {"q1_relevant": "F", "q2_faithful": "G", "q3_clinically_correct": "H", "q4_overall": "I"}
NORMAL = {"yes": "Yes", "partly": "Partly", "partially": "Partly", "no": "No", "no explanation": "No explanation",
          "good": "Good", "acceptable": "Acceptable", "poor": "Poor"}


def norm(v) -> str:
    if v is None:
        return ""
    s = str(v).strip()
    return NORMAL.get(s.lower(), s)


def read(files: list[str]) -> dict[str, dict[str, dict[str, str]]]:
    raters: dict[str, dict[str, dict[str, str]]] = {}
    for f in files:
        m = re.search(r"Reviewer\s*(\d+)", Path(f).name, re.I)
        label = f"R{m.group(1)}" if m else Path(f).stem
        ws = load_workbook(f, data_only=True)["1 Answers"]
        for r in range(2, ws.max_row + 1):
            qid = ws[f"A{r}"].value
            if qid:
                raters.setdefault(label, {})[str(qid).strip()] = {q: norm(ws[f"{c}{r}"].value) for q, c in QS.items()}
    return raters


def cohen(a: list[str], b: list[str]) -> float | None:
    n = len(a)
    if not n:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return None if pe == 1 else round((po - pe) / (1 - pe), 3)


def fleiss(items: list[list[str]]) -> float | None:
    """Fleiss' kappa; every item rated by the same number of raters."""
    if not items:
        return None
    n = len(items[0])
    cats = sorted({c for it in items for c in it})
    N = len(items)
    p_j = {c: sum(it.count(c) for it in items) / (N * n) for c in cats}
    P_i = [(sum(it.count(c) ** 2 for c in cats) - n) / (n * (n - 1)) for it in items]
    Pbar, Pe = sum(P_i) / N, sum(v * v for v in p_j.values())
    return None if Pe == 1 else round((Pbar - Pe) / (1 - Pe), 3)


def main(pattern: str) -> Path:
    files = sorted(glob.glob(pattern))
    R = read(files)
    labels = sorted(R)
    ids = sorted(set.intersection(*(set(R[l]) for l in labels)))
    metrics, counts = {}, {}
    for q in QS:
        rows = [[R[l][i][q] for l in labels] for i in ids if all(R[l][i][q] for l in labels)]
        metrics[f"{q}_fleiss_kappa"] = {"value": fleiss(rows), "denominator": len(rows)}
        metrics[f"{q}_all_agree"] = {"value": round(sum(len(set(r)) == 1 for r in rows) / len(rows), 4) if rows else None,
                                     "numerator": sum(len(set(r)) == 1 for r in rows), "denominator": len(rows)}
        for a, b in combinations(range(len(labels)), 2):
            metrics[f"{q}_cohen_{labels[a]}_{labels[b]}"] = {"value": cohen([r[a] for r in rows], [r[b] for r in rows])}
        maj = Counter()
        for r in rows:
            top, k = Counter(r).most_common(1)[0]
            maj[top if k >= 2 else "no majority"] += 1
        counts[q] = {"per_rater": {l: dict(Counter(R[l][i][q] for i in ids if R[l][i][q])) for l in labels},
                     "majority": dict(maj)}
    out = ROOT / "eval" / "results" / f"expert_panel_{dt.datetime.now():%Y%m%d_%H%M%S}.json"
    out.write_text(json.dumps({"created_at": dt.datetime.now(dt.timezone.utc).isoformat(), "raters": labels,
                               "n_answers": len(ids), "note": "Raters anonymised at their request; names not stored.",
                               "metrics": metrics, "counts": counts}, ensure_ascii=False, indent=1), encoding="utf-8")
    for q in QS:
        print(f"\n{q}: majority {counts[q]['majority']}")
        for l in labels:
            print(f"   {l}: {counts[q]['per_rater'][l]}")
        print(f"   Fleiss κ {metrics[q + '_fleiss_kappa']['value']} | all three agree {metrics[q + '_all_agree']['numerator']}/{metrics[q + '_all_agree']['denominator']}")
    print(out)
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
