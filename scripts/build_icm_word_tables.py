#!/usr/bin/env python3
"""
Automated Springer / Intensive Care Medicine (ICM) Three-Line Word Table Builder
Reads single-source-of-truth CSVs from ICM_Submission_Final/Tables_CSV/ and generates:
1. Standalone Tables_Direction8_ICM.docx (Tables 1–4 with full footnotes)
2. Reusable table-DataFrames & docx table formatters for Main Manuscript, ESM (Tables S1–S8),
   and Chinese Translation so zero cell-level discrepancy can ever occur (Issue 12 resolved).
"""
import os
import json
import numpy as np
import pandas as pd
import docx
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from _paths import PROJECT_ROOT, RESULTS_DIR

SUB_ICM_DIR = PROJECT_ROOT / "ICM_Submission_Final"
os.makedirs(SUB_ICM_DIR, exist_ok=True)
TDIR = (SUB_ICM_DIR / "Tables_CSV") if (SUB_ICM_DIR / "Tables_CSV").exists() else RESULTS_DIR


def fmt_p(p):
    if pd.isna(p):
        return "—"
    p = float(p)
    if p < 0.001:
        return "<0.001"
    return f"{p:.3f}"


def fmt_s(v, dec=2):
    if pd.isna(v):
        return "—"
    v = float(v)
    if abs(v) < 0.5 * (10 ** (-dec)):
        return f"{0.0:.{dec}f}"
    return f"+{v:.{dec}f}" if v > 0 else f"−{abs(v):.{dec}f}"


def fmt_ci(est, lo, hi, dec=2):
    if pd.isna(est):
        return "—"
    return f"{fmt_s(est, dec)} ({fmt_s(lo, dec)} to {fmt_s(hi, dec)})"


def set_cell_borders(cell, top=None, bottom=None, left=None, right=None):
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = tcPr.first_child_found_in("w:tcBorders")
    if tcBorders is None:
        tcBorders = OxmlElement("w:tcBorders")
        tcPr.append(tcBorders)
    for edge, spec in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        tag = f"w:{edge}"
        element = tcBorders.find(qn(tag))
        if element is None:
            element = OxmlElement(tag)
            tcBorders.append(element)
        if spec is None:
            element.set(qn("w:val"), "nil")
        else:
            val, sz, color = spec
            element.set(qn("w:val"), val)
            element.set(qn("w:sz"), str(sz))
            element.set(qn("w:space"), "0")
            element.set(qn("w:color"), color)


def add_three_line_table(doc, title, headers, rows, footnote="", font_name="Times New Roman", font_size=8.5):
    p_title = doc.add_paragraph()
    p_title.paragraph_format.space_before = Pt(10)
    p_title.paragraph_format.space_after = Pt(4)
    r_t = p_title.add_run(title)
    r_t.bold = True
    r_t.font.name = font_name
    r_t.font.size = Pt(10.0)

    table = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    # Header row (top thick border 12, bottom medium border 6)
    hdr_cells = table.rows[0].cells
    for j, h_txt in enumerate(headers):
        c = hdr_cells[j]
        c.text = ""
        p = c.paragraphs[0]
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j <= 1 else WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(str(h_txt))
        run.bold = True
        run.font.name = font_name
        run.font.size = Pt(font_size)
        set_cell_borders(c, top=("single", 12, "1E293B"), bottom=("single", 6, "1E293B"))

    # Body rows (bottom thick border 12 on last row)
    n_r = len(rows)
    for i, row_vals in enumerate(rows):
        rcells = table.rows[i + 1].cells
        is_last = (i == n_r - 1)
        b_spec = ("single", 12, "1E293B") if is_last else None
        for j, val in enumerate(row_vals):
            c = rcells[j]
            c.text = ""
            p = c.paragraphs[0]
            p.paragraph_format.space_before = Pt(1.5)
            p.paragraph_format.space_after = Pt(1.5)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j <= 1 else WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(str(val))
            run.font.name = font_name
            run.font.size = Pt(font_size)
            set_cell_borders(c, top=None, bottom=b_spec)

    if footnote:
        p_fn = doc.add_paragraph()
        p_fn.paragraph_format.space_before = Pt(3)
        p_fn.paragraph_format.space_after = Pt(8)
        r_fn = p_fn.add_run(footnote)
        r_fn.font.name = font_name
        r_fn.font.size = Pt(8.0)
        r_fn.font.color.rgb = RGBColor(0x33, 0x41, 0x55)

    return table


def load_formatted_main_tables():
    t1 = pd.read_csv(TDIR / "Table1_FourDB_Baseline.csv")
    t2 = pd.read_csv(TDIR / "Table2_Phase1_Resuscitation_TTE.csv")
    t3 = pd.read_csv(TDIR / "Table3_Phase2_Causal_Mediation.csv")
    t4 = pd.read_csv(TDIR / "Table4_Mediation_Subgroups.csv")
    with open(TDIR / "master_icm_summary.json") as f:
        msum = json.load(f)

    # ---- TABLE 1 (Transposed Characteristic x 4 Databases for ICM readability!) ----
    dbs = ["MIMIC-IV", "eICU-CRD", "SICdb", "NWICU"]
    dmap = {r["Database"]: r for _, r in t1.iterrows()}
    tot_n = int(t1["Patients"].sum())
    t1_headers = [
        "Characteristic",
        f"MIMIC-IV v3.1\n(n = {int(dmap['MIMIC-IV']['Patients']):,})",
        f"eICU-CRD v2.0\n(n = {int(dmap['eICU-CRD']['Patients']):,})",
        f"SICdb v1.0.8\n(n = {int(dmap['SICdb']['Patients']):,})",
        f"NWICU v0.1.0 EMAR\n(n = {int(dmap['NWICU']['Patients']):,})",
    ]
    t1_rows = [
        ["Age, median (IQR), years"] + [dmap[d]["Age_Median_IQR"] for d in dbs],
        ["Male sex, %"] + [f"{dmap[d]['Male_pct']:.1f}" for d in dbs],
        ["ICU length of stay ≥24 h, %"] + [f"{dmap[d]['LOS_ge_24h_pct']:.1f}" for d in dbs],
        ["Sepsis or septic shock, %"] + [f"{dmap[d]['Sepsis_pct']:.1f}" for d in dbs],
        ["Cirrhosis or liver failure, %"] + [f"{dmap[d]['Cirrhosis_pct']:.1f}" for d in dbs],
        ["Chronic kidney disease (non-ESRD), %"] + [f"{dmap[d]['CKD_pct']:.1f}" for d in dbs],
        ["Congestive heart failure, %"] + [f"{dmap[d]['CHF_pct']:.1f}" for d in dbs],
        ["Baseline reference creatinine, median (IQR), mg/dL"] + [dmap[d]["Cr_Ref_Median_IQR"] for d in dbs],
        ["Pre-treatment serum albumin, mean ± SD, g/dL"] + [dmap[d]["Albumin_Base_Mean_SD"] for d in dbs],
        ["Serum albumin measured pre-treatment, %"] + [f"{dmap[d]['Albumin_Measured_pct']:.1f}" for d in dbs],
        ["Hypoalbuminemia (<3.0 g/dL among measured), %"] + [f"{dmap[d]['Hypoalb_lt3_pct']:.1f}" for d in dbs],
        ["Early vasopressor support (0–24 h), %"] + [f"{dmap[d]['Vaso_0_24_pct']:.1f}" for d in dbs],
        ["Early mechanical ventilation (0–24 h), %"] + [f"{dmap[d]['MV_0_24_pct']:.1f}" for d in dbs],
        ["Phase 1 eligible resuscitation patients, n"] + [f"{int(dmap[d]['Phase1_Eligible_n']):,}" for d in dbs],
        ["  Hyperoncotic (20%/25%) albumin initiators, n"] + [f"{int(dmap[d]['Phase1_Hyper_n']):,}" for d in dbs],
        ["  Iso-oncotic (4%/5%) albumin initiators, n"] + [f"{int(dmap[d]['Phase1_Iso_n']):,}" for d in dbs],
        ["  Isotonic crystalloid active comparators, n"] + [f"{int(dmap[d]['Phase1_Cryst_n']):,}" for d in dbs],
        ["Phase 2 eligible loop-diuretic trials (unique patients), n"] + [
            f"{int(dmap[d]['Phase2_SeqTTE_Trials']):,} ({int(dmap[d]['Phase2_Unique_Patients']):,})" for d in dbs
        ],
        ["  20%/25% albumin + loop diuretic co-administration, n"] + [f"{int(dmap[d]['Phase2_HyperCoAdmin_n']):,}" for d in dbs],
        ["  4%/5% albumin + loop diuretic co-administration, n"] + [f"{int(dmap[d]['Phase2_IsoCoAdmin_n']):,}" for d in dbs],
        ["ICU mortality, %"] + [f"{dmap[d]['Mort_ICU_pct']:.1f}" for d in dbs],
        ["In-hospital mortality (among known status), %"] + [f"{dmap[d]['Mort_Hosp_pct']:.1f}" for d in dbs],
        ["Inpatient 30-day mortality (harmonized across 4 DBs), %"] + [f"{dmap[d]['Mort_Inpat_30d_pct']:.1f}" for d in dbs],
        ["Registry-linked 30-day all-cause mortality, %"] + [
            f"{dmap[d]['Mort_Reg_30d_pct']:.1f}" if pd.notna(dmap[d]["Mort_Reg_30d_pct"]) else "Not tracked post-discharge"
            for d in dbs
        ],
        ["Repeat post-baseline serum creatinine available, %"] + [f"{dmap[d]['Repeat_Cr_Avail_pct']:.1f}" for d in dbs],
        ["Incident new RRT within 30 days, %"] + [f"{dmap[d]['New_RRT_30d_pct']:.1f}" for d in dbs],
        ["Persistent renal dysfunction (final Cr ≥2× baseline), %"] + [f"{dmap[d]['Persistent_RD_30d_pct']:.1f}" for d in dbs],
        ["Peak KDIGO stage 2–3 doubling (peak Cr ≥2× baseline), %"] + [f"{dmap[d]['Peak_AKI_Stage23_30d_pct']:.1f}" for d in dbs],
        ["MAKE30 — SMART persistent definition, %"] + [f"{dmap[d]['MAKE30_SMART_pct']:.1f}" for d in dbs],
        ["MAKE30 — Peak-creatinine definition, %"] + [f"{dmap[d]['MAKE30_Peak_pct']:.1f}" for d in dbs],
    ]
    sic_miss = int(dmap["SICdb"]["Mort_Hosp_Missing_n"])
    eicu_miss = int(dmap["eICU-CRD"]["Mort_Hosp_Missing_n"])
    t1_title = f"Table 1 Baseline characteristics, target-trial exposures, harmonized mortality, and renal endpoints across four international ICU databases (N = {tot_n:,} adult first ICU admissions)"
    t1_fn = (
        f"Base cohorts include all adult (≥18 years) first ICU stays without pre-existing ESRD or pre-ICU RRT and with pre-treatment serum creatinine available, "
        f"without imposing a post-baseline ≥24-h length-of-stay restriction. In SICdb, ICU mortality reflects DischargeState=2215 whereas in-hospital mortality reflects "
        f"HospitalDischargeType=3130 (missing hospital discharge disposition in {sic_miss} SICdb and {eicu_miss} eICU-CRD stays). eICU-CRD tracks survival only until hospital discharge; "
        f"registry-linked 30-day all-cause mortality incorporates post-discharge death dates in MIMIC-IV, SICdb, and NWICU. SMART persistent MAKE30 comprises inpatient 30-day death, "
        f"incident new RRT, or final inpatient serum creatinine ≤30 days ≥200% of baseline reference creatinine."
    )

    # ---- TABLE 2: Phase 1 Early Resuscitation Target Trial ----
    t2_headers = [
        "Database", "Phase 1 Comparison (0–24 h)", "n (Trt / Ctrl)\n[ATO ESS]",
        "Inpatient 30d Mortality\nRD (95% CI), pp", "P value",
        "SMART Persistent MAKE30\nRD (95% CI), pp", "MAKE30 P",
        "New RRT / Persistent RD\nRD, pp", "Post-48h Net Balance\nDiff (95% CI), L"
    ]
    t2_rows_fmt = []
    comp_order = [
        ("Iso-oncotic (4%/5%) vs Crystalloid", "4%/5% Iso-oncotic vs Crystalloid"),
        ("Hyperoncotic (20%/25%) vs Crystalloid", "20%/25% Hyperoncotic vs Crystalloid"),
        ("Hyperoncotic (20%/25%) vs Iso-oncotic (4%/5%)", "20%/25% vs 4%/5% Albumin (Head-to-Head)"),
    ]
    for db in dbs:
        for c_raw, c_short in comp_order:
            sub = t2[(t2["Database"] == db) & (t2["Comparison"] == c_raw)]
            if len(sub) == 0:
                continue
            rm = sub[sub["Outcome"] == "Inpatient 30-Day Mortality"].iloc[0]
            rk = sub[sub["Outcome"] == "MAKE30 (SMART Persistent)"].iloc[0]
            rrt = sub[sub["Outcome"] == "New RRT (30d)"].iloc[0]
            prd = sub[sub["Outcome"] == "Persistent Renal Dysfunction (30d)"].iloc[0]
            rfb = sub[sub["Outcome"] == "Net Fluid Balance Post-48h (L)"]
            fb_str = fmt_ci(rfb.iloc[0]["Est_RD_or_Diff"], rfb.iloc[0]["CI_Lo"], rfb.iloc[0]["CI_Hi"]) if len(rfb) else "Not recorded (EMAR)"
            t2_rows_fmt.append([
                db,
                c_short,
                f"{int(rk['N_Trt']):,} / {int(rk['N_Ctrl']):,}\n[{rk['ESS_Trt']:.0f} / {rk['ESS_Ctrl']:.0f}]",
                fmt_ci(rm["Est_RD_or_Diff"], rm["CI_Lo"], rm["CI_Hi"]),
                fmt_p(rm["P_Value"]),
                fmt_ci(rk["Est_RD_or_Diff"], rk["CI_Lo"], rk["CI_Hi"]),
                fmt_p(rk["P_Value"]),
                f"{fmt_s(rrt['Est_RD_or_Diff'])} / {fmt_s(prd['Est_RD_or_Diff'])}",
                fb_str,
            ])
    tot_p1 = int(t1["Phase1_Eligible_n"].sum())
    t2_title = f"Table 2 Phase 1 early resuscitation active-comparator new-user target trial (N = {tot_p1:,}): overlap-weighted (ATO) mortality, SMART persistent MAKE30, individual renal components, and fluid-balance contrasts"
    t2_fn = (
        "Estimates represent overlap-weighted (average treatment effect in the overlap population, ATO) risk differences in percentage points (pp) or mean differences in Liters (L), "
        "with 95% confidence intervals from 1,000 bootstrap replicates re-estimating propensity weights within each resample. Time Zero (T0) is exact initial albumin initiation in [0, 24 h) "
        "or prescription time-distribution–matched (PTDM) index time for documented isotonic crystalloid recipients (vasopressor-only stays without documented fluid excluded). All 14 covariates "
        "(including pre-T0 creatinine, albumin, lactate, vasopressors, mechanical ventilation, prior fluid intake, and exact T0) were measured strictly ≤T0 (all post-ATO |SMD| <0.005; "
        "stabilized IPTW, pure-concentration, and fixed 24-h landmark sensitivities in ESM Tables S2–S3)."
    )

    # ---- TABLE 3: Phase 2 Causal Interventional Mediation (Complete with CIs & ALL SICdb rows!) ----
    t3_headers = [
        "Cohort / Design", "Mediator", "Outcome", "Trials (Co-Admin)\n[Patients]",
        "Mediator Shift\nΔM (95% CI)", "Total Effect, TE\n(95% CI), pp", "TE P",
        "Balance-Mediated IIE\n(95% CI), pp", "IIE P",
        "Unmediated Direct IDE\n(95% CI), pp", "IDE P"
    ]
    t3_rows_fmt = []
    for _, r in t3.iterrows():
        u_unit = " pp" if "%" in r["Mediator"] else " L"
        dm_str = f"{fmt_s(r['Delta_M'])}{u_unit} ({fmt_s(r['Delta_M_Lo'])} to {fmt_s(r['Delta_M_Hi'])})"
        t3_rows_fmt.append([
            r["Cohort"],
            r["Mediator"],
            r["Outcome"],
            f"{int(r['N_trials']):,} ({int(r['N_coadmin']):,})\n[{int(r['N_patients']):,}]",
            dm_str,
            fmt_ci(r["TE_pp"], r["TE_Lo"], r["TE_Hi"]),
            fmt_p(r["TE_P"]),
            fmt_ci(r["IIE_pp"], r["IIE_Lo"], r["IIE_Hi"]),
            fmt_p(r["IIE_P"]),
            fmt_ci(r["IDE_pp"], r["IDE_Lo"], r["IDE_Hi"]),
            fmt_p(r["IDE_P"]),
        ])
    het_te = msum["heterogeneity_phase2_make30"]["TE"]
    het_ide = msum["heterogeneity_phase2_make30"]["IDE"]
    t3_title = "Table 3 Phase 2 event-anchored sequential de-resuscitation target trial and longitudinal interventional G-formula causal mediation decomposition"
    t3_fn = (
        f"Active exposure (A = 1) is concomitant 20%/25% hyperoncotic albumin within [t_diu − 4 h, T1 = t_diu + 2 h] of loop diuretic initiation compared with loop diuretic alone (A = 0; "
        f"4%/5% iso-oncotic co-administration excluded from primary contrast and evaluated head-to-head in ESM Table S5). All 17 pre-diuretic confounders (including pre-diuretic 12-h urine output "
        f"and pre-diuretic creatinine) were measured strictly ≤t_diu; 95% CIs and P values derive from 1,000 patient-level cluster bootstrap replicates. Strict non-overlapping AGReMA landmark analyses "
        f"restrict to patients alive and free of RRT or creatinine doubling throughout the [T1, T2] mediator window and ascertain incident outcomes strictly after T2. "
        f"Between-database SMART MAKE30 heterogeneity across MIMIC-IV, eICU-CRD, and SICdb: TE Q = {het_te['Q']:.2f} (P = {het_te['P_het']:.3f}, I² = {het_te['I2_pct']:.1f}%); "
        f"IDE Q = {het_ide['Q']:.2f} (P = {het_ide['P_het']:.3f}, I² = {het_ide['I2_pct']:.1f}%). Per AGReMA guidance, unstable proportion-mediated ratios are not reported for near-null or opposing-sign decompositions."
    )

    # ---- TABLE 4: Subgroup Heterogeneity with Formal P_interaction & BH-FDR q ----
    t4_headers = [
        "Endpoint / Clinical Subgroup", "Trials (Co-Admin)", "Δ48h Net Balance\n(95% CI), L",
        "Total Effect, TE\n(95% CI), pp", "TE P",
        "Balance-Mediated IIE\n(95% CI), pp",
        "Unmediated Direct IDE\n(95% CI), pp", "IDE P",
        "P_interaction\n(BH-FDR q)"
    ]
    t4_rows_fmt = []
    for _, r in t4.iterrows():
        ep_short = "SMART MAKE30" if "MAKE30" in r["Outcome"] else "Inpatient 30d Death"
        pint_s = f"{r['P_Interaction']:.3f} ({r['FDR_q_Interaction']:.3f})" if pd.notna(r["P_Interaction"]) else "—"
        t4_rows_fmt.append([
            f"{ep_short} | {r['Subgroup']}",
            f"{int(r['N_trials']):,} ({int(r['N_coadmin']):,})",
            fmt_ci(r["Delta_M"], r["Delta_M_Lo"], r["Delta_M_Hi"]),
            fmt_ci(r["TE_pp"], r["TE_Lo"], r["TE_Hi"]),
            fmt_p(r["TE_P"]),
            fmt_ci(r["IIE_pp"], r["IIE_Lo"], r["IIE_Hi"]),
            fmt_ci(r["IDE_pp"], r["IDE_Lo"], r["IDE_Hi"]),
            fmt_p(r["IDE_P"]),
            pint_s,
        ])
    t4_title = "Table 4 Pre-specified subgroup causal mediation heterogeneity with formal interaction testing and Benjamini–Hochberg false discovery rate adjustment (Pooled 3-Database Phase 2 Cohort)"
    t4_fn = (
        "All estimates derive from 1,000-replicate patient-level cluster bootstrap interventional G-formula models in the pooled 3-database Phase 2 cohort. "
        "P_interaction tests homogeneity of treatment effects across mutually exclusive strata within each pre-specified subgroup family; BH-FDR q values adjust for multiplicity across the five subgroup families per endpoint."
    )

    return [
        (t1_title, t1_headers, t1_rows, t1_fn),
        (t2_title, t2_headers, t2_rows_fmt, t2_fn),
        (t3_title, t3_headers, t3_rows_fmt, t3_fn),
        (t4_title, t4_headers, t4_rows_fmt, t4_fn),
    ]


def main():
    doc = docx.Document()
    for section in doc.sections:
        section.left_margin = Inches(0.55)
        section.right_margin = Inches(0.55)
        section.top_margin = Inches(0.6)
        section.bottom_margin = Inches(0.6)

    p0 = doc.add_paragraph()
    r0 = p0.add_run("Main Tables (Tables 1–4) — Intensive Care Medicine Submission")
    r0.bold = True
    r0.font.name = "Times New Roman"
    r0.font.size = Pt(12)

    for title, headers, rows, fn in load_formatted_main_tables():
        add_three_line_table(doc, title, headers, rows, footnote=fn, font_size=8.0)

    out_p = SUB_ICM_DIR / "Tables_Direction8_ICM.docx"
    doc.save(out_p)
    print(f"Saved standalone ICM tables: {out_p}", flush=True)


if __name__ == "__main__":
    main()
