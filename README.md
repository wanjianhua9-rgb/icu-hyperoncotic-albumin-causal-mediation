# Hyperoncotic (20%/25%) Versus Iso-Oncotic (4%/5%) Albumin Across Early Resuscitation and Loop-Diuretic De-Resuscitation in Critical Illness

> **Reproducible code, aggregate tables and publication figures** for the *Intensive Care Medicine* manuscript:
> **"Hyperoncotic (20%/25%) Versus Iso-Oncotic (4%/5%) Albumin Across Early Resuscitation and Loop-Diuretic De-Resuscitation in Critical Illness: A Four-Database Target Trial Emulation and Non-Overlapping Causal Mediation Study"**
> *(MIMIC-IV v3.1 · eICU-CRD v2.0 · SICdb v1.0.8 · bar-coded NWICU EMAR v0.1.0 · N = 232,916 adult first ICU admissions · overlap weighting (ATO) target trial emulation + non-overlapping AGReMA interventional mediation + 1,000-replicate patient-cluster bootstrap · MIT License)*

Authors: Qiaofeng Chen, Yiji Chen, Huajing Ke, Yingqing Xie, Jiabao Jin, Shixuan Xiong, Liang Xia, Jianhua Wan\* (Intensive Care Unit of Gastroenterology, Department of Gastroenterology, The First Affiliated Hospital, Jiangxi Medical College, Nanchang University, Nanchang, Jiangxi 330006, China). \*Correspondence: ndyfy07545@ncu.edu.cn

![Figure 1](figures/Figure1_Cohort_and_Temporal_Architecture.png)

## Headline findings

1. **Early resuscitation (Phase 1, N = 121,820 eligible target trials).** Iso-oncotic 4%/5% albumin lowered inpatient 30-day mortality (**−5.73 to −6.65 pp**) and persistent MAKE30 (**−3.95 to −6.81 pp**) versus crystalloids in the U.S. cohorts, whereas hyperoncotic 20%/25% albumin **increased persistent MAKE30 in all four databases** (**+5.76 to +7.83 pp**, all *P* ≤ 0.015) and versus 4%/5% albumin (**+4.93 to +8.90 pp**). All contrasts use active-comparator new-user design, prescription time-distribution matching, and overlap weighting over 14 strictly pre-*T0* covariates.
2. **Loop-diuretic de-resuscitation (Phase 2, 27,933 primary 3-database trials among 25,484 patients).** Concomitant 20%/25% albumin **failed to improve 48-h net fluid balance** (+0.10 L; *P* = 0.526), so balance-mediated indirect effects were null (IIE +0.15 pp; *P* = 0.576). Persistent MAKE30 was non-significantly higher (+2.60 pp; *P* = 0.096; between-database *I²* = 70.0%), while **new renal replacement therapy (+1.45 pp; *P* = 0.028)** and **peak-creatinine-doubling MAKE30 (+6.10 pp; *P* = 0.002)** increased through balance-unmediated pathways — including pre-diuretic KDIGO-0 non-oliguric patients (+8.11 pp; *P* = 0.008).
3. **Conclusion.** Hyperoncotic 20%/25% albumin neither outperforms 4%/5% albumin during early resuscitation nor promotes negative-balance diuresis during de-resuscitation, while increasing acute kidney events through fluid-balance–unmediated pathways.

## Data sources (never redistributed here)

| Database | Version | Base cohort | Access |
|---|---|---|---|
| MIMIC-IV | 3.1 | 63,119 | PhysioNet credentialed |
| eICU-CRD | 2.0 | 127,009 | PhysioNet credentialed |
| SICdb | 1.0.8 (Salzburg, Europe) | 20,467 | PhysioNet credentialed |
| NWICU (bar-coded EMAR) | 0.1.0 | 22,321 | PhysioNet credentialed |

Patient-level base / phase-1 / phase-2 extracts and STROBE counts are written to `DERIVED_DIR` and are **excluded from version control**. Only aggregate tables and figures are published.

## Repository layout

```text
icu-hyperoncotic-albumin-causal-mediation/
├── config/paths.example.env          # copy to config/paths.env and edit
├── scripts/
│   ├── _paths.py                     # single source of truth for all paths (env-var driven)
│   ├── extract_all_4db_icm.py        # timestamp-aligned 4-database extraction + STROBE
│   ├── run_causal_mediation_icm.py   # ATO target trials, AGReMA mediation, 1,000-rep bootstrap
│   └── generate_icm_figures.py       # Figures 1-5 and ESM Figures S1-S3 (350 dpi PNG + vector PDF)
├── results/                          # aggregate CSV/JSON tables (safe to publish)
├── figures/                          # publication figures
├── CITATION.cff, LICENSE, README.md, README_zh.md, requirements.txt, run_all.sh
```

## Quick start

**Figures only, straight from the published aggregate `results/`** (no credentialed data needed):

```bash
git clone https://github.com/wanjianhua9-rgb/icu-hyperoncotic-albumin-causal-mediation.git
cd icu-hyperoncotic-albumin-causal-mediation
python -m pip install -r requirements.txt
bash run_all.sh
```

**Full rebuild from the raw databases** (PhysioNet credentialing required):

```bash
cp config/paths.example.env config/paths.env
# edit ICU_DATA_ROOT (and per-database overrides if your mirror differs), then:
set -a; source config/paths.env; set +a
bash run_all.sh --full          # extract -> analyse -> figures
```

Patient-level outputs go to `D8_DATA_DIR` (default `derived/`, git-ignored), aggregate tables to `RESULTS_DIR`, figures to `FIGURES_DIR`. The 1,000-replicate patient-cluster bootstrap dominates the runtime of the analysis stage. Never commit `config/paths.env`.

- **Verified end-to-end.** From the shipped scripts, `run_causal_mediation_icm.py` regenerates all 12 tables byte-identically (534 s, 1,000 cluster bootstraps included) and `generate_icm_figures.py` regenerates all 8 figures pixel-identically to the published versions (2026-12-29 check).

## Result inventory

**Main display items.** Table 1 four-database baseline; Table 2 Phase-1 resuscitation target trial (hyperoncotic vs crystalloid, iso-oncotic vs crystalloid, head-to-head); Table 3 Phase-2 causal mediation (total, indirect and direct effects across mediators and outcomes); Table 4 mediation subgroups with *P*<sub>interaction</sub> and BH-FDR *q*; Figures 1–5.

**Supplementary tables.** S2 Phase-1 sensitivity suite (stabilized IPTW, single-concentration, fixed 24-h landmark, complete repeat creatinine, eICU confirmed infusion); S3 per-database balance and effective sample size; S4 Phase-2 components and sensitivities; S5 head-to-head and NWICU EMAR; S6 guardrails and IV triangulation; S7 Phase-2 covariate balance; S8 IV instrument-balance diagnostics; `master_icm_summary.json` (STROBE counts, heterogeneity, ATO verification).

**ESM figures.** S1 Phase-1 per-database balance and sensitivities; S2 Phase-2 covariate balance; S3 hospital IV and instrument balance.

The manuscript/ESM/cover-letter builders and the Word-table builders are not part of this release; all numbers in the submitted documents are reproducible from `results/` via the scripts above.

## Data and code availability

Code: this repository (MIT). Aggregate tables and figures: included. Patient-level data: not redistributable — obtain MIMIC-IV 3.1, eICU-CRD 2.0, SICdb 1.0.8 and NWICU 0.1.0 from PhysioNet after completing the required training and data-use agreements, then run `bash run_all.sh --full`.

## Citation & license

See `CITATION.cff`; please cite both the article and this repository. Licensed under MIT — see `LICENSE`.

## 中文说明

中文版见 [`README_zh.md`](README_zh.md)。