#!/usr/bin/env python3
"""
Direction 8 Extraction: eICU-CRD v2.0 & SICdb v1.0.8
Two-Phase Hyperoncotic (20%/25%) vs Iso-oncotic (4%/5%) Albumin
Phase 1: Resuscitation (0-24h) | Phase 2: De-resuscitation + Loop Diuretic Mediation (24-72h)
"""
import os, gzip, csv, json, re
from collections import defaultdict
import numpy as np
import pandas as pd

OUT_DIR = os.environ.get("RESULTS_DIR", "./results")
os.makedirs(OUT_DIR, exist_ok=True)

EICU_DIR = os.path.join(os.environ.get("ICU_DATA_ROOT", "./data"), "EICU 2.0数据")
SIC_DIR  = os.path.join(os.environ.get("ICU_DATA_ROOT", "./data"), "SICdb数据库/salzburg-intensive-care-database-sicdb-a-freely-accessible-intensive-care-database-1.0.8/salzburg-intensive-care-database-sicdb-a-freely-accessible-intensive-care-database-1.0.8")

def extract_eicu():
    print("=== Extracting eICU-CRD v2.0 ===")
    strobe = {}
    all_pts = []
    with gzip.open(os.path.join(EICU_DIR, "patient.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            all_pts.append(r)
    strobe["total_icu_stays"] = len(all_pts)

    # First adult ICU stay per patienthealthsystemstayid / uniquepid
    all_pts.sort(key=lambda x: (x["uniquepid"], int(x.get("unitvisitnumber") or 1)))
    seen_pid = set()
    stays = {}
    excl_los = 0
    for r in all_pts:
        upid = r["uniquepid"]
        if upid in seen_pid:
            continue
        age_s = (r.get("age") or "").strip()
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
            los_h = float(r.get("unitdischargeoffset") or 0) / 60.0
        except Exception:
            los_h = 0.0
        if los_h < 24.0:
            excl_los += 1
            continue
        stid = r["patientunitstayid"]
        mort_hosp = 1 if (r.get("hospitaldischargestatus") or "").lower() == "expired" else 0
        try:
            h_disch_h = float(r.get("hospitaldischargeoffset") or 0) / 60.0
        except Exception:
            h_disch_h = los_h
        mort_28d = 1 if (mort_hosp == 1 and h_disch_h <= 28*24.0) else 0
        dx = (r.get("apacheadmissiondx") or "").lower()
        try:
            wt = float(r.get("admissionweight") or np.nan)
            if not (30 <= wt <= 250): wt = np.nan
        except Exception:
            wt = np.nan
        stays[stid] = {
            "db": "eICU-CRD", "stay_id": stid,
            "unit_or_hosp_id": r.get("hospitalid", "HOSP"),
            "los_h": los_h, "age": age,
            "sex_male": 1 if (r.get("gender") or "").lower() == "male" else 0,
            "weight_kg": wt, "mort_hosp": mort_hosp, "mort_28d": mort_28d,
            "sepsis": 1 if "sepsis" in dx else 0,
            "cirrhosis_liver": 1 if any(k in dx for k in ["cirrhosis", "hepatic failure", "liver"]) else 0,
            "ckd": 0, "chf": 1 if "chf" in dx or "heart failure" in dx else 0, "esrd": 0,
            "severity_score": np.nan,
            "alb_base": np.nan, "alb_post": np.nan, "cr_base": np.nan, "cr_peak_7d": np.nan, "lac_base": np.nan,
            "vaso_0_24": 0, "vaso_24_48": 0, "vaso_48_72": 0, "mv_0_24": 0, "crrt_any": 0,
            "alb_hyper_0_24": 0, "alb_iso_0_24": 0, "cryst_0_24": 0,
            "alb_hyper_24_48": 0, "alb_iso_24_48": 0, "alb_hyper_48_72": 0, "alb_iso_48_72": 0,
            "diu_24_48": 0, "diu_48_72": 0,
            "co_admin_24_48": 0, "co_admin_48_72": 0, "co_admin_iso_24_48": 0, "co_admin_iso_48_72": 0,
            "in_0_24_ml": 0.0, "out_0_24_ml": 0.0,
            "in_0_48_ml": 0.0, "out_0_48_ml": 0.0,
            "in_24_72_ml": 0.0, "out_24_72_ml": 0.0,
            "in_48_96_ml": 0.0, "out_48_96_ml": 0.0,
        }
    strobe["adult_first_stays"] = len(seen_pid)
    strobe["excl_los_lt_24h"] = excl_los

    # APACHE IV
    with gzip.open(os.path.join(EICU_DIR, "apachePatientResult.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            stid = r.get("patientunitstayid")
            if stid in stays and r.get("apacheversion") == "IVa":
                try:
                    sc = float(r.get("apachescore"))
                    if sc >= 0: stays[stid]["severity_score"] = sc
                except Exception:
                    pass
    with gzip.open(os.path.join(EICU_DIR, "apacheApsVar.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            stid = r.get("patientunitstayid")
            if stid in stays:
                if r.get("intubated") == "1" or r.get("vent") == "1":
                    stays[stid]["mv_0_24"] = 1
                if r.get("dialysis") == "1":
                    stays[stid]["esrd"] = 1

    # Diagnosis table
    with gzip.open(os.path.join(EICU_DIR, "diagnosis.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            stid = r.get("patientunitstayid")
            if stid not in stays:
                continue
            ds = (r.get("diagnosisstring") or "").lower()
            s = stays[stid]
            if "sepsis" in ds or "septic shock" in ds: s["sepsis"] = 1
            if "cirrhosis" in ds or "hepatic failure" in ds: s["cirrhosis_liver"] = 1
            if "chronic kidney" in ds or "chronic renal" in ds: s["ckd"] = 1
            if "end stage renal" in ds or "esrd" in ds: s["esrd"] = 1
            if "congestive heart failure" in ds or "heart failure" in ds: s["chf"] = 1

    esrd_ids = [k for k, v in stays.items() if v["esrd"] == 1]
    for k in esrd_ids:
        del stays[k]
    strobe["excl_esrd"] = len(esrd_ids)

    # Labs
    alb_t, cr_t, lac_t = {}, {}, {}
    with gzip.open(os.path.join(EICU_DIR, "lab.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            stid = r.get("patientunitstayid")
            if stid not in stays:
                continue
            lname = (r.get("labname") or "").lower()
            if lname not in ("albumin", "creatinine", "lactate"):
                continue
            try:
                val = float(r["labresult"])
                h = float(r["labresultoffset"]) / 60.0
            except Exception:
                continue
            if h < -24.0 or h > 168.0:
                continue
            s = stays[stid]
            if lname == "albumin" and 0.5 <= val <= 6.5:
                if -24 <= h <= 24:
                    if stid not in alb_t or abs(h) < alb_t[stid]:
                        alb_t[stid] = abs(h); s["alb_base"] = val
                elif 48 <= h <= 120:
                    if np.isnan(s["alb_post"]):
                        s["alb_post"] = val
            elif lname == "creatinine" and 0.1 <= val <= 25.0:
                if -24 <= h <= 24:
                    if stid not in cr_t or abs(h) < cr_t[stid]:
                        cr_t[stid] = abs(h); s["cr_base"] = val
                if 0 <= h <= 168:
                    if np.isnan(s["cr_peak_7d"]) or val > s["cr_peak_7d"]:
                        s["cr_peak_7d"] = val
            elif lname == "lactate" and 0.1 <= val <= 30.0:
                if -24 <= h <= 24:
                    if stid not in lac_t or abs(h) < lac_t[stid]:
                        lac_t[stid] = abs(h); s["lac_base"] = val

    # Medications & Infusions (Albumin 25%/20% vs 5%/4%, Loop diuretics, Vasopressors)
    diu_times = defaultdict(list)
    hy_times  = defaultdict(list)
    iso_times = defaultdict(list)

    def parse_drug(stid, name, h):
        if h < -6.0 or h > 72.0:
            return
        nl = name.lower()
        s = stays[stid]
        if "albumin" in nl:
            if re.search(r'\b(25|20)\s*%', nl) or "25%" in nl or "20%" in nl or "25 %" in nl:
                hy_times[stid].append(h)
                if 0 <= h < 24: s["alb_hyper_0_24"] = 1
                elif 24 <= h < 48: s["alb_hyper_24_48"] = 1
                elif 48 <= h < 72: s["alb_hyper_48_72"] = 1
            elif re.search(r'\b(5|4)\s*%', nl) or "5%" in nl or "4%" in nl or "5 %" in nl:
                iso_times[stid].append(h)
                if 0 <= h < 24: s["alb_iso_0_24"] = 1
                elif 24 <= h < 48: s["alb_iso_24_48"] = 1
                elif 48 <= h < 72: s["alb_iso_48_72"] = 1
        elif any(k in nl for k in ["furosemide", "lasix", "bumetanide", "torsemide"]):
            diu_times[stid].append(h)
            if 24 <= h < 48: s["diu_24_48"] = 1
            elif 48 <= h < 72: s["diu_48_72"] = 1
        elif any(k in nl for k in ["norepinephrine", "levophed", "epinephrine", "vasopressin", "phenylephrine", "neosynephrine", "dopamine"]):
            if 0 <= h < 24: s["vaso_0_24"] = 1
            elif 24 <= h < 48: s["vaso_24_48"] = 1
            elif 48 <= h < 72: s["vaso_48_72"] = 1
        elif any(k in nl for k in ["lactated ringer", "plasma-lyte", "0.9%", "normal saline"]) and not any(k in nl for k in ["flush", "syringe", "0.45", "3%"]):
            if 0 <= h < 24: s["cryst_0_24"] = 1

    with gzip.open(os.path.join(EICU_DIR, "medication.csv.gz"), "rt", errors="ignore") as f:
        for r in csv.DictReader(f):
            stid = r.get("patientunitstayid")
            if stid not in stays: continue
            if (r.get("drugordercancelled") or "").lower() == "yes": continue
            try: h = float(r.get("drugstartoffset") or 0) / 60.0
            except Exception: continue
            parse_drug(stid, r.get("drugname") or "", h)

    with gzip.open(os.path.join(EICU_DIR, "infusionDrug.csv.gz"), "rt", errors="ignore") as f:
        for r in csv.DictReader(f):
            stid = r.get("patientunitstayid")
            if stid not in stays: continue
            try: h = float(r.get("infusionoffset") or 0) / 60.0
            except Exception: continue
            parse_drug(stid, r.get("drugname") or "", h)

    # IntakeOutput (Fluid balance & CRRT & crystalloid)
    with gzip.open(os.path.join(EICU_DIR, "intakeOutput.csv.gz"), "rt", errors="ignore") as f:
        for r in csv.DictReader(f):
            stid = r.get("patientunitstayid")
            if stid not in stays: continue
            try:
                h = float(r.get("intakeoutputoffset") or 0) / 60.0
                itot = float(r.get("intaketotal") or 0)
                otot = float(r.get("outputtotal") or 0)
            except Exception:
                continue
            if h < 0 or h > 96:
                continue
            s = stays[stid]
            cl = (r.get("celllabel") or "").lower()
            if "crrt" in cl or "dialysis" in cl:
                s["crrt_any"] = 1
            if 0 <= itot <= 10000:
                if 0 <= h < 24: s["in_0_24_ml"] += itot
                if 0 <= h < 48: s["in_0_48_ml"] += itot
                if 24 <= h < 72: s["in_24_72_ml"] += itot
                if 48 <= h < 96: s["in_48_96_ml"] += itot
            if 0 <= otot <= 10000:
                if 0 <= h < 24: s["out_0_24_ml"] += otot
                if 0 <= h < 48: s["out_0_48_ml"] += otot
                if 24 <= h < 72: s["out_24_72_ml"] += otot
                if 48 <= h < 96: s["out_48_96_ml"] += otot
            if 0 <= h < 24 and itot >= 250:
                s["cryst_0_24"] = 1

    rows = []
    for stid, s in stays.items():
        for dh in diu_times.get(stid, []):
            if 24 <= dh < 48:
                if any(abs(ah - dh) <= 12.0 for ah in hy_times.get(stid, [])): s["co_admin_24_48"] = 1
                if any(abs(ah - dh) <= 12.0 for ah in iso_times.get(stid, [])): s["co_admin_iso_24_48"] = 1
            elif 48 <= dh < 72:
                if any(abs(ah - dh) <= 12.0 for ah in hy_times.get(stid, [])): s["co_admin_48_72"] = 1
                if any(abs(ah - dh) <= 12.0 for ah in iso_times.get(stid, [])): s["co_admin_iso_48_72"] = 1
        s["net_0_24_ml"] = s["in_0_24_ml"] - s["out_0_24_ml"]
        s["net_0_48_ml"] = s["in_0_48_ml"] - s["out_0_48_ml"]
        s["net_24_72_ml"] = s["in_24_72_ml"] - s["out_24_72_ml"]
        s["net_48_96_ml"] = s["in_48_96_ml"] - s["out_48_96_ml"]
        cr0, crp = s["cr_base"], s["cr_peak_7d"]
        aki = 1 if (s["crrt_any"] == 1 or (not np.isnan(cr0) and not np.isnan(crp) and (crp >= 2.0 * cr0 or crp >= 4.0))) else 0
        s["aki_kdigo23"] = aki
        s["make30"] = 1 if (s["mort_hosp"] == 1 or s["crrt_any"] == 1 or aki == 1) else 0
        del s["esrd"]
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
    df.to_csv(os.path.join(OUT_DIR, "eicu_d8.csv"), index=False)
    print("eICU-CRD done:", strobe)
    return strobe

def extract_sicdb():
    print("=== Extracting SICdb v1.0.8 ===")
    strobe = {}
    # Find lactate lab IDs dynamically
    dr = pd.read_csv(os.path.join(SIC_DIR, "d_references.csv.gz"))
    lac_ids = set(dr[(dr["ReferenceName"] == "Laboratory") & (dr["ReferenceValue"].str.contains("lactat|laktat", case=False, na=False))]["ReferenceGlobalID"].astype(str).tolist())
    alb_ids = {"287"}
    cr_ids  = {"367", "368", "369"}
    print("SICdb lab IDs -> alb:", alb_ids, "cr:", cr_ids, "lac:", lac_ids)

    all_cases = []
    with gzip.open(os.path.join(SIC_DIR, "cases.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            all_cases.append(r)
    strobe["total_icu_stays"] = len(all_cases)
    all_cases.sort(key=lambda x: (x["PatientID"], int(x.get("OffsetAfterFirstAdmission") or 0)))
    seen_pid = set()
    stays = {}
    excl_los = 0
    for r in all_cases:
        pid = r["PatientID"]
        if pid in seen_pid:
            continue
        try:
            age = float(r.get("AgeOnAdmission") or 0)
        except Exception:
            continue
        if age < 18:
            continue
        seen_pid.add(pid)
        try:
            los_h = float(r.get("TimeOfStay") or 0) / 3600.0
        except Exception:
            los_h = 0.0
        if los_h < 24.0:
            excl_los += 1
            continue
        cid = r["CaseID"]
        icd = (r.get("ICD10Main") or "").upper()
        mort_hosp = 1 if r.get("DischargeState") == "2215" else 0
        ood = r.get("OffsetOfDeath")
        mort_28d = 1 if (mort_hosp == 1 or (ood and float(ood) <= 28*86400)) else 0
        crrt_h = float(r.get("HoursOfCRRT") or 0)
        wt_g = float(r.get("WeightOnAdmission") or 0)
        wt_kg = wt_g / 1000.0 if 30000 <= wt_g <= 250000 else np.nan
        stays[cid] = {
            "db": "SICdb", "stay_id": cid, "unit_or_hosp_id": r.get("HospitalUnit", "SIC"),
            "los_h": los_h, "age": age,
            "sex_male": 1 if r.get("Sex") == "735" else 0,
            "weight_kg": wt_kg, "mort_hosp": mort_hosp, "mort_28d": mort_28d,
            "sepsis": 1 if (r.get("AdmissionFormHasSepsis") == "740" or icd.startswith(("A40", "A41", "R65", "R572"))) else 0,
            "cirrhosis_liver": 1 if icd.startswith(("K70", "K72", "K74")) else 0,
            "ckd": 1 if icd.startswith("N18") else 0,
            "chf": 1 if icd.startswith("I50") else 0,
            "esrd": 1 if icd.startswith("N186") else 0,
            "severity_score": float(r["saps3"]) if r.get("saps3") else np.nan,
            "alb_base": np.nan, "alb_post": np.nan, "cr_base": np.nan, "cr_peak_7d": np.nan, "lac_base": np.nan,
            "vaso_0_24": 0, "vaso_24_48": 0, "vaso_48_72": 0, "mv_0_24": 0,
            "crrt_any": 1 if crrt_h > 0 else 0,
            "alb_hyper_0_24": 0, "alb_iso_0_24": 0, "cryst_0_24": 0,
            "alb_hyper_24_48": 0, "alb_iso_24_48": 0, "alb_hyper_48_72": 0, "alb_iso_48_72": 0,
            "diu_24_48": 0, "diu_48_72": 0,
            "co_admin_24_48": 0, "co_admin_48_72": 0, "co_admin_iso_24_48": 0, "co_admin_iso_48_72": 0,
            "in_0_24_ml": 0.0, "out_0_24_ml": 0.0,
            "in_0_48_ml": 0.0, "out_0_48_ml": 0.0,
            "in_24_72_ml": 0.0, "out_24_72_ml": 0.0,
            "in_48_96_ml": 0.0, "out_48_96_ml": 0.0,
        }
    strobe["adult_first_stays"] = len(seen_pid)
    strobe["excl_los_lt_24h"] = excl_los
    esrd_ids = [k for k, v in stays.items() if v["esrd"] == 1]
    for k in esrd_ids: del stays[k]
    strobe["excl_esrd"] = len(esrd_ids)

    # Labs
    all_lids = alb_ids | cr_ids | lac_ids
    alb_t, cr_t, lac_t = {}, {}, {}
    with gzip.open(os.path.join(SIC_DIR, "laboratory.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            lid = r.get("LaboratoryID")
            if lid not in all_lids: continue
            cid = r.get("CaseID")
            if cid not in stays: continue
            try:
                val = float(r["LaboratoryValue"])
                h = float(r["Offset"]) / 3600.0
            except Exception:
                continue
            if h < -24.0 or h > 168.0: continue
            s = stays[cid]
            if lid in alb_ids and 0.5 <= val <= 6.5:
                if -24 <= h <= 24:
                    if cid not in alb_t or abs(h) < alb_t[cid]: alb_t[cid] = abs(h); s["alb_base"] = val
                elif 48 <= h <= 120:
                    if np.isnan(s["alb_post"]): s["alb_post"] = val
            elif lid in cr_ids and 0.1 <= val <= 25.0:
                if -24 <= h <= 24:
                    if cid not in cr_t or abs(h) < cr_t[cid]: cr_t[cid] = abs(h); s["cr_base"] = val
                if 0 <= h <= 168:
                    if np.isnan(s["cr_peak_7d"]) or val > s["cr_peak_7d"]: s["cr_peak_7d"] = val
            elif lid in lac_ids and 0.1 <= val <= 30.0:
                if -24 <= h <= 24:
                    if cid not in lac_t or abs(h) < lac_t[cid]: lac_t[cid] = abs(h); s["lac_base"] = val

    # Medication: 2040 (Humanalbumin 20%), 1417/1450/1654 (Loop diuretics), 1562/1550 (Vasopressors), 2032/2035/2036/2037 (Crystalloids)
    HYPER_IDS = {"2040", "2169"}
    ISO_IDS   = {"2123", "2170"}
    DIU_IDS   = {"1417", "1450", "1654"}
    VASO_IDS  = {"1562", "1550"}
    CRYST_IDS = {"2032", "2035", "2036", "2037", "2038"}
    TARGET_DRUGS = HYPER_IDS | ISO_IDS | DIU_IDS | VASO_IDS | CRYST_IDS
    iso_times = defaultdict(list)
    diu_times = defaultdict(list)
    hy_times  = defaultdict(list)
    with gzip.open(os.path.join(SIC_DIR, "medication.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            did = r.get("DrugID")
            if did not in TARGET_DRUGS: continue
            cid = r.get("CaseID")
            if cid not in stays: continue
            try: h = float(r["Offset"]) / 3600.0
            except Exception: continue
            if h < -6.0 or h > 72.0: continue
            s = stays[cid]
            if did in HYPER_IDS:
                hy_times[cid].append(h)
                if 0 <= h < 24: s["alb_hyper_0_24"] = 1
                elif 24 <= h < 48: s["alb_hyper_24_48"] = 1
                elif 48 <= h < 72: s["alb_hyper_48_72"] = 1
            elif did in ISO_IDS:
                iso_times[cid].append(h)
                if 0 <= h < 24: s["alb_iso_0_24"] = 1
                elif 24 <= h < 48: s["alb_iso_24_48"] = 1
                elif 48 <= h < 72: s["alb_iso_48_72"] = 1
            elif did in DIU_IDS:
                diu_times[cid].append(h)
                if 24 <= h < 48: s["diu_24_48"] = 1
                elif 48 <= h < 72: s["diu_48_72"] = 1
            elif did in VASO_IDS:
                if 0 <= h < 24: s["vaso_0_24"] = 1
                elif 24 <= h < 48: s["vaso_24_48"] = 1
                elif 48 <= h < 72: s["vaso_48_72"] = 1
            elif did in CRYST_IDS:
                if 0 <= h < 24: s["cryst_0_24"] = 1

    # Hourly intake (2200) and urine output (725) from data_float_h.csv.gz
    with gzip.open(os.path.join(SIC_DIR, "data_float_h.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            did = r.get("DataID")
            if did not in ("2200", "725"): continue
            cid = r.get("CaseID")
            if cid not in stays: continue
            try:
                h = float(r["Offset"]) / 3600.0
                val = float(r["Val"])
            except Exception:
                continue
            if h < 0 or h > 96 or val < 0 or val > 5000: continue
            s = stays[cid]
            if did == "2200":
                if 0 <= h < 24: s["in_0_24_ml"] += val
                if 0 <= h < 48: s["in_0_48_ml"] += val
                if 24 <= h < 72: s["in_24_72_ml"] += val
                if 48 <= h < 96: s["in_48_96_ml"] += val
            elif did == "725":
                if 0 <= h < 24: s["out_0_24_ml"] += val
                if 0 <= h < 48: s["out_0_48_ml"] += val
                if 24 <= h < 72: s["out_24_72_ml"] += val
                if 48 <= h < 96: s["out_48_96_ml"] += val

    rows = []
    for cid, s in stays.items():
        for dh in diu_times.get(cid, []):
            if 24 <= dh < 48:
                if any(abs(ah - dh) <= 12.0 for ah in hy_times.get(cid, [])): s["co_admin_24_48"] = 1
                if any(abs(ah - dh) <= 12.0 for ah in iso_times.get(cid, [])): s["co_admin_iso_24_48"] = 1
            elif 48 <= dh < 72:
                if any(abs(ah - dh) <= 12.0 for ah in hy_times.get(cid, [])): s["co_admin_48_72"] = 1
                if any(abs(ah - dh) <= 12.0 for ah in iso_times.get(cid, [])): s["co_admin_iso_48_72"] = 1
        s["net_0_24_ml"] = s["in_0_24_ml"] - s["out_0_24_ml"]
        s["net_0_48_ml"] = s["in_0_48_ml"] - s["out_0_48_ml"]
        s["net_24_72_ml"] = s["in_24_72_ml"] - s["out_24_72_ml"]
        s["net_48_96_ml"] = s["in_48_96_ml"] - s["out_48_96_ml"]
        cr0, crp = s["cr_base"], s["cr_peak_7d"]
        aki = 1 if (s["crrt_any"] == 1 or (not np.isnan(cr0) and not np.isnan(crp) and (crp >= 2.0 * cr0 or crp >= 4.0))) else 0
        s["aki_kdigo23"] = aki
        s["make30"] = 1 if (s["mort_hosp"] == 1 or s["crrt_any"] == 1 or aki == 1) else 0
        del s["esrd"]
        rows.append(s)

    df = pd.DataFrame(rows)
    excl_no_cr = int(df["cr_base"].isna().sum())
    df = df[df["cr_base"].notna()].copy()
    strobe["excl_no_cr_base"] = excl_no_cr
    strobe["final_analytic_n"] = len(df)
    strobe["phase1_hyper_n"] = int((df["alb_hyper_0_24"] == 1).sum())
    strobe["phase2_diu_24_48_n"] = int(((df["los_h"] >= 48) & (df["diu_24_48"] == 1)).sum())
    strobe["phase2_coadmin_24_48_n"] = int(((df["los_h"] >= 48) & (df["co_admin_24_48"] == 1)).sum())
    df.to_csv(os.path.join(OUT_DIR, "sicdb_d8.csv"), index=False)
    print("SICdb done:", strobe)
    return strobe

if __name__ == "__main__":
    out = {"eICU-CRD": extract_eicu(), "SICdb": extract_sicdb()}
    with open(os.path.join(OUT_DIR, "d8_strobe_eicu_sicdb.json"), "w") as f:
        json.dump(out, f, indent=2)
    print("=== eICU-CRD + SICdb EXTRACTION COMPLETE ===")
