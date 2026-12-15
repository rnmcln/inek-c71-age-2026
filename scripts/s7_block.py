"""Table S7: replication across data years (principal-diagnosis cohort). Used by 07_supplement.py."""
import json, math

LAB = [("death", "In-hospital mortality"), ("home", "Discharge home"),
       ("nursing", "Transfer to a nursing home"), ("hospice", "Transfer to hospice care"),
       ("transfer", "Transfer to another hospital"),
       ("cm_diabetes", "Diabetes mellitus (coded)"), ("cm_renal", "Renal failure or CKD (coded)"),
       ("cm_dementia", "Dementia (coded)"), ("cm_heartfailure", "Heart failure (coded)"),
       ("cm_cerebrovascular", "Cerebrovascular disease (coded)")]


def _pct(Y, k, band):
    o = Y["outcomes"][k]; n = Y["n"][band]
    if [band, k] in Y["suppressed"]:
        return "<" + f"{math.ceil(1000 * 5 / n) / 10:.1f}"
    return f"{o['pct'][band]:.1f}"


def build_s7(para, table, path="derived_data/multiyear.json"):
    M = json.load(open(path)); ys = [str(y) for y in M["years"]]
    para("Table S7", bold=True, size=11, after=2)
    para("Replication across data years in the principal-diagnosis cohort (C71 as principal "
         "diagnosis, adults). All counts were extracted directly from the InEK DatenBrowser with one "
         "query per data year, age band, and outcome. The 2023 extraction reproduced every disposition "
         "count of the June 2025 extraction; all other cells were extracted in two independent passes, and "
         "disagreements were resolved by a third query. For each outcome, cells give the percentage in the youngest (18-29) and "
         "oldest (80 or older) bands and the odds ratio per decade of age from a grouped-binomial "
         "logistic trend model (95% CI). Discharge categories: death (discharge reason 07), home (01, "
         "02), nursing home (10), hospice (11), another hospital (06, 08). Comorbidities are episodes "
         "with at least one secondary diagnosis from the listed rubrics: diabetes E10-E14; renal N17-N19; "
         "dementia F00-F04, F05.0, F05.1, G30; heart failure I11.0, I50; cerebrovascular disease I61, "
         "I62, I63, I65, I69. Because they refer to the principal-diagnosis cohort, the comorbidity "
         "percentages are not directly comparable with Table S1, which uses the C71-coded population. "
         "A value shown as <x.x is below the display threshold (fewer than five episodes); such cells "
         "were counted as zero in the trend models.",
         size=10, after=6)
    hdr = ["Measure"] + [f"{y} data year" for y in ys]
    rows = [["Episodes, n"] + [f"{M['by_year'][y]['N']:,}" for y in ys]]
    rows.append(["Aged 65 or older, %"] + [
        f"{100 * sum(M['by_year'][y]['n'][b] for b in ['65-74', '75-79', '80+']) / M['by_year'][y]['N']:.1f}"
        for y in ys])
    rows.append(["Male, %"] + [f"{M['by_year'][y]['male_pct_all']:.1f}" for y in ys])
    for k, lab in LAB:
        if k not in M["by_year"][ys[0]]["outcomes"]:
            continue
        cells = [lab]
        for y in ys:
            Y = M["by_year"][y]; o = Y["outcomes"][k]
            orr = o["or_decade"]
            cells.append(f"{_pct(Y, k, '18-29')} to {_pct(Y, k, '80+')}; "
                         f"OR {orr[0]:.2f} ({orr[1]:.2f}-{orr[2]:.2f})")
        rows.append(cells)
    w = [2.1] + [1.75] * len(ys)
    table(hdr, rows, w, sum(w))
