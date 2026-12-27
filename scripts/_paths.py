#!/usr/bin/env python3
"""
Portable path resolver for Direction 8 (ICM Revision):
Hyperoncotic (20%/25%) vs Iso-oncotic (4%/5%) Albumin Two-Phase Target Trial
Emulation and Longitudinal Causal Interventional Mediation Analysis.
"""
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = REPO_ROOT.parent

DEFAULT_VOLUME_DB = Path("/Volumes/万剑华硬盘/数据库")
ICU_DATA_ROOT = Path(os.environ.get("ICU_DATA_ROOT", str(DEFAULT_VOLUME_DB)))

MIMIC_HOSP = Path(os.environ.get(
    "MIMIC_HOSP_DIR",
    str(ICU_DATA_ROOT / "项目20：公共数据库爬取/raw_data/mimiciv-3.1/hosp")
))
MIMIC_ICU = Path(os.environ.get(
    "MIMIC_ICU_DIR",
    str(ICU_DATA_ROOT / "项目20：公共数据库爬取/raw_data/mimiciv-3.1/icu")
))
EICU_DIR = Path(os.environ.get(
    "EICU_DIR",
    str(ICU_DATA_ROOT / "EICU 2.0数据")
))
SIC_DIR = Path(os.environ.get(
    "SICDB_DIR",
    str(ICU_DATA_ROOT / "SICdb数据库/salzburg-intensive-care-database-sicdb-a-freely-accessible-intensive-care-database-1.0.8/salzburg-intensive-care-database-sicdb-a-freely-accessible-intensive-care-database-1.0.8")
))
NW_HOSP = Path(os.environ.get(
    "NWICU_HOSP_DIR",
    str(ICU_DATA_ROOT / "northwestern-icu-nwicu-database-0.1.0/data/nw_hosp")
))
NW_ICU = Path(os.environ.get(
    "NWICU_ICU_DIR",
    str(ICU_DATA_ROOT / "northwestern-icu-nwicu-database-0.1.0/data/nw_icu")
))

DATA_ICM_DIR = Path(os.environ.get("D8_DATA_DIR", str(PROJECT_ROOT / "data_icm")))
RESULTS_DIR = REPO_ROOT / "results"
FIGURES_DIR = REPO_ROOT / "figures"
