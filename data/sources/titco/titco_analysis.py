"""Real-data analysis of the public TITCO-I trauma cohort (CC BY 4.0).

Data: Towards Improved Trauma Care Outcomes (TITCO) collaborators (2020).
The original anonymized TITCO cohort (v1.0.0). Zenodo. doi:10.5281/zenodo.7832819
Source file: https://github.com/titco/titco-I  (titco-I-full-dataset-v1.csv)

4 public university hospitals: JPNATC (Delhi), KEM (Mumbai), LTMGH/Sion (Mumbai),
SSKM (Kolkata), 2013-2015. Hospital IDs are randomised in the public file.

Usage:  python -I titco_analysis.py <path-to-full.csv> <out.json>
"""
import json
import sys

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

src, out = sys.argv[1], sys.argv[2]
df = pd.read_csv(src, na_values=["NA", ""], low_memory=False, encoding="latin-1")
R = {"n_total": int(len(df))}


def ts(d, t):
    return pd.to_datetime(df[d].astype(str) + " " + df[t].astype(str), errors="coerce")


df["t_inj"] = ts("doi", "toi")
df["t_arr"] = ts("doar", "toar")
df["t_adm"] = ts("doa", "toa")
df["inj_to_arr_h"] = (df["t_arr"] - df["t_inj"]).dt.total_seconds() / 3600
df["arr_to_adm_min"] = (df["t_adm"] - df["t_arr"]).dt.total_seconds() / 60
df.loc[(df["inj_to_arr_h"] < 0) | (df["inj_to_arr_h"] > 24 * 30), "inj_to_arr_h"] = np.nan
df.loc[(df["arr_to_adm_min"] < 0) | (df["arr_to_adm_min"] > 60 * 72), "arr_to_adm_min"] = np.nan

df["died01"] = (df["died"] == "Yes").astype(float)
df.loc[df["died"].isna(), "died01"] = np.nan
df["tran01"] = (df["tran"] == "Yes").astype(float)
df.loc[df["tran"].isna(), "tran01"] = np.nan
df["rti"] = df["moi"].astype(str).str.startswith("Road traffic")
df["rail"] = df["moi"] == "Railway injury"
df["amb"] = df["mot"] == "Ambulance"
df["iss_ge16"] = df["iss"] >= 16
df["age_n"] = pd.to_numeric(df["age"].astype(str).str.replace(">89", "90", regex=False), errors="coerce")


def q(s):
    s = s.dropna()
    if len(s) == 0:
        return None
    return {"n": int(len(s)), "median": round(float(s.median()), 2),
            "p25": round(float(s.quantile(.25)), 2), "p75": round(float(s.quantile(.75)), 2),
            "p90": round(float(s.quantile(.90)), 2)}


# 1. Per (anonymised) hospital profile
hos = {}
for h, g in df.groupby("hos"):
    hos[str(h)] = {
        "n": int(len(g)),
        "pct_transferred": round(100 * g["tran01"].mean(), 1),
        "pct_ambulance": round(100 * g["amb"].mean(), 1),
        "pct_railway_injury": round(100 * g["rail"].mean(), 1),
        "pct_rti": round(100 * g["rti"].mean(), 1),
        "mortality_pct": round(100 * g["died01"].mean(), 1),
        "inj_to_arr_h": q(g["inj_to_arr_h"]),
    }
R["per_hospital"] = hos

# 2. Pooled transfer + transport profile
R["pct_transferred"] = round(100 * df["tran01"].mean(), 1)
R["mode_of_transport_pct"] = {str(k): round(100 * v, 1) for k, v in
                              df["mot"].value_counts(normalize=True, dropna=False).items()}
R["mot_by_transfer_pct"] = {str(t): {str(k): round(100 * v, 1) for k, v in
                                     g["mot"].value_counts(normalize=True).items()}
                            for t, g in df.groupby("tran")}

# 3. Times by transfer status
R["inj_to_arr_h_by_transfer"] = {str(t): q(g["inj_to_arr_h"]) for t, g in df.groupby("tran")}
R["arr_to_adm_min_by_transfer"] = {str(t): q(g["arr_to_adm_min"]) for t, g in df.groupby("tran")}
R["pct_arrive_within_1h"] = {str(t): round(100 * (g["inj_to_arr_h"].dropna() <= 1).mean(), 1)
                             for t, g in df.groupby("tran")}

# 4. Mortality by transfer status, crude and within ISS bands
R["mortality_by_transfer_pct"] = {str(t): {"n": int(g["died01"].notna().sum()),
                                           "mortality": round(100 * g["died01"].mean(), 1),
                                           "median_iss": float(g["iss"].median())}
                                  for t, g in df.groupby("tran")}
df["iss_band"] = pd.cut(df["iss"], [-1, 8, 15, 24, 75], labels=["1-8", "9-15", "16-24", "25-75"])
R["mortality_by_iss_band_and_transfer_pct"] = {
    f"{b}|{t}": {"n": int(g["died01"].notna().sum()), "mortality": round(100 * g["died01"].mean(), 1)}
    for (b, t), g in df.groupby(["iss_band", "tran"], observed=True)}

# 5. Adjusted logistic regression
m = df[["died01", "tran01", "age_n", "sex", "iss", "sbp_1", "gcs_t_1", "hr_1", "hos", "rti",
        "inj_to_arr_h"]].copy()
for c in ["sbp_1", "gcs_t_1", "hr_1", "iss"]:
    m[c] = pd.to_numeric(m[c], errors="coerce")
m["hos"] = m["hos"].astype(str)
m["rti"] = m["rti"].astype(int)


def fit(formula, data, key):
    d = data.dropna(subset=[c for c in data.columns if c in formula])
    try:
        res = smf.logit(formula, data=d).fit(disp=0, maxiter=200)
        ci = res.conf_int()
        R[key] = {"n": int(res.nobs),
                  "terms": {k: {"OR": round(float(np.exp(res.params[k])), 3),
                                "CI95": [round(float(np.exp(ci.loc[k, 0])), 3),
                                         round(float(np.exp(ci.loc[k, 1])), 3)],
                                "p": float(res.pvalues[k])}
                            for k in res.params.index if k != "Intercept" and not k.startswith("C(hos)")}}
    except Exception as e:  # report, never hide
        R[key] = {"error": repr(e)}


base = "died01 ~ tran01 + age_n + C(sex) + iss + sbp_1 + gcs_t_1 + hr_1 + rti + C(hos)"
fit(base, m, "logit_transfer_adjusted")
m["delay_gt1h"] = (m["inj_to_arr_h"] > 1).astype(float)
m.loc[m["inj_to_arr_h"].isna(), "delay_gt1h"] = np.nan
fit(base + " + delay_gt1h", m, "logit_transfer_plus_delay_adjusted")
fit("died01 ~ tran01 + age_n + C(sex) + iss + sbp_1 + gcs_t_1 + hr_1 + rti + C(hos)",
    m[m["iss"] >= 16], "logit_transfer_adjusted_iss_ge16")

# 6. Arrival hour (are arrivals concentrated in peak traffic?)
hr = pd.to_datetime(df["toar"].astype(str), format="%H:%M", errors="coerce").dt.hour
R["arrival_hour_pct"] = {int(k): round(100 * v, 1) for k, v in hr.value_counts(normalize=True).sort_index().items()}

# 7. Per-hospital stratification (hospital IDs are anonymised; no hospital is named)
strat = {}
for h, g in df.groupby("hos"):
    s = {"inj_to_arr_h": {str(t): q(gg["inj_to_arr_h"]) for t, gg in g.groupby("tran")},
         "pct_within_1h": {str(t): round(100 * (gg["inj_to_arr_h"].dropna() <= 1).mean(), 1)
                           for t, gg in g.groupby("tran")},
         "mortality": {str(t): round(100 * gg["died01"].mean(), 1) for t, gg in g.groupby("tran")},
         "mortality_iss_ge16": {str(t): round(100 * gg.loc[gg["iss"] >= 16, "died01"].mean(), 1)
                                for t, gg in g.groupby("tran")},
         "median_iss": {str(t): float(gg["iss"].median()) for t, gg in g.groupby("tran")}}
    mh = m[m["hos"] == str(h)]
    key = f"_tmp_{h}"
    fit("died01 ~ tran01 + age_n + C(sex) + iss + sbp_1 + gcs_t_1 + hr_1 + rti", mh, key)
    s["adj_OR_transfer"] = R.pop(key).get("terms", {}).get("tran01")
    strat[str(h)] = s
R["per_hospital_stratified"] = strat

with open(out, "w", encoding="utf-8") as f:
    json.dump(R, f, indent=1, default=str)
print(json.dumps(R, indent=1, default=str))
