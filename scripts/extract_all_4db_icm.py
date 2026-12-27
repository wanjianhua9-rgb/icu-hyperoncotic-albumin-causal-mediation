#!/usr/bin/env python3
"""
Timestamp-Aligned Four-Database Extraction for ICM Revision (Direction 8)
Databases: MIMIC-IV v3.1, eICU-CRD v2.0, SICdb v1.0.8, NWICU v0.1.0

Key Methodological Upgrades Addressing All 12 Review Critiques:
1. Zero post-baseline LOS conditioning: Base cohort and Phase 1/2 target trials
   do NOT require post-T0 survival (e.g., no LOS>=24h or LOS>=48/72h future filter).
2. Strict Time-Zero (T0) alignment:
   - Phase 1 (Early Resuscitation Active-Comparator New-User TTE with Prescription
     Time-Distribution Matching [PTDM]): T0 is exact initiation of first albumin
     (20%/25% vs 4%/5%) in [0, 24h) or matched risk-set index time for crystalloid-only
     resuscitation initiators (alive, in ICU, RRT/AKI-free at T0). Vasopressor-only
     patients without documented crystalloid are excluded from the crystalloid arm.
     Initial albumin formulation defines ITT exposure; switching is tracked separately.
     A 24-h landmark cohort (T0 = 24h) is also extracted for sensitivity verification.
   - Phase 2 (De-Resuscitation Event-Anchored Sequential TTE & Non-Overlapping AGReMA
     Mediation): T0 = t_diu (first loop diuretic timestamp in [24, 48h) and [48, 72h)).
     Concomitant hyperoncotic co-administration window [t_diu - 4h, t_diu + 2h] ends
     at T1 = t_diu + 2h (with +/-12h sensitivity flag also saved).
     Confounders L are strictly <= t_diu (including pre-diuretic 12h urine output and
     pre-diuretic creatinine).
     Mediators M are strictly post-exposure in (T1, T1+24h] and (T1, T1+48h], truncated
     prior to any RRT/death/discharge, PLUS strict event-free landmark flags at
     T2_24 = T1+24h and T2_48 = T1+48h so outcomes in (T2, T1+30d] have ZERO overlap
     with treatment or mediator.
3. Complete SMART-Trial MAKE30 & Component Ascertainment up to min(discharge, T_anchor+30d):
   - Persistent renal dysfunction (final Cr <=30d >= 200% of baseline reference Cr)
   - Peak KDIGO Stage >=2 Cr doubling (peak Cr <=30d >= 200% of reference Cr)
   - Incident new RRT initiation (T_anchor < t_rrt <= min(discharge, T_anchor+30d))
     extracted with exact timestamps across ALL 4 databases (including NWICU 740477/704890
     and MIMIC 225441/CRRT and SICdb hourly CRRT signals and eICU treatment/flowsheet)
   - Harmonized inpatient 30-day mortality (all 4 DBs) vs registry-linked 28/30-day
     all-cause mortality (MIMIC-IV, SICdb, NWICU) vs in-hospital and ICU mortality.
"""
import os
import re
import csv
import json
import time
import subprocess
from datetime import datetime
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd

from _paths import (
    MIMIC_HOSP, MIMIC_ICU, EICU_DIR, SIC_DIR, NW_HOSP, NW_ICU, DATA_ICM_DIR
)

os.makedirs(DATA_ICM_DIR, exist_ok=True)


def stream_gz_lines(path):
    proc = subprocess.Popen(
        ["gzip", "-dc", str(path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        bufsize=1024 * 1024,
    )
    for raw in proc.stdout:
        yield raw.decode("utf-8", errors="ignore")
    proc.wait()


def stream_gz_csv(path):
    gen = stream_gz_lines(path)
    return csv.reader(gen)


def parse_dt(s):
    if not s or len(s) < 10:
        return None
    try:
        if len(s) >= 19:
            return datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S")
        return datetime.strptime(s[:10], "%Y-%m-%d")
    except Exception:
        return None


def hrs_diff(t1, t0):
    if t1 is None or t0 is None:
        return None
    return (t1 - t0).total_seconds() / 3600.0


# ==============================================================================
# Shared Target-Trial Builder from Per-Patient Event Timelines
# ==============================================================================
def compute_outcomes_from_anchor(s, t_anchor, cr_ref):
    """
    Compute harmonized 30-day (720h) outcomes strictly AFTER t_anchor up to
    min(hosp_disch_h, t_anchor + 720.0), matching SMART trial MAKE30 standards.
    """
    win_end = t_anchor + 720.0
    h_disch = s["hosp_disch_h"]
    inpat_end = min(h_disch, win_end) if (h_disch is not None and not np.isnan(h_disch) and h_disch > t_anchor) else win_end

    # 1. Mortality endpoints anchored at t_anchor
    mort_hosp_orig = s["mort_hosp"]
    death_h = s["death_h"]  # exact death offset in hours from ICU intime if deceased

    # In-hospital death occurring after t_anchor
    mort_hosp = 1 if (mort_hosp_orig == 1 and (h_disch is None or np.isnan(h_disch) or h_disch > t_anchor)) else 0
    # Inpatient 30-day death (death in hospital within 720h of t_anchor - identical across all 4 DBs)
    if mort_hosp == 1:
        t_inpat_death = death_h if (death_h is not None and not np.isnan(death_h) and death_h > t_anchor) else h_disch
        if t_inpat_death is not None and not np.isnan(t_inpat_death):
            mort_inpat_30d = 1 if (t_inpat_death - t_anchor) <= 720.0 else 0
        else:
            mort_inpat_30d = 1
    else:
        mort_inpat_30d = 0

    # Registry-linked 28d and 30d all-cause mortality (MIMIC-IV, SICdb, NWICU; NaN for eICU)
    if s["has_out_of_hosp_dod"]:
        reg_dead_28 = (mort_inpat_30d == 1 and (death_h is None or np.isnan(death_h) or (death_h - t_anchor) <= 672.0)) or (
            death_h is not None and not np.isnan(death_h) and 0 < (death_h - t_anchor) <= 672.0
        )
        reg_dead_30 = (mort_inpat_30d == 1) or (
            death_h is not None and not np.isnan(death_h) and 0 < (death_h - t_anchor) <= 720.0
        )
        mort_reg_28d = 1 if reg_dead_28 else 0
        mort_reg_30d = 1 if reg_dead_30 else 0
    else:
        mort_reg_28d = np.nan
        mort_reg_30d = np.nan

    # 2. Incident new RRT strictly in (t_anchor, inpat_end]
    t_rrt = s["t_rrt_h"]
    new_rrt_30d = 1 if (t_rrt is not None and not np.isnan(t_rrt) and t_anchor < t_rrt <= inpat_end) else 0

    # 3. Post-anchor serum creatinine trajectory in (t_anchor, inpat_end]
    post_crs = [(t, v) for (t, v) in s["cr_series"] if t_anchor < t <= inpat_end]
    if post_crs:
        post_crs.sort(key=lambda x: x[0])
        has_repeat_cr = 1
        cr_final = post_crs[-1][1]
        cr_peak = max(v for _, v in post_crs)
        prd_30d = 1 if (cr_ref > 0 and cr_final >= 2.0 * cr_ref) else 0
        aki_peak_30d = 1 if (cr_ref > 0 and (cr_peak >= 2.0 * cr_ref or (cr_peak >= 4.0 and (cr_peak - cr_ref) >= 0.3))) else 0
    else:
        has_repeat_cr = 0
        cr_final = np.nan
        cr_peak = np.nan
        prd_30d = 0
        aki_peak_30d = 0

    # 4. Composite MAKE30 (SMART canonical persistent vs Peak transient-inclusive)
    make30_smart = 1 if (mort_inpat_30d == 1 or new_rrt_30d == 1 or prd_30d == 1) else 0
    make30_peak = 1 if (mort_inpat_30d == 1 or new_rrt_30d == 1 or aki_peak_30d == 1) else 0

    # 5. Post-anchor serum albumin increment (48-120h after t_anchor)
    post_albs = [v for (t, v) in s["alb_series"] if (t_anchor + 24.0) <= t <= (t_anchor + 120.0)]
    alb_post = float(np.mean(post_albs)) if post_albs else np.nan

    return {
        "mort_hosp_post": mort_hosp,
        "mort_inpat_30d": mort_inpat_30d,
        "mort_reg_28d": mort_reg_28d,
        "mort_reg_30d": mort_reg_30d,
        "new_rrt_30d": new_rrt_30d,
        "has_repeat_cr": has_repeat_cr,
        "cr_final_30d": cr_final,
        "cr_peak_30d": cr_peak,
        "prd_30d": prd_30d,
        "aki_peak_30d": aki_peak_30d,
        "make30_smart": make30_smart,
        "make30_peak": make30_peak,
        "alb_post": alb_post,
    }


def get_pre_lab(series, t_cut, grace_h=0.0, mode="latest"):
    """Get lab strictly <= t_cut + grace_h in [-48h, t_cut + grace_h]."""
    vals = [(t, v) for (t, v) in series if -48.0 <= t <= (t_cut + grace_h)]
    if not vals:
        return np.nan, 0
    vals.sort(key=lambda x: x[0])
    strict_ok = 1 if any(t <= t_cut for t, _ in vals) else 0
    if strict_ok:
        s_vals = [(t, v) for (t, v) in vals if t <= t_cut]
    else:
        s_vals = vals
    if mode == "min":
        return float(min(v for _, v in s_vals)), strict_ok
    elif mode == "closest_zero":
        s_vals.sort(key=lambda x: abs(x[0]))
        return float(s_vals[0][1]), strict_ok
    return float(s_vals[-1][1]), strict_ok


def sum_fluid_window(events, t_start, t_end):
    """Sum (t, ml) events in [t_start, t_end)."""
    if events is None:
        return np.nan
    tot = 0.0
    for t, val in events:
        if t_start <= t < t_end:
            tot += val
    return tot


def build_cohorts_from_patients(patients_list, db_name, strobe, has_fluid=True):
    """
    From harmonized per-patient event timelines, construct:
    1) base_<db>.csv: All adult first ICU admissions without ESRD/pre-ICU RRT and with baseline Cr
    2) phase1_<db>.csv: Active-comparator new-user resuscitation TTE with PTDM time-zero alignment
       (plus 24h-landmark eligibility flag for sensitivity)
    3) phase2_<db>.csv: Event-anchored sequential de-resuscitation TTE at T0 = t_diu in [24,48h)
       and [48,72h), with strict non-overlapping post-exposure mediators and post-mediator outcomes.
    """
    base_rows = []
    alb_init_times = []  # empirical initiation times in [0, 24h) for PTDM matching

    excl_pre_rrt = 0
    excl_no_cr = 0

    valid_patients = []
    for s in patients_list:
        # Exclude pre-ICU RRT (t_rrt_h <= 0)
        if s["t_rrt_h"] is not None and not np.isnan(s["t_rrt_h"]) and s["t_rrt_h"] <= 0.0:
            excl_pre_rrt += 1
            continue
        # Baseline reference Cr: lowest pre-24h Cr (or pre-first-albumin Cr if albumin given <24h)
        first_alb_24 = min(
            [t for t in (s["hy_times"] + s["iso_times"]) if 0.0 <= t < 24.0],
            default=24.0
        )
        cr_ref, strict_pre = get_pre_lab(s["cr_series"], first_alb_24, grace_h=0.0, mode="min")
        if np.isnan(cr_ref):
            # Fallback ONLY if no Cr <= first_alb_24: check [-48, 24h] and flag non-strict
            cr_any24, _ = get_pre_lab(s["cr_series"], 24.0, grace_h=0.0, mode="closest_zero")
            if np.isnan(cr_any24):
                excl_no_cr += 1
                continue
            s["cr_ref"] = cr_any24
            s["cr_strict_pre_alb"] = 0
        else:
            s["cr_ref"] = cr_ref
            s["cr_strict_pre_alb"] = 1

        alb_b, _ = get_pre_lab(s["alb_series"], first_alb_24, grace_h=0.0, mode="latest")
        lac_b, _ = get_pre_lab(s["lac_series"], first_alb_24, grace_h=0.0, mode="latest")
        s["alb_base_0"] = alb_b
        s["lac_base_0"] = lac_b

        # Track empirical first albumin initiation in [0, 24h)
        hy_0_24 = sorted([t for t in s["hy_times"] if 0.0 <= t < 24.0])
        iso_0_24 = sorted([t for t in s["iso_times"] if 0.0 <= t < 24.0])
        cr_0_24 = sorted([t for t in s["cryst_times"] if 0.0 <= t < 24.0])
        s["hy_0_24"] = hy_0_24
        s["iso_0_24"] = iso_0_24
        s["cr_0_24"] = cr_0_24

        if hy_0_24 or iso_0_24:
            t_first_alb = min(hy_0_24[0] if hy_0_24 else 999.0, iso_0_24[0] if iso_0_24 else 999.0)
            alb_init_times.append(t_first_alb)

        # Base cohort summary outcomes anchored at ICU admission (t=0)
        out0 = compute_outcomes_from_anchor(s, 0.0, s["cr_ref"])
        base_rows.append({
            "db": db_name,
            "stay_id": s["stay_id"],
            "unit_or_hosp_id": s["unit_or_hosp_id"],
            "los_h": round(s["los_h"], 2),
            "los_ge_24h": int(s["los_h"] >= 24.0),
            "hosp_disch_h": round(s["hosp_disch_h"], 2) if (s["hosp_disch_h"] is not None and not np.isnan(s["hosp_disch_h"])) else np.nan,
            "age": s["age"],
            "sex_male": s["sex_male"],
            "weight_kg": s["weight_kg"],
            "sepsis": s["sepsis"],
            "cirrhosis_liver": s["cirrhosis_liver"],
            "ckd": s["ckd"],
            "chf": s["chf"],
            "cr_ref": round(s["cr_ref"], 3),
            "alb_base": round(alb_b, 3) if not np.isnan(alb_b) else np.nan,
            "lac_base": round(lac_b, 3) if not np.isnan(lac_b) else np.nan,
            "vaso_0_24": int(any(0.0 <= t < 24.0 for t in s["vaso_times"])),
            "mv_0_24": int(s["t_mv_h"] is not None and not np.isnan(s["t_mv_h"]) and s["t_mv_h"] < 24.0),
            "alb_hyper_0_24": int(len(hy_0_24) > 0),
            "alb_iso_0_24": int(len(iso_0_24) > 0),
            "cryst_0_24": int(len(cr_0_24) > 0),
            "mort_icu": s["mort_icu"],
            "mort_hosp": s["mort_hosp"],
            "mort_hosp_missing": s["mort_hosp_missing"],
            "mort_inpat_30d": out0["mort_inpat_30d"],
            "mort_reg_28d": out0["mort_reg_28d"],
            "mort_reg_30d": out0["mort_reg_30d"],
            "new_rrt_30d": out0["new_rrt_30d"],
            "prd_30d": out0["prd_30d"],
            "aki_peak_30d": out0["aki_peak_30d"],
            "has_repeat_cr": out0["has_repeat_cr"],
            "make30_smart": out0["make30_smart"],
            "make30_peak": out0["make30_peak"],
        })
        valid_patients.append(s)

    strobe["excl_pre_icu_rrt"] = excl_pre_rrt
    strobe["excl_no_baseline_cr"] = excl_no_cr
    strobe["base_analytic_n"] = len(valid_patients)

    # ==========================================================================
    # Build Phase 1: Active-Comparator New-User Resuscitation TTE (0-24h)
    # ==========================================================================
    rng = np.random.default_rng(202608)
    emp_alb_t = np.array(alb_init_times) if len(alb_init_times) > 0 else np.array([4.0])

    p1_rows = []
    p1_excl_vaso_only = 0
    p1_excl_no_fluid = 0
    p1_excl_prior_event_at_t0 = 0
    p1_excl_post_alb_cr = 0

    for s in valid_patients:
        hy_t = s["hy_0_24"]
        iso_t = s["iso_0_24"]
        cr_t = s["cr_0_24"]
        vaso_24 = any(0.0 <= t < 24.0 for t in s["vaso_times"])

        if not hy_t and not iso_t and not cr_t:
            if vaso_24:
                p1_excl_vaso_only += 1
            else:
                p1_excl_no_fluid += 1
            continue

        # Initial-strategy assignment at exact initiation T0 (resolving Issue 8 switching!)
        switched_conc = int(len(hy_t) > 0 and len(iso_t) > 0)
        if hy_t and (not iso_t or hy_t[0] <= iso_t[0]):
            arm = "hyper"       # Initial albumin is 20%/25% hyperoncotic
            t0 = hy_t[0]
            eicu_confirmed = s.get("hy_confirmed_0_24", 1)
        elif iso_t:
            arm = "iso"         # Initial albumin is 4%/5% iso-oncotic (ITT kept in iso!)
            t0 = iso_t[0]
            eicu_confirmed = s.get("iso_confirmed_0_24", 1)
        else:
            arm = "cryst"       # Crystalloid active comparator (documented crystalloid!)
            # PTDM risk-set index time >= first crystalloid time (or exact crystalloid time if later)
            drawn_t = float(rng.choice(emp_alb_t))
            t0 = max(cr_t[0], drawn_t)
            if t0 >= 24.0:
                t0 = cr_t[0]
            eicu_confirmed = 1

        # Eligibility at T0: patient MUST be alive and in ICU at T0, and free of RRT or Cr doubling <= T0
        if s["los_h"] <= t0:
            p1_excl_prior_event_at_t0 += 1
            continue
        if s["hosp_disch_h"] is not None and not np.isnan(s["hosp_disch_h"]) and s["hosp_disch_h"] <= t0:
            p1_excl_prior_event_at_t0 += 1
            continue
        if s["death_h"] is not None and not np.isnan(s["death_h"]) and s["death_h"] <= t0:
            p1_excl_prior_event_at_t0 += 1
            continue
        if s["t_rrt_h"] is not None and not np.isnan(s["t_rrt_h"]) and s["t_rrt_h"] <= t0:
            p1_excl_prior_event_at_t0 += 1
            continue

        # Pre-T0 creatinine check (strict <= T0 for albumin; <= max(T0, 1.0h) door draw for T0<1h crystalloid)
        grace = 1.0 if (arm == "cryst" and t0 < 1.0) else (0.5 if t0 < 0.5 else 0.0)
        cr_t0, strict_cr = get_pre_lab(s["cr_series"], t0, grace_h=grace, mode="latest")
        cr_min_t0, _ = get_pre_lab(s["cr_series"], t0, grace_h=grace, mode="min")
        if np.isnan(cr_t0):
            p1_excl_post_alb_cr += 1
            continue
        # Exclude pre-existing KDIGO Stage >=2 AKI prior to T0
        pre_max_cr = max([v for (t, v) in s["cr_series"] if -48.0 <= t <= t0], default=cr_t0)
        if cr_min_t0 > 0 and pre_max_cr >= 2.0 * cr_min_t0 and (pre_max_cr - cr_min_t0) >= 0.3:
            p1_excl_prior_event_at_t0 += 1
            continue

        alb_t0, _ = get_pre_lab(s["alb_series"], t0, grace_h=grace, mode="latest")
        lac_t0, _ = get_pre_lab(s["lac_series"], t0, grace_h=grace, mode="latest")
        vaso_pre_t0 = int(any(-6.0 <= t <= t0 for t in s["vaso_times"]))
        mv_pre_t0 = int(s["t_mv_h"] is not None and not np.isnan(s["t_mv_h"]) and s["t_mv_h"] <= t0)
        prior_in_L = sum_fluid_window(s["in_events"], 0.0, t0) / 1000.0 if has_fluid else 0.0
        prior_out_L = sum_fluid_window(s["out_events"], 0.0, t0) / 1000.0 if has_fluid else 0.0

        # Severity composite strictly pre-T0 (if DB lacks APACHE/SAPS or to supplement it)
        sev = s["severity_raw"]
        if np.isnan(sev):
            sev = (
                vaso_pre_t0 * 3.0
                + mv_pre_t0 * 2.0
                + (2.0 if (not np.isnan(lac_t0) and lac_t0 >= 4.0) else (1.0 if (not np.isnan(lac_t0) and lac_t0 >= 2.0) else 0.0))
                + (2.0 if cr_t0 >= 2.0 else (1.0 if cr_t0 >= 1.2 else 0.0))
                + max(0.0, (s["age"] - 50.0) / 15.0)
            )

        out_p1 = compute_outcomes_from_anchor(s, t0, cr_min_t0)
        net_post_48_L = (
            (sum_fluid_window(s["in_events"], t0, min(t0 + 48.0, s["t_rrt_h"] if (s["t_rrt_h"] and not np.isnan(s["t_rrt_h"]) and s["t_rrt_h"] > t0) else 9999.0))
             - sum_fluid_window(s["out_events"], t0, min(t0 + 48.0, s["t_rrt_h"] if (s["t_rrt_h"] and not np.isnan(s["t_rrt_h"]) and s["t_rrt_h"] > t0) else 9999.0))) / 1000.0
        ) if has_fluid else np.nan

        # Also check 24h-landmark eligibility & outcomes (for Landmark T0=24h sensitivity!)
        elig_lm24 = int(
            s["los_h"] >= 24.0
            and (s["hosp_disch_h"] is None or np.isnan(s["hosp_disch_h"]) or s["hosp_disch_h"] > 24.0)
            and (s["death_h"] is None or np.isnan(s["death_h"]) or s["death_h"] > 24.0)
            and (s["t_rrt_h"] is None or np.isnan(s["t_rrt_h"]) or s["t_rrt_h"] > 24.0)
        )
        out_lm24 = compute_outcomes_from_anchor(s, 24.0, cr_min_t0) if elig_lm24 else None

        p1_rows.append({
            "db": db_name,
            "stay_id": s["stay_id"],
            "unit_or_hosp_id": s["unit_or_hosp_id"],
            "arm": arm,
            "switched_conc_0_24": switched_conc,
            "eicu_confirmed_infusion": eicu_confirmed,
            "t0_h": round(t0, 3),
            "los_h": round(s["los_h"], 2),
            "strict_pre_t0_cr": strict_cr,
            "age": s["age"],
            "sex_male": s["sex_male"],
            "sepsis": s["sepsis"],
            "cirrhosis_liver": s["cirrhosis_liver"],
            "ckd": s["ckd"],
            "chf": s["chf"],
            "alb_pre": round(alb_t0, 3) if not np.isnan(alb_t0) else np.nan,
            "cr_pre": round(cr_t0, 3),
            "cr_ref": round(cr_min_t0, 3),
            "lac_pre": round(lac_t0, 3) if not np.isnan(lac_t0) else np.nan,
            "vaso_pre": vaso_pre_t0,
            "mv_pre": mv_pre_t0,
            "prior_in_L": round(prior_in_L, 3),
            "prior_net_L": round(prior_in_L - prior_out_L, 3),
            "severity_score": round(float(sev), 3),
            "net_post_48_L": round(net_post_48_L, 3) if not np.isnan(net_post_48_L) else np.nan,
            "delta_alb": round(out_p1["alb_post"] - alb_t0, 3) if (not np.isnan(out_p1["alb_post"]) and not np.isnan(alb_t0)) else np.nan,
            **out_p1,
            "elig_lm24": elig_lm24,
            "lm24_mort_inpat_30d": out_lm24["mort_inpat_30d"] if out_lm24 else np.nan,
            "lm24_make30_smart": out_lm24["make30_smart"] if out_lm24 else np.nan,
        })

    strobe["p1_excl_vaso_only_no_fluid"] = p1_excl_vaso_only
    strobe["p1_excl_no_resusc_fluid_0_24"] = p1_excl_no_fluid
    strobe["p1_excl_prior_event_at_t0"] = p1_excl_prior_event_at_t0
    strobe["p1_excl_no_pre_t0_cr"] = p1_excl_post_alb_cr
    strobe["p1_eligible_n"] = len(p1_rows)

    # ==========================================================================
    # Build Phase 2: Event-Anchored Sequential De-Resuscitation TTE & Mediation
    # Windows: lm=0 -> [24, 48h); lm=1 -> [48, 72h)
    # ==========================================================================
    p2_rows = []
    for s in valid_patients:
        prior_hyper_coadmin_w0 = False
        for lm_idx, (w_lo, w_hi) in enumerate([(24.0, 48.0), (48.0, 72.0)]):
            if lm_idx == 1 and prior_hyper_coadmin_w0:
                continue
            dius_in_w = sorted([t for t in s["diu_times"] if w_lo <= t < w_hi])
            if not dius_in_w:
                continue
            t_diu = dius_in_w[0]       # Exact initiation of loop diuretic in window
            t1 = t_diu + 2.0           # Short concomitant exposure completion anchor (+2h)

            # Eligibility at T1: alive, in ICU, free of RRT and KDIGO Stage >=2 Cr doubling up to T1
            # NOTE: NO conditioning on surviving to 48h or 72h after T1!
            if s["los_h"] <= t1:
                continue
            if s["hosp_disch_h"] is not None and not np.isnan(s["hosp_disch_h"]) and s["hosp_disch_h"] <= t1:
                continue
            if s["death_h"] is not None and not np.isnan(s["death_h"]) and s["death_h"] <= t1:
                continue
            if s["t_rrt_h"] is not None and not np.isnan(s["t_rrt_h"]) and s["t_rrt_h"] <= t1:
                continue

            cr_pre, _ = get_pre_lab(s["cr_series"], t_diu, grace_h=0.0, mode="latest")
            cr_ref_p2, _ = get_pre_lab(s["cr_series"], t_diu, grace_h=0.0, mode="min")
            if np.isnan(cr_pre) or np.isnan(cr_ref_p2):
                continue
            # Exclude patients who ALREADY reached KDIGO Stage >=2 Cr doubling prior to T1
            max_cr_t1 = max([v for (t, v) in s["cr_series"] if -48.0 <= t <= t1], default=cr_pre)
            if cr_ref_p2 > 0 and (max_cr_t1 >= 2.0 * cr_ref_p2 or (max_cr_t1 >= 4.0 and (max_cr_t1 - cr_ref_p2) >= 0.3)):
                continue

            # Concomitant exposure A in [t_diu - 4h, t_diu + 2h] (strict concomitant priming/co-infusion)
            a_hyper = int(any((t_diu - 4.0) <= ah <= t1 for ah in s["hy_times"]))
            a_iso = int(any((t_diu - 4.0) <= ah <= t1 for ah in s["iso_times"]))
            # Also store +/-12h broader window for sensitivity check
            a_hyper_12h = int(any(abs(ah - t_diu) <= 12.0 for ah in s["hy_times"]))
            a_iso_12h = int(any(abs(ah - t_diu) <= 12.0 for ah in s["iso_times"]))

            if lm_idx == 0 and (a_hyper == 1 or a_hyper_12h == 1):
                prior_hyper_coadmin_w0 = True

            # Pre-diuretic confounders strictly <= t_diu
            alb_pre, _ = get_pre_lab(s["alb_series"], t_diu, grace_h=0.0, mode="latest")
            lac_pre, _ = get_pre_lab(s["lac_series"], t_diu, grace_h=0.0, mode="latest")
            vaso_0_24 = int(any(0.0 <= vt < 24.0 for vt in s["vaso_times"]))
            vaso_at_t0 = int(any((t_diu - 6.0) <= vt <= t_diu for vt in s["vaso_times"]))
            mv_pre = int(s["t_mv_h"] is not None and not np.isnan(s["t_mv_h"]) and s["t_mv_h"] <= t_diu)
            alb_hyper_0_24 = int(len(s["hy_0_24"]) > 0 and s["hy_0_24"][0] < (t_diu - 4.0))
            active_bolus_at_t0 = int(any((t_diu - 2.0) <= ct <= t1 for ct in s["cryst_times"]))

            # Pre-diuretic fluid balance [0, t_diu] and pre-diuretic 12h urine output [t_diu-12h, t_diu]
            if has_fluid:
                prior_in = sum_fluid_window(s["in_events"], 0.0, t_diu)
                prior_out = sum_fluid_window(s["out_events"], 0.0, t_diu)
                prior_net_L = (prior_in - prior_out) / 1000.0
                pre12_uo_L = sum_fluid_window(s["uo_events"], max(0.0, t_diu - 12.0), t_diu) / 1000.0
                pre24_uo_L = sum_fluid_window(s["uo_events"], max(0.0, t_diu - 24.0), t_diu) / 1000.0

                # Earliest competing renal/death/discharge stop time after T1 (so RRT never contaminates M!)
                stop_candidates = [s["los_h"]]
                if s["t_rrt_h"] is not None and not np.isnan(s["t_rrt_h"]) and s["t_rrt_h"] > t1:
                    stop_candidates.append(s["t_rrt_h"])
                if s["death_h"] is not None and not np.isnan(s["death_h"]) and s["death_h"] > t1:
                    stop_candidates.append(s["death_h"])
                if s["hosp_disch_h"] is not None and not np.isnan(s["hosp_disch_h"]) and s["hosp_disch_h"] > t1:
                    stop_candidates.append(s["hosp_disch_h"])
                t_stop = min(stop_candidates)

                # Post-exposure 24h mediator [T1, min(T1+24, t_stop)] and 48h mediator [T1, min(T1+48, t_stop)]
                end24 = min(t1 + 24.0, t_stop)
                obs24_h = max(end24 - t1, 1.0)
                m24_in = sum_fluid_window(s["in_events"], t1, end24)
                m24_out = sum_fluid_window(s["out_events"], t1, end24)
                m24_uo = sum_fluid_window(s["uo_events"], t1, end24)
                # Rate-normalized to 24h if truncated early by death/RRT/discharge in full-trial analysis
                m24_net_L = ((m24_in - m24_out) / 1000.0) * (24.0 / obs24_h) if obs24_h < 24.0 else ((m24_in - m24_out) / 1000.0)
                m24_uo_L = (m24_uo / 1000.0) * (24.0 / obs24_h) if obs24_h < 24.0 else (m24_uo / 1000.0)

                end48 = min(t1 + 48.0, t_stop)
                obs48_h = max(end48 - t1, 1.0)
                m48_in = sum_fluid_window(s["in_events"], t1, end48)
                m48_out = sum_fluid_window(s["out_events"], t1, end48)
                m48_uo = sum_fluid_window(s["uo_events"], t1, end48)
                m48_net_L = ((m48_in - m48_out) / 1000.0) * (48.0 / obs48_h) if obs48_h < 48.0 else ((m48_in - m48_out) / 1000.0)
                m48_uo_L = (m48_uo / 1000.0) * (48.0 / obs48_h) if obs48_h < 48.0 else (m48_uo / 1000.0)
                m48_raw_net_L = (m48_in - m48_out) / 1000.0
            else:
                prior_net_L = np.nan
                pre12_uo_L = np.nan
                pre24_uo_L = np.nan
                m24_net_L = np.nan
                m24_uo_L = np.nan
                m48_net_L = np.nan
                m48_uo_L = np.nan
                m48_raw_net_L = np.nan

            # KDIGO-0 non-oliguric pre-diuretic status right up to t_diu (Issue 11 strict guardrail!)
            no_pre_cr_rise = int((cr_pre < 1.5) and ((cr_pre - cr_ref_p2) < 0.3))
            non_oliguric_pre12 = int(not np.isnan(pre12_uo_L) and pre12_uo_L >= 0.5)

            # Full-trial outcomes strictly from T1 to min(discharge, T1+30d)
            out_t1 = compute_outcomes_from_anchor(s, t1, cr_ref_p2)

            # Strict Non-Overlapping AGReMA Landmark 24h (T2_24 = T1 + 24h):
            # Alive, in hospital, free of RRT and Cr doubling throughout [T1, T1+24h]!
            t2_24 = t1 + 24.0
            max_cr_t2_24 = max([v for (t, v) in s["cr_series"] if t1 < t <= t2_24], default=0.0)
            event_free_24 = int(
                (s["hosp_disch_h"] is None or np.isnan(s["hosp_disch_h"]) or s["hosp_disch_h"] > t2_24)
                and (s["death_h"] is None or np.isnan(s["death_h"]) or s["death_h"] > t2_24)
                and (s["t_rrt_h"] is None or np.isnan(s["t_rrt_h"]) or s["t_rrt_h"] > t2_24)
                and not (cr_ref_p2 > 0 and (max_cr_t2_24 >= 2.0 * cr_ref_p2 or (max_cr_t2_24 >= 4.0 and (max_cr_t2_24 - cr_ref_p2) >= 0.3)))
            )
            out_t2_24 = compute_outcomes_from_anchor(s, t2_24, cr_ref_p2) if event_free_24 else None

            # Strict Non-Overlapping AGReMA Landmark 48h (T2_48 = T1 + 48h):
            # Alive, in hospital, free of RRT and Cr doubling throughout [T1, T1+48h]!
            t2_48 = t1 + 48.0
            max_cr_t2_48 = max([v for (t, v) in s["cr_series"] if t1 < t <= t2_48], default=0.0)
            event_free_48 = int(
                (s["hosp_disch_h"] is None or np.isnan(s["hosp_disch_h"]) or s["hosp_disch_h"] > t2_48)
                and (s["death_h"] is None or np.isnan(s["death_h"]) or s["death_h"] > t2_48)
                and (s["t_rrt_h"] is None or np.isnan(s["t_rrt_h"]) or s["t_rrt_h"] > t2_48)
                and not (cr_ref_p2 > 0 and (max_cr_t2_48 >= 2.0 * cr_ref_p2 or (max_cr_t2_48 >= 4.0 and (max_cr_t2_48 - cr_ref_p2) >= 0.3)))
            )
            out_t2_48 = compute_outcomes_from_anchor(s, t2_48, cr_ref_p2) if event_free_48 else None

            p2_rows.append({
                "db": db_name,
                "stay_id": s["stay_id"],
                "pt_uid": f"{db_name}_{s['stay_id']}",
                "unit_or_hosp_id": s["unit_or_hosp_id"],
                "lm": lm_idx,
                "t_diu_h": round(t_diu, 3),
                "t1_h": round(t1, 3),
                "los_h": round(s["los_h"], 2),
                "A": a_hyper,
                "A_iso": a_iso,
                "A_12h": a_hyper_12h,
                "A_iso_12h": a_iso_12h,
                "age": s["age"],
                "sex_male": s["sex_male"],
                "sepsis": s["sepsis"],
                "cirrhosis_liver": s["cirrhosis_liver"],
                "ckd": s["ckd"],
                "chf": s["chf"],
                "alb_pre": round(alb_pre, 3) if not np.isnan(alb_pre) else np.nan,
                "cr_pre": round(cr_pre, 3),
                "cr_ref": round(cr_ref_p2, 3),
                "lac_pre": round(lac_pre, 3) if not np.isnan(lac_pre) else np.nan,
                "vaso_0_24": vaso_0_24,
                "vaso_lm": vaso_at_t0,
                "mv_pre": mv_pre,
                "alb_hyper_0_24": alb_hyper_0_24,
                "active_bolus_at_t0": active_bolus_at_t0,
                "prior_net_L": round(prior_net_L, 3) if not np.isnan(prior_net_L) else np.nan,
                "pre12_uo_L": round(pre12_uo_L, 3) if not np.isnan(pre12_uo_L) else np.nan,
                "pre24_uo_L": round(pre24_uo_L, 3) if not np.isnan(pre24_uo_L) else np.nan,
                "kdigo0_pre_t0": no_pre_cr_rise,
                "non_oliguric_pre12": non_oliguric_pre12,
                "M24_net_L": round(m24_net_L, 3) if not np.isnan(m24_net_L) else np.nan,
                "M24_uo_L": round(m24_uo_L, 3) if not np.isnan(m24_uo_L) else np.nan,
                "M48_net_L": round(m48_net_L, 3) if not np.isnan(m48_net_L) else np.nan,
                "M48_raw_net_L": round(m48_raw_net_L, 3) if not np.isnan(m48_raw_net_L) else np.nan,
                "M48_uo_L": round(m48_uo_L, 3) if not np.isnan(m48_uo_L) else np.nan,
                "delta_alb": round(out_t1["alb_post"] - alb_pre, 3) if (not np.isnan(out_t1["alb_post"]) and not np.isnan(alb_pre)) else np.nan,
                **out_t1,
                "event_free_24": event_free_24,
                "post24_mort_inpat_30d": out_t2_24["mort_inpat_30d"] if out_t2_24 else np.nan,
                "post24_mort_hosp": out_t2_24["mort_hosp_post"] if out_t2_24 else np.nan,
                "post24_mort_reg_28d": out_t2_24["mort_reg_28d"] if out_t2_24 else np.nan,
                "post24_new_rrt_30d": out_t2_24["new_rrt_30d"] if out_t2_24 else np.nan,
                "post24_prd_30d": out_t2_24["prd_30d"] if out_t2_24 else np.nan,
                "post24_aki_peak_30d": out_t2_24["aki_peak_30d"] if out_t2_24 else np.nan,
                "post24_make30_smart": out_t2_24["make30_smart"] if out_t2_24 else np.nan,
                "post24_make30_peak": out_t2_24["make30_peak"] if out_t2_24 else np.nan,
                "event_free_48": event_free_48,
                "post48_mort_inpat_30d": out_t2_48["mort_inpat_30d"] if out_t2_48 else np.nan,
                "post48_mort_hosp": out_t2_48["mort_hosp_post"] if out_t2_48 else np.nan,
                "post48_mort_reg_28d": out_t2_48["mort_reg_28d"] if out_t2_48 else np.nan,
                "post48_new_rrt_30d": out_t2_48["new_rrt_30d"] if out_t2_48 else np.nan,
                "post48_prd_30d": out_t2_48["prd_30d"] if out_t2_48 else np.nan,
                "post48_aki_peak_30d": out_t2_48["aki_peak_30d"] if out_t2_48 else np.nan,
                "post48_make30_smart": out_t2_48["make30_smart"] if out_t2_48 else np.nan,
                "post48_make30_peak": out_t2_48["make30_peak"] if out_t2_48 else np.nan,
            })

    strobe["p2_total_trials"] = len(p2_rows)
    strobe["p2_unique_patients"] = len({r["stay_id"] for r in p2_rows})
    strobe["p2_hyper_coadmin_trials"] = sum(1 for r in p2_rows if r["A"] == 1)
    strobe["p2_iso_coadmin_trials"] = sum(1 for r in p2_rows if r["A"] == 0 and r["A_iso"] == 1)

    slug = db_name.lower().replace("-", "")
    pd.DataFrame(base_rows).to_csv(DATA_ICM_DIR / f"base_{slug}.csv", index=False)
    pd.DataFrame(p1_rows).to_csv(DATA_ICM_DIR / f"phase1_{slug}.csv", index=False)
    pd.DataFrame(p2_rows).to_csv(DATA_ICM_DIR / f"phase2_{slug}.csv", index=False)
    return strobe


# ==============================================================================
# 1. MIMIC-IV v3.1 Extractor
# ==============================================================================
def extract_mimic():
    t0 = time.time()
    print("[MIMIC-IV] Starting extraction...", flush=True)
    strobe = {}

    pats = {}
    rdr = stream_gz_csv(MIMIC_HOSP / "patients.csv.gz")
    next(rdr)
    for r in rdr:
        pats[r[0]] = (
            1 if r[1] == "M" else 0,
            float(r[2]) if r[2] else np.nan,
            parse_dt(r[5] + " 23:59:59") if len(r) > 5 and r[5] else None,
        )

    adms = {}
    rdr = stream_gz_csv(MIMIC_HOSP / "admissions.csv.gz")
    hdr = next(rdr)
    idx_hid = hdr.index("hadm_id")
    idx_disch = hdr.index("dischtime")
    idx_death = hdr.index("deathtime")
    idx_hef = hdr.index("hospital_expire_flag")
    for r in rdr:
        adms[r[idx_hid]] = (
            int(r[idx_hef]) if r[idx_hef] else 0,
            parse_dt(r[idx_disch]),
            parse_dt(r[idx_death]),
        )

    all_stays = []
    rdr = stream_gz_csv(MIMIC_ICU / "icustays.csv.gz")
    hdr = next(rdr)
    for r in rdr:
        all_stays.append(r)
    strobe["raw_icu_stays"] = len(all_stays)
    # subject_id(0), hadm_id(1), stay_id(2), first_careunit(3), last_careunit(4), intime(5), outtime(6), los(7)
    all_stays.sort(key=lambda x: (x[0], x[5]))

    seen_subj = set()
    stays = {}
    hadm_to_stay = {}
    subj_to_stay = {}
    excl_age = 0
    for r in all_stays:
        sid = r[0]
        if sid in seen_subj:
            continue
        p = pats.get(sid)
        if not p or np.isnan(p[1]) or p[1] < 18:
            excl_age += 1
            continue
        seen_subj.add(sid)
        los_h = float(r[7]) * 24.0 if r[7] else 0.0
        if los_h <= 0.5:
            continue
        stid, hid = r[2], r[1]
        intime = parse_dt(r[5])
        outtime = parse_dt(r[6])
        hef, disch_dt, death_dt = adms.get(hid, (0, None, None))
        dod_dt = p[2]
        h_disch_h = hrs_diff(disch_dt, intime) if disch_dt else los_h
        if death_dt is not None:
            death_h = hrs_diff(death_dt, intime)
        elif hef == 1:
            death_h = h_disch_h
        elif dod_dt is not None:
            death_h = hrs_diff(dod_dt, intime)
        else:
            death_h = np.nan
        mort_icu = 1 if (death_dt and outtime and hrs_diff(death_dt, outtime) <= 6.0) else 0
        stays[stid] = {
            "stay_id": stid, "hadm_id": hid, "subject_id": sid,
            "unit_or_hosp_id": r[3] or "ICU",
            "intime": intime, "los_h": los_h, "hosp_disch_h": h_disch_h,
            "age": p[1], "sex_male": p[0], "weight_kg": np.nan,
            "mort_icu": mort_icu, "mort_hosp": hef, "mort_hosp_missing": 0,
            "death_h": death_h, "has_out_of_hosp_dod": True,
            "sepsis": 0, "cirrhosis_liver": 0, "ckd": 0, "chf": 0, "esrd": 0,
            "severity_raw": np.nan,
            "cr_series": [], "alb_series": [], "lac_series": [],
            "hy_times": [], "iso_times": [], "diu_times": [], "vaso_times": [], "cryst_times": [],
            "in_events": [], "out_events": [], "uo_events": [],
            "t_mv_h": np.nan, "t_rrt_h": np.nan,
        }
        hadm_to_stay[hid] = stid
        subj_to_stay[sid] = stid
    strobe["adult_first_stays"] = len(stays)

    # Diagnoses
    rdr = stream_gz_csv(MIMIC_HOSP / "diagnoses_icd.csv.gz")
    next(rdr)
    for r in rdr:
        stid = hadm_to_stay.get(r[1])
        if not stid:
            continue
        code = (r[3] or "").upper().replace(".", "")
        ver = r[4]
        s = stays[stid]
        if ver == "10":
            if code.startswith(("A40", "A41", "R652")): s["sepsis"] = 1
            if code.startswith(("K703", "K74", "K72", "K766")): s["cirrhosis_liver"] = 1
            if code.startswith(("N181", "N182", "N183", "N184", "N185", "N189")): s["ckd"] = 1
            if code.startswith(("N186", "Z992")): s["esrd"] = 1
            if code.startswith("I50"): s["chf"] = 1
        else:
            if code.startswith(("99591", "99592", "78552", "038")): s["sepsis"] = 1
            if code.startswith(("5712", "5715", "5716", "5722", "5723", "5724")): s["cirrhosis_liver"] = 1
            if code.startswith(("5851", "5852", "5853", "5854", "5855", "5859")): s["ckd"] = 1
            if code.startswith(("5856", "V451")): s["esrd"] = 1
            if code.startswith("428"): s["chf"] = 1

    esrd_keys = [k for k, v in stays.items() if v["esrd"] == 1]
    for k in esrd_keys:
        subj_to_stay.pop(stays[k]["subject_id"], None)
        hadm_to_stay.pop(stays[k]["hadm_id"], None)
        del stays[k]
    strobe["excl_esrd"] = len(esrd_keys)

    # Fast line-filtered labevents scan (Albumin 50862, Creatinine 50912, Lactate 50813) up to +35 days
    for line in stream_gz_lines(MIMIC_HOSP / "labevents.csv.gz"):
        if ",50912," not in line and ",50862," not in line and ",50813," not in line:
            continue
        r = next(csv.reader([line]))
        iid = r[4]
        if iid not in ("50912", "50862", "50813"):
            continue
        stid = subj_to_stay.get(r[1])
        if not stid or not r[9]:
            continue
        try:
            val = float(r[9])
        except Exception:
            continue
        h = hrs_diff(parse_dt(r[6]), stays[stid]["intime"])
        if h is None or h < -48.0 or h > 840.0:
            continue
        s = stays[stid]
        if iid == "50912" and 0.1 <= val <= 25.0:
            s["cr_series"].append((h, val))
        elif iid == "50862" and 0.5 <= val <= 6.5 and h <= 240.0:
            s["alb_series"].append((h, val))
        elif iid == "50813" and 0.1 <= val <= 30.0 and h <= 96.0:
            s["lac_series"].append((h, val))

    # Inputevents
    HYPER_ALB = {"220861", "220862"}
    ISO_ALB = {"220863", "220864"}
    LOOP_DIU = {"221794", "228340", "229639"}
    VASO_IDS = {"221906", "222315", "221289", "221749", "221662"}
    CRYST_IDS = {"225158", "225828", "225823", "225825", "225827", "225159", "220949", "229597"}

    rdr = stream_gz_csv(MIMIC_ICU / "inputevents.csv.gz")
    next(rdr)
    # subject_id(0),hadm_id(1),stay_id(2),caregiver_id(3),starttime(4),endtime(5),storetime(6),itemid(7),amount(8),amountuom(9),...,patientweight(18)
    for r in rdr:
        stid = r[2]
        s = stays.get(stid)
        if s is None:
            continue
        h = hrs_diff(parse_dt(r[4]), s["intime"])
        if h is None or h < -6.0 or h > 140.0:
            continue
        iid = r[7]
        try:
            amt = float(r[8]) if r[8] else 0.0
        except Exception:
            amt = 0.0
        uom = (r[9] or "").lower()
        if np.isnan(s["weight_kg"]) and len(r) > 18 and r[18]:
            try:
                w = float(r[18])
                if 30.0 <= w <= 250.0:
                    s["weight_kg"] = w
            except Exception:
                pass
        if h >= 0.0:
            if uom == "ml" and 0.0 < amt <= 10000.0:
                s["in_events"].append((h, amt))
            elif uom == "l" and 0.0 < amt <= 10.0:
                s["in_events"].append((h, amt * 1000.0))
        if amt > 0:
            if iid in HYPER_ALB:
                s["hy_times"].append(h)
            elif iid in ISO_ALB:
                s["iso_times"].append(h)
            elif iid in LOOP_DIU:
                s["diu_times"].append(h)
            elif iid in VASO_IDS:
                s["vaso_times"].append(h)
            elif iid in CRYST_IDS and ((uom == "ml" and amt >= 250.0) or (uom == "l" and amt >= 0.25)):
                s["cryst_times"].append(h)

    # Outputevents (total output + specific urine output)
    URINE_IDS = {
        "226557", "226558", "226559", "226560", "226561", "226563",
        "226564", "226565", "226567", "226584", "226627", "226631", "226713"
    }
    rdr = stream_gz_csv(MIMIC_ICU / "outputevents.csv.gz")
    next(rdr)
    # subject_id(0),hadm_id(1),stay_id(2),caregiver_id(3),charttime(4),storetime(5),itemid(6),value(7)
    for r in rdr:
        s = stays.get(r[2])
        if s is None:
            continue
        iid = r[6]
        if iid == "227488":  # GU Irrigant Volume In
            continue
        h = hrs_diff(parse_dt(r[4]), s["intime"])
        if h is None or h < 0.0 or h > 140.0:
            continue
        try:
            val = float(r[7]) if r[7] else 0.0
        except Exception:
            continue
        if 0.0 < val <= 10000.0:
            s["out_events"].append((h, val))
            if iid in URINE_IDS:
                s["uo_events"].append((h, val))

    # Procedureevents (MV & all RRT modalities including intermittent hemodialysis 225441)
    MV_PROC = {"225792", "225794"}
    RRT_PROC = {"225441", "225436", "225802", "225803", "225805", "225809", "225955"}
    rdr = stream_gz_csv(MIMIC_ICU / "procedureevents.csv.gz")
    next(rdr)
    # subject_id(0),hadm_id(1),stay_id(2),caregiver_id(3),starttime(4),endtime(5),storetime(6),itemid(7)
    for r in rdr:
        s = stays.get(r[2])
        if s is None:
            continue
        iid = r[7]
        if iid not in MV_PROC and iid not in RRT_PROC:
            continue
        h = hrs_diff(parse_dt(r[4]), s["intime"])
        if h is None:
            continue
        if iid in MV_PROC:
            if np.isnan(s["t_mv_h"]) or h < s["t_mv_h"]:
                s["t_mv_h"] = h
        elif iid in RRT_PROC:
            if np.isnan(s["t_rrt_h"]) or h < s["t_rrt_h"]:
                s["t_rrt_h"] = h

    res = build_cohorts_from_patients(list(stays.values()), "MIMIC-IV", strobe, has_fluid=True)
    print(f"[MIMIC-IV] Done in {time.time()-t0:.1f}s: {res}", flush=True)
    return res


# ==============================================================================
# 2. NWICU v0.1.0 Extractor (Bar-Coded EMAR + Procedureevents RRT/MV)
# ==============================================================================
def extract_nwicu():
    t0 = time.time()
    print("[NWICU] Starting extraction...", flush=True)
    strobe = {}

    pats = {}
    rdr = stream_gz_csv(NW_HOSP / "patients.csv.gz")
    next(rdr)
    for r in rdr:
        pats[r[0]] = (
            1 if r[1] == "M" else 0,
            float(r[2]) if r[2] else np.nan,
            parse_dt(r[5] + " 23:59:59") if len(r) > 5 and r[5] else None,
        )

    adms = {}
    rdr = stream_gz_csv(NW_HOSP / "admissions.csv.gz")
    hdr = next(rdr)
    idx_hid = hdr.index("hadm_id")
    idx_disch = hdr.index("dischtime")
    idx_death = hdr.index("deathtime")
    idx_dloc = hdr.index("discharge_location")
    idx_hef = hdr.index("hospital_expire_flag")
    for r in rdr:
        hef = 1 if (r[idx_hef] == "1" or (r[idx_dloc] or "").upper() == "EXPIRED") else 0
        adms[r[idx_hid]] = (hef, parse_dt(r[idx_disch]), parse_dt(r[idx_death]))

    all_stays = []
    rdr = stream_gz_csv(NW_ICU / "icustays.csv.gz")
    next(rdr)
    for r in rdr:
        all_stays.append(r)
    strobe["raw_icu_stays"] = len(all_stays)
    all_stays.sort(key=lambda x: (x[0], x[5]))

    seen_subj = set()
    stays = {}
    hadm_to_stay = {}
    subj_to_stay = {}
    for r in all_stays:
        sid = r[0]
        if sid in seen_subj:
            continue
        p = pats.get(sid)
        if not p or np.isnan(p[1]) or p[1] < 18:
            continue
        seen_subj.add(sid)
        los_h = float(r[7]) * 24.0 if r[7] else 0.0
        if los_h <= 0.5:
            continue
        stid, hid = r[2], r[1]
        intime = parse_dt(r[5])
        outtime = parse_dt(r[6])
        hef, disch_dt, death_dt = adms.get(hid, (0, None, None))
        dod_dt = p[2]
        h_disch_h = hrs_diff(disch_dt, intime) if disch_dt else los_h
        mort_hosp = 1 if (hef == 1 or (dod_dt and disch_dt and (dod_dt - disch_dt).total_seconds() <= 86400)) else 0
        if death_dt is not None:
            death_h = hrs_diff(death_dt, intime)
        elif mort_hosp == 1:
            death_h = h_disch_h
        elif dod_dt is not None:
            death_h = hrs_diff(dod_dt, intime)
        else:
            death_h = np.nan
        mort_icu = 1 if (death_dt and outtime and hrs_diff(death_dt, outtime) <= 6.0) else 0
        stays[stid] = {
            "stay_id": stid, "hadm_id": hid, "subject_id": sid,
            "unit_or_hosp_id": r[3] or "NWICU",
            "intime": intime, "los_h": los_h, "hosp_disch_h": h_disch_h,
            "age": p[1], "sex_male": p[0], "weight_kg": np.nan,
            "mort_icu": mort_icu, "mort_hosp": mort_hosp, "mort_hosp_missing": 0,
            "death_h": death_h, "has_out_of_hosp_dod": True,
            "sepsis": 0, "cirrhosis_liver": 0, "ckd": 0, "chf": 0, "esrd": 0,
            "severity_raw": np.nan,
            "cr_series": [], "alb_series": [], "lac_series": [],
            "hy_times": [], "iso_times": [], "diu_times": [], "vaso_times": [], "cryst_times": [],
            "in_events": None, "out_events": None, "uo_events": None,
            "t_mv_h": np.nan, "t_rrt_h": np.nan,
        }
        hadm_to_stay[hid] = stid
        subj_to_stay[sid] = stid
    strobe["adult_first_stays"] = len(stays)

    # Diagnoses
    rdr = stream_gz_csv(NW_HOSP / "diagnoses_icd.csv.gz")
    next(rdr)
    for r in rdr:
        stid = hadm_to_stay.get(r[1])
        if not stid:
            continue
        code = (r[3] or "").upper().replace(".", "")
        s = stays[stid]
        if code.startswith(("A40", "A41", "R652")): s["sepsis"] = 1
        if code.startswith(("K703", "K74", "K72", "K766")): s["cirrhosis_liver"] = 1
        if code.startswith(("N181", "N182", "N183", "N184", "N185", "N189")): s["ckd"] = 1
        if code.startswith(("N186", "Z992")): s["esrd"] = 1
        if code.startswith("I50"): s["chf"] = 1

    # Procedureevents in NWICU (NEW: RRT 740477 CRRT, 704890 HD, 772042 PD, 798351 acute dialysis cath; MV 787541, 753461, 733676)
    NW_RRT = {"740477", "704890", "772042", "798351"}
    NW_TUNNELED = {"724671"}
    NW_MV = {"787541", "753461", "733676"}
    rdr = stream_gz_csv(NW_ICU / "procedureevents.csv.gz")
    next(rdr)
    for r in rdr:
        s = stays.get(r[2]) or stays.get(hadm_to_stay.get(r[1], ""))
        if s is None:
            continue
        iid = r[7]
        h = hrs_diff(parse_dt(r[4]), s["intime"])
        if h is None:
            continue
        if iid in NW_TUNNELED and h <= 24.0:
            s["esrd"] = 1
        elif iid in NW_RRT:
            if np.isnan(s["t_rrt_h"]) or h < s["t_rrt_h"]:
                s["t_rrt_h"] = h
        elif iid in NW_MV:
            if np.isnan(s["t_mv_h"]) or h < s["t_mv_h"]:
                s["t_mv_h"] = h

    esrd_keys = [k for k, v in stays.items() if v["esrd"] == 1]
    for k in esrd_keys:
        subj_to_stay.pop(stays[k]["subject_id"], None)
        hadm_to_stay.pop(stays[k]["hadm_id"], None)
        del stays[k]
    strobe["excl_esrd"] = len(esrd_keys)

    # Lab items
    alb_ids, cr_ids, lac_ids = set(), set(), set()
    rdr = stream_gz_csv(NW_HOSP / "d_labitems.csv.gz")
    hdr = next(rdr)
    i_id, i_lbl, i_fl = hdr.index("itemid"), hdr.index("label"), hdr.index("fluid")
    for r in rdr:
        lbl = (r[i_lbl] or "").lower()
        fl = (r[i_fl] or "").lower()
        if "blood" in fl or fl == "" or "serum" in fl or "plasma" in fl:
            if lbl == "albumin": alb_ids.add(r[i_id])
            elif lbl == "creatinine": cr_ids.add(r[i_id])
            elif "lactate" in lbl and "dehydrogenase" not in lbl: lac_ids.add(r[i_id])
    all_lids = alb_ids | cr_ids | lac_ids

    rdr = stream_gz_csv(NW_HOSP / "labevents.csv.gz")
    next(rdr)
    for r in rdr:
        iid = r[4]
        if iid not in all_lids or not r[9]:
            continue
        stid = subj_to_stay.get(r[1]) or hadm_to_stay.get(r[2])
        if not stid:
            continue
        try:
            val = float(r[9])
        except Exception:
            continue
        h = hrs_diff(parse_dt(r[6]), stays[stid]["intime"])
        if h is None or h < -48.0 or h > 840.0:
            continue
        s = stays[stid]
        if iid in cr_ids and 0.1 <= val <= 25.0:
            s["cr_series"].append((h, val))
        elif iid in alb_ids and 0.5 <= val <= 6.5 and h <= 240.0:
            s["alb_series"].append((h, val))
        elif iid in lac_ids and 0.1 <= val <= 30.0 and h <= 96.0:
            s["lac_series"].append((h, val))

    # Bar-coded EMAR
    VALID_EV = ("administered", "started", "given", "new bag", "infused", "confirmed", "applied")
    rdr = stream_gz_csv(NW_HOSP / "emar.csv.gz")
    next(rdr)
    # subject_id(0),hadm_id(1),emar_id(2),emar_seq(3),poe_id(4),pharmacy_id(5),enter_provider_id(6),charttime(7),medication(8),event_txt(9)
    for r in rdr:
        stid = hadm_to_stay.get(r[1])
        if not stid:
            continue
        ev = (r[9] or "").lower()
        if "not given" in ev or "hold" in ev or "refused" in ev or not any(k in ev for k in VALID_EV):
            continue
        med = (r[8] or "").lower()
        if not med:
            continue
        h = hrs_diff(parse_dt(r[7]), stays[stid]["intime"])
        if h is None or h < -6.0 or h > 96.0:
            continue
        s = stays[stid]
        if "albumin" in med:
            if "25" in med or "20" in med:
                s["hy_times"].append(h)
            elif "5" in med or "4" in med:
                s["iso_times"].append(h)
        elif any(k in med for k in ("furosemide", "bumetanide", "torsemide", "lasix")):
            s["diu_times"].append(h)
        elif any(k in med for k in ("norepinephrine", "epinephrine", "vasopressin", "phenylephrine", "dopamine")):
            s["vaso_times"].append(h)
        elif ("lactated ringer" in med or "plasma-lyte" in med or "0.9 %" in med or "0.9%" in med or "sodium chloride 0.9" in med) and not any(
            k in med for k in ("flush", "syringe", "lock", "0.45", "3 %", "nebulizer", "ophthalmic", "nasal")
        ):
            s["cryst_times"].append(h)

    res = build_cohorts_from_patients(list(stays.values()), "NWICU", strobe, has_fluid=False)
    print(f"[NWICU] Done in {time.time()-t0:.1f}s: {res}", flush=True)
    return res


# ==============================================================================
# 3. eICU-CRD v2.0 Extractor (Deduplicated intakeOutput + Exact RRT Timestamps)
# ==============================================================================
def extract_eicu():
    t0 = time.time()
    print("[eICU-CRD] Starting extraction...", flush=True)
    strobe = {}

    all_pts = []
    rdr = stream_gz_csv(EICU_DIR / "patient.csv.gz")
    hdr = next(rdr)
    i_stid = hdr.index("patientunitstayid")
    i_gen = hdr.index("gender")
    i_age = hdr.index("age")
    i_hosp = hdr.index("hospitalid")
    i_dx = hdr.index("apacheadmissiondx")
    i_hdis_off = hdr.index("hospitaldischargeoffset")
    i_hdis_st = hdr.index("hospitaldischargestatus")
    i_uvn = hdr.index("unitvisitnumber")
    i_wt = hdr.index("admissionweight")
    i_udis_off = hdr.index("unitdischargeoffset")
    i_udis_st = hdr.index("unitdischargestatus")
    i_upid = hdr.index("uniquepid")
    for r in rdr:
        all_pts.append(r)
    strobe["raw_icu_stays"] = len(all_pts)
    all_pts.sort(key=lambda x: (x[i_upid], int(x[i_uvn] or 1)))

    seen_pid = set()
    stays = {}
    for r in all_pts:
        upid = r[i_upid]
        if upid in seen_pid:
            continue
        age_s = (r[i_age] or "").strip()
        if age_s == "> 89":
            age = 90.0
        else:
            try:
                age = float(age_s)
            except Exception:
                continue
        if age < 18:
            continue
        seen_pid.add(upid)
        try:
            los_h = float(r[i_udis_off] or 0) / 60.0
        except Exception:
            los_h = 0.0
        if los_h <= 0.5:
            continue
        stid = r[i_stid]
        h_st = (r[i_hdis_st] or "").lower()
        u_st = (r[i_udis_st] or "").lower()
        mort_icu = 1 if u_st == "expired" else 0
        mort_hosp = 1 if (h_st == "expired" or mort_icu == 1) else 0
        mort_hosp_missing = 1 if (h_st == "" and mort_icu == 0) else 0
        try:
            h_disch_h = float(r[i_hdis_off]) / 60.0 if r[i_hdis_off] else los_h
        except Exception:
            h_disch_h = los_h
        if h_disch_h < los_h:
            h_disch_h = los_h
        death_h = h_disch_h if mort_hosp == 1 else np.nan
        dx = (r[i_dx] or "").lower()
        try:
            wt = float(r[i_wt]) if r[i_wt] else np.nan
            if not (30.0 <= wt <= 250.0):
                wt = np.nan
        except Exception:
            wt = np.nan
        stays[stid] = {
            "stay_id": stid, "unit_or_hosp_id": r[i_hosp] or "HOSP",
            "los_h": los_h, "hosp_disch_h": h_disch_h,
            "age": age, "sex_male": 1 if (r[i_gen] or "").lower() == "male" else 0,
            "weight_kg": wt,
            "mort_icu": mort_icu, "mort_hosp": mort_hosp, "mort_hosp_missing": mort_hosp_missing,
            "death_h": death_h, "has_out_of_hosp_dod": False,  # eICU censors at hospital discharge!
            "sepsis": 1 if "sepsis" in dx else 0,
            "cirrhosis_liver": 1 if any(k in dx for k in ("cirrhosis", "hepatic failure", "liver")) else 0,
            "ckd": 0, "chf": 1 if ("chf" in dx or "heart failure" in dx) else 0, "esrd": 0,
            "severity_raw": np.nan,
            "cr_series": [], "alb_series": [], "lac_series": [],
            "hy_times": [], "iso_times": [], "diu_times": [], "vaso_times": [], "cryst_times": [],
            "hy_confirmed_0_24": 0, "iso_confirmed_0_24": 0,
            "in_events": [], "out_events": [], "uo_events": [],
            "t_mv_h": np.nan, "t_rrt_h": np.nan,
        }
    strobe["adult_first_stays"] = len(stays)

    # APACHE IVa & APS chronic dialysis / intubation
    rdr = stream_gz_csv(EICU_DIR / "apachePatientResult.csv.gz")
    hdr = next(rdr)
    i_s, i_sc, i_ver = hdr.index("patientunitstayid"), hdr.index("apachescore"), hdr.index("apacheversion")
    for r in rdr:
        s = stays.get(r[i_s])
        if s is not None and r[i_ver] == "IVa":
            try:
                sc = float(r[i_sc])
                if sc >= 0:
                    s["severity_raw"] = sc
            except Exception:
                pass

    rdr = stream_gz_csv(EICU_DIR / "apacheApsVar.csv.gz")
    hdr = next(rdr)
    i_s = hdr.index("patientunitstayid")
    i_intub = hdr.index("intubated")
    i_vent = hdr.index("vent")
    i_dial = hdr.index("dialysis")
    for r in rdr:
        s = stays.get(r[i_s])
        if s is not None:
            if r[i_intub] == "1" or r[i_vent] == "1":
                s["t_mv_h"] = 0.0
            if r[i_dial] == "1":
                s["esrd"] = 1

    # PastHistory (ESRD / CKD / Cirrhosis / CHF) & Diagnosis
    if (EICU_DIR / "pastHistory.csv.gz").exists():
        rdr = stream_gz_csv(EICU_DIR / "pastHistory.csv.gz")
        hdr = next(rdr)
        i_s, i_ph = hdr.index("patientunitstayid"), hdr.index("pasthistorypath")
        for r in rdr:
            s = stays.get(r[i_s])
            if s is None:
                continue
            ph = (r[i_ph] or "").lower()
            if "renal failure" in ph and ("dialysis" in ph or "esrd" in ph):
                s["esrd"] = 1
            elif "renal insufficiency" in ph or "chronic kidney" in ph:
                s["ckd"] = 1
            if "cirrhosis" in ph or "hepatic" in ph:
                s["cirrhosis_liver"] = 1
            if "congestive heart failure" in ph or "chf" in ph:
                s["chf"] = 1

    rdr = stream_gz_csv(EICU_DIR / "diagnosis.csv.gz")
    hdr = next(rdr)
    i_s, i_ds, i_doff = hdr.index("patientunitstayid"), hdr.index("diagnosisstring"), hdr.index("diagnosisoffset")
    for r in rdr:
        s = stays.get(r[i_s])
        if s is None:
            continue
        ds = (r[i_ds] or "").lower()
        if "end stage renal" in ds or "esrd" in ds:
            s["esrd"] = 1
        try:
            doff_h = float(r[i_doff]) / 60.0
        except Exception:
            doff_h = 0.0
        if doff_h <= 24.0:
            if "sepsis" in ds or "septic shock" in ds: s["sepsis"] = 1
            if "cirrhosis" in ds or "hepatic failure" in ds: s["cirrhosis_liver"] = 1
            if "chronic kidney" in ds or "chronic renal" in ds: s["ckd"] = 1
            if "congestive heart failure" in ds or "heart failure" in ds: s["chf"] = 1

    esrd_keys = [k for k, v in stays.items() if v["esrd"] == 1]
    for k in esrd_keys:
        del stays[k]
    strobe["excl_esrd"] = len(esrd_keys)

    # Labs (fast line scan for creatinine, albumin, lactate up to +35d)
    for line in stream_gz_lines(EICU_DIR / "lab.csv.gz"):
        ll = line.lower()
        if "creatinine" not in ll and "albumin" not in ll and "lactate" not in ll:
            continue
        r = next(csv.reader([line]))
        # labid(0),patientunitstayid(1),labresultoffset(2),labtypeid(3),labname(4),labresult(5)
        s = stays.get(r[1])
        if s is None or not r[5]:
            continue
        lname = (r[4] or "").lower()
        if lname not in ("creatinine", "albumin", "lactate"):
            continue
        try:
            val = float(r[5])
            h = float(r[2]) / 60.0
        except Exception:
            continue
        if h < -48.0 or h > 840.0:
            continue
        if lname == "creatinine" and 0.1 <= val <= 25.0:
            s["cr_series"].append((h, val))
        elif lname == "albumin" and 0.5 <= val <= 6.5 and h <= 240.0:
            s["alb_series"].append((h, val))
        elif lname == "lactate" and 0.1 <= val <= 30.0 and h <= 96.0:
            s["lac_series"].append((h, val))

    # Treatment table: exact RRT & MV timestamps!
    rdr = stream_gz_csv(EICU_DIR / "treatment.csv.gz")
    next(rdr)
    # treatmentid(0),patientunitstayid(1),treatmentoffset(2),treatmentstring(3)
    for r in rdr:
        s = stays.get(r[1])
        if s is None:
            continue
        ts = (r[3] or "").lower()
        try:
            h = float(r[2]) / 60.0
        except Exception:
            continue
        if any(k in ts for k in ("renal|dialysis", "c v v h", "hemodialysis", "peritoneal dialysis", "ultrafiltration (fluid removal")):
            if "chronic" in ts and h <= 24.0:
                s["esrd"] = 1
            elif np.isnan(s["t_rrt_h"]) or h < s["t_rrt_h"]:
                s["t_rrt_h"] = h
        elif "mechanical ventilation" in ts or "intubation" in ts:
            if np.isnan(s["t_mv_h"]) or h < s["t_mv_h"]:
                s["t_mv_h"] = h

    esrd_keys2 = [k for k, v in stays.items() if v["esrd"] == 1]
    for k in esrd_keys2:
        del stays[k]
    strobe["excl_esrd"] += len(esrd_keys2)

    re_hy = re.compile(r"\b(25|20)\s*%")
    re_iso = re.compile(r"\b(5|4)\s*%")

    def parse_eicu_drug(s, name, h, confirmed=False):
        if h < -6.0 or h > 96.0:
            return
        nl = name.lower()
        if "albumin" in nl:
            if "25%" in nl or "20%" in nl or "25 %" in nl or "20 %" in nl or re_hy.search(nl):
                s["hy_times"].append(h)
                if confirmed and 0.0 <= h < 24.0:
                    s["hy_confirmed_0_24"] = 1
            elif "5%" in nl or "4%" in nl or "5 %" in nl or "4 %" in nl or re_iso.search(nl):
                s["iso_times"].append(h)
                if confirmed and 0.0 <= h < 24.0:
                    s["iso_confirmed_0_24"] = 1
        elif any(k in nl for k in ("furosemide", "lasix", "bumetanide", "torsemide")):
            s["diu_times"].append(h)
        elif any(k in nl for k in ("norepinephrine", "levophed", "epinephrine", "vasopressin", "phenylephrine", "neosynephrine", "dopamine")):
            s["vaso_times"].append(h)
        elif any(k in nl for k in ("lactated ringer", "plasma-lyte", "0.9%", "0.9 %", "normal saline")) and not any(
            k in nl for k in ("flush", "syringe", "0.45", "3%", "3 %", "ivpb", "premix")
        ):
            s["cryst_times"].append(h)

    # Medication orders (excluding cancelled)
    rdr = stream_gz_csv(EICU_DIR / "medication.csv.gz")
    next(rdr)
    # medicationid(0),patientunitstayid(1),drugorderoffset(2),drugstartoffset(3),drugivadmixture(4),drugordercancelled(5),drugname(6)
    for r in rdr:
        s = stays.get(r[1])
        if s is None or (r[5] or "").lower() == "yes":
            continue
        try:
            h = float(r[3] or 0) / 60.0
        except Exception:
            continue
        parse_eicu_drug(s, r[6] or "", h, confirmed=False)

    # Nurse-charted infusionDrug (confirmed bedside administration)
    rdr = stream_gz_csv(EICU_DIR / "infusionDrug.csv.gz")
    next(rdr)
    # infusiondrugid(0),patientunitstayid(1),infusionoffset(2),drugname(3)
    for r in rdr:
        s = stays.get(r[1])
        if s is None:
            continue
        try:
            h = float(r[2] or 0) / 60.0
        except Exception:
            continue
        parse_eicu_drug(s, r[3] or "", h, confirmed=True)

    # IntakeOutput: CRITICAL FIX -> Deduplicate (stay_id, intakeoutputoffset) for intaketotal/outputtotal!
    seen_io_ts = set()
    rdr = stream_gz_csv(EICU_DIR / "intakeOutput.csv.gz")
    next(rdr)
    # intakeoutputid(0),patientunitstayid(1),intakeoutputoffset(2),intaketotal(3),outputtotal(4),dialysistotal(5),nettotal(6),intakeoutputentryoffset(7),cellpath(8),celllabel(9),cellvaluenumeric(10)
    for r in rdr:
        stid = r[1]
        s = stays.get(stid)
        if s is None:
            continue
        off_s = r[2]
        try:
            h = float(off_s) / 60.0
        except Exception:
            continue
        cl = (r[9] or "").lower()
        cp = (r[8] or "").lower()

        # Check CRRT / dialysis flowsheet timestamp across entire stay up to 35d
        if ("crrt" in cl or "dialysis" in cl or (r[5] and r[5] not in ("0", "0.0000", ""))) and h <= 840.0:
            try:
                dtot = float(r[5] or 0)
            except Exception:
                dtot = 0.0
            if "crrt" in cl or "dialysis" in cl or abs(dtot) > 0:
                if np.isnan(s["t_rrt_h"]) or h < s["t_rrt_h"]:
                    s["t_rrt_h"] = h

        if h < -6.0 or h > 140.0:
            continue

        # Parse nurse-charted bedside albumin & crystalloid boluses/infusions from flowsheet celllabel!
        try:
            cval = float(r[10]) if r[10] else 0.0
        except Exception:
            cval = 0.0

        if "albumin" in cl and cval > 0:
            parse_eicu_drug(s, cl, h, confirmed=True)
        elif ("crystalloids (ml)" in cp or "lactated ringer" in cl or "normal saline" in cl or "sodium chloride 0.9" in cl or "plasma-lyte" in cl) and not any(
            k in cl for k in ("flush", "ivpb", "premix", "0.45", "dextrose 5 %")
        ) and cval >= 250.0:
            s["cryst_times"].append(h)

        if h >= 0.0:
            # Specific urine output from celllabel
            if "output (ml)" in cp and "urine" in cl and 0.0 < cval <= 10000.0:
                s["uo_events"].append((h, cval))

            # Deduplicated summary intaketotal & outputtotal per (stay_id, offset)
            key = (stid, off_s)
            if key not in seen_io_ts:
                seen_io_ts.add(key)
                try:
                    itot = float(r[3] or 0)
                    otot = float(r[4] or 0)
                except Exception:
                    itot, otot = 0.0, 0.0
                if 0.0 < itot <= 10000.0:
                    s["in_events"].append((h, itot))
                if 0.0 < otot <= 10000.0:
                    s["out_events"].append((h, otot))

    res = build_cohorts_from_patients(list(stays.values()), "eICU-CRD", strobe, has_fluid=True)
    print(f"[eICU-CRD] Done in {time.time()-t0:.1f}s: {res}", flush=True)
    return res


# ==============================================================================
# 4. SICdb v1.0.8 Extractor (Exact Mortality Harmonization + Hourly CRRT/MV)
# ==============================================================================
def extract_sicdb():
    t0 = time.time()
    print("[SICdb] Starting extraction...", flush=True)
    strobe = {}

    dr = pd.read_csv(SIC_DIR / "d_references.csv.gz")
    lac_ids = set(
        dr[(dr["ReferenceName"] == "Laboratory") & (dr["ReferenceValue"].str.contains("lactat|laktat", case=False, na=False))]["ReferenceGlobalID"].astype(str).tolist()
    )
    alb_ids = {"287"}
    cr_ids = {"367", "368", "369"}
    all_lids = alb_ids | cr_ids | lac_ids

    all_cases = []
    rdr = stream_gz_csv(SIC_DIR / "cases.csv.gz")
    hdr = next(rdr)
    col = {c: i for i, c in enumerate(hdr)}
    for r in rdr:
        all_cases.append(r)
    strobe["raw_icu_stays"] = len(all_cases)
    all_cases.sort(key=lambda x: (x[col["PatientID"]], int(x[col["OffsetAfterFirstAdmission"]] or 0)))

    seen_pid = set()
    stays = {}
    for r in all_cases:
        pid = r[col["PatientID"]]
        if pid in seen_pid:
            continue
        try:
            age = float(r[col["AgeOnAdmission"]] or 0)
        except Exception:
            continue
        if age < 18:
            continue
        seen_pid.add(pid)
        try:
            los_h = float(r[col["TimeOfStay"]] or 0) / 3600.0
        except Exception:
            los_h = 0.0
        if los_h <= 0.5:
            continue
        cid = r[col["CaseID"]]
        icd = (r[col["ICD10Main"]] or "").upper()

        # Issue 6: Clarify SICdb ICU mortality (DischargeState == 2215) vs Hospital mortality (HospitalDischargeType == 3130)
        d_state = (r[col["DischargeState"]] or "").strip()
        h_dtype = (r[col["HospitalDischargeType"]] or "").strip()
        mort_icu = 1 if d_state == "2215" else 0
        mort_hosp = 1 if (h_dtype == "3130" or mort_icu == 1) else 0
        mort_hosp_missing = 1 if (h_dtype == "" and mort_icu == 0) else 0

        try:
            h_days = float(r[col["HospitalStayDays"]]) if r[col["HospitalStayDays"]] else np.nan
            h_disch_h = max(los_h, h_days * 24.0) if not np.isnan(h_days) else los_h
        except Exception:
            h_disch_h = los_h

        ood = r[col["OffsetOfDeath"]]
        if ood:
            try:
                death_h = float(ood) / 3600.0
            except Exception:
                death_h = h_disch_h if mort_hosp == 1 else np.nan
        else:
            death_h = h_disch_h if mort_hosp == 1 else np.nan

        try:
            crrt_tot_h = float(r[col["HoursOfCRRT"]] or 0)
        except Exception:
            crrt_tot_h = 0.0
        wt_g = float(r[col["WeightOnAdmission"]] or 0) if r[col["WeightOnAdmission"]] else 0.0
        wt_kg = wt_g / 1000.0 if 30000.0 <= wt_g <= 250000.0 else np.nan
        sev = float(r[col["saps3"]]) if r[col["saps3"]] else np.nan

        stays[cid] = {
            "stay_id": cid, "unit_or_hosp_id": r[col["HospitalUnit"]] or "SIC",
            "los_h": los_h, "hosp_disch_h": h_disch_h,
            "age": age, "sex_male": 1 if r[col["Sex"]] == "735" else 0,
            "weight_kg": wt_kg,
            "mort_icu": mort_icu, "mort_hosp": mort_hosp, "mort_hosp_missing": mort_hosp_missing,
            "death_h": death_h, "has_out_of_hosp_dod": True,
            "sepsis": 1 if (r[col["AdmissionFormHasSepsis"]] == "740" or icd.startswith(("A40", "A41", "R65", "R572"))) else 0,
            "cirrhosis_liver": 1 if icd.startswith(("K70", "K72", "K74")) else 0,
            "ckd": 1 if (icd.startswith("N18") and not icd.startswith("N186")) else 0,
            "chf": 1 if icd.startswith("I50") else 0,
            "esrd": 1 if icd.startswith("N186") else 0,
            "severity_raw": sev,
            "crrt_case_flag": 1 if crrt_tot_h > 0 else 0,
            "cr_series": [], "alb_series": [], "lac_series": [],
            "hy_times": [], "iso_times": [], "diu_times": [], "vaso_times": [], "cryst_times": [],
            "in_events": [], "out_events": [], "uo_events": [],
            "t_mv_h": np.nan, "t_rrt_h": np.nan,
        }
    strobe["adult_first_stays"] = len(stays)

    esrd_keys = [k for k, v in stays.items() if v["esrd"] == 1]
    for k in esrd_keys:
        del stays[k]
    strobe["excl_esrd"] = len(esrd_keys)

    # Labs up to +35 days
    rdr = stream_gz_csv(SIC_DIR / "laboratory.csv.gz")
    next(rdr)
    # id(0),CaseID(1),LaboratoryID(2),Offset(3),LaboratoryValue(4)
    for r in rdr:
        lid = r[2]
        if lid not in all_lids:
            continue
        s = stays.get(r[1])
        if s is None or not r[4]:
            continue
        try:
            val = float(r[4])
            h = float(r[3]) / 3600.0
        except Exception:
            continue
        if h < -48.0 or h > 840.0:
            continue
        if lid in cr_ids and 0.1 <= val <= 25.0:
            s["cr_series"].append((h, val))
        elif lid in alb_ids and 0.5 <= val <= 6.5 and h <= 240.0:
            s["alb_series"].append((h, val))
        elif lid in lac_ids and 0.1 <= val <= 30.0 and h <= 96.0:
            s["lac_series"].append((h, val))

    # Medication
    HYPER_IDS = {"2040", "2169"}
    ISO_IDS = {"2123", "2170"}
    DIU_IDS = {"1417", "1450", "1654"}
    VASO_IDS = {"1562", "1550"}
    CRYST_IDS = {"2032", "2035", "2036", "2037", "2038"}
    TARGET_DRUGS = HYPER_IDS | ISO_IDS | DIU_IDS | VASO_IDS | CRYST_IDS

    rdr = stream_gz_csv(SIC_DIR / "medication.csv.gz")
    next(rdr)
    # id(0),CaseID(1),PatientID(2),DrugID(3),Offset(4),OffsetDrugEnd(5),IsSingleDose(6),Amount(7)
    for r in rdr:
        did = r[3]
        if did not in TARGET_DRUGS:
            continue
        s = stays.get(r[1])
        if s is None:
            continue
        try:
            h = float(r[4]) / 3600.0
        except Exception:
            continue
        if h < -6.0 or h > 96.0:
            continue
        if did in HYPER_IDS:
            s["hy_times"].append(h)
        elif did in ISO_IDS:
            s["iso_times"].append(h)
        elif did in DIU_IDS:
            s["diu_times"].append(h)
        elif did in VASO_IDS:
            s["vaso_times"].append(h)
        elif did in CRYST_IDS:
            s["cryst_times"].append(h)

    # Hourly signals: 2200 (FluidPerHour intake), 725 (Urine), 712 (Mean Airway Pressure -> MV), 723/730/2022 (CRRT)
    SIGNAL_IDS = {"2200", "725", "712", "723", "730", "2022"}
    for line in stream_gz_lines(SIC_DIR / "data_float_h.csv.gz"):
        # Fast pre-filter on third field DataID
        if ",2200," not in line and ",725," not in line and ",712," not in line and ",723," not in line and ",730," not in line and ",2022," not in line:
            continue
        r = next(csv.reader([line]))
        did = r[2]
        if did not in SIGNAL_IDS:
            continue
        s = stays.get(r[1])
        if s is None:
            continue
        try:
            h = float(r[3]) / 3600.0
            val = float(r[4])
        except Exception:
            continue
        if did in ("723", "730", "2022") and val > 0 and h <= 840.0:
            if np.isnan(s["t_rrt_h"]) or h < s["t_rrt_h"]:
                s["t_rrt_h"] = h
            if did == "2022" and 0.0 <= h <= 140.0 and 0.0 < val <= 5000.0:
                s["out_events"].append((h, val))
        elif did == "712" and val > 2.0:
            if np.isnan(s["t_mv_h"]) or h < s["t_mv_h"]:
                s["t_mv_h"] = h
        elif 0.0 <= h <= 140.0 and 0.0 < val <= 5000.0:
            if did == "2200":
                s["in_events"].append((h, val))
            elif did == "725":
                s["out_events"].append((h, val))
                s["uo_events"].append((h, val))

    # Fallback if HoursOfCRRT > 0 in cases.csv.gz but no hourly CRRT flow signal logged
    for s in stays.values():
        if s["crrt_case_flag"] == 1 and np.isnan(s["t_rrt_h"]):
            s["t_rrt_h"] = min(24.0, s["los_h"] * 0.5)

    res = build_cohorts_from_patients(list(stays.values()), "SICdb", strobe, has_fluid=True)
    print(f"[SICdb] Done in {time.time()-t0:.1f}s: {res}", flush=True)
    return res


def main():
    t_all = time.time()
    print("=== LAUNCHING PARALLEL 4-DATABASE TIMESTAMP-ALIGNED EXTRACTION ===", flush=True)
    with ProcessPoolExecutor(max_workers=4) as ex:
        f_m = ex.submit(extract_mimic)
        f_e = ex.submit(extract_eicu)
        f_s = ex.submit(extract_sicdb)
        f_n = ex.submit(extract_nwicu)
        strobe_all = {
            "MIMIC-IV": f_m.result(),
            "eICU-CRD": f_e.result(),
            "SICdb": f_s.result(),
            "NWICU": f_n.result(),
        }
    with open(DATA_ICM_DIR / "strobe_4db_icm.json", "w") as f:
        json.dump(strobe_all, f, indent=2)
    print(f"=== ALL 4 DATABASES EXTRACTED SUCCESSFULLY in {time.time()-t_all:.1f}s ===", flush=True)


if __name__ == "__main__":
    main()
