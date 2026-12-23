#!/usr/bin/env python3
"""
Direction 8 Extraction: MIMIC-IV v3.1 & NWICU v0.1.0
Two-Phase Hyperoncotic (20%/25%) vs Iso-oncotic (4%/5%) Albumin
Phase 1: Resuscitation (0-24h) | Phase 2: De-resuscitation + Loop Diuretic Mediation (24-72h)
"""
import os, gzip, csv, json
from datetime import datetime
from collections import defaultdict
import numpy as np
import pandas as pd

OUT_DIR = os.environ.get("RESULTS_DIR", "./results")
os.makedirs(OUT_DIR, exist_ok=True)

MIMIC_HOSP = os.path.join(os.environ.get("ICU_DATA_ROOT", "./data"), "项目20：公共数据库爬取/raw_data/mimiciv-3.1/hosp")
MIMIC_ICU  = os.path.join(os.environ.get("ICU_DATA_ROOT", "./data"), "项目20：公共数据库爬取/raw_data/mimiciv-3.1/icu")
NW_HOSP    = os.path.join(os.environ.get("ICU_DATA_ROOT", "./data"), "northwestern-icu-nwicu-database-0.1.0/data/nw_hosp")
NW_ICU     = os.path.join(os.environ.get("ICU_DATA_ROOT", "./data"), "northwestern-icu-nwicu-database-0.1.0/data/nw_icu")

def parse_dt(s):
    if not s:
        return None
    try:
        return datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S")
    except Exception:
        return None

def hrs_diff(t1, t0):
    if t1 is None or t0 is None:
        return None
    return (t1 - t0).total_seconds() / 3600.0

def extract_mimic():
    print("=== Extracting MIMIC-IV v3.1 ===")
    strobe = {}
    # 1. Patients & admissions
    pats = {}
    with gzip.open(os.path.join(MIMIC_HOSP, "patients.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            pats[r["subject_id"]] = (
                1 if r["gender"] == "M" else 0,
                float(r["anchor_age"]) if r["anchor_age"] else np.nan,
                int(r["anchor_year"]) if r["anchor_year"] else 2015,
                parse_dt(r["dod"] + " 23:59:59") if r.get("dod") else None
            )
    adms = {}
    with gzip.open(os.path.join(MIMIC_HOSP, "admissions.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            adms[r["hadm_id"]] = (
                int(r["hospital_expire_flag"]) if r.get("hospital_expire_flag") else 0,
                parse_dt(r.get("admittime")),
                parse_dt(r.get("dischtime")),
            )

    # 2. First adult ICU stay
    all_stays = []
    with gzip.open(os.path.join(MIMIC_ICU, "icustays.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            all_stays.append(r)
    strobe["total_icu_stays"] = len(all_stays)
    all_stays.sort(key=lambda x: (x["subject_id"], x["intime"]))
    seen_subj = set()
    stays = {}
    hadm_to_stay = {}
    excl_los = 0
    for r in all_stays:
        sid = r["subject_id"]
        if sid in seen_subj:
            continue
        p = pats.get(sid)
        if not p or np.isnan(p[1]) or p[1] < 18:
            continue
        seen_subj.add(sid)
        los_h = float(r["los"]) * 24.0 if r.get("los") else 0.0
        if los_h < 24.0:
            excl_los += 1
            continue
        stid = r["stay_id"]
        hid = r["hadm_id"]
        intime = parse_dt(r["intime"])
        adm = adms.get(hid, (0, None, None))
        mort_hosp = adm[0]
        dod = p[3]
        mort_28d = 1 if (mort_hosp == 1 or (dod and intime and (dod - intime).total_seconds() <= 28*86400)) else 0
        stays[stid] = {
            "db": "MIMIC-IV", "stay_id": stid, "hadm_id": hid, "subject_id": sid,
            "unit_or_hosp_id": r.get("first_careunit", "ICU"),
            "intime": intime, "los_h": los_h,
            "age": p[1], "sex_male": p[0], "weight_kg": np.nan,
            "mort_hosp": mort_hosp, "mort_28d": mort_28d,
            "sepsis": 0, "cirrhosis_liver": 0, "ckd": 0, "chf": 0, "esrd": 0,
            "alb_base": np.nan, "alb_post": np.nan, "cr_base": np.nan, "cr_peak_7d": np.nan, "lac_base": np.nan,
            "vaso_0_24": 0, "vaso_24_48": 0, "vaso_48_72": 0, "mv_0_24": 0, "crrt_any": 0,
            "alb_hyper_0_24": 0, "alb_iso_0_24": 0, "cryst_0_24": 0,
            "alb_hyper_24_48": 0, "alb_iso_24_48": 0, "alb_hyper_48_72": 0, "alb_iso_48_72": 0,
            "diu_24_48": 0, "diu_48_72": 0,
            "co_admin_24_48": 0, "co_admin_48_72": 0, "co_admin_iso_24_48": 0, "co_admin_iso_48_72": 0,
            "in_0_24_ml": 0.0, "out_0_24_ml": 0.0,
            "in_24_72_ml": 0.0, "out_24_72_ml": 0.0,
            "in_48_96_ml": 0.0, "out_48_96_ml": 0.0,
            "in_0_48_ml": 0.0, "out_0_48_ml": 0.0,
        }
        hadm_to_stay[hid] = stid
    strobe["adult_first_stays"] = len(seen_subj)
    strobe["excl_los_lt_24h"] = excl_los

    # 3. Diagnoses (Sepsis, Cirrhosis, CKD, CHF, ESRD)
    with gzip.open(os.path.join(MIMIC_HOSP, "diagnoses_icd.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            stid = hadm_to_stay.get(r["hadm_id"])
            if not stid:
                continue
            code = (r.get("icd_code") or "").upper().replace(".", "")
            ver = r.get("icd_version", "10")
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

    # Remove ESRD
    esrd_ids = [k for k, v in stays.items() if v["esrd"] == 1]
    for k in esrd_ids:
        del stays[k]
    strobe["excl_esrd"] = len(esrd_ids)
    valid_hadms = {v["hadm_id"]: k for k, v in stays.items()}

    # 4. Labs (Albumin 50862, Creatinine 50912, Lactate 50813)
    alb_base_t, cr_base_t, lac_base_t = {}, {}, {}
    with gzip.open(os.path.join(MIMIC_HOSP, "labevents.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            iid = r.get("itemid")
            if iid not in ("50862", "50912", "50813"):
                continue
            stid = valid_hadms.get(r.get("hadm_id"))
            if not stid:
                continue
            val_s = r.get("valuenum")
            if not val_s:
                continue
            try:
                val = float(val_s)
            except Exception:
                continue
            dt = parse_dt(r.get("charttime"))
            h = hrs_diff(dt, stays[stid]["intime"])
            if h is None or h < -24.0 or h > 168.0:
                continue
            s = stays[stid]
            if iid == "50862" and 0.5 <= val <= 6.5:
                if -24.0 <= h <= 24.0:
                    if stid not in alb_base_t or abs(h) < alb_base_t[stid]:
                        alb_base_t[stid] = abs(h); s["alb_base"] = val
                elif 48.0 <= h <= 120.0:
                    if np.isnan(s["alb_post"]):
                        s["alb_post"] = val
            elif iid == "50912" and 0.1 <= val <= 25.0:
                if -24.0 <= h <= 24.0:
                    if stid not in cr_base_t or abs(h) < cr_base_t[stid]:
                        cr_base_t[stid] = abs(h); s["cr_base"] = val
                if 0.0 <= h <= 168.0:
                    if np.isnan(s["cr_peak_7d"]) or val > s["cr_peak_7d"]:
                        s["cr_peak_7d"] = val
            elif iid == "50813" and 0.1 <= val <= 30.0:
                if -24.0 <= h <= 24.0:
                    if stid not in lac_base_t or abs(h) < lac_base_t[stid]:
                        lac_base_t[stid] = abs(h); s["lac_base"] = val

    # 5. Inputevents: Albumin (220861/220862 hyper; 220863/220864 iso), Loop diuretics (221794/228340/229639), Vasopressors, Crystalloids, Total intake
    HYPER_ALB = {"220861", "220862"}
    ISO_ALB   = {"220863", "220864"}
    LOOP_DIU  = {"221794", "228340", "229639"}
    VASO_IDS  = {"221906", "222315", "221289", "221749", "221662"}
    CRYST_IDS = {"225158", "225828", "225823", "225825", "225827", "225159", "220949", "229597"}

    # Store event times for ±12h co-administration check
    diu_times = defaultdict(list)
    hy_times  = defaultdict(list)
    iso_times = defaultdict(list)

    with gzip.open(os.path.join(MIMIC_ICU, "inputevents.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            stid = r.get("stay_id")
            if stid not in stays:
                continue
            s = stays[stid]
            dt = parse_dt(r.get("starttime"))
            h = hrs_diff(dt, s["intime"])
            if h is None or h < -6.0 or h > 96.0:
                continue
            iid = r.get("itemid")
            amt_s = r.get("amount")
            uom = (r.get("amountuom") or "").lower()
            try:
                amt = float(amt_s) if amt_s else 0.0
            except Exception:
                amt = 0.0
            if np.isnan(s["weight_kg"]) and r.get("patientweight"):
                try:
                    w = float(r["patientweight"])
                    if 30 <= w <= 250: s["weight_kg"] = w
                except Exception:
                    pass
            # Total fluid intake in mL
            if uom == "ml" and 0 < amt <= 10000:
                if 0 <= h < 24: s["in_0_24_ml"] += amt
                if 0 <= h < 48: s["in_0_48_ml"] += amt
                if 24 <= h < 72: s["in_24_72_ml"] += amt
                if 48 <= h < 96: s["in_48_96_ml"] += amt
            elif uom == "l" and 0 < amt <= 10:
                ml = amt * 1000.0
                if 0 <= h < 24: s["in_0_24_ml"] += ml
                if 0 <= h < 48: s["in_0_48_ml"] += ml
                if 24 <= h < 72: s["in_24_72_ml"] += ml
                if 48 <= h < 96: s["in_48_96_ml"] += ml

            if iid in HYPER_ALB and amt > 0:
                hy_times[stid].append(h)
                if 0 <= h < 24: s["alb_hyper_0_24"] = 1
                elif 24 <= h < 48: s["alb_hyper_24_48"] = 1
                elif 48 <= h < 72: s["alb_hyper_48_72"] = 1
            elif iid in ISO_ALB and amt > 0:
                iso_times[stid].append(h)
                if 0 <= h < 24: s["alb_iso_0_24"] = 1
                elif 24 <= h < 48: s["alb_iso_24_48"] = 1
                elif 48 <= h < 72: s["alb_iso_48_72"] = 1
            elif iid in LOOP_DIU and amt > 0:
                diu_times[stid].append(h)
                if 24 <= h < 48: s["diu_24_48"] = 1
                elif 48 <= h < 72: s["diu_48_72"] = 1
            elif iid in VASO_IDS and amt > 0:
                if 0 <= h < 24: s["vaso_0_24"] = 1
                elif 24 <= h < 48: s["vaso_24_48"] = 1
                elif 48 <= h < 72: s["vaso_48_72"] = 1
            elif iid in CRYST_IDS and amt >= 250:
                if 0 <= h < 24: s["cryst_0_24"] = 1

    # 6. Outputevents (total fluid output)
    with gzip.open(os.path.join(MIMIC_ICU, "outputevents.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            stid = r.get("stay_id")
            if stid not in stays:
                continue
            s = stays[stid]
            h = hrs_diff(parse_dt(r.get("charttime")), s["intime"])
            if h is None or h < 0 or h > 96:
                continue
            try:
                val = float(r.get("value", 0))
            except Exception:
                continue
            if 0 < val <= 10000:
                if 0 <= h < 24: s["out_0_24_ml"] += val
                if 0 <= h < 48: s["out_0_48_ml"] += val
                if 24 <= h < 72: s["out_24_72_ml"] += val
                if 48 <= h < 96: s["out_48_96_ml"] += val

    # 7. Procedureevents (MV & CRRT)
    MV_PROC = {"225792", "225794"}
    CRRT_PROC = {"225802", "225803", "225805", "225809", "225955"}
    with gzip.open(os.path.join(MIMIC_ICU, "procedureevents.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            stid = r.get("stay_id")
            if stid not in stays:
                continue
            iid = r.get("itemid")
            if iid in MV_PROC:
                h = hrs_diff(parse_dt(r.get("starttime")), stays[stid]["intime"])
                if h is not None and -6 <= h <= 24:
                    stays[stid]["mv_0_24"] = 1
            elif iid in CRRT_PROC:
                stays[stid]["crrt_any"] = 1

    # Compute co-administration (±12h), net balances, AKI, MAKE30
    rows = []
    for stid, s in stays.items():
        # Co-admin check
        for dh in diu_times.get(stid, []):
            if 24 <= dh < 48:
                if any(abs(ah - dh) <= 12.0 for ah in hy_times.get(stid, [])):
                    s["co_admin_24_48"] = 1
                if any(abs(ah - dh) <= 12.0 for ah in iso_times.get(stid, [])):
                    s["co_admin_iso_24_48"] = 1
            elif 48 <= dh < 72:
                if any(abs(ah - dh) <= 12.0 for ah in hy_times.get(stid, [])):
                    s["co_admin_48_72"] = 1
                if any(abs(ah - dh) <= 12.0 for ah in iso_times.get(stid, [])):
                    s["co_admin_iso_48_72"] = 1
        s["net_0_24_ml"] = s["in_0_24_ml"] - s["out_0_24_ml"]
        s["net_0_48_ml"] = s["in_0_48_ml"] - s["out_0_48_ml"]
        s["net_24_72_ml"] = s["in_24_72_ml"] - s["out_24_72_ml"]
        s["net_48_96_ml"] = s["in_48_96_ml"] - s["out_48_96_ml"]
        cr0, crp = s["cr_base"], s["cr_peak_7d"]
        aki = 1 if (s["crrt_any"] == 1 or (not np.isnan(cr0) and not np.isnan(crp) and (crp >= 2.0 * cr0 or crp >= 4.0))) else 0
        s["aki_kdigo23"] = aki
        s["make30"] = 1 if (s["mort_hosp"] == 1 or s["crrt_any"] == 1 or aki == 1) else 0
        s["severity_score"] = (s["vaso_0_24"]*3 + s["mv_0_24"]*2 + (2 if (not np.isnan(s["lac_base"]) and s["lac_base"]>=4) else (1 if (not np.isnan(s["lac_base"]) and s["lac_base"]>=2) else 0)) + (2 if (not np.isnan(cr0) and cr0>=2.0) else 0))
        del s["intime"]; del s["hadm_id"]; del s["subject_id"]; del s["esrd"]
        rows.append(s)

    df = pd.DataFrame(rows)
    # Require either resuscitation fluid or loop diuretic or albumin exposure and non-missing baseline Cr
    excl_no_cr = int(df["cr_base"].isna().sum())
    df = df[df["cr_base"].notna()].copy()
    strobe["excl_no_cr_base"] = excl_no_cr
    strobe["final_analytic_n"] = len(df)
    strobe["phase1_hyper_n"] = int((df["alb_hyper_0_24"] == 1).sum())
    strobe["phase1_iso_n"] = int(((df["alb_iso_0_24"] == 1) & (df["alb_hyper_0_24"] == 0)).sum())
    strobe["phase2_diu_24_48_n"] = int(((df["los_h"] >= 48) & (df["diu_24_48"] == 1)).sum())
    strobe["phase2_coadmin_24_48_n"] = int(((df["los_h"] >= 48) & (df["co_admin_24_48"] == 1)).sum())
    df.to_csv(os.path.join(OUT_DIR, "mimic_d8.csv"), index=False)
    print("MIMIC-IV done:", strobe)
    return strobe

def extract_nwicu():
    print("=== Extracting NWICU v0.1.0 (EMAR) ===")
    strobe = {}
    pats = {}
    with gzip.open(os.path.join(NW_HOSP, "patients.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            pats[r["subject_id"]] = (
                1 if r["gender"] == "M" else 0,
                float(r["anchor_age"]) if r.get("anchor_age") else np.nan,
                parse_dt(r["dod"] + " 23:59:59") if r.get("dod") else None
            )
    adms = {}
    with gzip.open(os.path.join(NW_HOSP, "admissions.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            hef = 1 if (r.get("hospital_expire_flag") == "1" or (r.get("discharge_location") or "").upper() == "EXPIRED") else 0
            adms[r["hadm_id"]] = (hef, parse_dt(r.get("dischtime")))

    all_stays = []
    with gzip.open(os.path.join(NW_ICU, "icustays.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            all_stays.append(r)
    strobe["total_icu_stays"] = len(all_stays)
    all_stays.sort(key=lambda x: (x["subject_id"], x["intime"]))
    seen_subj = set()
    stays = {}
    hadm_to_stay = {}
    excl_los = 0
    for r in all_stays:
        sid = r["subject_id"]
        if sid in seen_subj:
            continue
        p = pats.get(sid)
        if not p or np.isnan(p[1]) or p[1] < 18:
            continue
        seen_subj.add(sid)
        los_h = float(r["los"]) * 24.0 if r.get("los") else 0.0
        if los_h < 24.0:
            excl_los += 1
            continue
        stid = r["stay_id"]
        hid = r["hadm_id"]
        intime = parse_dt(r["intime"])
        adm = adms.get(hid, (0, None))
        dod = p[2]
        mort_hosp = 1 if (adm[0] == 1 or (dod and adm[1] and (dod - adm[1]).total_seconds() <= 86400)) else 0
        mort_28d = 1 if (mort_hosp == 1 or (dod and intime and (dod - intime).total_seconds() <= 28*86400)) else 0
        stays[stid] = {
            "db": "NWICU", "stay_id": stid, "hadm_id": hid, "subject_id": sid,
            "unit_or_hosp_id": r.get("first_careunit", "NWICU"),
            "intime": intime, "los_h": los_h,
            "age": p[1], "sex_male": p[0], "weight_kg": np.nan,
            "mort_hosp": mort_hosp, "mort_28d": mort_28d,
            "sepsis": 0, "cirrhosis_liver": 0, "ckd": 0, "chf": 0, "esrd": 0,
            "alb_base": np.nan, "alb_post": np.nan, "cr_base": np.nan, "cr_peak_7d": np.nan, "lac_base": np.nan,
            "vaso_0_24": 0, "vaso_24_48": 0, "vaso_48_72": 0, "mv_0_24": 0, "crrt_any": 0,
            "alb_hyper_0_24": 0, "alb_iso_0_24": 0, "cryst_0_24": 0,
            "alb_hyper_24_48": 0, "alb_iso_24_48": 0, "alb_hyper_48_72": 0, "alb_iso_48_72": 0,
            "diu_24_48": 0, "diu_48_72": 0,
            "co_admin_24_48": 0, "co_admin_48_72": 0, "co_admin_iso_24_48": 0, "co_admin_iso_48_72": 0,
            "in_0_24_ml": np.nan, "out_0_24_ml": np.nan, "net_0_24_ml": np.nan,
            "in_0_48_ml": np.nan, "out_0_48_ml": np.nan, "net_0_48_ml": np.nan,
            "in_24_72_ml": np.nan, "out_24_72_ml": np.nan, "net_24_72_ml": np.nan,
            "in_48_96_ml": np.nan, "out_48_96_ml": np.nan, "net_48_96_ml": np.nan,
        }
        hadm_to_stay[hid] = stid
    strobe["adult_first_stays"] = len(seen_subj)
    strobe["excl_los_lt_24h"] = excl_los

    # Diagnoses
    with gzip.open(os.path.join(NW_HOSP, "diagnoses_icd.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            stid = hadm_to_stay.get(r["hadm_id"])
            if not stid:
                continue
            code = (r.get("icd_code") or "").upper().replace(".", "")
            s = stays[stid]
            if code.startswith(("A40", "A41", "R652")): s["sepsis"] = 1
            if code.startswith(("K703", "K74", "K72", "K766")): s["cirrhosis_liver"] = 1
            if code.startswith(("N181", "N182", "N183", "N184", "N185", "N189")): s["ckd"] = 1
            if code.startswith(("N186", "Z992")): s["esrd"] = 1
            if code.startswith("I50"): s["chf"] = 1

    esrd_ids = [k for k, v in stays.items() if v["esrd"] == 1]
    for k in esrd_ids:
        del stays[k]
    strobe["excl_esrd"] = len(esrd_ids)
    valid_hadms = {v["hadm_id"]: k for k, v in stays.items()}

    # Lab items lookup for NWICU
    alb_ids, cr_ids, lac_ids = set(), set(), set()
    with gzip.open(os.path.join(NW_HOSP, "d_labitems.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            lbl = (r.get("label") or "").lower()
            fl = (r.get("fluid") or "").lower()
            if "blood" in fl or fl == "":
                if lbl == "albumin": alb_ids.add(r["itemid"])
                elif lbl == "creatinine": cr_ids.add(r["itemid"])
                elif "lactate" in lbl and "dehydrogenase" not in lbl: lac_ids.add(r["itemid"])
    all_lids = alb_ids | cr_ids | lac_ids
    alb_t, cr_t, lac_t = {}, {}, {}
    with gzip.open(os.path.join(NW_HOSP, "labevents.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            iid = r.get("itemid")
            if iid not in all_lids:
                continue
            stid = valid_hadms.get(r.get("hadm_id"))
            if not stid:
                continue
            try:
                val = float(r["valuenum"])
            except Exception:
                continue
            h = hrs_diff(parse_dt(r.get("charttime")), stays[stid]["intime"])
            if h is None or h < -24.0 or h > 168.0:
                continue
            s = stays[stid]
            if iid in alb_ids and 0.5 <= val <= 6.5:
                if -24 <= h <= 24:
                    if stid not in alb_t or abs(h) < alb_t[stid]:
                        alb_t[stid] = abs(h); s["alb_base"] = val
                elif 48 <= h <= 120:
                    if np.isnan(s["alb_post"]):
                        s["alb_post"] = val
            elif iid in cr_ids and 0.1 <= val <= 25.0:
                if -24 <= h <= 24:
                    if stid not in cr_t or abs(h) < cr_t[stid]:
                        cr_t[stid] = abs(h); s["cr_base"] = val
                if 0 <= h <= 168:
                    if np.isnan(s["cr_peak_7d"]) or val > s["cr_peak_7d"]:
                        s["cr_peak_7d"] = val
            elif iid in lac_ids and 0.1 <= val <= 30.0:
                if -24 <= h <= 24:
                    if stid not in lac_t or abs(h) < lac_t[stid]:
                        lac_t[stid] = abs(h); s["lac_base"] = val

    # EMAR: Albumin 25% vs 5%, Loop Diuretics, Vasopressors, Crystalloids
    diu_times = defaultdict(list)
    hy_times  = defaultdict(list)
    iso_times = defaultdict(list)
    with gzip.open(os.path.join(NW_HOSP, "emar.csv.gz"), "rt", errors="ignore") as f:
        for r in csv.DictReader(f):
            stid = valid_hadms.get(r.get("hadm_id"))
            if not stid:
                continue
            ev = (r.get("event_txt") or "").lower()
            if "not given" in ev or not any(k in ev for k in ["administered", "started", "given", "new bag", "infused", "confirmed", "applied"]):
                continue
            med = (r.get("medication") or "").lower()
            h = hrs_diff(parse_dt(r.get("charttime")), stays[stid]["intime"])
            if h is None or h < -6.0 or h > 72.0:
                continue
            s = stays[stid]
            if "albumin" in med:
                if "25" in med or "20" in med:
                    hy_times[stid].append(h)
                    if 0 <= h < 24: s["alb_hyper_0_24"] = 1
                    elif 24 <= h < 48: s["alb_hyper_24_48"] = 1
                    elif 48 <= h < 72: s["alb_hyper_48_72"] = 1
                elif "5" in med or "4" in med:
                    iso_times[stid].append(h)
                    if 0 <= h < 24: s["alb_iso_0_24"] = 1
                    elif 24 <= h < 48: s["alb_iso_24_48"] = 1
                    elif 48 <= h < 72: s["alb_iso_48_72"] = 1
            elif any(k in med for k in ["furosemide", "bumetanide", "torsemide", "lasix"]):
                diu_times[stid].append(h)
                if 24 <= h < 48: s["diu_24_48"] = 1
                elif 48 <= h < 72: s["diu_48_72"] = 1
            elif any(k in med for k in ["norepinephrine", "epinephrine", "vasopressin", "phenylephrine", "dopamine"]):
                if 0 <= h < 24: s["vaso_0_24"] = 1
                elif 24 <= h < 48: s["vaso_24_48"] = 1
                elif 48 <= h < 72: s["vaso_48_72"] = 1
            elif ("lactated ringer" in med or "plasma-lyte" in med or "0.9 %" in med or "0.9%" in med or "sodium chloride 0.9" in med) and not any(k in med for k in ["flush", "syringe", "lock", "0.45", "3 %"]):
                if 0 <= h < 24: s["cryst_0_24"] = 1

    rows = []
    for stid, s in stays.items():
        for dh in diu_times.get(stid, []):
            if 24 <= dh < 48:
                if any(abs(ah - dh) <= 12.0 for ah in hy_times.get(stid, [])):
                    s["co_admin_24_48"] = 1
                if any(abs(ah - dh) <= 12.0 for ah in iso_times.get(stid, [])):
                    s["co_admin_iso_24_48"] = 1
            elif 48 <= dh < 72:
                if any(abs(ah - dh) <= 12.0 for ah in hy_times.get(stid, [])):
                    s["co_admin_48_72"] = 1
                if any(abs(ah - dh) <= 12.0 for ah in iso_times.get(stid, [])):
                    s["co_admin_iso_48_72"] = 1
        cr0, crp = s["cr_base"], s["cr_peak_7d"]
        aki = 1 if (not np.isnan(cr0) and not np.isnan(crp) and (crp >= 2.0 * cr0 or crp >= 4.0)) else 0
        s["aki_kdigo23"] = aki
        s["make30"] = 1 if (s["mort_hosp"] == 1 or aki == 1) else 0
        s["severity_score"] = (s["vaso_0_24"]*3 + (2 if (not np.isnan(s["lac_base"]) and s["lac_base"]>=4) else (1 if (not np.isnan(s["lac_base"]) and s["lac_base"]>=2) else 0)) + (2 if (not np.isnan(cr0) and cr0>=2.0) else 0))
        del s["intime"]; del s["hadm_id"]; del s["subject_id"]; del s["esrd"]
        rows.append(s)

    df = pd.DataFrame(rows)
    excl_no_cr = int(df["cr_base"].isna().sum())
    df = df[df["cr_base"].notna()].copy()
    strobe["excl_no_cr_base"] = excl_no_cr
    strobe["final_analytic_n"] = len(df)
    strobe["phase1_hyper_n"] = int((df["alb_hyper_0_24"] == 1).sum())
    strobe["phase1_iso_n"] = int(((df["alb_iso_0_24"] == 1) & (df["alb_hyper_0_24"] == 0)).sum())
    strobe["phase2_diu_24_48_n"] = int(((df["los_h"] >= 48) & (df["diu_24_48"] == 1)).sum())
    strobe["phase2_coadmin_24_48_n"] = int(((df["los_h"] >= 48) & (df["co_admin_24_48"] == 1)).sum())
    df.to_csv(os.path.join(OUT_DIR, "nwicu_d8.csv"), index=False)
    print("NWICU done:", strobe)
    return strobe

if __name__ == "__main__":
    out = {"MIMIC-IV": extract_mimic(), "NWICU": extract_nwicu()}
    with open(os.path.join(OUT_DIR, "d8_strobe_mimic_nwicu.json"), "w") as f:
        json.dump(out, f, indent=2)
    print("=== MIMIC-IV + NWICU EXTRACTION COMPLETE ===")
