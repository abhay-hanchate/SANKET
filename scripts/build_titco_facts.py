"""S1.11: screen facts from our TITCO-I analysis -> data/derived/titco_facts.json.

    backend\\.venv\\Scripts\\python scripts\\build_titco_facts.py

Input:  data/sources/titco/out_titco.json   (output of data/sources/titco/titco_analysis.py,
                                              copied from ../PS01_GoldenHour_Ambulance/sim/)
Every number in a fact is READ from that file by its JSON path; nothing is typed by hand.
A missing path fails the build. The English text is a reference; the UI translates it (i18n).
"""
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "sources" / "titco" / "out_titco.json"
OUT = ROOT / "data" / "derived" / "titco_facts.json"

CITATION = {
    "dataset": "Towards Improved Trauma Care Outcomes (TITCO) collaborators (2020). The original anonymized "
               "TITCO cohort (v1.0.0). Zenodo.",
    "doi": "https://doi.org/10.5281/zenodo.7832819",
    "data_url": "https://github.com/titco/titco-I",
    "licence": "CC BY 4.0",
    "cohort": "16,000 trauma patients, 4 public university hospitals (JPNATC Delhi, KEM Mumbai, LTMGH Sion "
              "Mumbai, SSKM Kolkata), 2013-2015",
    "analysis": "SANKET team, data/sources/titco/titco_analysis.py (computed, not peer-reviewed)",
}

FACTS = [
    {"id": "transferred_share",
     "text_en": "{pct}% of trauma patients reached these hospitals only after being sent on from another hospital.",
     "values": {"pct": "pct_transferred"},
     "scope": "Patients with transfer status recorded, 4 hospitals, 2013-2015."},
    {"id": "delay_transferred_vs_direct",
     "text_en": "Median injury-to-arrival time: {tr} h if transferred, {dir} h if brought directly.",
     "values": {"tr": "inj_to_arr_h_by_transfer.Yes.median", "dir": "inj_to_arr_h_by_transfer.No.median",
                "n_tr": "inj_to_arr_h_by_transfer.Yes.n", "n_dir": "inj_to_arr_h_by_transfer.No.n"},
     "scope": "Patients with valid injury and arrival times."},
    {"id": "golden_hour_share",
     "text_en": "Arrived within 1 hour of injury: {tr}% of transferred patients vs {dir}% of direct ones.",
     "values": {"tr": "pct_arrive_within_1h.Yes", "dir": "pct_arrive_within_1h.No"},
     "scope": "Patients with valid injury and arrival times."},
    {"id": "ambulance_share_transferred",
     "text_en": "{pct}% of transferred patients came by ambulance.",
     "values": {"pct": "mot_by_transfer_pct.Yes.Ambulance"},
     "scope": "Transferred patients with a recorded mode of transport."},
    {"id": "mortality_transferred_vs_direct",
     "text_en": "Deaths: {tr}% of transferred vs {dir}% of direct patients (unadjusted).",
     "values": {"tr": "mortality_by_transfer_pct.Yes.mortality", "dir": "mortality_by_transfer_pct.No.mortality",
                "or": "logit_transfer_adjusted.terms.tran01.OR",
                "ci_lo": "logit_transfer_adjusted.terms.tran01.CI95.0",
                "ci_hi": "logit_transfer_adjusted.terms.tran01.CI95.1"},
     "scope": "Unadjusted. After adjusting for age, sex, ISS, BP, GCS, heart rate and mechanism, the "
              "transfer odds ratio is {or} (95% CI {ci_lo}-{ci_hi}): not significant. Do not claim transfer causes deaths."},
]


def get_path(data, path: str):
    cur = data
    for part in path.split("."):
        cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    return cur


def build(src: dict, spec: list[dict]) -> list[dict]:
    out = []
    for f in spec:
        vals = {k: get_path(src, p) for k, p in f["values"].items()}
        fill = lambda t: re.sub(r"\{(\w+)\}", lambda m: str(vals[m.group(1)]), t)
        out.append({"id": f["id"], "text_en": fill(f["text_en"]), "scope": fill(f.get("scope", "")) or None,
                    "values": {k: {"path": p, "value": vals[k]} for k, p in f["values"].items()}})
    return out


def main():
    raw = SRC.read_bytes()
    src = json.loads(raw)
    try:
        facts = build(src, FACTS)
    except (KeyError, IndexError) as e:
        print("BUILD FAILED: path not in out_titco.json:", e)
        sys.exit(1)
    doc = {"provenance": {"id": "titco_facts", "kind": "computed",
                          "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                          "input": {"file": "data/sources/titco/out_titco.json",
                                    "sha256": hashlib.sha256(raw).hexdigest(), "n_total": src["n_total"]},
                          "citation": CITATION},
           "facts": facts}
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    for f in facts:
        print(f"  {f['id']:<34} {f['text_en']}")
    print("Wrote", OUT.relative_to(ROOT), f"({len(facts)} facts, n_total {src['n_total']})")
    print("BUILD OK")


if __name__ == "__main__":
    main()
