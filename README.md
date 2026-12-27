# Hyperoncotic (20%/25%) Versus Iso-Oncotic (4%/5%) Albumin Across Early Resuscitation and Loop-Diuretic De-Resuscitation in Critical Illness

> Official end-to-end reproducible extraction, time-zero–aligned target trial emulation, non-overlapping interventional causal mediation, and figure/table generation pipeline for submission to ***Intensive Care Medicine***.

## Study Overview
- **Four International ICU Databases (`N = 232,916` adult first ICU admissions, zero post-baseline length-of-stay filtering):** MIMIC-IV v3.1 (`n = 63,119`), eICU-CRD v2.0 (`n = 127,009`), European SICdb v1.0.8 (`n = 20,467`), and contemporary bar-coded NWICU EMAR v0.1.0 (`n = 22,321`).
- **Phase 1 (`N = 121,820`):** Active-comparator new-user early resuscitation target trial (`0–24 h`) with prescription time-distribution matching (PTDM), excluding vasopressor-only stays without documented resuscitation fluid, adjusting exclusively for 14 strictly pre-`T0` covariates via **Overlap Weighting (ATO)** (with stabilized IPTW, pure single-concentration, fixed 24-h landmark, complete repeat-creatinine, and eICU confirmed-infusion sensitivity suites).
- **Phase 2 (`32,967` sequential loop-diuretic trials across `25,484` patients):** Event-anchored de-resuscitation trials at exact loop-diuretic initiation `t_diu` (`24–72 h`) with concomitant exposure `[t_diu - 4 h, T1 = t_diu + 2 h]`, strictly pre-diuretic confounders `<= t_diu` (including pre-12h urine output), post-exposure net fluid balance mediators, **strict non-overlapping 24-h and 48-h AGReMA event-free landmarks**, separate decomposition of canonical SMART persistent MAKE30 vs peak-creatinine MAKE30 and individual components, formal subgroup `P_interaction` with Benjamini–Hochberg FDR `q` values, and **1,000-replicate patient-level cluster bootstrap** inference.

## Repository Structure
```text
icu-hyperoncotic-albumin-causal-mediation/
├── config/paths.example.env                    # Portable database path configuration
├── scripts/
│   ├── _paths.py                               # Portable path resolver
│   ├── extract_all_4db_icm.py                  # Parallel timestamp-aligned 4-DB extraction
│   ├── run_causal_mediation_icm.py             # ATO/IPTW, G-formula mediation & 1,000-rep bootstrap
│   ├── build_icm_word_tables.py                # Automated Springer/ICM three-line Word tables
│   ├── generate_icm_figures.py                 # Unified Figures 1-5 & ESM Figures S1-S3
│   └── build_icm_submission_docs.py            # Deterministic manuscript & ESM assembly
├── results/                                    # De-identified aggregate CSV/JSON outputs
├── figures/                                    # Vector PDF & 350 DPI PNG figures (Fig 1-5, Fig S1-S3)
├── requirements.txt
├── run_all.sh
└── LICENSE
```

## Quick Start
1. **Reproduce all tables and figures directly from aggregate de-identified `results/`:**
   ```bash
   pip install -r requirements.txt
   bash run_all.sh
   ```
2. **Full raw-database extraction + 1,000-replicate bootstrap modeling (requires credentialed PhysioNet datasets):**
   ```bash
   cp config/paths.example.env config/paths.env
   # Edit ICU_DATA_ROOT in config/paths.env
   bash run_all.sh --full
   ```

## Data Governance & Ethics
Individual-level clinical databases (MIMIC-IV, eICU-CRD, SICdb, NWICU) require PhysioNet credentialing and are excluded from version control via `.gitignore`. Only aggregate summary tables and reproducible analytical code are distributed.
