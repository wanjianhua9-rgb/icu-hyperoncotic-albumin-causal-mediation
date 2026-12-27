#!/usr/bin/env python3
"""
ICM (Intensive Care Medicine / Springer Nature) Unified Publication-Grade Figure Suite
Generates 5 Main Figures (Fig 1–5) and 3 Electronic Supplementary Material Figures (Fig S1–S3)
from the single-source-of-truth CSV/JSON results in ICM_Submission_Final/Tables_CSV/.

Every panel matches in-text citations and Figure Legends 1-to-1 (Issues 7 & 12 resolved).
"""
import os
import json
import shutil
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from _paths import PROJECT_ROOT, FIGURES_DIR, RESULTS_DIR

SUB_ICM_DIR = PROJECT_ROOT / "ICM_Submission_Final"
TDIR = (SUB_ICM_DIR / "Tables_CSV") if (SUB_ICM_DIR / "Tables_CSV").exists() else RESULTS_DIR
FDIR = SUB_ICM_DIR / "Figures"
os.makedirs(FDIR, exist_ok=True)
os.makedirs(FIGURES_DIR, exist_ok=True)

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "mathtext.fontset": "dejavusans",
    "axes.edgecolor": "#1E293B",
    "axes.linewidth": 1.05,
    "xtick.color": "#0F172A",
    "ytick.color": "#0F172A",
    "text.color": "#0F172A",
    "axes.titlesize": 11.2,
    "axes.titleweight": "bold",
    "axes.labelsize": 10.2,
    "axes.labelweight": "bold",
    "xtick.labelsize": 9.3,
    "ytick.labelsize": 9.3,
    "legend.fontsize": 8.6,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})

# ICM / Springer clinical blue-centric palette with accessible contrast accents
NAVY = "#0F2C59"
BLUE = "#1D4ED8"
SKY = "#0284C7"
TEAL = "#0F766E"
CRIMSON = "#B91C1C"
AMBER = "#B45309"
SLATE = "#475569"
BG_BLUE = "#EFF6FF"
BG_SKY = "#F0F9FF"
BG_TEAL = "#F0FDFA"
BG_RED = "#FEF2F2"
BG_GRAY = "#F8FAFC"


def save_icm_fig(fig, stem):
    pdf_p = FDIR / f"{stem}.pdf"
    png_p = FDIR / f"{stem}.png"
    fig.savefig(pdf_p, dpi=350, bbox_inches="tight", facecolor="white")
    fig.savefig(png_p, dpi=350, bbox_inches="tight", facecolor="white")
    shutil.copy2(pdf_p, FIGURES_DIR / f"{stem}.pdf")
    shutil.copy2(png_p, FIGURES_DIR / f"{stem}.png")
    plt.close(fig)
    print(f"  [Saved] {stem}.pdf & .png", flush=True)


def fmt_p_short(p):
    if pd.isna(p):
        return ""
    p = float(p)
    if p < 0.001:
        return "P<0.001"
    return f"P={p:.3f}"


def main():
    print("=== GENERATING ICM UNIFIED FIGURE SUITE (FIG 1–5 & FIG S1–S3) ===", flush=True)
    t1 = pd.read_csv(TDIR / "Table1_FourDB_Baseline.csv")
    t2 = pd.read_csv(TDIR / "Table2_Phase1_Resuscitation_TTE.csv")
    t3 = pd.read_csv(TDIR / "Table3_Phase2_Causal_Mediation.csv")
    t4 = pd.read_csv(TDIR / "Table4_Mediation_Subgroups.csv")
    ts2 = pd.read_csv(TDIR / "TableS2_Phase1_Sensitivity_Suite.csv")
    ts3 = pd.read_csv(TDIR / "TableS3_Phase1_PerDB_Balance_and_ESS.csv")
    ts4 = pd.read_csv(TDIR / "TableS4_Phase2_Components_and_Sensitivities.csv")
    ts5 = pd.read_csv(TDIR / "TableS5_HeadToHead_and_NWICU_EMAR.csv")
    ts6 = pd.read_csv(TDIR / "TableS6_Guardrails_and_IV_Triangulation.csv")
    ts7 = pd.read_csv(TDIR / "TableS7_Phase2_Covariate_Balance.csv")
    ts8 = pd.read_csv(TDIR / "TableS8_IV_Instrument_Balance_Diagnostics.csv")
    with open(TDIR / "master_icm_summary.json") as f:
        msum = json.load(f)
    strobe = msum["strobe"]

    # ==========================================================================
    # FIGURE 1: STROBE Four-Database Flow (a) & Non-Overlapping Temporal DAG (b)
    # ==========================================================================
    fig, axes = plt.subplots(2, 1, figsize=(14.2, 9.6), gridspec_kw={"height_ratios": [1.32, 0.92]})
    plt.subplots_adjust(hspace=0.12)

    def draw_box(ax, x, y, w, h, title, body, fc="#FFFFFF", ec=NAVY, tc=NAVY, tfs=9.8, bfs=8.6, lw=1.4):
        p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.0",
                           facecolor=fc, edgecolor=ec, linewidth=lw)
        ax.add_patch(p)
        ax.text(x + w / 2, y + h - 2.0, title, ha="center", va="top", fontsize=tfs, fontweight="bold", color=tc)
        ax.text(x + w / 2, y + (h - 3.2) / 2, body, ha="center", va="center", fontsize=bfs, color="#0F172A", linespacing=1.28)

    def draw_arr(ax, x1, y1, x2, y2, col=NAVY, lw=1.5):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>,head_width=0.32,head_length=0.5", color=col, lw=lw))

    # Panel a: STROBE Screening & Two-Phase Target Trial Selection
    ax = axes[0]
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")
    ax.text(0.5, 98.5, "a  Four-Database STROBE Screening and Two-Phase Target Trial Selection",
            ha="left", va="top", fontsize=11.8, fontweight="bold", color=NAVY)

    db_order = ["MIMIC-IV", "eICU-CRD", "SICdb", "NWICU"]
    xs = [1.5, 26.2, 50.9, 75.6]
    cols_db = [NAVY, BLUE, SKY, TEAL]
    bgs_db = [BG_BLUE, BG_SKY, BG_BLUE, BG_TEAL]

    tot_base = int(t1["Patients"].sum())
    tot_p1 = int(t1["Phase1_Eligible_n"].sum())
    tot_p1_hy = int(t1["Phase1_Hyper_n"].sum())
    tot_p1_iso = int(t1["Phase1_Iso_n"].sum())
    tot_p1_cr = int(t1["Phase1_Cryst_n"].sum())

    for x0, dbk, col, bg in zip(xs, db_order, cols_db, bgs_db):
        st = strobe[dbk]
        r1 = t1[t1["Database"] == dbk].iloc[0]
        b_txt = (
            f"Raw ICU stays: {st['raw_icu_stays']:,}\n"
            f"Adult first stays: {st['adult_first_stays']:,}\n"
            f"Excl. ESRD/prior RRT: {st['excl_esrd'] + st['excl_pre_icu_rrt']:,} | No Cr: {st['excl_no_baseline_cr']:,}\n"
            f"Base Cohort: n = {int(r1['Patients']):,}\n"
            f"Phase 1: {int(r1['Phase1_Eligible_n']):,} ({int(r1['Phase1_Hyper_n']):,} Hyper / {int(r1['Phase1_Iso_n']):,} Iso)\n"
            f"Phase 2: {int(r1['Phase2_SeqTTE_Trials']):,} trials ({int(r1['Phase2_HyperCoAdmin_n']):,} Hyper+Diu)"
        )
        draw_box(ax, x0, 56.0, 22.8, 36.5, f"{dbk}", b_txt, fc=bg, ec=col, tc=col, tfs=10.1, bfs=8.3)
        ax.plot([x0 + 11.4, x0 + 11.4], [56.0, 49.0], color=NAVY, lw=1.4)

    ax.plot([12.9, 87.0], [49.0, 49.0], color=NAVY, lw=1.4)
    draw_arr(ax, 26.0, 49.0, 26.0, 42.5, NAVY)
    draw_arr(ax, 74.0, 49.0, 74.0, 42.5, TEAL)

    p1_ex_vo = sum(strobe[d]["p1_excl_vaso_only_no_fluid"] for d in db_order)
    p1_ex_nf = sum(strobe[d]["p1_excl_no_resusc_fluid_0_24"] for d in db_order)
    p1_ex_ev = sum(strobe[d]["p1_excl_prior_event_at_t0"] + strobe[d]["p1_excl_no_pre_t0_cr"] for d in db_order)

    draw_box(
        ax, 1.5, 4.0, 47.0, 38.0,
        f"Phase 1: Early Resuscitation Active-Comparator TTE (N = {tot_p1:,})",
        f"From {tot_base:,} base stays: excluded no IV resuscitation fluid ({p1_ex_nf:,}),\n"
        f"vasopressor-only without fluid ({p1_ex_vo:,}), or event/missing Cr ≤ T0 ({p1_ex_ev:,}).\n"
        f"• Hyperoncotic 20%/25% Albumin Initiators: n = {tot_p1_hy:,}\n"
        f"• Iso-oncotic 4%/5% Albumin Initiators: n = {tot_p1_iso:,}\n"
        f"• Isotonic Crystalloid Active Comparators (PTDM-aligned T0): n = {tot_p1_cr:,}\n"
        f"Primary: Overlap Weighting (ATO) | Sensitivities: IPTW, Pure-Conc, 24h-Landmark",
        fc=BG_BLUE, ec=NAVY, tc=NAVY, tfs=9.7, bfs=8.4
    )

    p2_3db_trials = sum(int(t1[t1["Database"] == d]["Phase2_SeqTTE_Trials"].iloc[0]) for d in ["MIMIC-IV", "eICU-CRD", "SICdb"])
    p2_3db_iso = sum(int(t1[t1["Database"] == d]["Phase2_IsoCoAdmin_n"].iloc[0]) for d in ["MIMIC-IV", "eICU-CRD", "SICdb"])
    p2_3db_prim = p2_3db_trials - p2_3db_iso
    p2_nw_trials = int(t1[t1["Database"] == "NWICU"]["Phase2_SeqTTE_Trials"].iloc[0])
    p2_nw_iso = int(t1[t1["Database"] == "NWICU"]["Phase2_IsoCoAdmin_n"].iloc[0])
    p2_nw_prim = p2_nw_trials - p2_nw_iso

    draw_box(
        ax, 51.5, 4.0, 47.0, 38.0,
        f"Phase 2: Event-Anchored De-Resuscitation TTE & Mediation",
        f"3 Fluid-Balance DBs: {p2_3db_trials:,} eligible loop-diuretic trials at T0 = t_diu\n"
        f"• Primary Mediation (excl. {p2_3db_iso:,} 4%/5%+Diu): {p2_3db_prim:,} trials\n"
        f"• Head-to-Head 20%/25%+Diu vs 4%/5%+Diu: {int(ts5.iloc[0]['Analytic_Denominator_Trials']):,} trials\n"
        f"• Strict Non-Overlapping AGReMA Landmarks: 24h & 48h event-free cohorts\n"
        f"NWICU Bar-Coded EMAR: {p2_nw_trials:,} total trials → {p2_nw_prim:,} primary\n"
        f"(excl. {p2_nw_iso:,} 5%+Diu) & {int(ts5[ts5['Comparison'].str.contains('Head-to-Head')].iloc[0]['Analytic_Denominator_Trials']):,} head-to-head 25% vs 5% trials",
        fc=BG_TEAL, ec=TEAL, tc=TEAL, tfs=9.7, bfs=8.4
    )

    # Panel b: Strict Temporal Ordering & Causal Mediation Timeline (AGReMA)
    ax = axes[1]
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")
    ax.text(0.5, 96.5, "b  Strict Non-Overlapping Temporal Alignment Eliminating Immortal Time and Exposure–Mediator–Outcome Overlap",
            ha="left", va="top", fontsize=11.8, fontweight="bold", color=NAVY)

    # Timeline boxes from left to right
    draw_box(ax, 2.0, 30.0, 21.5, 50.0,
             "1. Pre-Diuretic Confounders (L)\nStrictly t ≤ t_diu",
             "• Pre-diuretic Cr, Alb, Lactate\n• Pre-12h Urine Output [t_diu−12h, t_diu]\n• Cumulative Balance [0, t_diu]\n• Vasopressor, MV, Sepsis, CKD, Cirrhosis\n• Alive, in ICU, RRT- & AKI-free at t_diu",
             fc=BG_GRAY, ec=SLATE, tc=SLATE, tfs=9.3, bfs=8.2)
    draw_arr(ax, 23.8, 55.0, 27.2, 55.0, NAVY, 1.8)

    draw_box(ax, 27.5, 30.0, 20.5, 50.0,
             "2. Concomitant Exposure (A)\n[t_diu − 4 h, T1 = t_diu + 2 h]",
             "• A = 1: 20%/25% Albumin priming\n  or co-infusion with loop diuretic\n• A = 0: Loop diuretic alone\n• Short +2 h anchor prevents rescue\n  albumin for post-diuretic oliguria",
             fc=BG_BLUE, ec=BLUE, tc=BLUE, tfs=9.3, bfs=8.2)
    draw_arr(ax, 48.3, 55.0, 51.7, 55.0, BLUE, 1.8)

    draw_box(ax, 52.0, 30.0, 21.5, 50.0,
             "3. Post-Exposure Mediator (M)\nStrictly (T1, T2]",
             "• Net Fluid Balance & Urine Output\n  in (T1, T1+24h] and (T1, T1+48h]\n• Truncated prior to any RRT/death\n• Strict AGReMA Landmark requires\n  zero RRT/AKI/death through T2",
             fc=BG_TEAL, ec=TEAL, tc=TEAL, tfs=9.3, bfs=8.2)
    draw_arr(ax, 73.8, 55.0, 77.2, 55.0, CRIMSON, 1.8)

    draw_box(ax, 77.5, 30.0, 20.5, 50.0,
             "4. Incident 30-Day Outcomes (Y)\nStrictly Post-Anchor ≤ Day 30",
             "• SMART Persistent MAKE30:\n  (1) Inpatient 30d death\n  (2) Incident new RRT\n  (3) Final Cr ≥ 200% baseline\n• Plus Peak-Cr MAKE30 & components",
             fc=BG_RED, ec=CRIMSON, tc=CRIMSON, tfs=9.3, bfs=8.2)

    # Direct IDE arrow arching below from Exposure A to Outcome Y
    ax.annotate("", xy=(87.5, 29.0), xytext=(37.5, 29.0),
                arrowprops=dict(arrowstyle="-|>,head_width=0.35,head_length=0.55",
                                connectionstyle="arc3,rad=0.14", color=CRIMSON, lw=1.8, linestyle="--"))
    ax.text(62.5, 8.0,
            "Fluid-Balance–Unmediated Direct Pathway ($\\mathrm{IDE} = E[Y(1, G_0)] - E[Y(0, G_0)]$): Captures non-balance pathways (oncotic/renal, unmeasured factors)",
            ha="center", va="center", fontsize=8.9, fontweight="bold", color=CRIMSON)

    save_icm_fig(fig, "Figure1_Cohort_and_Temporal_Architecture")

    # ==========================================================================
    # FIGURE 2: Phase 1 Early Resuscitation Target Trial (Overlap Weighting ATO)
    # Panels: a = Inpatient 30d Mortality, b = SMART Persistent MAKE30, c = ΔAlbumin & 48h Net Balance
    # ==========================================================================
    fig, axes = plt.subplots(1, 3, figsize=(16.2, 5.8), gridspec_kw={"width_ratios": [1.15, 1.15, 1.08]})
    plt.subplots_adjust(wspace=0.38)

    dbs = ["MIMIC-IV", "eICU-CRD", "SICdb", "NWICU"]
    y2 = np.arange(len(dbs))[::-1]
    comps = [
        ("Hyperoncotic (20%/25%) vs Crystalloid", CRIMSON, "D", 0.23, "20%/25% Albumin vs Crystalloid"),
        ("Hyperoncotic (20%/25%) vs Iso-oncotic (4%/5%)", BLUE, "s", 0.0, "20%/25% vs 4%/5% Albumin"),
        ("Iso-oncotic (4%/5%) vs Crystalloid", TEAL, "o", -0.23, "4%/5% Albumin vs Crystalloid"),
    ]

    for idx, (out_name, p_title) in enumerate([
        ("Inpatient 30-Day Mortality", "a  Phase 1 Inpatient 30-Day Mortality"),
        ("MAKE30 (SMART Persistent)", "b  Phase 1 SMART Persistent MAKE30"),
    ]):
        ax = axes[idx]
        ax.axvline(0, color=SLATE, linestyle="--", lw=1.1)
        sub_all = t2[t2["Outcome"] == out_name]
        lo_min = min(-10.0, float(sub_all["CI_Lo"].min()) - 3.0)
        hi_max = max(24.0, float(sub_all["Est_RD_or_Diff"].max()) + 14.0)
        lo_min = max(lo_min, -30.0)
        hi_max = min(hi_max, 46.0)
        for di, db in enumerate(dbs):
            y0 = y2[di]
            for cname, col, mk, dy, clbl in comps:
                sub = t2[(t2["Database"] == db) & (t2["Comparison"] == cname) & (t2["Outcome"] == out_name)]
                if len(sub) == 0:
                    continue
                r = sub.iloc[0]
                e = float(r["Est_RD_or_Diff"])
                lo = max(float(r["CI_Lo"]), lo_min + 0.8)
                hi = min(float(r["CI_Hi"]), hi_max - 7.5)
                ax.errorbar(e, y0 + dy, xerr=[[max(0, e - lo)], [max(0, hi - e)]],
                            fmt=mk, color=col, ecolor=col, elinewidth=1.7, capsize=3.0,
                            markersize=6.2, markeredgecolor="#0F172A", label=clbl if di == 0 else None)
                star = "*" if float(r["P_Value"]) < 0.05 else ""
                ax.text(hi + 0.5, y0 + dy, f"{e:+.1f}{star}", va="center", ha="left", fontsize=8.4, fontweight="bold", color=col)
        ax.set_yticks(y2); ax.set_yticklabels(dbs, fontweight="bold")
        ax.set_xlim(lo_min, hi_max); ax.set_ylim(-0.6, 3.7)
        ax.set_xlabel("Overlap-Weighted (ATO) Risk Difference (pp, 95% CI)")
        ax.set_title(p_title, loc="left", pad=10)
        ax.grid(axis="x", linestyle=":", alpha=0.45)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
        if idx == 0:
            ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.0)

    # Panel c: Intermediate Mechanisms (Δ Serum Albumin vs Post-T0 48h Net Fluid Balance)
    ax = axes[2]
    ax.axvline(0, color=SLATE, linestyle="--", lw=1.1)
    for di, db in enumerate(dbs):
        y0 = y2[di]
        ra = t2[(t2["Database"] == db) & (t2["Comparison"] == "Hyperoncotic (20%/25%) vs Crystalloid") & (t2["Outcome"] == "Delta Serum Albumin (g/dL)")]
        rf = t2[(t2["Database"] == db) & (t2["Comparison"] == "Hyperoncotic (20%/25%) vs Crystalloid") & (t2["Outcome"] == "Net Fluid Balance Post-48h (L)")]
        if len(ra):
            r = ra.iloc[0]
            e, lo, hi = float(r["Est_RD_or_Diff"]), float(r["CI_Lo"]), float(r["CI_Hi"])
            ax.errorbar(e, y0 + 0.16, xerr=[[max(0, e - lo)], [max(0, hi - e)]],
                        fmt="o", color=BLUE, ecolor=BLUE, elinewidth=1.8, capsize=3.2, markersize=6.5,
                        markeredgecolor="#0F172A", label="Δ Serum Albumin (g/dL)" if di == 0 else None)
            star = "*" if float(r["P_Value"]) < 0.05 else ""
            ax.text(hi + 0.08, y0 + 0.16, f"{e:+.2f} g/dL{star}", va="center", ha="left", fontsize=8.4, fontweight="bold", color=BLUE)
        if len(rf):
            r = rf.iloc[0]
            e, lo, hi = float(r["Est_RD_or_Diff"]), float(r["CI_Lo"]), float(r["CI_Hi"])
            ax.errorbar(e, y0 - 0.16, xerr=[[max(0, e - lo)], [max(0, hi - e)]],
                        fmt="s", color=AMBER, ecolor=AMBER, elinewidth=1.8, capsize=3.2, markersize=6.5,
                        markeredgecolor="#0F172A", label="Δ Post-48h Net Balance (L)" if di == 0 else None)
            star = "*" if float(r["P_Value"]) < 0.05 else ""
            ax.text(hi + 0.08, y0 - 0.16, f"{e:+.2f} L{star}", va="center", ha="left", fontsize=8.4, fontweight="bold", color=AMBER)
    ax.set_yticks(y2); ax.set_yticklabels(dbs, fontweight="bold")
    all_c_hi = t2[(t2["Comparison"] == "Hyperoncotic (20%/25%) vs Crystalloid") & (t2["Outcome"].isin(["Delta Serum Albumin (g/dL)", "Net Fluid Balance Post-48h (L)"]))]["CI_Hi"].max()
    all_c_lo = t2[(t2["Comparison"] == "Hyperoncotic (20%/25%) vs Crystalloid") & (t2["Outcome"].isin(["Delta Serum Albumin (g/dL)", "Net Fluid Balance Post-48h (L)"]))]["CI_Lo"].min()
    ax.set_xlim(min(-0.8, float(all_c_lo) - 0.4), max(2.8, float(all_c_hi) + 1.4))
    ax.set_ylim(-0.6, 3.7)
    ax.set_xlabel("20%/25% vs Crystalloid ATO Difference (95% CI)")
    ax.set_title("c  Phase 1 Biochemical & Fluid Balance Shifts", loc="left", pad=10)
    ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.0)
    ax.grid(axis="x", linestyle=":", alpha=0.45)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    save_icm_fig(fig, "Figure2_Phase1_Resuscitation_Concentration_TTE")

    # ==========================================================================
    # FIGURE 3: Phase 2 Interventional Causal Mediation & Component Audit
    # a = Pooled All-Trials vs Strict Non-Overlapping Landmarks
    # b = Per-Database SMART MAKE30 Decomposition + Heterogeneity (Q, I^2)
    # c = Individual MAKE30 Components (Death, New RRT, Persistent RD, Peak AKI)
    # ==========================================================================
    fig, axes = plt.subplots(1, 3, figsize=(16.5, 6.1), gridspec_kw={"width_ratios": [1.22, 1.10, 1.15]})
    plt.subplots_adjust(wspace=0.44)

    # Panel a
    ax = axes[0]
    ax.axvline(0, color=SLATE, linestyle="--", lw=1.1)
    pa_specs = [
        ("Pooled 3-DB (All Eligible Trials)", "MAKE30 (SMART Persistent)", "All Trials:\nSMART MAKE30"),
        ("Strict Non-Overlapping 24h-Mediator Landmark (3-DB)", "Incident Post-24h MAKE30 (SMART)", "Strict 24h Landmark:\nPost-24h MAKE30"),
        ("Strict Non-Overlapping 48h-Mediator Landmark (3-DB)", "Incident Post-48h MAKE30 (SMART)", "Strict 48h Landmark:\nPost-48h MAKE30"),
        ("Pooled 3-DB (All Eligible Trials)", "Inpatient 30-Day Mortality", "All Trials:\nInpatient 30d Death"),
        ("Strict Non-Overlapping 24h-Mediator Landmark (3-DB)", "Incident Post-24h Inpatient 30d Death", "Strict 24h Landmark:\nPost-24h 30d Death"),
    ]
    ya = np.arange(len(pa_specs))[::-1]
    max_hi_a, min_lo_a = 12.0, -4.0
    for idx_a, (coh_k, out_k, ylbl) in enumerate(pa_specs):
        sub = t3[(t3["Cohort"] == coh_k) & (t3["Outcome"] == out_k)]
        if len(sub) == 0:
            continue
        r = sub.iloc[0]
        y0 = ya[idx_a]
        for est, lo, hi, pv, col, mk, dy, lbl in [
            (r["TE_pp"], r["TE_Lo"], r["TE_Hi"], r["TE_P"], NAVY, "D", 0.22, "Total Effect (TE)"),
            (r["IIE_pp"], r["IIE_Lo"], r["IIE_Hi"], r["IIE_P"], AMBER, "o", 0.0, "Balance-Mediated (IIE)"),
            (r["IDE_pp"], r["IDE_Lo"], r["IDE_Hi"], r["IDE_P"], CRIMSON, "s", -0.22, "Balance-Unmediated (IDE)"),
        ]:
            max_hi_a = max(max_hi_a, float(hi) + 3.5)
            min_lo_a = min(min_lo_a, float(lo) - 1.0)
            ax.errorbar(est, y0 + dy, xerr=[[max(0, est - lo)], [max(0, hi - est)]],
                        fmt=mk, color=col, ecolor=col, elinewidth=1.7, capsize=2.8,
                        markersize=6.0, markeredgecolor="#0F172A", label=lbl if idx_a == 0 else None)
            star = "*" if float(pv) < 0.05 else ""
            ax.text(hi + 0.3, y0 + dy, f"{est:+.2f}{star}", va="center", ha="left", fontsize=8.1, fontweight="bold", color=col)
    ax.set_yticks(ya); ax.set_yticklabels([x[2] for x in pa_specs], fontsize=8.7, fontweight="bold")
    ax.set_xlim(min_lo_a, max_hi_a + 7.5); ax.set_ylim(-0.6, len(pa_specs) - 0.35)
    ax.set_xlabel("Risk Difference (pp, 95% CI; 1,000 Cluster Bootstraps)")
    ax.set_title("a  Pooled & Strict Non-Overlapping Mediation", loc="left", pad=10)
    ax.legend(loc="center right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=7.9)
    ax.grid(axis="x", linestyle=":", alpha=0.45)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    # Panel b: Cross-Database SMART MAKE30 Mediation + Heterogeneity
    ax = axes[1]
    ax.axvline(0, color=SLATE, linestyle="--", lw=1.1)
    db_med = ["MIMIC-IV", "eICU-CRD", "SICdb"]
    yb = np.arange(len(db_med))[::-1]
    max_hi_b, min_lo_b = 16.0, -6.0
    for di, db in enumerate(db_med):
        sub = t3[(t3["Cohort"] == db) & (t3["Outcome"] == "MAKE30 (SMART Persistent)")]
        if len(sub) == 0:
            continue
        r = sub.iloc[0]
        y0 = yb[di]
        for est, lo, hi, pv, col, mk, dy in [
            (r["TE_pp"], r["TE_Lo"], r["TE_Hi"], r["TE_P"], NAVY, "D", 0.22),
            (r["IIE_pp"], r["IIE_Lo"], r["IIE_Hi"], r["IIE_P"], AMBER, "o", 0.0),
            (r["IDE_pp"], r["IDE_Lo"], r["IDE_Hi"], r["IDE_P"], CRIMSON, "s", -0.22),
        ]:
            max_hi_b = max(max_hi_b, float(hi) + 4.8)
            min_lo_b = min(min_lo_b, float(lo) - 1.5)
            ax.errorbar(est, y0 + dy, xerr=[[max(0, est - lo)], [max(0, hi - est)]],
                        fmt=mk, color=col, ecolor=col, elinewidth=1.7, capsize=2.8,
                        markersize=6.0, markeredgecolor="#0F172A")
            star = "*" if float(pv) < 0.05 else ""
            ax.text(hi + 0.35, y0 + dy, f"{est:+.2f}{star}", va="center", ha="left", fontsize=8.2, fontweight="bold", color=col)
    het_te = msum["heterogeneity_phase2_make30"]["TE"]
    het_ide = msum["heterogeneity_phase2_make30"]["IDE"]
    ax.text(0.03, 0.04,
            f"Heterogeneity across 3 DBs:\nTE: I²={het_te['I2_pct']:.1f}% (P={het_te['P_het']:.2f})\nIDE: I²={het_ide['I2_pct']:.1f}% (P={het_ide['P_het']:.2f})",
            transform=ax.transAxes, fontsize=8.1, va="bottom", ha="left",
            bbox=dict(boxstyle="round,pad=0.35", facecolor=BG_GRAY, edgecolor="#CBD5E1"))
    ax.set_yticks(yb); ax.set_yticklabels(db_med, fontweight="bold")
    ax.set_xlim(min_lo_b, max_hi_b); ax.set_ylim(-0.65, 2.65)
    ax.set_xlabel("SMART MAKE30 Risk Difference (pp, 95% CI)")
    ax.set_title("b  Database-Specific MAKE30 Decomposition", loc="left", pad=10)
    ax.grid(axis="x", linestyle=":", alpha=0.45)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    # Panel c: Individual MAKE30 Components Decomposition
    ax = axes[2]
    ax.axvline(0, color=SLATE, linestyle="--", lw=1.1)
    comp_rows = ts4[ts4["Analysis"] == "Pooled 3-DB Component Mediation"].head(4).reset_index(drop=True)
    comp_lbls = [
        "Inpatient 30d\nMortality",
        "Incident New\nRRT (30d)",
        "Persistent Renal\nDysfunction (≥2×)",
        "Peak Creatinine\nDoubling (≥2×)"
    ]
    yc = np.arange(len(comp_rows))[::-1]
    max_hi_c, min_lo_c = 12.0, -3.5
    for ci_idx, (_, r) in enumerate(comp_rows.iterrows()):
        y0 = yc[ci_idx]
        for est, lo, hi, pv, col, mk, dy in [
            (r["TE_pp"], r["TE_Lo"], r["TE_Hi"], r["TE_P"], NAVY, "D", 0.20),
            (r["IIE_pp"], r["IIE_Lo"], r["IIE_Hi"], r["IIE_P"], AMBER, "o", 0.0),
            (r["IDE_pp"], r["IDE_Lo"], r["IDE_Hi"], r["IDE_P"], CRIMSON, "s", -0.20),
        ]:
            max_hi_c = max(max_hi_c, float(hi) + 3.5)
            min_lo_c = min(min_lo_c, float(lo) - 1.0)
            ax.errorbar(est, y0 + dy, xerr=[[max(0, est - lo)], [max(0, hi - est)]],
                        fmt=mk, color=col, ecolor=col, elinewidth=1.7, capsize=2.8,
                        markersize=6.0, markeredgecolor="#0F172A")
            star = "*" if float(pv) < 0.05 else ""
            ax.text(hi + 0.3, y0 + dy, f"{est:+.2f}{star}", va="center", ha="left", fontsize=8.1, fontweight="bold", color=col)
    ax.set_yticks(yc); ax.set_yticklabels(comp_lbls[:len(comp_rows)], fontsize=8.7, fontweight="bold")
    ax.set_xlim(min_lo_c, max_hi_c); ax.set_ylim(-0.6, len(comp_rows) - 0.35)
    ax.set_xlabel("Component Risk Difference (pp, 95% CI)")
    ax.set_title("c  Separate MAKE30 Component Decomposition", loc="left", pad=10)
    ax.grid(axis="x", linestyle=":", alpha=0.45)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    save_icm_fig(fig, "Figure3_Phase2_Causal_Mediation_Decomposition")

    # ==========================================================================
    # FIGURE 4: Subgroup Heterogeneity with Formal Interaction P & BH-FDR q
    # a = SMART Persistent MAKE30 | b = Inpatient 30-Day Mortality
    # ==========================================================================
    fig, axes = plt.subplots(1, 2, figsize=(16.0, 6.8), sharey=True)
    plt.subplots_adjust(wspace=0.14)

    t4_mk = t4[t4["Outcome"] == "MAKE30 (SMART Persistent)"].reset_index(drop=True)
    t4_mt = t4[t4["Outcome"] == "Inpatient 30-Day Mortality"].reset_index(drop=True)
    y4 = np.arange(len(t4_mk))[::-1]

    for p_idx, (df_sg, p_title) in enumerate([
        (t4_mk, "a  Subgroup SMART Persistent MAKE30 (TE & IDE, with Formal P_interaction / FDR q)"),
        (t4_mt, "b  Subgroup Inpatient 30-Day Mortality (TE & IDE, with Formal P_interaction / FDR q)"),
    ]):
        ax = axes[p_idx]
        ax.axvline(0, color=SLATE, linestyle="--", lw=1.1)
        lo_lim = min(-8.0, float(df_sg["TE_Lo"].min()) - 2.0)
        hi_lim = max(20.0, float(df_sg["TE_Hi"].max()) + 12.0)
        lo_lim = max(lo_lim, -22.0)
        hi_lim = min(hi_lim, 36.0)
        for i, (_, r) in enumerate(df_sg.iterrows()):
            yi = y4[i]
            e_te, lo_te, hi_te = float(r["TE_pp"]), max(float(r["TE_Lo"]), lo_lim + 0.5), min(float(r["TE_Hi"]), hi_lim - 9.5)
            e_id, lo_id, hi_id = float(r["IDE_pp"]), max(float(r["IDE_Lo"]), lo_lim + 0.5), min(float(r["IDE_Hi"]), hi_lim - 9.5)
            ax.errorbar(e_te, yi + 0.15, xerr=[[max(0, e_te - lo_te)], [max(0, hi_te - e_te)]],
                        fmt="D", color=NAVY, ecolor=NAVY, elinewidth=1.7, capsize=2.8, markersize=5.8,
                        markeredgecolor="#0F172A", label="Total Effect (TE)" if i == 0 else None)
            ax.errorbar(e_id, yi - 0.15, xerr=[[max(0, e_id - lo_id)], [max(0, hi_id - e_id)]],
                        fmt="s", color=CRIMSON, ecolor=CRIMSON, elinewidth=1.5, capsize=2.6, markersize=5.4,
                        markeredgecolor="#0F172A", label="Unmediated Direct Effect (IDE)" if i == 0 else None)
            star = "*" if float(r["TE_P"]) < 0.05 else ""
            pint_txt = ""
            if pd.notna(r["P_Interaction"]):
                pint_txt = f"  [P_int={r['P_Interaction']:.2f}, q={r['FDR_q_Interaction']:.2f}]"
            ax.text(hi_te + 0.35, yi + 0.05, f"{e_te:+.1f}{star}{pint_txt}", va="center", ha="left", fontsize=8.0, color=NAVY, fontweight="bold" if star else "normal")
        if p_idx == 0:
            ax.set_yticks(y4)
            ax.set_yticklabels(df_sg["Subgroup"], fontsize=9.0, fontweight="bold")
        ax.set_xlim(lo_lim, hi_lim); ax.set_ylim(-0.65, len(t4_mk) - 0.3)
        ax.set_xlabel("Risk Difference (pp, 95% CI)")
        ax.set_title(p_title, loc="left", pad=10)
        ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.1)
        ax.grid(axis="x", linestyle=":", alpha=0.45)
        ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    save_icm_fig(fig, "Figure4_Subgroup_Mediation_and_Interactions")

    # ==========================================================================
    # FIGURE 5: Head-to-Head Concentration & NWICU EMAR (a) + Pre-Diuretic KDIGO-0 Guardrails (b)
    # ==========================================================================
    fig, axes = plt.subplots(1, 2, figsize=(16.0, 6.0), gridspec_kw={"width_ratios": [1.08, 1.15]})
    plt.subplots_adjust(wspace=0.44)

    # Panel a: Head-to-Head 20%/25% vs 4%/5% + NWICU EMAR
    ax = axes[0]
    ax.axvline(0, color=SLATE, linestyle="--", lw=1.1)
    h2h_keep = []
    for coh_k, cmp_sub, out_k, lbl in [
        ("Pooled 3-DB", "Iso-oncotic", "MAKE30 (SMART Persistent)", "3-DB H2H (20/25% vs 4/5%)\nSMART MAKE30"),
        ("Pooled 3-DB", "Iso-oncotic", "Inpatient 30-Day Mortality", "3-DB H2H (20/25% vs 4/5%)\nInpatient 30d Death"),
        ("Pooled 3-DB", "Iso-oncotic", "Incident New RRT (30d)", "3-DB H2H (20/25% vs 4/5%)\nIncident New RRT"),
        ("NWICU", "Diuretic Alone", "MAKE30 (SMART Persistent)", "NWICU EMAR (25% vs Diu)\nSMART MAKE30"),
        ("NWICU", "Diuretic Alone", "Inpatient 30-Day Mortality", "NWICU EMAR (25% vs Diu)\nInpatient 30d Death"),
        ("NWICU", "Head-to-Head", "MAKE30 (SMART Persistent)", "NWICU H2H (25% vs 5%)\nSMART MAKE30"),
    ]:
        m = ts5[ts5["Cohort"].str.contains(coh_k, regex=False) & ts5["Comparison"].str.contains(cmp_sub, regex=False) & (ts5["Outcome"] == out_k)]
        if len(m):
            h2h_keep.append((lbl, m.iloc[0]))

    ya5 = np.arange(len(h2h_keep))[::-1]
    lo5a, hi5a = -12.0, 38.0
    for yi, (lbl, r) in zip(ya5, h2h_keep):
        e, lo, hi, pv = float(r["Est"]), float(r["CI_Lo"]), float(r["CI_Hi"]), float(r["P_Value"])
        lo5a = min(lo5a, lo - 2.0)
        hi5a = max(hi5a, hi + 8.0)
        col = CRIMSON if "MAKE30" in lbl or "RRT" in lbl else NAVY
        ax.errorbar(e, yi, xerr=[[max(0, e - lo)], [max(0, hi - e)]], fmt="D", color=col, ecolor=col,
                    elinewidth=1.8, capsize=3.2, markersize=6.4, markeredgecolor="#0F172A")
        star = "*" if pv < 0.05 else ""
        ax.text(hi + 0.5, yi, f"{e:+.1f} pp{star} (n={int(r['Analytic_Denominator_Trials']):,})",
                va="center", ha="left", fontsize=8.2, fontweight="bold", color=col)
    ax.set_yticks(ya5); ax.set_yticklabels([x[0] for x in h2h_keep], fontsize=8.7, fontweight="bold")
    ax.set_xlim(max(lo5a, -25.0), min(hi5a, 58.0)); ax.set_ylim(-0.6, len(h2h_keep) - 0.35)
    ax.set_xlabel("Overlap-Weighted (ATO) Risk Difference (pp, 95% CI)")
    ax.set_title("a  Head-to-Head (20%/25% vs 4%/5%) & NWICU EMAR", loc="left", pad=10)
    ax.grid(axis="x", linestyle=":", alpha=0.45)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    # Panel b: Strict Pre-Diuretic KDIGO-0 Non-Oliguric Guardrails
    ax = axes[1]
    ax.axvline(0, color=SLATE, linestyle="--", lw=1.1)
    gr = ts6[ts6["Analysis_Type"].str.startswith("Pre-Diuretic")].reset_index(drop=True)
    gr_mk = gr[gr["Outcome"] == "MAKE30 (SMART Persistent)"].reset_index(drop=True)
    gr_short = [
        "Pre-Diuretic KDIGO-0 &\nNon-Oliguric (12h UO ≥0.5 L)",
        "Strict Post-24h Landmark +\nPre-Diuretic KDIGO-0 Non-Oliguric",
        "Active De-Resuscitation\n(Vaso Off, No Bolus, Net >0 L)",
        "Severe Hypoalbuminemia (<2.5) +\nPre-Diuretic KDIGO-0",
        "Non-Cirrhotic +\nPre-Diuretic KDIGO-0 Non-Oliguric",
    ]
    yb5 = np.arange(len(gr_mk))[::-1]
    lo5b, hi5b = -5.0, 22.0
    for yi, (_, r) in zip(yb5, gr_mk.iterrows()):
        e, lo, hi, pv = float(r["TE_or_RD_pp"]), float(r["CI_Lo"]), float(r["CI_Hi"]), float(r["P_Value"])
        ide_e = float(r["IDE_pp"])
        lo5b = min(lo5b, lo - 1.5); hi5b = max(hi5b, hi + 7.5)
        ax.errorbar(e, yi + 0.14, xerr=[[max(0, e - lo)], [max(0, hi - e)]],
                    fmt="D", color=NAVY, ecolor=NAVY, elinewidth=1.8, capsize=3.2, markersize=6.4,
                    markeredgecolor="#0F172A", label="Total Effect (TE, MAKE30)" if yi == yb5[0] else None)
        ax.errorbar(ide_e, yi - 0.14, xerr=[[max(0, ide_e - float(r["IDE_Lo"]))], [max(0, float(r["IDE_Hi"]) - ide_e)]],
                    fmt="s", color=CRIMSON, ecolor=CRIMSON, elinewidth=1.6, capsize=2.8, markersize=5.8,
                    markeredgecolor="#0F172A", label="Unmediated Direct Effect (IDE)" if yi == yb5[0] else None)
        star = "*" if pv < 0.05 else ""
        ax.text(hi + 0.4, yi + 0.05, f"TE {e:+.1f}{star} / IDE {ide_e:+.1f} (n={int(r['N']):,})",
                va="center", ha="left", fontsize=8.1, fontweight="bold", color=NAVY)
    ax.set_yticks(yb5); ax.set_yticklabels(gr_short[:len(gr_mk)], fontsize=8.6, fontweight="bold")
    ax.set_xlim(max(lo5b, -15.0), min(hi5b, 38.0)); ax.set_ylim(-0.65, len(gr_mk) - 0.3)
    ax.set_xlabel("SMART MAKE30 Risk Difference (pp, 95% CI)")
    ax.set_title("b  Pre-Diuretic KDIGO-0 Non-Oliguric Reverse-Causality Guardrails", loc="left", pad=10)
    ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.0)
    ax.grid(axis="x", linestyle=":", alpha=0.45)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    save_icm_fig(fig, "Figure5_HeadToHead_NWICU_and_Guardrails")

    # ==========================================================================
    # ESM FIGURE S1: Phase 1 Per-Database Covariate Balance (ATO vs IPTW) & Sensitivity Suite
    # ==========================================================================
    fig, axes = plt.subplots(1, 2, figsize=(16.6, 6.0), gridspec_kw={"width_ratios": [1.0, 1.22]})
    plt.subplots_adjust(wspace=0.78)

    ax = axes[0]
    ts3_hc = ts3[ts3["Comparison"] == "Hyperoncotic (20%/25%) vs Crystalloid"].reset_index(drop=True)
    ys1 = np.arange(len(ts3_hc))[::-1]
    ax.axvline(0.10, color=CRIMSON, linestyle="--", lw=1.1, label="SMD = 0.10 threshold")
    ax.scatter(ts3_hc["Max_SMD_Unweighted"], ys1, color=CRIMSON, marker="s", s=70, label="Unweighted Max |SMD|", zorder=4)
    ax.scatter(ts3_hc["Max_SMD_IPTW"], ys1, color=AMBER, marker="^", s=75, label="Stabilized IPTW Max |SMD|", zorder=5)
    ax.scatter(ts3_hc["Max_SMD_ATO"], ys1, color=TEAL, marker="o", s=75, label="Overlap-Weighted (ATO) Max |SMD|", zorder=6)
    ax.set_yticks(ys1); ax.set_yticklabels([f"{r['Database']}\n(ESS_trt={r['ESS_Trt_ATO']:.0f})" for _, r in ts3_hc.iterrows()], fontweight="bold")
    ax.set_xlabel("Max |SMD| Across 14 Pre-T0 Covariates")
    ax.set_title("a  Phase 1 Per-Database Covariate Balance", loc="left", pad=10)
    ax.legend(loc="center right", bbox_to_anchor=(0.98, 0.56), frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.0)
    ax.grid(axis="x", linestyle=":", alpha=0.45)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    ax = axes[1]
    ax.axvline(0, color=SLATE, linestyle="--", lw=1.1)
    s_hc_mk = ts2[(ts2["Comparison"] == "Hyperoncotic (20%/25%) vs Crystalloid") & (ts2["Outcome"] == "MAKE30 (SMART Persistent)")].reset_index(drop=True)
    s_sub = s_hc_mk[s_hc_mk["Database"].isin(["MIMIC-IV", "eICU-CRD"])].reset_index(drop=True)
    short_mod = {
        "Stabilized IPTW (1st–99th pct truncated, ATE)": "Stabilized IPTW (ATE)",
        "Pure Single-Concentration (No 0–24h Switching)": "Pure Single-Conc (No Switch)",
        "Fixed 24-h Landmark TTE (T0 = 24 h, Outcomes >24 h)": "Fixed 24-h Landmark (T0=24h)",
        "Complete-Case Repeat Creatinine Available": "Complete Repeat Cr Available",
        "eICU Confirmed Bedside Infusion/Flowsheet Only": "Confirmed Infusion/Flowsheet",
    }
    ys1b = np.arange(len(s_sub))[::-1]
    for yi, (_, r) in zip(ys1b, s_sub.iterrows()):
        e, lo, hi = float(r["Est_pp"]), float(r["CI_Lo"]), float(r["CI_Hi"])
        col = NAVY if r["Database"] == "MIMIC-IV" else BLUE
        ax.errorbar(e, yi, xerr=[[max(0, e - lo)], [max(0, hi - e)]], fmt="o", color=col, ecolor=col,
                    elinewidth=1.6, capsize=2.8, markersize=5.8, markeredgecolor="#0F172A")
        ax.text(hi + 0.4, yi, f"{e:+.1f} pp", va="center", ha="left", fontsize=8.0, fontweight="bold", color=col)
    ax.set_yticks(ys1b)
    ax.set_yticklabels([f"{r['Database']} | {short_mod.get(r['Sensitivity_Model'], r['Sensitivity_Model'][:28])}" for _, r in s_sub.iterrows()], fontsize=8.3, fontweight="bold")
    ax.set_xlim(min(-5.0, float(s_sub["CI_Lo"].min()) - 2.0), float(s_sub["CI_Hi"].max()) + 6.5)
    ax.set_xlabel("SMART MAKE30 Risk Difference (pp, 95% CI)")
    ax.set_title("b  Phase 1 Estimator & Design Sensitivity Audit", loc="left", pad=10)
    ax.grid(axis="x", linestyle=":", alpha=0.45)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    save_icm_fig(fig, "FigureS1_Phase1_PerDB_Balance_and_Sensitivities")

    # ==========================================================================
    # ESM FIGURE S2: Phase 2 Pre-Diuretic Covariate Balance Love Plot
    # ==========================================================================
    fig, ax = plt.subplots(figsize=(10.5, 6.0))
    cov_pretty = {
        "vaso_lm": "Active Vasopressor at t_diu",
        "prior_net_L": "Prior Cumulative Net Fluid Balance [0, t_diu]",
        "mv_pre": "Mechanical Ventilation Prior to t_diu",
        "vaso_0_24": "Early Vasopressor Infusion (0–24 h)",
        "cirrhosis_liver": "Cirrhosis / Liver Failure",
        "alb_hyper_0_24": "Prior Resuscitation 20%/25% Albumin (<24 h)",
        "lac_pre": "Pre-Diuretic Lactate (≤ t_diu)",
        "alb_pre": "Pre-Diuretic Serum Albumin (≤ t_diu)",
        "pre12_uo_L": "Pre-Diuretic 12-h Urine Output [t_diu−12h, t_diu]",
        "sepsis": "Sepsis / Septic Shock",
        "ckd": "Chronic Kidney Disease",
        "chf": "Congestive Heart Failure",
        "cr_pre": "Pre-Diuretic Serum Creatinine (≤ t_diu)",
        "t_diu_h": "Exact Diuretic Initiation Time (t_diu)",
        "lm": "Sequential Interval Indicator (24–48 h vs 48–72 h)",
        "sex_male": "Male Sex",
        "age": "Age (years)",
    }
    ys2 = np.arange(len(ts7))[::-1]
    ax.axvline(0.10, color=CRIMSON, linestyle="--", lw=1.2, label="SMD = 0.10 threshold")
    ax.scatter(ts7["SMD_Unweighted"], ys2, color=CRIMSON, s=70, marker="s", label="Unweighted Pre-Diuretic |SMD|", zorder=4)
    ax.scatter(ts7["SMD_Overlap_Weighted"], ys2, color=TEAL, s=75, marker="o", label="Overlap-Weighted (ATO) |SMD|", zorder=5)
    ax.set_yticks(ys2)
    ax.set_yticklabels([cov_pretty.get(c, c) for c in ts7["Covariate"]], fontsize=9.2, fontweight="bold")
    ax.set_xlabel("Absolute Standardized Mean Difference (|SMD|)")
    ax.set_title("Phase 2 Pre-Diuretic Covariate Balance Before and After Overlap Weighting", loc="left", pad=10)
    ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.8)
    ax.grid(axis="x", linestyle=":", alpha=0.45)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    save_icm_fig(fig, "FigureS2_Phase2_Covariate_Balance")

    # ==========================================================================
    # ESM FIGURE S3: Exploratory Hospital-Preference IV & Instrument Balance Audit
    # ==========================================================================
    fig, axes = plt.subplots(1, 2, figsize=(16.2, 5.8), gridspec_kw={"width_ratios": [1.05, 1.15]})
    plt.subplots_adjust(wspace=0.66)

    ax = axes[0]
    ax.axvline(0, color=SLATE, linestyle="--", lw=1.1)
    iv_df = ts6[ts6["Analysis_Type"].str.startswith("Exploratory")].reset_index(drop=True)
    ys3 = np.arange(len(iv_df))[::-1]
    for yi, (_, r) in zip(ys3, iv_df.iterrows()):
        e, lo, hi, pv = float(r["TE_or_RD_pp"]), float(r["CI_Lo"]), float(r["CI_Hi"]), float(r["P_Value"])
        p_txt = "P<0.001" if pv < 0.001 else f"P={pv:.2f}"
        ax.errorbar(e, yi, xerr=[[max(0, e - lo)], [max(0, hi - e)]], fmt="D", color=SKY, ecolor=SKY,
                    elinewidth=1.9, capsize=3.5, markersize=6.8, markeredgecolor="#0F172A")
        ax.text(hi + 0.7, yi, f"{e:+.1f} pp ({lo:+.1f} to {hi:+.1f}; {p_txt})",
                va="center", ha="left", fontsize=8.1, fontweight="bold", color=NAVY)
    ax.set_yticks(ys3)
    ax.set_yticklabels([f"{'Phase 1' if 'Phase 1' in r['Stratum'] else 'Phase 2'} (F={r['FirstStage_F']:.0f})\n{r['Outcome']}" for _, r in iv_df.iterrows()],
                       fontsize=8.8, fontweight="bold")
    ax.set_xlim(min(-30.0, float(iv_df["CI_Lo"].min()) - 3.0), max(30.0, float(iv_df["CI_Hi"].max()) + 24.0))
    ax.set_ylim(-0.6, len(iv_df) - 0.3)
    ax.set_xlabel("Hospital-Preference 2SRI Risk Difference (pp, 95% Hospital-Cluster CI)")
    ax.set_title("a  Exploratory eICU-CRD Hospital-Preference IV Estimates", loc="left", pad=10)
    ax.grid(axis="x", linestyle=":", alpha=0.45)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    ax = axes[1]
    iv_pretty_p1 = {
        "alb_pre": "Pre-T0 Serum Albumin (≤ T0)",
        "cirrhosis_liver": "Cirrhosis / Liver Failure",
        "severity_score": "Illness Severity Score (≤ T0)",
        "cr_pre": "Pre-T0 Serum Creatinine (≤ T0)",
        "vaso_pre": "Pre-T0 Vasopressor Support",
        "new_rrt_30d": "Hospital 30-Day RRT Rate",
        "sepsis": "Sepsis / Septic Shock",
        "mv_pre": "Pre-T0 Mechanical Ventilation",
        "lac_pre": "Pre-T0 Lactate (≤ T0)",
        "prior_in_L": "Pre-T0 Fluid Intake (L)",
        "chf": "Congestive Heart Failure",
        "ckd": "Chronic Kidney Disease",
        "age": "Age (years)",
        "t0_h": "Initiation Time T0 (hours)",
        "sex_male": "Male Sex",
    }
    iv_b1 = ts8[ts8["Phase"].str.startswith("Phase 1")].sort_values("SMD_Across_Treatment_A", ascending=True).reset_index(drop=True)
    ys3b = np.arange(len(iv_b1))
    ax.axvline(0.10, color=CRIMSON, linestyle="--", lw=1.1, label="SMD = 0.10 reference")
    ax.scatter(iv_b1["SMD_Across_Treatment_A"], ys3b, color=CRIMSON, s=62, marker="s", label="|SMD| Across Patient Treatment A")
    ax.scatter(iv_b1["SMD_Across_Instrument_Z_HighVsLow"], ys3b, color=SKY, s=68, marker="o", label="|SMD| Across High vs Low IV Preference Z")
    ax.set_yticks(ys3b)
    ax.set_yticklabels([iv_pretty_p1.get(c, c) for c in iv_b1["Covariate"]], fontsize=8.5, fontweight="bold")
    ax.set_xlabel("Absolute Standardized Mean Difference (|SMD|)")
    ax.set_title("b  Instrument Covariate & Hospital-RRT Balance Audit (Phase 1)", loc="left", pad=10)
    ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.1)
    ax.grid(axis="x", linestyle=":", alpha=0.45)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

    save_icm_fig(fig, "FigureS3_Hospital_IV_and_Instrument_Balance")
    print("=== ALL 8 ICM FIGURES (FIG 1–5 & FIG S1–S3) GENERATED SUCCESSFULLY ===", flush=True)


if __name__ == "__main__":
    main()
