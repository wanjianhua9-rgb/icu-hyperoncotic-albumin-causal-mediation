# Concentration-Specific Effects and Causal Mediation of Hyperoncotic Albumin in Critically Ill Adults

> Official reproducible code, aggregate summary tables, and publication-grade Times New Roman figures for submission to *Critical Care*.

## Study Summary
N = 171,498 admissions across MIMIC-IV, eICU-CRD, SICdb, and NWICU EMAR. Phase 1 early resuscitation TTE (N = 118,737) and Phase 2 sequential target-trial mediation (25,318 trials) decomposing MAKE30 harm (+8.33 pp; IDE +7.70 pp [92.5%]).

## Repository Structure
```text
icu-hyperoncotic-albumin-causal-mediation/
├── config/paths.example.env   # Portable data path template (zero hardcoded local paths)
├── scripts/                   # Extraction, causal modeling, and figure generation scripts
│   ├── _paths.py
│   ├── d8_generate_figures_pdf.py
│   ├── extract_eicu_sicdb_d8.py
│   ├── extract_mimic_nwicu_d8.py
├── results/                   # Aggregate summary CSV/JSON tables (de-identified, no patient-level rows)
├── figures/                   # Publication-grade 300 DPI Times New Roman PDFs & Graphical Abstract
├── requirements.txt
├── run_all.sh
└── LICENSE (MIT)
```

## Quick Start
```bash
pip install -r requirements.txt
export ICU_DATA_ROOT="/path/to/your/physionet_databases"
```

## Data Availability & Ethics
Individual-level ICU datasets (MIMIC-IV, eICU-CRD, HiRID, SICdb, NWICU) are credentialed PhysioNet resources and are **excluded** from this repository via `.gitignore`. Only aggregate summary tables and reproducible code are shared.
