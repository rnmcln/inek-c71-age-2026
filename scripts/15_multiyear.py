#!/usr/bin/env python3
"""Replication of the principal-diagnosis cohort results for the 2023, 2024 and 2025 data years.

Input: data/multiyear_extraction.csv, one row per DatenBrowser query
(data year x age band x outcome), produced by live extraction from the InEK DatenBrowser
(C71.0-C71.9 as principal diagnosis; age-group filter; discharge-reason filter):
  cohort   no discharge filter
  death    07
  home     01 + 02
  nursing  10
  hospice  11
  transfer 06 + 08
  comorbidity rows (k = cm_<name>) use a secondary-diagnosis filter (rubric lists below).
res = ok | zero (no cases) | few (below display threshold).
Output: derived_data/multiyear.json and multiyear_by_band.csv
"""
import csv, json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))

BANDS = ["18-29", "30-39", "40-49", "50-54", "55-59", "60-64", "65-74", "75-79", "80+"]
MID = [23.5, 34.5, 44.5, 52.0, 57.0, 62.0, 69.5, 77.0, 85.0]
OUTCOMES = ["death", "home", "nursing", "hospice", "transfer"]
COMORB = {"cm_diabetes": "Diabetes mellitus", "cm_renal": "Renal failure / chronic kidney disease",
          "cm_dementia": "Dementia", "cm_heartfailure": "Heart failure",
          "cm_cerebrovascular": "Cerebrovascular disease"}
Z = 1.959963984540054


def norm_p(z):
    return 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))


def wilson(k, n):
    p = k / n; d = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / d
    h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return c - h, c + h


def newcombe(k1, n1, k2, n2):
    l1, u1 = wilson(k1, n1); l2, u2 = wilson(k2, n2)
    d = k2 / n2 - k1 / n1
    return d, d - Z * math.sqrt(l2 * (1 - l2) / n2 + u1 * (1 - u1) / n1), \
        d + Z * math.sqrt(u2 * (1 - u2) / n2 + l1 * (1 - l1) / n1)


def ca(events, totals, scores):
    r = np.array(events, float); n = np.array(totals, float); x = np.array(scores, float)
    N = n.sum(); p = r.sum() / N
    T = np.sum(x * (r - n * p))
    v = p * (1 - p) * (np.sum(n * x * x) - np.sum(n * x) ** 2 / N)
    z = T / math.sqrt(v)
    return z, norm_p(z)


def logit_trend(events, totals, scores):
    e = np.array(events, float); n = np.array(totals, float); x = np.array(scores, float)
    b0 = b1 = 0.0
    for _ in range(200):
        p = 1 / (1 + np.exp(-(b0 + b1 * x))); w = n * p * (1 - p)
        g0 = np.sum(e - n * p); g1 = np.sum(x * (e - n * p))
        h00, h01, h11 = np.sum(w), np.sum(x * w), np.sum(x * x * w)
        det = h00 * h11 - h01 ** 2
        d0 = (h11 * g0 - h01 * g1) / det; d1 = (-h01 * g0 + h00 * g1) / det
        b0 += d0; b1 += d1
        if abs(d0) < 1e-12 and abs(d1) < 1e-12:
            break
    p = 1 / (1 + np.exp(-(b0 + b1 * x))); w = n * p * (1 - p)
    h00, h01, h11 = np.sum(w), np.sum(x * w), np.sum(x * x * w)
    se = math.sqrt(h00 / (h00 * h11 - h01 ** 2))
    return math.exp(10 * b1), math.exp(10 * (b1 - Z * se)), math.exp(10 * (b1 + Z * se))


def chi2(events, totals):
    e = np.array(events, float); n = np.array(totals, float)
    p = e.sum() / n.sum(); ex1 = n * p; ex0 = n * (1 - p)
    return float(np.sum((e - ex1) ** 2 / ex1) + np.sum(((n - e) - ex0) ** 2 / ex0))


rows = list(csv.DictReader(open("data/multiyear_extraction.csv")))
D = {}
for r in rows:
    D[(int(r["year"]), r["band"], r["k"])] = r
years = sorted({int(r["year"]) for r in rows})
out = {"years": years, "bands": BANDS, "by_year": {}}
flat = []
for y in years:
    n = [int(D[(y, b, "cohort")]["n"]) for b in BANDS]
    male = [round(float(D[(y, b, "cohort")]["male_pct"]) / 100 * nn) for b, nn in zip(BANDS, n)]
    # male count must be recoverable exactly from the 2-dp percentage
    for b, nn in zip(BANDS, n):
        pm = float(D[(y, b, "cohort")]["male_pct"]) / 100 * nn
        assert abs(pm - round(pm)) <= nn * 0.00005 + 1e-6, (y, b, pm)
    Y = {"n": dict(zip(BANDS, n)), "N": sum(n), "male": dict(zip(BANDS, male)),
         "suppressed": [], "outcomes": {}}
    for k in OUTCOMES + list(COMORB):
        if (y, BANDS[0], k) not in D:
            continue
        ev = []
        for b in BANDS:
            r = D[(y, b, k)]
            if r["res"] == "ok":
                ev.append(int(r["n"]))
            elif r["res"] == "zero":
                ev.append(0)
            else:                      # below display threshold: 1-4, treated as 0 and flagged
                ev.append(0); Y["suppressed"].append([b, k])
        z, p = ca(ev, n, MID)
        rd, rl, ru = newcombe(ev[0], n[0], ev[-1], n[-1])
        orr = logit_trend(ev, n, MID)
        Y["outcomes"][k] = {"events": dict(zip(BANDS, ev)), "total": sum(ev),
                            "pct": {b: 100 * e / nn for b, e, nn in zip(BANDS, ev, n)},
                            "pct_all": 100 * sum(ev) / sum(n),
                            "chi2": chi2(ev, n), "z_trend": z, "p_trend": p,
                            "rd_pp": [100 * rd, 100 * rl, 100 * ru], "or_decade": list(orr)}
        for b, e, nn in zip(BANDS, ev, n):
            flat.append([y, b, k, nn, e, round(100 * e / nn, 2)])
    zs, ps = ca(male, n, MID)
    Y["male_pct_all"] = 100 * sum(male) / sum(n); Y["male_p_trend"] = ps
    res = Y["N"] - sum(Y["outcomes"][k]["total"] for k in OUTCOMES)
    Y["other_residual"] = res
    out["by_year"][str(y)] = Y
json.dump(out, open("derived_data/multiyear.json", "w"), indent=2)
with open("derived_data/multiyear_by_band.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["year", "band", "outcome", "n_band", "events", "pct"]); w.writerows(flat)
for y in years:
    Y = out["by_year"][str(y)]
    print(y, "N", Y["N"], "male %.1f" % Y["male_pct_all"])
    for k, o in Y["outcomes"].items():
        print("  %-20s all %.1f%%  youngest %.1f  oldest %.1f  OR/decade %.2f (%.2f-%.2f)  p=%.2g" %
              (k, o["pct_all"], o["pct"]["18-29"], o["pct"]["80+"], *o["or_decade"], o["p_trend"]))
