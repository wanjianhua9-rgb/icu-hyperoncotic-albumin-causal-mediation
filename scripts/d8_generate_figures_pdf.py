import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

BASE = os.environ.get("RESULTS_DIR", "./results")
CSV_DIR = os.path.join(BASE, "Tables_CSV")
PDF_DIR = os.path.join(BASE, "Figures_PDF")
OPT_DIR = os.path.join(BASE, "Figures_Optimized_TopJournal")
os.makedirs(PDF_DIR, exist_ok=True); os.makedirs(OPT_DIR, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "axes.edgecolor": "#1F2937", "axes.linewidth": 1.15,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.labelsize": 14.5, "axes.titlesize": 15.5, "axes.titleweight": "bold",
    "xtick.labelsize": 12.8, "ytick.labelsize": 12.8, "legend.fontsize": 12.2,
    "figure.titlesize": 17.0, "figure.titleweight": "bold",
    "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.dpi": 300,
    "savefig.bbox": "tight", "savefig.facecolor": "white",
})
NAVY, RED, TEAL, AMBER, BLUE, SLATE = "#1B365D", "#B91C1C", "#0F766E", "#D97706", "#2563EB", "#475569"

def save_fig(fig, stem):
    fig.savefig(os.path.join(PDF_DIR, f"{stem}.pdf"), dpi=300, bbox_inches="tight")
    fig.savefig(os.path.join(OPT_DIR, f"{stem}.pdf"), dpi=300, bbox_inches="tight")
    fig.savefig(os.path.join(OPT_DIR, f"{stem}.png"), dpi=300, bbox_inches="tight")
    plt.close(fig); print(f"D8 Saved {stem}")

t1 = pd.read_csv(os.path.join(CSV_DIR, "Table1_FourDB_Baseline.csv"))
t2 = pd.read_csv(os.path.join(CSV_DIR, "Table2_Phase1_Resuscitation_TTE.csv"))
t3 = pd.read_csv(os.path.join(CSV_DIR, "Table3_Phase2_Causal_Mediation.csv"))
t4 = pd.read_csv(os.path.join(CSV_DIR, "Table4_Mediation_Subgroups.csv"))
ts1 = pd.read_csv(os.path.join(CSV_DIR, "TableS1_NWICU_EMAR_and_Concentration_H2H.csv"))
ts2 = pd.read_csv(os.path.join(CSV_DIR, "TableS2_Phase2_Covariate_Balance.csv"))
ts3 = pd.read_csv(os.path.join(CSV_DIR, "TableS3_Direction8_IV_and_PreservedRenal_Sensitivity.csv"))

# Figure 1: Cohort Selection Flow
fig, ax = plt.subplots(figsize=(13.5, 8.0))
ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis("off")
def box(x, y, w, h, title, body, fc="#EFF6FF", ec=NAVY, tc=NAVY):
    ax.add_patch(mpatches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.6,rounding_size=1.2", facecolor=fc, edgecolor=ec, lw=1.6))
    ax.text(x+w/2, y+h-2.5, title, ha="center", va="top", fontsize=13.5, fontweight="bold", color=tc)
    ax.text(x+w/2, y+h/2-1.8, body, ha="center", va="center", fontsize=11.8, color="#1F2937", linespacing=1.32)
ax.text(50, 97, "Figure 1. Two-Phase Albumin Concentration Target-Trial & Causal Mediation Study Flow", ha="center", va="top", fontsize=16, fontweight="bold", color=NAVY)
box(12, 78, 76, 13, "Four International ICU Databases: Total N = 171,498 Adult Admissions",
    "MIMIC-IV (n = 49,705)  |  eICU-CRD (n = 90,672)  |  SICdb (n = 14,378)  |  NWICU EMAR (n = 16,743)",
    fc="#F1F5F9", ec=NAVY)
ax.annotate("", xy=(28, 60), xytext=(40, 78), arrowprops=dict(arrowstyle="-|>", lw=2.0, color=NAVY))
ax.annotate("", xy=(72, 60), xytext=(60, 78), arrowprops=dict(arrowstyle="-|>", lw=2.0, color=TEAL))
box(4, 34, 44, 26, "Phase 1: Early Resuscitation TTE (0–24 h)",
    "N = 118,737 Eligible Admissions (4 Databases)\n• 4%/5% Iso-oncotic Albumin vs. Crystalloid\n• 20%/25% Hyperoncotic Albumin vs. Crystalloid\n• Exact Overlap Weighting (SMD < 0.005)\n• Outcomes: Mortality, MAKE30, 24–72 h Balance",
    fc="#EFF6FF", ec=NAVY, tc=NAVY)
box(52, 34, 44, 26, "Phase 2: De-resuscitation Mediation (24–120 h)",
    "25,318 Sequential Trials (20,039 Patients; 3 DBs)\n• 20%/25% Albumin + Loop Diuretic vs. Diuretic Alone\n• Natural Interventional Direct (IDE) & Indirect (IIE)\n  Effects via 48-h Net Fluid Balance Mediator\n• Plus NWICU EMAR Concentration Verification",
    fc="#ECFDF5", ec=TEAL, tc=TEAL)
box(14, 6, 72, 18, "Causal Guardrails & Robustness Sensitivity Suite",
    "• Hospital-Preference Instrumental Variable (2SRI, eICU-CRD, F = 2,209.3)  •  Preserved-Renal Subcohort (KDIGO 0)\n• Head-to-Head 20%/25% vs. 4%/5% Albumin Co-Administration (n = 2,589)  •  NWICU Contemporary EMAR Verification",
    fc="#FFFBEB", ec=AMBER, tc="#92400E")
save_fig(fig, "Figure1_Cohort_Selection_Flow")

# Figure 2: Phase 1 Resuscitation Concentration TTE
fig, axes = plt.subplots(1, 2, figsize=(15.5, 6.8), sharey=True)
comps = t2["Comparison"].unique().tolist()[:2]
dbs = t2["Database"].unique().tolist()
for idx, (out, title) in enumerate([("In-Hospital Mortality", "A. Phase 1 In-Hospital Mortality RD (pp)"),
                                    ("MAKE30", "B. Phase 1 MAKE30 RD (pp)")]):
    ax = axes[idx]
    sub = t2[t2["Outcome"] == out]
    rows = []
    for db in dbs:
        for cp in comps:
            r = sub[(sub["Database"] == db) & (sub["Comparison"] == cp)]
            if len(r):
                r = r.iloc[0]
                short_cp = "20%/25% Hyper" if "Hyper" in cp else "4%/5% Iso"
                rows.append((f"{db} | {short_cp}", r["Est_RD_or_Diff"], r["CI_Lo"], r["CI_Hi"], "Hyper" in cp))
    y = np.arange(len(rows))[::-1]
    ax.axvline(0, color="#64748B", linestyle="--", lw=1.3)
    for yi, (lbl, e, lo, hi, is_h) in zip(y, rows):
        col = RED if is_h else TEAL
        ax.errorbar(e, yi, xerr=[[e-lo], [hi-e]], fmt="s" if is_h else "o", color=col, ecolor=col,
                    markersize=8.5, elinewidth=2.0, capsize=4, markeredgecolor="#111827")
        ax.text(hi + 0.4, yi, f"{e:+.2f} pp", va="center", fontsize=11.2, fontweight="bold" if abs(e)>2 else "normal")
    if idx == 0:
        ax.set_yticks(y); ax.set_yticklabels([r[0] for r in rows], fontsize=12.0, fontweight="bold")
    ax.set_xlabel("Overlap-Weighted Risk Difference vs. Crystalloid (pp)")
    ax.set_title(title, pad=10)
    ax.set_xlim(-10, 22)
    ax.grid(axis="x", linestyle=":", alpha=0.4)
fig.suptitle("Figure 2. Phase 1 Early Resuscitation (0–24 h): Iso-Oncotic vs. Hyperoncotic Albumin Target Trials", y=1.01)
save_fig(fig, "Figure2_Phase1_Resuscitation_Concentration_TTE")

# Figure 3: Causal Mediation Decomposition
fig, axes = plt.subplots(1, 2, figsize=(15.0, 6.2))
pooled = t3[t3["Cohort"].str.contains("Pooled", case=False, na=False)].head(3)
ax = axes[0]
x = np.arange(len(pooled)); w = 0.25
for j, (col_e, col_l, col_h, lab, c) in enumerate([
    ("TE_pp", "TE_Lo", "TE_Hi", "Total Effect (TE)", NAVY),
    ("IIE_pp", "IIE_Lo", "IIE_Hi", "Indirect via Fluid Balance (IIE)", AMBER),
    ("IDE_pp", "IDE_Lo", "IDE_Hi", "Direct Osmotic/Renal Effect (IDE)", RED),
]):
    vals = pooled[col_e].values
    lo = vals - pooled[col_l].values
    hi = pooled[col_h].values - vals
    pos = x + (j - 1)*w
    ax.bar(pos, vals, width=w*0.9, color=c, alpha=0.86, edgecolor="#111827", label=lab)
    ax.errorbar(pos, vals, yerr=[lo, hi], fmt="none", ecolor="#111827", elinewidth=1.4, capsize=3.5)
ax.axhline(0, color="#64748B", linestyle="--", lw=1.2)
ax.set_xticks(x); ax.set_xticklabels(pooled["Outcome"], fontweight="bold", fontsize=12.0)
ax.set_ylabel("Risk Difference (percentage points)")
ax.set_title("A. Pooled 3-DB Interventional Mediation Decomposition\n(25,318 Trials; Δ48-h Balance = +0.69 L)")
ax.legend(frameon=True, facecolor="white", loc="upper left")
ax.grid(axis="y", linestyle=":", alpha=0.4)

ax = axes[1]
sub_k = t3[t3["Outcome"] == "MAKE30"].copy()
y = np.arange(len(sub_k))[::-1]
ax.axvline(0, color="#64748B", linestyle="--", lw=1.2)
for yi, (_, r) in zip(y, sub_k.iterrows()):
    ax.errorbar(r["TE_pp"], yi+0.18, xerr=[[r["TE_pp"]-r["TE_Lo"]], [r["TE_Hi"]-r["TE_pp"]]], fmt="o", color=NAVY, markersize=8, capsize=3.5, label="Total Effect (TE)" if yi==y[0] else None)
    ax.errorbar(r["IDE_pp"], yi, xerr=[[r["IDE_pp"]-r["IDE_Lo"]], [r["IDE_Hi"]-r["IDE_pp"]]], fmt="s", color=RED, markersize=8, capsize=3.5, label="Direct Effect (IDE)" if yi==y[0] else None)
    ax.errorbar(r["IIE_pp"], yi-0.18, xerr=[[r["IIE_pp"]-r["IIE_Lo"]], [r["IIE_Hi"]-r["IIE_pp"]]], fmt="D", color=AMBER, markersize=7.5, capsize=3.5, label="Indirect Effect (IIE)" if yi==y[0] else None)
ax.set_yticks(y); ax.set_yticklabels([c.replace(" (MIMIC-IV + eICU-CRD + SICdb)", "") for c in sub_k["Cohort"]], fontsize=11.5, fontweight="bold")
ax.set_xlabel("MAKE30 Risk Difference (pp)")
ax.set_title("B. Cohort-Specific MAKE30 Mediation Decomposition")
ax.legend(frameon=True, facecolor="white", loc="lower right")
ax.grid(axis="x", linestyle=":", alpha=0.4)
fig.suptitle("Figure 3. Phase 2 Causal Mediation Decomposition of Hyperoncotic Albumin + Loop Diuretic Co-Administration", y=1.02)
save_fig(fig, "Figure3_Causal_Mediation_Decomposition")

# Figure 4: Subgroup Mediation Heterogeneity
fig, ax = plt.subplots(figsize=(14.5, 7.2))
y = np.arange(len(t4))[::-1]
ax.axvline(0, color="#64748B", linestyle="--", lw=1.3)
for yi, (_, r) in zip(y, t4.iterrows()):
    ax.errorbar(r["TE_pp"], yi+0.18, xerr=[[r["TE_pp"]-r["TE_Lo"]], [r["TE_Hi"]-r["TE_pp"]]], fmt="o", color=NAVY, markersize=8, capsize=3.5, label="Total Effect (TE)" if yi==y[0] else None)
    ax.errorbar(r["IDE_pp"], yi, xerr=[[r["IDE_pp"]-r["IDE_Lo"]], [r["IDE_Hi"]-r["IDE_pp"]]], fmt="s", color=RED, markersize=8, capsize=3.5, label="Direct Effect (IDE)" if yi==y[0] else None)
    ax.errorbar(r["IIE_pp"], yi-0.18, xerr=[[r["IIE_pp"]-r["IIE_Lo"]], [r["IIE_Hi"]-r["IIE_pp"]]], fmt="D", color=AMBER, markersize=7.5, capsize=3.5, label="Indirect via Fluid Balance (IIE)" if yi==y[0] else None)
ax.set_yticks(y); ax.set_yticklabels(t4["Subgroup"], fontsize=12.0, fontweight="bold")
ax.set_xlabel("Risk Difference (percentage points)")
ax.set_title("Figure 4. Subgroup Mediation Heterogeneity by Baseline Albumin, Fluid Overload & Clinical Phenotype", pad=12)
ax.legend(frameon=True, facecolor="white", loc="lower right")
ax.grid(axis="x", linestyle=":", alpha=0.4)
save_fig(fig, "Figure4_Subgroup_Mediation_Heterogeneity")

# Figure 5: Head-to-Head & NWICU EMAR Validation
fig, ax = plt.subplots(figsize=(14.5, 6.8))
y = np.arange(len(ts1))[::-1]
ax.axvline(0, color="#64748B", linestyle="--", lw=1.3)
for yi, (_, r) in zip(y, ts1.iterrows()):
    col = RED if r["Est"] > 0 and r["P"] < 0.05 else (TEAL if r["Est"] < 0 else NAVY)
    e, lo, hi = r["Est"], r["CI_Lo"], r["CI_Hi"]
    ax.errorbar(e, yi, xerr=[[e-lo], [hi-e]], fmt="o", color=col, ecolor=col, markersize=8.5, elinewidth=2.0, capsize=4, markeredgecolor="#111827")
    ax.text(hi + 0.6, yi, f"{e:+.2f} (P={r['P']:.3f})", va="center", fontsize=11.2, fontweight="bold" if r["P"] < 0.05 else "normal")
ax.set_yticks(y); ax.set_yticklabels([f"{r['Cohort'][:18]} | {r['Comparison'][:26]}\n[{r['Outcome']}]" for _, r in ts1.iterrows()], fontsize=10.5)
ax.set_xlabel("Effect Estimate (RD in pp or Fluid Balance Diff in L)")
ax.set_title("Figure 5. Head-to-Head Concentration Comparison (20%/25% vs. 4%/5%) & NWICU EMAR Validation", pad=12)
ax.grid(axis="x", linestyle=":", alpha=0.4)
save_fig(fig, "Figure5_HeadToHead_and_NWICU_EMAR_Validation")

# Figure S1: Phase 2 Covariate Balance Love Plot
fig, ax = plt.subplots(figsize=(11.5, 6.8))
y = np.arange(len(ts2))[::-1]
ax.axvline(0.10, color=RED, linestyle="--", lw=1.3, label="SMD = 0.10 threshold")
ax.scatter(ts2["SMD_Unweighted"], y, color=RED, s=85, marker="s", label="Unweighted (Raw)", zorder=4)
ax.scatter(ts2["SMD_Overlap_Weighted"], y, color=TEAL, s=90, marker="o", label="Overlap-Weighted (ATO)", zorder=5)
ax.set_yticks(y); ax.set_yticklabels(ts2["Covariate"], fontsize=12.5, fontweight="bold")
ax.set_xlabel("Absolute Standardized Mean Difference (|SMD|)")
ax.set_title("Figure S1. Phase 2 Sequential Target-Trial Covariate Balance Before and After Overlap Weighting", pad=12)
ax.legend(frameon=True, facecolor="white", loc="lower right")
ax.grid(axis="x", linestyle=":", alpha=0.4)
save_fig(fig, "FigureS1_Phase2_Covariate_Balance")

# Figure S2: Hyperoncotic IV & Reverse-Causality Guardrails
fig, ax = plt.subplots(figsize=(14.5, 6.8))
y = np.arange(len(ts3))[::-1]
ax.axvline(0, color="#64748B", linestyle="--", lw=1.3)
for yi, (_, r) in zip(y, ts3.iterrows()):
    e, lo, hi = r["TE_or_RD_pp"], r["CI_Low"], r["CI_High"]
    col = RED if (e > 0 and r["P_Value"] < 0.05) else NAVY
    ax.errorbar(e, yi, xerr=[[e-lo], [hi-e]], fmt="o", color=col, ecolor=col, markersize=8.5, elinewidth=2.0, capsize=4, markeredgecolor="#111827")
    ax.text(hi + 0.6, yi, f"{e:+.2f} pp (P={r['P_Value']:.3f})", va="center", fontsize=11.0, fontweight="bold" if r["P_Value"] < 0.05 else "normal")
ax.set_yticks(y); ax.set_yticklabels([f"{r['Analysis_Type'][:24]} | {r['Stratum'][:26]}\n[{r['Outcome']}]" for _, r in ts3.iterrows()], fontsize=10.5)
ax.set_xlabel("Effect Estimate (percentage points)")
ax.set_title("Figure S2. Hospital-Preference IV (2SRI) & Preserved-Renal (Reverse-Causality) Sensitivity Guardrails", pad=12)
ax.grid(axis="x", linestyle=":", alpha=0.4)
save_fig(fig, "FigureS2_Hyperoncotic_IV_and_ReverseCausality_Guardrails")
print("ALL 7 D8 FIGURES DONE!")
