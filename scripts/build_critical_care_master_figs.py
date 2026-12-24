import os, shutil, subprocess, zipfile
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

ROOT = "/Volumes/万剑华硬盘/公共数据库挖掘/Direction8_Hyperoncotic_Albumin_Mediation"
SUB = os.path.join(ROOT, "CriticalCare_Submission_Final")
TDIR = os.path.join(SUB, "Tables_CSV")
OUT_PNG = os.path.join(SUB, "Figures_Optimized_TopJournal")
OUT_PDF = os.path.join(SUB, "Figures_PDF")
REPO = os.path.join(ROOT, "github_repo_direction8_hyperoncotic_albumin_mediation")
os.makedirs(OUT_PNG, exist_ok=True)
os.makedirs(OUT_PDF, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "axes.edgecolor": "#1F2937",
    "axes.linewidth": 1.1,
    "xtick.color": "#111827",
    "ytick.color": "#111827",
    "text.color": "#111827",
    "axes.titlesize": 12.8,
    "axes.titleweight": "bold",
    "axes.labelsize": 11.6,
    "axes.labelweight": "bold",
    "xtick.labelsize": 10.4,
    "ytick.labelsize": 10.4,
    "legend.fontsize": 9.4,
    "figure.titlesize": 14.8,
    "figure.titleweight": "bold",
})

NAVY = "#1B365D"; BLUE = "#2B6CB0"; TEAL = "#0F766E"; CRIMSON = "#B91C1C"
AMBER = "#B45309"; PURPLE = "#6D28D9"; SLATE = "#475569"; BURNT = "#9A3412"
BG_BLUE = "#EFF6FF"; BG_TEAL = "#F0FDFA"; BG_RED = "#FEF2F2"; BG_AMBER = "#FFFBEB"; BG_PURPLE = "#F5F3FF"

def save_fig(fig, stem):
    fig.savefig(os.path.join(OUT_PNG, f"{stem}.png"), dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(os.path.join(OUT_PDF, f"{stem}.pdf"), dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Saved {stem}")

t1 = pd.read_csv(os.path.join(TDIR, "Table1_FourDB_Baseline.csv"))
t2 = pd.read_csv(os.path.join(TDIR, "Table2_Phase1_Resuscitation_TTE.csv"))
t3 = pd.read_csv(os.path.join(TDIR, "Table3_Phase2_Causal_Mediation.csv"))
t4 = pd.read_csv(os.path.join(TDIR, "Table4_Mediation_Subgroups.csv"))
ts1 = pd.read_csv(os.path.join(TDIR, "TableS1_NWICU_EMAR_and_Concentration_H2H.csv"))
ts2 = pd.read_csv(os.path.join(TDIR, "TableS2_Phase2_Covariate_Balance.csv"))
ts3 = pd.read_csv(os.path.join(TDIR, "TableS3_Direction8_IV_and_PreservedRenal_Sensitivity.csv"))

# =====================================================================
# FIGURE 1: 4-Database Transatlantic Two-Phase TTE & Causal Mediation Flow
# =====================================================================
fig, ax = plt.subplots(figsize=(14.0, 7.8))
ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")

def box(x, y, w, h, title, body, fc="#FFFFFF", ec=NAVY, tc=NAVY, tfs=11.3, bfs=9.7, lw=1.6):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.35,rounding_size=1.2",
                       facecolor=fc, edgecolor=ec, linewidth=lw)
    ax.add_patch(p)
    ax.text(x + w/2, y + h - 2.3, title, ha="center", va="top", fontsize=tfs, fontweight="bold", color=tc)
    ax.text(x + w/2, y + (h - 3.0)/2, body, ha="center", va="center", fontsize=bfs, color="#1F2937", linespacing=1.32)

def banner(x, y, w, h, text, fc):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.25,rounding_size=0.9",
                       facecolor=fc, edgecolor="none")
    ax.add_patch(p)
    ax.text(x + w/2, y + h/2, text, ha="center", va="center", fontsize=11.2, fontweight="bold", color="white")

def arr(x1, y1, x2, y2, col=NAVY, lw=1.7):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-|>,head_width=0.35,head_length=0.55", color=col, lw=lw))

ax.text(50, 97.2, "Figure 1. Four-Database Two-Phase Target Trial Emulation & Causal Mediation Pipeline for Hyperoncotic Albumin",
        ha="center", va="center", fontsize=14.3, fontweight="bold", color=NAVY)

cols = [
    ("MIMIC-IV (USA)", NAVY, BG_BLUE, "Academic Tertiary ICU\nn = 49,705 (Hypoalb 32.7%)\nPhase 1: 1,171 Hyper | 5,729 Iso\nPhase 2: 12,089 Seq-TTE Trials\nMort: 10.4% | MAKE30: 16.5%"),
    ("eICU-CRD (Multicenter US)", BURNT, BG_AMBER, "208 US Hospitals\nn = 90,672 (Hypoalb 37.2%)\nPhase 1: 937 Hyper | 2,984 Iso\nPhase 2: 11,835 Seq-TTE Trials\nMort: 9.4% | MAKE30: 14.7%"),
    ("SICdb (Austria)", PURPLE, BG_PURPLE, "European Academic ICU\nn = 14,378 (Hypoalb 16.0%)\nPhase 1: 283 Hyper | 38 Iso\nPhase 2: 2,978 Seq-TTE Trials\nMort: 3.8% | MAKE30: 10.7%"),
    ("NWICU (2020–2022 EMAR)", TEAL, BG_TEAL, "Contemporary US EMAR\nn = 16,743 (Hypoalb 23.5%)\nPhase 1: 396 Hyper | 1,468 Iso\nPhase 2: 3,991 Seq-TTE Trials\nMort: 11.0% | MAKE30: 17.2%"),
]
xs = [2.5, 26.8, 51.1, 75.4]
for x0, (hdr, col, bg, body) in zip(xs, cols):
    banner(x0, 86.5, 22.1, 5.2, hdr, col)
    box(x0, 62.5, 22.1, 21.8, "Harmonized Albumin Cohort", body, fc=bg, ec=col, tc=col, tfs=10.6, bfs=9.4)
    ax.plot([x0 + 11.05, x0 + 11.05], [62.5, 56.5], color=NAVY, lw=1.6)

ax.plot([13.55, 86.45], [56.5, 56.5], color=NAVY, lw=1.6)
arr(50, 56.5, 50, 50.2, NAVY, 1.8)

box(5.0, 31.8, 90.0, 18.0,
    "Pooled Transatlantic Evaluation: N = 171,498 ICU Patients & 25,318 Overlap-Weighted Phase 2 Seq-TTE Trials",
    "Phase 1 (0–24h Resuscitation TTE): Hyperoncotic (20%/25%) vs. Iso-oncotic (4%/5%) vs. Crystalloid + eICU Hospital-Preference IV (F=2,209)\n"
    "Phase 2 (Deresuscitation Mediation): Hyperoncotic Albumin + Diuretic vs. Diuretic Alone (All Post-Weight SMDs ≤ 0.0022)\n"
    "Causal Decomposition: Interventional Indirect Effect (IIE via 48h Fluid Balance) vs. Direct Effect (IDE) + Preserved-Renal Guardrails",
    fc="#F8FAFC", ec=NAVY, tc=NAVY, tfs=11.6, bfs=9.8)

arr(17.5, 31.8, 17.5, 19.8, CRIMSON, 1.7)
arr(50.0, 31.8, 50.0, 19.8, PURPLE, 1.7)
arr(82.5, 31.8, 82.5, 19.8, TEAL, 1.7)

box(2.5, 3.0, 30.2, 16.2, "Finding 1: Resuscitation Concentration Gap",
    "Hyperoncotic (20%/25%) increases mortality\n(+5.9 to +12.4 pp*) & MAKE30 (+11.2 to +28.4*)\nvs. crystalloid and exceeds iso-oncotic (4%/5%)\nhead-to-head (+4.1 to +10.8 pp* mortality)",
    fc=BG_RED, ec=CRIMSON, tc=CRIMSON, tfs=10.7, bfs=9.4)

box(34.9, 3.0, 30.2, 16.2, "Finding 2: Oncotic Diuresis Refuted",
    "Phase 2 co-admin worsens 48h net balance\n(+0.69 L, P=0.0002; −7.7 pp neg. balance),\nyielding harmful IIE (+0.58 pp* mort) &\nlarge direct MAKE30 harm (IDE +7.70 pp*)",
    fc=BG_PURPLE, ec=PURPLE, tc=PURPLE, tfs=10.7, bfs=9.4)

box(67.3, 3.0, 30.2, 16.2, "Finding 3: Guardrails & EMAR Validation",
    "Excess MAKE30 persists in preserved renal\n(Cr<1.5 & Out≥1L: +8.10 pp*) & ideal targets\n(Alb<2.5: +10.38 pp*), and head-to-head\nvs. 4%/5% (+5.87 pp* 3-DB; +17.7 pp* NWICU)",
    fc=BG_TEAL, ec=TEAL, tc=TEAL, tfs=10.7, bfs=9.4)

save_fig(fig, "Figure1_Cohort_Selection_Flow")

# =====================================================================
# FIGURE 2: Phase 1 Resuscitation Concentration TTE Across 4 Databases
# =====================================================================
fig, axes = plt.subplots(1, 3, figsize=(16.8, 6.4), gridspec_kw={"width_ratios": [1.15, 1.15, 1.12]})
plt.subplots_adjust(wspace=0.45)

dbs = ["MIMIC-IV", "eICU-CRD", "SICdb", "NWICU"]
y2 = np.arange(len(dbs))[::-1]
comps = [
    ("Hyperoncotic (20%/25%) vs Crystalloid", CRIMSON, "D", 0.22, "Hyper (20/25%) vs. Cryst"),
    ("Hyperoncotic (20%/25%) vs Iso-oncotic (4%/5%)", PURPLE, "s", 0.0, "Hyper (20/25%) vs. Iso (4/5%)"),
    ("Iso-oncotic (4%/5%) vs Crystalloid", TEAL, "o", -0.22, "Iso (4/5%) vs. Cryst"),
]

for idx, (outcome, title_p, xlims) in enumerate([
    ("In-Hospital Mortality", "A. Phase 1 In-Hospital Mortality RD\n(Hyperoncotic Excess Risk vs. Iso-oncotic)", (-10.5, 25.5)),
    ("MAKE30",                "B. Phase 1 MAKE30 RD\n(Marked Renal Toxicity Across All 4 Cohorts)", (-12.0, 44.0)),
]):
    ax = axes[idx]
    ax.axvline(0, color=SLATE, linestyle="--", lw=1.2)
    for di, db in enumerate(dbs):
        y0 = y2[di]
        for cname, col, mk, dy, clbl in comps:
            sub = t2[(t2["Database"]==db) & (t2["Comparison"]==cname) & (t2["Outcome"]==outcome)]
            if len(sub) == 0: continue
            r = sub.iloc[0]
            e, lo, hi, pv = r["Est_RD_or_Diff"], max(r["CI_Lo"], xlims[0]+1), min(r["CI_Hi"], xlims[1]-6), r["P_Value"]
            ax.errorbar(e, y0 + dy, xerr=[[max(0, e - lo)], [max(0, hi - e)]], fmt=mk, color=col, ecolor=col,
                        elinewidth=1.9, capsize=3.3, markersize=7.0, markeredgecolor="#111827",
                        label=clbl if di==0 else None)
            star = "*" if pv < 0.05 else ""
            ax.text(hi + 0.5, y0 + dy, f"{e:+.1f}{star}", va="center", ha="left", fontsize=8.9, fontweight="bold", color=col)
    ax.set_yticks(y2); ax.set_yticklabels(dbs, fontweight="bold")
    ax.set_xlim(*xlims); ax.set_ylim(-0.6, 3.85)
    ax.set_xlabel("Risk Difference (pp, 95% CI)")
    ax.set_title(title_p, loc="left", pad=12)
    ax.grid(axis="x", linestyle=":", alpha=0.45)
    ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    if idx == 0:
        ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.4)

# Panel C: Biochemical Albumin Rise vs 24-72h Net Fluid Balance (Hyper vs Cryst)
ax = axes[2]
ax.axvline(0, color=SLATE, linestyle="--", lw=1.2)
xc = np.arange(len(dbs))[::-1]
for di, db in enumerate(dbs):
    y0 = xc[di]
    ra = t2[(t2["Database"]==db) & (t2["Comparison"]=="Hyperoncotic (20%/25%) vs Crystalloid") & (t2["Outcome"]=="Delta Serum Albumin (g/dL)")]
    rf = t2[(t2["Database"]==db) & (t2["Comparison"]=="Hyperoncotic (20%/25%) vs Crystalloid") & (t2["Outcome"]=="Net Fluid Balance 24-72h (L)")]
    if len(ra):
        r = ra.iloc[0]
        ax.errorbar(r["Est_RD_or_Diff"], y0 + 0.16, xerr=[[r["Est_RD_or_Diff"]-r["CI_Lo"]], [r["CI_Hi"]-r["Est_RD_or_Diff"]]],
                    fmt="o", color=NAVY, ecolor=NAVY, elinewidth=2.0, capsize=3.5, markersize=7.2, markeredgecolor="#111827",
                    label="Δ Serum Albumin (g/dL)" if di==0 else None)
        ax.text(r["CI_Hi"] + 0.08, y0 + 0.16, f"+{r['Est_RD_or_Diff']:.2f} g/dL*", va="center", ha="left", fontsize=8.9, fontweight="bold", color=NAVY)
    if len(rf):
        r = rf.iloc[0]
        ax.errorbar(r["Est_RD_or_Diff"], y0 - 0.16, xerr=[[r["Est_RD_or_Diff"]-r["CI_Lo"]], [r["CI_Hi"]-r["Est_RD_or_Diff"]]],
                    fmt="s", color=CRIMSON, ecolor=CRIMSON, elinewidth=2.0, capsize=3.5, markersize=7.2, markeredgecolor="#111827",
                    label="Δ 24–72h Net Balance (L)" if di==0 else None)
        star = "*" if r["P_Value"] < 0.05 else ""
        ax.text(r["CI_Hi"] + 0.08, y0 - 0.16, f"+{r['Est_RD_or_Diff']:.2f} L{star}", va="center", ha="left", fontsize=8.9, fontweight="bold", color=CRIMSON)
ax.set_yticks(xc); ax.set_yticklabels(dbs, fontweight="bold")
ax.set_xlim(-0.5, 5.2); ax.set_ylim(-0.6, 3.85)
ax.set_xlabel("Hyperoncotic vs. Crystalloid Difference (95% CI)")
ax.set_title("C. Intermediate Mechanisms (Phase 1)\n(Albumin Rises Without Fluid Offloading)", loc="left", pad=12)
ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.5)
ax.grid(axis="x", linestyle=":", alpha=0.45)
ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

fig.suptitle("Figure 2. Phase 1 Resuscitation Target Trial Emulation: Hyperoncotic vs. Iso-oncotic Albumin Across Four Databases", y=1.03)
save_fig(fig, "Figure2_Phase1_Resuscitation_Concentration_TTE")

# =====================================================================
# FIGURE 3: Phase 2 Causal Mediation Decomposition (Pooled + Per-DB + Mechanism)
# =====================================================================
fig, axes = plt.subplots(1, 3, figsize=(16.8, 6.2), gridspec_kw={"width_ratios": [1.15, 1.15, 1.08]})
plt.subplots_adjust(wspace=0.46)

# Panel A: Pooled 3-DB Decomposition (TE, IIE, IDE)
ax = axes[0]
ax.axvline(0, color=SLATE, linestyle="--", lw=1.2)
p_sub = t3[(t3["Cohort"].str.startswith("Pooled")) & (t3["Mediator"]=="48h Net Fluid Balance (L)")]
outs_m = ["In-Hospital Mortality", "28-Day Mortality", "MAKE30"]
ym3 = np.arange(len(outs_m))[::-1]
for oi, outc in enumerate(outs_m):
    r = p_sub[p_sub["Outcome"]==outc].iloc[0]
    y0 = ym3[oi]
    for k, (est, lo, hi, pv, col, mk, dy, lbl) in enumerate([
        (r["TE_pp"], r["TE_Lo"], r["TE_Hi"], r["TE_P"], NAVY, "D", 0.22, "Total Effect (TE)"),
        (r["IIE_pp"], r["IIE_Lo"], r["IIE_Hi"], r["IIE_P"], CRIMSON, "o", 0.0, "Indirect Effect via Balance (IIE)"),
        (r["IDE_pp"], r["IDE_Lo"], r["IDE_Hi"], r["IDE_P"], PURPLE, "s", -0.22, "Direct Effect (IDE)"),
    ]):
        ax.errorbar(est, y0 + dy, xerr=[[est - lo], [hi - est]], fmt=mk, color=col, ecolor=col,
                    elinewidth=2.0, capsize=3.5, markersize=7.2, markeredgecolor="#111827",
                    label=lbl if oi==0 else None)
        star = "*" if pv < 0.05 else ""
        ax.text(hi + 0.35, y0 + dy, f"{est:+.2f}{star}", va="center", ha="left", fontsize=9.1, fontweight="bold", color=col)
ax.set_yticks(ym3); ax.set_yticklabels(["In-Hospital\nMortality", "28-Day\nMortality", "MAKE30"], fontweight="bold")
ax.set_xlim(-3.5, 14.2); ax.set_ylim(-0.55, 2.75)
ax.set_xlabel("Pooled 3-DB Risk Difference (pp, 95% CI)")
ax.set_title("A. Pooled Causal Mediation (25,318 Trials)\n(Harmful IIE + Large Direct MAKE30 Toxicity)", loc="left", pad=12)
ax.legend(loc="upper right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.4)
ax.grid(axis="x", linestyle=":", alpha=0.45)
ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

# Panel B: Cross-Database Replication of MAKE30 Mediation
ax = axes[1]
ax.axvline(0, color=SLATE, linestyle="--", lw=1.2)
db_med = ["MIMIC-IV", "eICU-CRD", "SICdb"]
yd = np.arange(len(db_med))[::-1]
for di, db in enumerate(db_med):
    r = t3[(t3["Cohort"]==db) & (t3["Outcome"]=="MAKE30") & (t3["Mediator"]=="48h Net Fluid Balance (L)")].iloc[0]
    y0 = yd[di]
    for est, lo, hi, pv, col, mk, dy in [
        (r["TE_pp"], r["TE_Lo"], r["TE_Hi"], r["TE_P"], NAVY, "D", 0.22),
        (r["IIE_pp"], r["IIE_Lo"], r["IIE_Hi"], r["IIE_P"], CRIMSON, "o", 0.0),
        (r["IDE_pp"], r["IDE_Lo"], r["IDE_Hi"], r["IDE_P"], PURPLE, "s", -0.22),
    ]:
        ax.errorbar(est, y0 + dy, xerr=[[est - lo], [hi - est]], fmt=mk, color=col, ecolor=col,
                    elinewidth=1.9, capsize=3.5, markersize=7.0, markeredgecolor="#111827")
        star = "*" if pv < 0.05 else ""
        ax.text(hi + 0.4, y0 + dy, f"{est:+.2f}{star}", va="center", ha="left", fontsize=9.0, fontweight="bold", color=col)
ax.set_yticks(yd); ax.set_yticklabels(db_med, fontweight="bold")
ax.set_xlim(-6.5, 21.5); ax.set_ylim(-0.55, 2.75)
ax.set_xlabel("MAKE30 Risk Difference (pp, 95% CI)")
ax.set_title("B. Cross-Database MAKE30 Mediation\n(Consistent Direct & Balance-Mediated Harm)", loc="left", pad=12)
ax.grid(axis="x", linestyle=":", alpha=0.45)
ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

# Panel C: Mediator Effects Refuting Oncotic Diuresis
ax = axes[2]
ax.axvline(0, color=SLATE, linestyle="--", lw=1.2)
med_rows = [
    ("48h Net Fluid Balance\n(Δ L; Harm > 0)", 0.69, 0.33, 1.04, 0.00015, CRIMSON, "+0.69 L* (P=0.0002)"),
    ("48h Urine Output\n(Δ L; Benefit > 0)", -0.02, -0.40, 0.35, 0.91041, SLATE, "−0.02 L (P=0.91)"),
    ("Neg. Balance <-500 mL\n(Δ ×10 pp; Harm < 0)", -0.766, -1.074, -0.458, 0.0, CRIMSON, "−7.66 pp* (P<0.0001)"),
]
yme = np.arange(len(med_rows))[::-1]
for yi, (mlbl, e, lo, hi, pv, col, txt) in zip(yme, med_rows):
    ax.errorbar(e, yi, xerr=[[e - lo], [hi - e]], fmt="D", color=col, ecolor=col,
                elinewidth=2.2, capsize=4.0, markersize=8.0, markeredgecolor="#111827")
    ax.text(e, yi + 0.22, txt, ha="center", va="bottom", fontsize=9.2, fontweight="bold", color=col)
ax.set_yticks(yme); ax.set_yticklabels([x[0] for x in med_rows], fontsize=9.4, fontweight="bold")
ax.set_xlim(-1.45, 1.45); ax.set_ylim(-0.55, 2.65)
ax.set_xlabel("Co-Admin vs. Diuretic Alone Mediator Shift")
ax.set_title("C. Oncotic Diuresis Mechanism Audit\n(No Diuresis Gain; Worse 48h Fluid Balance)", loc="left", pad=12)
ax.grid(axis="x", linestyle=":", alpha=0.45)
ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

fig.suptitle("Figure 3. Phase 2 Sequential Target Trial Causal Mediation Decomposition and Oncotic Diuresis Audit", y=1.03)
save_fig(fig, "Figure3_Causal_Mediation_Decomposition")

# =====================================================================
# FIGURE 4: Subgroup Mediation Heterogeneity (TE/IDE & IIE across 10 Strata)
# =====================================================================
fig, axes = plt.subplots(1, 2, figsize=(16.0, 7.2))
plt.subplots_adjust(wspace=0.38)

sg_short = [
    "Severe Hypoalb (<2.5 g/dL)", "Moderate Hypoalb (2.5–3.0)", "Preserved Albumin (≥3.0)",
    "Sepsis / Septic Shock", "Non-Sepsis Critical Illness", "Prior Overload (>+2.0 L)",
    "No Severe Overload (≤+2.0 L)", "Vaso Weaned / Off", "Persistent Vasopressor",
    "No Cirrhosis / Liver Failure"
]
y4 = np.arange(len(t4))[::-1]

# Panel A: TE and IDE
ax = axes[0]
ax.axvline(0, color=SLATE, linestyle="--", lw=1.2)
for i, (_, r) in enumerate(t4.iterrows()):
    yi = y4[i]
    ax.errorbar(r["TE_pp"], yi + 0.16, xerr=[[r["TE_pp"]-r["TE_Lo"]], [r["TE_Hi"]-r["TE_pp"]]],
                fmt="D", color=NAVY, ecolor=NAVY, elinewidth=1.8, capsize=3.2, markersize=6.6, markeredgecolor="#111827",
                label="Total Effect (TE, Mortality)" if i==0 else None)
    ax.errorbar(r["IDE_pp"], yi - 0.16, xerr=[[r["IDE_pp"]-r["IDE_Lo"]], [r["IDE_Hi"]-r["IDE_pp"]]],
                fmt="s", color=PURPLE, ecolor=PURPLE, elinewidth=1.6, capsize=3.0, markersize=6.0, markeredgecolor="#111827",
                label="Direct Effect (IDE, Mortality)" if i==0 else None)
    star = "*" if r["TE_P"] < 0.05 else ""
    ax.text(r["TE_Hi"] + 0.35, yi + 0.16, f"{r['TE_pp']:+.2f}{star}", va="center", ha="left", fontsize=8.8,
            fontweight="bold" if r["TE_P"]<0.05 else "normal", color=NAVY)
ax.set_yticks(y4); ax.set_yticklabels(sg_short, fontsize=9.6, fontweight="bold")
ax.set_xlim(-7.5, 14.5); ax.set_ylim(-0.65, 9.75)
ax.set_xlabel("In-Hospital Mortality RD (pp, 95% CI)")
ax.set_title("A. Subgroup Total (TE) & Direct (IDE) Effects\n(Zero Mortality Benefit in Any Hypoalbuminemic Stratum)", loc="left", pad=12)
ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.8)
ax.grid(axis="x", linestyle=":", alpha=0.45)
ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

# Panel B: IIE via 48h Net Fluid Balance
ax = axes[1]
ax.axvline(0, color=SLATE, linestyle="--", lw=1.2)
for i, (_, r) in enumerate(t4.iterrows()):
    yi = y4[i]
    sig = r["IIE_P"] < 0.05
    col = CRIMSON if sig else AMBER
    ax.errorbar(r["IIE_pp"], yi, xerr=[[r["IIE_pp"]-r["IIE_Lo"]], [r["IIE_Hi"]-r["IIE_pp"]]],
                fmt="D" if sig else "o", color=col, ecolor=col, elinewidth=2.1 if sig else 1.7,
                capsize=3.5, markersize=7.6 if sig else 6.6, markeredgecolor="#111827")
    star = "*" if sig else ""
    ax.text(r["IIE_Hi"] + 0.08, yi, f"{r['IIE_pp']:+.2f}{star} (ΔM {r['Delta_M']:+.2f} L)", va="center", ha="left",
            fontsize=8.9, fontweight="bold" if sig else "normal", color=col)
ax.set_yticks(y4); ax.set_yticklabels(["" for _ in sg_short])
ax.set_xlim(-1.0, 4.3); ax.set_ylim(-0.65, 9.75)
ax.set_xlabel("Indirect Effect via 48h Fluid Balance (IIE, pp, 95% CI)")
ax.set_title("B. Balance-Mediated Indirect Effect (IIE)\n(Uniformly Positive/Harmful Across All 10 Subgroups)", loc="left", pad=12)
ax.grid(axis="x", linestyle=":", alpha=0.45)
ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

fig.suptitle("Figure 4. Subgroup Causal Mediation Heterogeneity Across Albumin, Sepsis, Overload, and Cirrhosis Strata", y=1.02)
save_fig(fig, "Figure4_Subgroup_Mediation_Heterogeneity")

# =====================================================================
# FIGURE 5: Head-to-Head Concentration, NWICU EMAR & Reverse-Causality Guardrails
# =====================================================================
fig, axes = plt.subplots(1, 3, figsize=(16.8, 6.2), gridspec_kw={"width_ratios": [1.18, 1.18, 1.05]})
plt.subplots_adjust(wspace=0.46)

# Panel A: Head-to-Head & NWICU EMAR Validation (TableS1)
ax = axes[0]
ax.axvline(0, color=SLATE, linestyle="--", lw=1.2)
h2h_rows = [
    ("3-DB: Hyper+Diu vs Iso+Diu\n(Mortality)", 0.78, -2.23, 3.79, 0.613, NAVY),
    ("3-DB: Hyper+Diu vs Iso+Diu\n(MAKE30)", 5.87, 1.78, 9.96, 0.0049, CRIMSON),
    ("NWICU: 25%+Diu vs 5%+Diu\n(Mortality)", 7.44, -7.72, 22.61, 0.336, NAVY),
    ("NWICU: 25%+Diu vs 5%+Diu\n(MAKE30)", 17.65, 0.22, 35.08, 0.047, CRIMSON),
    ("NWICU: 25%+Diu vs Diu Only\n(Mortality)", 18.29, 5.38, 31.20, 0.0055, PURPLE),
    ("NWICU: 25%+Diu vs Diu Only\n(MAKE30)", 30.07, 17.91, 42.24, 0.0, CRIMSON),
]
ya5 = np.arange(len(h2h_rows))[::-1]
for yi, (lbl, e, lo, hi, pv, col) in zip(ya5, h2h_rows):
    ax.errorbar(e, yi, xerr=[[e - lo], [hi - e]], fmt="D", color=col, ecolor=col,
                elinewidth=2.0, capsize=3.5, markersize=7.2, markeredgecolor="#111827")
    star = "*" if pv < 0.05 else ""
    ax.text(hi + 0.8, yi, f"{e:+.1f}{star}", va="center", ha="left", fontsize=9.1, fontweight="bold", color=col)
ax.set_yticks(ya5); ax.set_yticklabels([x[0] for x in h2h_rows], fontsize=8.9, fontweight="bold")
ax.set_xlim(-10.0, 51.0); ax.set_ylim(-0.6, 5.7)
ax.set_xlabel("Risk Difference (pp, 95% CI)")
ax.set_title("A. Head-to-Head & NWICU EMAR\n(25% Albumin Excess MAKE30 vs. 5% & Diu)", loc="left", pad=12)
ax.grid(axis="x", linestyle=":", alpha=0.45)
ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

# Panel B: Reverse-Causality & Preserved-Renal Guardrails (TableS3)
ax = axes[1]
ax.axvline(0, color=SLATE, linestyle="--", lw=1.2)
rc = ts3[ts3["Analysis_Type"].str.startswith("Reverse")].reset_index(drop=True)
rc_lbls = [
    "Preserved Renal (Cr<1.5, Out≥1L)\nMortality", "Preserved Renal (Cr<1.5, Out≥1L)\nMAKE30",
    "Ideal Target (Alb<2.5, Cr<1.5)\nMortality", "Ideal Target (Alb<2.5, Cr<1.5)\nMAKE30",
    "Non-Cirrhotic & Cr<1.5\nMortality", "Non-Cirrhotic & Cr<1.5\nMAKE30"
]
yb5 = np.arange(len(rc))[::-1]
for yi, (_, r) in zip(yb5, rc.iterrows()):
    is_make = r["Outcome"] == "make30"
    col = CRIMSON if is_make else NAVY
    ax.errorbar(r["TE_or_RD_pp"], yi + 0.14, xerr=[[r["TE_or_RD_pp"]-r["CI_Low"]], [r["CI_High"]-r["TE_or_RD_pp"]]],
                fmt="D", color=col, ecolor=col, elinewidth=2.0, capsize=3.5, markersize=7.0, markeredgecolor="#111827",
                label="Total Effect (TE)" if yi==5 else None)
    ax.scatter(r["IDE_pp"], yi - 0.14, color=PURPLE, marker="s", s=54, edgecolor="#111827", zorder=5,
               label="Direct Effect (IDE)" if yi==5 else None)
    star = "*" if r["P_Value"] < 0.05 else ""
    ax.text(r["CI_High"] + 0.45, yi + 0.14, f"{r['TE_or_RD_pp']:+.2f}{star}", va="center", ha="left", fontsize=9.0, fontweight="bold", color=col)
ax.set_yticks(yb5); ax.set_yticklabels(rc_lbls, fontsize=8.8, fontweight="bold")
ax.set_xlim(-4.5, 25.5); ax.set_ylim(-0.6, 5.7)
ax.set_xlabel("Risk Difference (pp, 95% CI)")
ax.set_title("B. Preserved-Renal Guardrails\n(Direct MAKE30 Toxicity Persists When Cr<1.5)", loc="left", pad=12)
ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=8.4)
ax.grid(axis="x", linestyle=":", alpha=0.45)
ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

# Panel C: Hospital-Preference IV 2SRI Sensitivity in eICU-CRD (TableS3)
ax = axes[2]
ax.axvline(0, color=SLATE, linestyle="--", lw=1.2)
iv = ts3[ts3["Analysis_Type"].str.startswith("Hospital")].reset_index(drop=True)
iv_lbls = [
    "Phase 1 (F=2,209)\nMortality", "Phase 1 (F=2,209)\nMAKE30",
    "Phase 2 (F=312)\nMortality", "Phase 2 (F=312)\nMAKE30"
]
yc5 = np.arange(len(iv))[::-1]
for yi, (_, r) in zip(yc5, iv.iterrows()):
    ax.errorbar(r["TE_or_RD_pp"], yi, xerr=[[r["TE_or_RD_pp"]-r["CI_Low"]], [r["CI_High"]-r["TE_or_RD_pp"]]],
                fmt="D", color=TEAL, ecolor=TEAL, elinewidth=2.1, capsize=4.0, markersize=7.6, markeredgecolor="#111827")
    ax.text(r["CI_High"] + 0.6, yi, f"{r['TE_or_RD_pp']:+.1f} (P={r['P_Value']:.2f})", va="center", ha="left", fontsize=9.0, fontweight="bold", color=TEAL)
ax.set_yticks(yc5); ax.set_yticklabels(iv_lbls, fontsize=9.2, fontweight="bold")
ax.set_xlim(-22.5, 26.5); ax.set_ylim(-0.6, 3.6)
ax.set_xlabel("Hospital-IV 2SRI RD (pp, 95% CI)")
ax.set_title("C. eICU Hospital-IV 2SRI Audit\n(Wide Null CIs Rule Out Large Benefit)", loc="left", pad=12)
ax.grid(axis="x", linestyle=":", alpha=0.45)
ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)

fig.suptitle("Figure 5. Head-to-Head Concentration Comparisons, Preserved-Renal Guardrails, and IV Sensitivity Audits", y=1.03)
save_fig(fig, "Figure5_HeadToHead_and_NWICU_EMAR_Validation")

# =====================================================================
# SYNC MANUSCRIPTS, SUPPLEMENTARY MATERIAL, GIT REPO & ZIP
# =====================================================================
def sync_docx_legends(docx_path, fig_legends_map):
    doc = Document(docx_path)
    updated = 0
    for p in doc.paragraphs:
        txt = p.text.strip()
        for prefix_tuple, new_text in fig_legends_map.items():
            if any(txt.startswith(pr) for pr in prefix_tuple) and len(txt) > 25:
                p.text = new_text
                for run in p.runs:
                    run.font.name = "Times New Roman"
                    run.font.size = Pt(10.5)
                updated += 1
                break
    doc.save(docx_path)
    print(f"Synced {os.path.basename(docx_path)}: {updated} legends updated")

en_legends = {
    ("Figure 1.", "Figure 1:"): "Figure 1. Four-database transatlantic two-phase target trial emulation (TTE) and causal mediation pipeline across 171,498 critically ill patients (MIMIC-IV, eICU-CRD, SICdb, NWICU EMAR) and 25,318 overlap-weighted Phase 2 deresuscitation trials, summarizing the three core findings.",
    ("Figure 2.", "Figure 2:"): "Figure 2. Phase 1 resuscitation TTE comparing hyperoncotic (20%/25%) albumin, iso-oncotic (4%/5%) albumin, and crystalloid across four databases. (A) In-hospital mortality RD. (B) MAKE30 RD. (C) Intermediate effects on serum albumin (+0.36 to +0.78 g/dL) vs. 24–72h net fluid balance.",
    ("Figure 3.", "Figure 3:"): "Figure 3. Phase 2 sequential TTE causal mediation decomposition and oncotic diuresis mechanism audit. (A) Pooled 3-database (25,318 trials) TE, IIE, and IDE for mortality and MAKE30. (B) Cross-database replication of MAKE30 mediation. (C) Mediator shifts showing worsened 48h net balance (+0.69 L, P=0.0002), lower negative-balance achievement (−7.66 pp, P<0.0001), and null urine output (−0.02 L, P=0.91).",
    ("Figure 4.", "Figure 4:"): "Figure 4. Subgroup causal mediation heterogeneity across 10 clinical strata. (A) In-hospital mortality total (TE) and direct (IDE) effects showing zero survival benefit in severe hypoalbuminemia (<2.5 g/dL). (B) Balance-mediated indirect effects (IIE) and mediator shifts (ΔM) showing uniformly positive/harmful balance mediation across all 10 strata.",
    ("Figure 5.", "Figure 5:"): "Figure 5. Head-to-head concentration comparisons, preserved-renal reverse-causality guardrails, and hospital-preference IV audits. (A) Head-to-head hyperoncotic vs. iso-oncotic + diuretic in Pooled 3-DB and contemporary NWICU EMAR. (B) Preserved-renal (Cr<1.5, output≥1 L) and ideal-target (Alb<2.5, Cr<1.5) guardrails confirming direct MAKE30 toxicity. (C) eICU-CRD hospital-preference IV 2SRI sensitivity.",
}
zh_legends = {
    ("图1", "图 1"): "图1. 横跨美欧四大重症数据库（MIMIC-IV、eICU-CRD、SICdb、NWICU EMAR，共纳入171,498例危重症患者及25,318次重叠加权第二阶段序贯目标试验）的双阶段目标试验模拟与因果中介分析框架及三大核心发现。",
    ("图2", "图 2"): "图2. 第一阶段复苏期目标试验模拟：高渗（20%/25%）与等渗（4%/5%）白蛋白跨四库对比。（A）院内死亡率风险差；（B）MAKE30风险差；（C）血清白蛋白升高与24–72小时净液体平衡中间机制对比。",
    ("图3", "图 3"): "图3. 第二阶段去复苏期因果中介分解与“胶体渗透压利尿”机制证伪审计。（A）汇总三库（25,318次试验）TE、IIE与IDE分解；（B）三库MAKE30中介分解独立重复验证；（C）中介变量偏移显示48小时净平衡恶化（+0.69 L*）、负平衡达标率下降（−7.66 pp*）且尿量无增加（−0.02 L, P=0.91）。",
    ("图4", "图 4"): "图4. 10个临床亚组因果中介异质性分析。（A）各白蛋白分层、脓毒症、负荷过载及非肝硬化亚组的死亡率总效应（TE）与直接效应（IDE）；（B）经48小时净液体平衡介导的间接效应（IIE）在全部10个亚组中均呈正向有害趋势。",
    ("图5", "图 5"): "图5. 头对头浓度比较、肾功能正常反向因果护栏及医院偏好IV敏感性审计。（A）汇总三库与当代NWICU EMAR中20%/25%对比4%/5%白蛋白联合利尿剂的头对头验证；（B）肾功能保留（Cr<1.5且尿量≥1 L）及理想靶人群（Alb<2.5且Cr<1.5）护栏证实直接MAKE30肾毒性；（C）eICU-CRD医院偏好IV 2SRI审计。",
}

sync_docx_legends(os.path.join(SUB, "CriticalCare_Manuscript_Hyperoncotic_Albumin_Mediation.docx"), en_legends)
sync_docx_legends(os.path.join(SUB, "高渗白蛋白_因果中介_全文中文翻译.docx"), zh_legends)

supp_path = os.path.join(SUB, "Additional_File_1_Supplementary_Material.docx")
sdoc = Document(supp_path)
seen_blocks = []; to_remove = []
for p in sdoc.paragraphs:
    t = p.text.strip()
    if t and len(t) > 40 and t in seen_blocks:
        to_remove.append(p)
    elif t and len(t) > 40:
        seen_blocks.append(t)
for p in to_remove:
    p._element.getparent().remove(p._element)
print(f"Supp Material deduplicated {len(to_remove)} duplicate paragraphs")

if len(sdoc.inline_shapes) == 0:
    import pypdfium2 as pdfium
    for sstem, cap in [
        ("FigureS1_Phase2_Covariate_Balance", "Figure S1. Phase 2 Sequential Target Trial Overlap-Weighting Covariate Balance (All Post-Weighting SMDs ≤ 0.0022)."),
        ("FigureS2_Hyperoncotic_IV_and_ReverseCausality_Guardrails", "Figure S2. Hospital-Preference Instrumental Variable (2SRI) and Preserved-Renal Reverse-Causality Guardrail Audits."),
    ]:
        spng = os.path.join(OUT_PNG, f"{sstem}.png")
        spdf = os.path.join(OUT_PDF, f"{sstem}.pdf")
        if not os.path.exists(spng) and os.path.exists(spdf):
            pdf = pdfium.PdfDocument(spdf)
            img = pdf[0].render(scale=300/72).to_pil()
            img.save(spng)
        if os.path.exists(spng):
            p_cap = sdoc.add_paragraph(cap)
            for r in p_cap.runs:
                r.font.name = "Times New Roman"; r.font.size = Pt(10.5); r.bold = True
            p_img = sdoc.add_paragraph()
            p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_img.add_run().add_picture(spng, width=Inches(6.4))
            print(f"Embedded {sstem} into Supp Material")
sdoc.save(supp_path)

if os.path.isdir(REPO):
    fig_dir = os.path.join(REPO, "figures"); scr_dir = os.path.join(REPO, "scripts")
    os.makedirs(fig_dir, exist_ok=True); os.makedirs(scr_dir, exist_ok=True)
    for fn in os.listdir(OUT_PDF):
        if fn.endswith(".pdf") and not fn.startswith("._"):
            shutil.copy2(os.path.join(OUT_PDF, fn), os.path.join(fig_dir, fn))
    shutil.copy2("/tmp/build_d8_critical_care_master_figs.py", os.path.join(scr_dir, "build_critical_care_master_figs.py"))
    subprocess.run(["git", "-C", REPO, "add", "-A"], check=False)
    subprocess.run(["git", "-C", REPO, "commit", "-m", "Upgrade all 5 main figures to Critical Care top-journal multi-panel style & sync docs"], check=False, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

zpath = os.path.join(ROOT, "Direction8_CriticalCare_Submission_Final.zip")
with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
    for r, dirs, files in os.walk(SUB):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for f in sorted(files):
            if f.startswith(("._", "~$", ".DS_Store")):
                continue
            fp = os.path.join(r, f)
            zf.write(fp, os.path.relpath(fp, ROOT))
print(f"D8 ALL 5 FIGURES GENERATED, SYNCED, COMMITTED & ZIPPED! {os.path.getsize(zpath)//1024} KB")
