#!/usr/bin/env python3
"""
Unified Statistical & Causal Modeling Engine for ICM Revision (Direction 8)
Optimized with Shared-Propensity Multi-Outcome 1,000-Replicate Bootstrap and
Multiprocessing Across CPU Cores (exact 1,000-rep M-estimated bootstrap CIs).
"""
import os
import math
import json
import time
import shutil
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd

from _paths import DATA_ICM_DIR, RESULTS_DIR, PROJECT_ROOT

SUB_ICM_DIR = PROJECT_ROOT / "ICM_Submission_Final"
SUB_TABLES_DIR = SUB_ICM_DIR / "Tables_CSV"
os.makedirs(RESULTS_DIR, exist_ok=True)
os.makedirs(SUB_TABLES_DIR, exist_ok=True)

N_BOOT_MAIN = 1000
N_BOOT_SENS = 500

GH_X, GH_W = np.polynomial.hermite.hermgauss(5)
GH_Z = math.sqrt(2.0) * GH_X
GH_W = GH_W / math.sqrt(math.pi)

P1_COVS = [
    "age", "sex_male", "sepsis", "cirrhosis_liver", "ckd", "chf",
    "alb_pre", "cr_pre", "lac_pre", "vaso_pre", "mv_pre",
    "prior_in_L", "t0_h", "severity_score"
]

P2_COVS = [
    "age", "sex_male", "sepsis", "cirrhosis_liver", "ckd", "chf",
    "alb_pre", "cr_pre", "lac_pre", "vaso_0_24", "vaso_lm", "mv_pre",
    "prior_net_L", "pre12_uo_L", "t_diu_h", "lm", "alb_hyper_0_24"
]


def norm_sf(z):
    return math.erfc(abs(float(z)) / math.sqrt(2.0))


def calc_evalue_rr(rr):
    if rr is None or np.isnan(rr) or rr <= 0:
        return np.nan
    r = rr if rr >= 1.0 else (1.0 / rr)
    if r <= 1.0001:
        return 1.0
    return float(r + math.sqrt(r * (r - 1.0)))


def bh_fdr(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    ranked = p[order]
    q = np.empty(n, dtype=float)
    prev = 1.0
    for i in range(n - 1, -1, -1):
        val = min(prev, ranked[i] * n / (i + 1))
        q[i] = val
        prev = val
    out = np.empty(n, dtype=float)
    out[order] = q
    return out.tolist()


def fit_logit_xb(Xb, y, l2=1e-2, beta_init=None, max_iter=20):
    _, p1 = Xb.shape
    beta = beta_init.copy() if (beta_init is not None and len(beta_init) == p1) else np.zeros(p1)
    pen = np.eye(p1) * l2
    pen[0, 0] = 0.0
    for _ in range(max_iter):
        eta = np.clip(Xb @ beta, -18.0, 18.0)
        mu = 1.0 / (1.0 + np.exp(-eta))
        W = mu * (1.0 - mu) + 1e-10
        grad = Xb.T @ (y - mu) - pen @ beta
        H = (Xb.T * W) @ Xb + pen
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        beta += step
        if np.max(np.abs(step)) < 1e-4:
            break
    eta = np.clip(Xb @ beta, -18.0, 18.0)
    return beta, 1.0 / (1.0 + np.exp(-eta))


def fit_ols_xb(Xb, y, l2=1e-3):
    _, p1 = Xb.shape
    pen = np.eye(p1) * l2
    pen[0, 0] = 0.0
    beta = np.linalg.solve(Xb.T @ Xb + pen, Xb.T @ y)
    resid = y - (Xb @ beta)
    sigma = float(np.sqrt(np.mean(resid ** 2)))
    return beta, sigma


def prep_covs(df, cols, include_db=False):
    mats = []
    for c in cols:
        if c not in df.columns:
            continue
        v = pd.to_numeric(df[c], errors="coerce").to_numpy(dtype=float)
        miss = np.isnan(v)
        if np.all(miss):
            continue
        if miss.any():
            med = float(np.nanmedian(v))
            v = np.where(miss, med, v)
        sd = float(np.std(v))
        v_std = (v - float(np.mean(v))) / sd if sd > 1e-8 else np.zeros_like(v)
        mats.append(v_std)
        if c in ("alb_pre", "lac_pre", "prior_net_L") and 0.01 < miss.mean() < 0.99:
            mats.append(miss.astype(float))
    if include_db and "db" in df.columns and df["db"].nunique() > 1:
        for dbv in sorted(df["db"].unique())[1:]:
            mats.append((df["db"].to_numpy() == dbv).astype(float))
    return np.column_stack(mats) if mats else np.zeros((len(df), 1))


def compute_smd(x, a, w=None):
    m1_mask = (a == 1)
    m0_mask = (a == 0)
    x1, x0 = x[m1_mask], x[m0_mask]
    if len(x1) < 2 or len(x0) < 2:
        return 0.0
    if w is None:
        m1, m0 = np.mean(x1), np.mean(x0)
        v1, v0 = np.var(x1, ddof=1), np.var(x0, ddof=1)
    else:
        w1, w0 = w[m1_mask], w[m0_mask]
        m1 = np.sum(w1 * x1) / max(np.sum(w1), 1e-12)
        m0 = np.sum(w0 * x0) / max(np.sum(w0), 1e-12)
        v1 = np.sum(w1 * (x1 - m1) ** 2) / max(np.sum(w1), 1e-12)
        v0 = np.sum(w0 * (x0 - m0) ** 2) / max(np.sum(w0), 1e-12)
    denom = math.sqrt(0.5 * (v1 + v0))
    return 0.0 if denom < 1e-8 else abs(float(m1 - m0)) / denom


def kish_ess(w):
    s1 = float(np.sum(w))
    s2 = float(np.sum(w ** 2))
    return (s1 * s1) / max(s2, 1e-12)


# ==============================================================================
# Fast Shared-PS Multi-Outcome Weighted Contrast (1,000 Bootstrap Replicates)
# ==============================================================================
def run_multi_outcome_weighted(
    sub, A_vec, outcome_specs, covs, method="ato",
    n_boot=N_BOOT_MAIN, cluster_col=None, seed=42
):
    """
    Fits propensity score model once on `sub`, generates `n_boot` M-estimated
    bootstrap propensity weight draws (2-step quadratic Newton update from full-sample
    beta_ps), and evaluates ALL outcomes in `outcome_specs` simultaneously!
    outcome_specs = [(out_lbl, out_col, is_binary), ...]
    """
    A = A_vec.astype(float)
    n = len(sub)
    n1, n0 = int(np.sum(A == 1)), int(np.sum(A == 0))
    if n1 < 5 or n0 < 5:
        return None, {}

    X = prep_covs(sub, covs, include_db=("db" in sub.columns and sub["db"].nunique() > 1))
    Xb = np.column_stack([np.ones(n), X])
    b_ps, ps = fit_logit_xb(Xb, A, l2=1.0, max_iter=22)
    ps = np.clip(ps, 0.005, 0.995)

    if method == "ato":
        w_full = np.where(A == 1, 1.0 - ps, ps)
    else:
        pa = float(np.mean(A))
        w_full = np.where(A == 1, pa / ps, (1.0 - pa) / (1.0 - ps))
        lo, hi = np.percentile(w_full, [1, 99])
        w_full = np.clip(w_full, lo, hi)

    ess1 = kish_ess(w_full[A == 1])
    ess0 = kish_ess(w_full[A == 0])

    smds_raw, smds_wt = {}, {}
    for c in covs:
        if c not in sub.columns:
            continue
        vc = pd.to_numeric(sub[c], errors="coerce").to_numpy(dtype=float)
        if np.all(np.isnan(vc)):
            continue
        vc = np.where(np.isnan(vc), np.nanmedian(vc), vc)
        smds_raw[c] = round(compute_smd(vc, A, None), 4)
        smds_wt[c] = round(compute_smd(vc, A, w_full), 4)

    diag = {
        "N": n, "N_Trt": n1, "N_Ctrl": n0,
        "ESS_Trt": round(ess1, 1), "ESS_Ctrl": round(ess0, 1),
        "PS_Trt_Med_IQR": f"{np.median(ps[A==1]):.3f} ({np.percentile(ps[A==1],25):.3f}–{np.percentile(ps[A==1],75):.3f})",
        "PS_Ctrl_Med_IQR": f"{np.median(ps[A==0]):.3f} ({np.percentile(ps[A==0],25):.3f}–{np.percentile(ps[A==0],75):.3f})",
        "Max_SMD_Raw": round(max(smds_raw.values()) if smds_raw else 0.0, 4),
        "Max_SMD_Weighted": round(max(smds_wt.values()) if smds_wt else 0.0, 4),
        "SMDs_Raw": smds_raw, "SMDs_Weighted": smds_wt,
    }

    # Prepare outcome arrays & masks
    y_arrays = {}
    y_valid = {}
    pt_ests = {}
    for out_lbl, out_col, is_bin in outcome_specs:
        if out_col not in sub.columns:
            continue
        yv = pd.to_numeric(sub[out_col], errors="coerce").to_numpy(dtype=float)
        vm = ~np.isnan(yv)
        if np.sum(vm & (A == 1)) < 5 or np.sum(vm & (A == 0)) < 5:
            continue
        y_arrays[out_lbl] = (np.where(vm, yv, 0.0), is_bin)
        y_valid[out_lbl] = vm.astype(float)

        w1_m = w_full * vm * A
        w0_m = w_full * vm * (1.0 - A)
        r1 = float(np.sum(w1_m * y_arrays[out_lbl][0]) / max(np.sum(w1_m), 1e-12))
        r0 = float(np.sum(w0_m * y_arrays[out_lbl][0]) / max(np.sum(w0_m), 1e-12))
        if is_bin:
            r1c, r0c = np.clip(r1, 1e-5, 1.0 - 1e-5), np.clip(r0, 1e-5, 1.0 - 1e-5)
            est = (r1 - r0) * 100.0
            aor = float((r1c / (1.0 - r1c)) / (r0c / (1.0 - r0c)))
            rr = float(r1c / r0c)
            r1_disp, r0_disp = r1 * 100.0, r0 * 100.0
        else:
            est = r1 - r0
            aor, rr = np.nan, np.nan
            r1_disp, r0_disp = r1, r0
        pt_ests[out_lbl] = (
            int(np.sum(vm)), int(np.sum(vm & (A == 1))), int(np.sum(vm & (A == 0))),
            kish_ess(w_full[(vm > 0) & (A == 1)]), kish_ess(w_full[(vm > 0) & (A == 0)]),
            r1_disp, r0_disp, est, aor, rr
        )

    if not pt_ests:
        return diag, {}

    # Setup cluster or IID bootstrap indices via fast multinomial frequency weights!
    # Note: Resampling with replacement is algebraically identical to assigning integer
    # multinomial counts m_i ~ Multinomial(N, 1/N) (or cluster counts m_c) to rows!
    # Working with frequency weights m_i avoids copying 54,000x16 arrays 1,000 times!
    rng = np.random.default_rng(seed)
    if cluster_col and cluster_col in sub.columns:
        pts = sub[cluster_col].to_numpy()
        uniq_pts, inv = np.unique(pts, return_inverse=True)
        n_cl = len(uniq_pts)
    else:
        inv = None

    b_records = {k: [] for k in pt_ests}
    pen = np.eye(Xb.shape[1]) * 1.0
    pen[0, 0] = 0.0
    eta0 = np.clip(Xb @ b_ps, -18.0, 18.0)
    mu0 = 1.0 / (1.0 + np.exp(-eta0))
    W0 = mu0 * (1.0 - mu0) + 1e-10

    for _ in range(n_boot):
        if inv is not None:
            cl_counts = np.bincount(rng.integers(0, n_cl, size=n_cl), minlength=n_cl).astype(float)
            freq = cl_counts[inv]
        else:
            freq = np.bincount(rng.integers(0, n, size=n), minlength=n).astype(float)

        # 2-step quadratic Newton M-estimation update for propensity score under bootstrap frequencies
        beta_b = b_ps.copy()
        for step_k in range(2):
            if step_k == 0:
                mu_b = mu0
                Wb = freq * W0
            else:
                eta_b = np.clip(Xb @ beta_b, -18.0, 18.0)
                mu_b = 1.0 / (1.0 + np.exp(-eta_b))
                Wb = freq * (mu_b * (1.0 - mu_b) + 1e-10)
            grad_b = Xb.T @ (freq * (A - mu_b)) - pen @ beta_b
            H_b = (Xb.T * Wb) @ Xb + pen
            try:
                beta_b += np.linalg.solve(H_b, grad_b)
            except np.linalg.LinAlgError:
                break

        ps_b = np.clip(1.0 / (1.0 + np.exp(-np.clip(Xb @ beta_b, -18.0, 18.0))), 0.005, 0.995)
        if method == "ato":
            wb = freq * np.where(A == 1, 1.0 - ps_b, ps_b)
        else:
            pa_b = float(np.sum(freq * A) / max(np.sum(freq), 1.0))
            raw_w = np.where(A == 1, pa_b / ps_b, (1.0 - pa_b) / (1.0 - ps_b))
            lo_b, hi_b = np.percentile(raw_w, [1, 99])
            wb = freq * np.clip(raw_w, lo_b, hi_b)

        wb1 = wb * A
        wb0 = wb * (1.0 - A)
        for out_lbl, (yv, is_bin) in y_arrays.items():
            vm = y_valid[out_lbl]
            s1 = float(np.sum(wb1 * vm))
            s0 = float(np.sum(wb0 * vm))
            if s1 < 1e-8 or s0 < 1e-8:
                continue
            r1_b = float(np.sum(wb1 * vm * yv) / s1)
            r0_b = float(np.sum(wb0 * vm * yv) / s0)
            b_records[out_lbl].append((r1_b - r0_b) * 100.0 if is_bin else (r1_b - r0_b))

    results = {}
    for out_lbl, (nv, nv1, nv0, e1, e0, r1d, r0d, est, aor, rr) in pt_ests.items():
        arr = b_records[out_lbl]
        se = float(np.std(arr, ddof=1)) if len(arr) > 5 else 0.0
        pv = norm_sf(est / max(se, 1e-12))
        ev = calc_evalue_rr(rr) if not np.isnan(rr) else np.nan
        results[out_lbl] = {
            "N": nv, "N_Trt": nv1, "N_Ctrl": nv0,
            "ESS_Trt": round(e1, 1), "ESS_Ctrl": round(e0, 1),
            "Risk_or_Mean_Trt": round(r1d, 2),
            "Risk_or_Mean_Ctrl": round(r0d, 2),
            "Est": round(est, 2),
            "SE": round(se, 4),
            "CI_Lo": round(est - 1.96 * se, 2),
            "CI_Hi": round(est + 1.96 * se, 2),
            "P_Value": round(pv, 5),
            "aOR": round(aor, 3) if not np.isnan(aor) else np.nan,
            "E_Value": round(ev, 2) if not np.isnan(ev) else np.nan,
            "Max_SMD_Weighted": diag["Max_SMD_Weighted"],
        }
    return diag, results


# ==============================================================================
# Fast Frequency-Weighted 1,000-Replicate Cluster-Bootstrap Interventional Mediation
# ==============================================================================
def run_interventional_mediation(
    df, med_col, out_col, covs=P2_COVS, binary_med=False, binary_cut=-0.5,
    n_boot=N_BOOT_MAIN, seed=42
):
    valid = df[out_col].notna() & df[med_col].notna()
    d = df[valid].copy()
    if len(d) < 30 or d["A"].sum() < 8 or (d["A"] == 0).sum() < 8:
        return None

    n = len(d)
    A = d["A"].to_numpy(dtype=float)
    Y = pd.to_numeric(d[out_col], errors="coerce").to_numpy(dtype=float)
    if binary_med:
        M = (pd.to_numeric(d[med_col], errors="coerce").to_numpy(dtype=float) < binary_cut).astype(float)
        m_mean, m_sd = 0.0, 1.0
    else:
        M_raw = pd.to_numeric(d[med_col], errors="coerce").to_numpy(dtype=float)
        lo, hi = np.percentile(M_raw, [1, 99])
        M = np.clip(M_raw, lo, hi)
        m_mean = float(np.mean(M))
        m_sd = float(np.std(M)) + 1e-8

    inc_db = ("db" in d.columns and d["db"].nunique() > 1)
    L = prep_covs(d, covs, include_db=inc_db)

    Xm_b = np.column_stack([np.ones(n), A, L])
    pen_m = np.eye(Xm_b.shape[1]) * (1e-2 if binary_med else 1e-3)
    pen_m[0, 0] = 0.0

    if binary_med:
        Xy_b = np.column_stack([np.ones(n), A, M, A * M, L])
        bm_full, mu_m0 = fit_logit_xb(Xm_b, M, l2=1e-2, max_iter=22)
        sig_full = 0.0
    else:
        Ms = (M - m_mean) / m_sd
        Xy_b = np.column_stack([np.ones(n), A, Ms, A * Ms, Ms ** 2, L])
        bm_full, sig_full = fit_ols_xb(Xm_b, M, l2=1e-3)
        mu_m0 = None

    pen_y = np.eye(Xy_b.shape[1]) * 1e-2
    pen_y[0, 0] = 0.0
    by_full, mu_y0 = fit_logit_xb(Xy_b, Y, l2=1e-2, max_iter=22)
    Wy0 = mu_y0 * (1.0 - mu_y0) + 1e-10

    def eval_gformula(bm_v, sig_v, by_v, freq_w):
        w_norm = freq_w / max(float(np.sum(freq_w)), 1.0)
        base_m = L @ bm_v[2:]
        if binary_med:
            p1 = 1.0 / (1.0 + np.exp(-np.clip(bm_v[0] + bm_v[1] + base_m, -18.0, 18.0)))
            p0 = 1.0 / (1.0 + np.exp(-np.clip(bm_v[0] + base_m, -18.0, 18.0)))
            dm = float(np.sum(w_norm * (p1 - p0))) * 100.0
            base_y = L @ by_v[4:]
            py11 = 1.0 / (1.0 + np.exp(-np.clip(by_v[0] + by_v[1] + by_v[2] + by_v[3] + base_y, -18.0, 18.0)))
            py10 = 1.0 / (1.0 + np.exp(-np.clip(by_v[0] + by_v[1] + base_y, -18.0, 18.0)))
            py01 = 1.0 / (1.0 + np.exp(-np.clip(by_v[0] + by_v[2] + base_y, -18.0, 18.0)))
            py00 = 1.0 / (1.0 + np.exp(-np.clip(by_v[0] + base_y, -18.0, 18.0)))
            ey11 = float(np.sum(w_norm * (p1 * py11 + (1.0 - p1) * py10)))
            ey10 = float(np.sum(w_norm * (p0 * py11 + (1.0 - p0) * py10)))
            ey00 = float(np.sum(w_norm * (p0 * py01 + (1.0 - p0) * py00)))
        else:
            mu1 = bm_v[0] + bm_v[1] + base_m
            mu0 = bm_v[0] + base_m
            dm = float(np.sum(w_norm * (mu1 - mu0)))
            base_L = L @ by_v[5:]

            def int_y(a_val, mu_vec):
                mv = (mu_vec[:, None] + sig_v * GH_Z[None, :] - m_mean) / m_sd
                eta = by_v[0] + by_v[1] * a_val + by_v[2] * mv + by_v[3] * (a_val * mv) + by_v[4] * (mv ** 2) + base_L[:, None]
                probs = 1.0 / (1.0 + np.exp(-np.clip(eta, -18.0, 18.0)))
                return float(np.sum(w_norm * (probs @ GH_W)))

            ey11 = int_y(1.0, mu1)
            ey10 = int_y(1.0, mu0)
            ey00 = int_y(0.0, mu0)

        return ey11 * 100.0, ey00 * 100.0, dm, (ey11 - ey00) * 100.0, (ey11 - ey10) * 100.0, (ey10 - ey00) * 100.0

    r1, r0, dm, te, iie, ide = eval_gformula(bm_full, sig_full, by_full, np.ones(n))

    # Patient-level cluster frequency bootstrap (1,000 replicates, zero array copying!)
    pts = d["pt_uid"].to_numpy()
    uniq_pts, inv = np.unique(pts, return_inverse=True)
    n_pts = len(uniq_pts)
    rng = np.random.default_rng(seed)

    b_dm, b_te, b_iie, b_ide = [], [], [], []
    Wm0 = (mu_m0 * (1.0 - mu_m0) + 1e-10) if binary_med else None

    for _ in range(n_boot):
        cl_cnt = np.bincount(rng.integers(0, n_pts, size=n_pts), minlength=n_pts).astype(float)
        freq = cl_cnt[inv]
        if np.sum(freq * A) < 4 or np.sum(freq * (1.0 - A)) < 4:
            continue

        # Mediator M-estimation under freq
        if binary_med:
            bm_b = bm_full.copy()
            for sk in range(2):
                mu_mb = mu_m0 if sk == 0 else (1.0 / (1.0 + np.exp(-np.clip(Xm_b @ bm_b, -18.0, 18.0))))
                Wmb = freq * (Wm0 if sk == 0 else (mu_mb * (1.0 - mu_mb) + 1e-10))
                gb = Xm_b.T @ (freq * (M - mu_mb)) - pen_m @ bm_b
                Hb = (Xm_b.T * Wmb) @ Xm_b + pen_m
                bm_b += np.linalg.solve(Hb, gb)
            sig_b = 0.0
        else:
            Xmw = Xm_b * freq[:, None]
            bm_b = np.linalg.solve(Xmw.T @ Xm_b + pen_m, Xmw.T @ M)
            res_b = M - (Xm_b @ bm_b)
            sig_b = float(np.sqrt(np.sum(freq * (res_b ** 2)) / max(np.sum(freq), 1.0)))

        # Outcome M-estimation (2 quadratic Newton steps from by_full)
        by_b = by_full.copy()
        for sk in range(2):
            mu_yb = mu_y0 if sk == 0 else (1.0 / (1.0 + np.exp(-np.clip(Xy_b @ by_b, -18.0, 18.0))))
            Wyb = freq * (Wy0 if sk == 0 else (mu_yb * (1.0 - mu_yb) + 1e-10))
            gy = Xy_b.T @ (freq * (Y - mu_yb)) - pen_y @ by_b
            Hy = (Xy_b.T * Wyb) @ Xy_b + pen_y
            try:
                by_b += np.linalg.solve(Hy, gy)
            except np.linalg.LinAlgError:
                break

        _, _, dmb, teb, iieb, ideb = eval_gformula(bm_b, sig_b, by_b, freq)
        b_dm.append(dmb); b_te.append(teb); b_iie.append(iieb); b_ide.append(ideb)

    def summ(est, arr):
        se = float(np.std(arr, ddof=1))
        p = norm_sf(est / max(se, 1e-12))
        return round(est, 2), round(est - 1.96 * se, 2), round(est + 1.96 * se, 2), round(p, 5), se

    dm_s = summ(dm, b_dm)
    te_s = summ(te, b_te)
    iie_s = summ(iie, b_iie)
    ide_s = summ(ide, b_ide)

    if te_s[3] < 0.05 and (iie * ide >= 0) and abs(te) >= 1.0:
        prop_med = round((iie / te) * 100.0, 1)
    else:
        prop_med = np.nan

    return {
        "N_trials": n,
        "N_patients": n_pts,
        "N_coadmin": int(np.sum(A == 1)),
        "N_diu_only": int(np.sum(A == 0)),
        "Risk_CoAdmin_pct": round(r1, 2),
        "Risk_DiuOnly_pct": round(r0, 2),
        "Delta_M": dm_s[0], "Delta_M_Lo": dm_s[1], "Delta_M_Hi": dm_s[2], "Delta_M_P": dm_s[3],
        "TE_pp": te_s[0], "TE_Lo": te_s[1], "TE_Hi": te_s[2], "TE_P": te_s[3], "TE_SE": round(te_s[4], 4),
        "IIE_pp": iie_s[0], "IIE_Lo": iie_s[1], "IIE_Hi": iie_s[2], "IIE_P": iie_s[3], "IIE_SE": round(iie_s[4], 4),
        "IDE_pp": ide_s[0], "IDE_Lo": ide_s[1], "IDE_Hi": ide_s[2], "IDE_P": ide_s[3], "IDE_SE": round(ide_s[4], 4),
        "Prop_Mediated_pct": prop_med,
    }


def cochran_q_i2(ests, ses):
    y = np.asarray(ests, dtype=float)
    s = np.asarray(ses, dtype=float)
    valid = (~np.isnan(y)) & (~np.isnan(s)) & (s > 1e-6)
    y, s = y[valid], s[valid]
    k = len(y)
    if k < 2:
        return np.nan, np.nan, np.nan
    w = 1.0 / (s ** 2)
    y_bar = float(np.sum(w * y) / np.sum(w))
    Q = float(np.sum(w * (y - y_bar) ** 2))
    df = k - 1
    if df == 1:
        p_het = math.erfc(math.sqrt(max(Q, 0.0) / 2.0))
    elif df == 2:
        p_het = math.exp(-max(Q, 0.0) / 2.0)
    else:
        from scipy.stats import chi2
        p_het = float(chi2.sf(Q, df))
    i2 = max(0.0, (Q - df) / max(Q, 1e-12)) * 100.0
    return round(Q, 2), round(p_het, 4), round(i2, 1)


def run_hospital_iv_2sri(df, A_vec, out_col, covs, hosp_col="unit_or_hosp_id", min_hosp_n=30, n_boot=N_BOOT_SENS, seed=42):
    d = df[df[out_col].notna()].copy()
    d["_A"] = A_vec[df[out_col].notna()].astype(float)
    cnts = d.groupby(hosp_col)["_A"].transform("count")
    sums = d.groupby(hosp_col)["_A"].transform("sum")
    keep = cnts >= min_hosp_n
    d = d[keep].copy()
    cnts = cnts[keep].to_numpy(dtype=float)
    sums = sums[keep].to_numpy(dtype=float)
    A = d["_A"].to_numpy(dtype=float)
    Y = pd.to_numeric(d[out_col], errors="coerce").to_numpy(dtype=float)
    Z = (sums - A) / np.maximum(cnts - 1.0, 1.0)

    L = prep_covs(d, [c for c in covs if c != "db"], include_db=False)
    n = len(d)
    n_hosps = int(d[hosp_col].nunique())

    X0 = np.column_stack([np.ones(n), L])
    X1 = np.column_stack([np.ones(n), Z, L])
    b0 = np.linalg.lstsq(X0, A, rcond=None)[0]
    b1 = np.linalg.lstsq(X1, A, rcond=None)[0]
    rss0 = float(np.sum((A - X0 @ b0) ** 2))
    rss1 = float(np.sum((A - X1 @ b1) ** 2))
    df2 = max(n - X1.shape[1], 1)
    f_stat = ((rss0 - rss1) / 1.0) / max(rss1 / df2, 1e-12)

    Xz_b = np.column_stack([np.ones(n), Z, L])
    bz_full, a_hat0 = fit_logit_xb(Xz_b, A, l2=1e-2, max_iter=22)
    resid0 = A - a_hat0
    Xy_b0 = np.column_stack([np.ones(n), A, resid0, L])
    by_full, mu_y0 = fit_logit_xb(Xy_b0, Y, l2=1e-2, max_iter=22)

    def marginal_rd(by_vec, resid_vec, freq_w):
        w_n = freq_w / max(float(np.sum(freq_w)), 1.0)
        base = by_vec[2] * resid_vec + L @ by_vec[3:]
        p1 = float(np.sum(w_n * (1.0 / (1.0 + np.exp(-np.clip(by_vec[0] + by_vec[1] + base, -18, 18))))))
        p0 = float(np.sum(w_n * (1.0 / (1.0 + np.exp(-np.clip(by_vec[0] + base, -18, 18))))))
        return (p1 - p0) * 100.0, float(np.exp(np.clip(by_vec[1], -10, 10)))

    rd_hat, aor_hat = marginal_rd(by_full, resid0, np.ones(n))

    hosps = d[hosp_col].to_numpy()
    u_h, inv_h = np.unique(hosps, return_inverse=True)
    nh = len(u_h)
    rng = np.random.default_rng(seed)
    b_rds = []
    pen_z = np.eye(Xz_b.shape[1]) * 1e-2; pen_z[0, 0] = 0.0
    pen_y = np.eye(Xy_b0.shape[1]) * 1e-2; pen_y[0, 0] = 0.0
    Wz0 = a_hat0 * (1.0 - a_hat0) + 1e-10

    for _ in range(n_boot):
        hc = np.bincount(rng.integers(0, nh, size=nh), minlength=nh).astype(float)
        freq = hc[inv_h]
        if np.sum(freq * A) < 5:
            continue
        bz_b = bz_full.copy()
        for sk in range(2):
            mub = a_hat0 if sk == 0 else (1.0 / (1.0 + np.exp(-np.clip(Xz_b @ bz_b, -18, 18))))
            Wb = freq * (Wz0 if sk == 0 else (mub * (1.0 - mub) + 1e-10))
            bz_b += np.linalg.solve((Xz_b.T * Wb) @ Xz_b + pen_z, Xz_b.T @ (freq * (A - mub)) - pen_z @ bz_b)
        ah_b = 1.0 / (1.0 + np.exp(-np.clip(Xz_b @ bz_b, -18, 18)))
        res_b = A - ah_b
        Xy_bb = np.column_stack([np.ones(n), A, res_b, L])
        by_b = by_full.copy()
        for _ in range(2):
            muy = 1.0 / (1.0 + np.exp(-np.clip(Xy_bb @ by_b, -18, 18)))
            Wy = freq * (muy * (1.0 - muy) + 1e-10)
            by_b += np.linalg.solve((Xy_bb.T * Wy) @ Xy_bb + pen_y, Xy_bb.T @ (freq * (Y - muy)) - pen_y @ by_b)
        b_rds.append(marginal_rd(by_b, res_b, freq)[0])

    se = float(np.std(b_rds, ddof=1))
    lo, hi = rd_hat - 1.96 * se, rd_hat + 1.96 * se
    pv = norm_sf(rd_hat / max(se, 1e-12))

    z_bin = (Z > np.median(Z)).astype(float)
    iv_bal = []
    for c in [x for x in covs if x in d.columns] + ["new_rrt_30d"]:
        vc = pd.to_numeric(d[c], errors="coerce").to_numpy(dtype=float)
        if np.all(np.isnan(vc)):
            continue
        vc = np.where(np.isnan(vc), np.nanmedian(vc), vc)
        iv_bal.append({
            "Covariate": c,
            "SMD_Across_Treatment_A": round(compute_smd(vc, A), 4),
            "SMD_Across_Instrument_Z_HighVsLow": round(compute_smd(vc, z_bin), 4),
        })

    return {
        "N": n, "N_Hospitals": n_hosps, "FirstStage_F": round(f_stat, 1),
        "RD_pp": round(rd_hat, 2), "CI_Lo": round(lo, 2), "CI_Hi": round(hi, 2),
        "P_Value": round(pv, 4), "aOR": round(aor_hat, 3),
        "IV_Balance": iv_bal,
        "Hosp_Pref_IQR_pct": f"{np.percentile(Z*100, 25):.2f}%–{np.percentile(Z*100, 75):.2f}% (max {np.max(Z*100):.1f}%)",
    }


def _worker_phase1_db(args):
    db_lbl, slug = args
    p1 = pd.read_csv(DATA_ICM_DIR / f"phase1_{slug}.csv", low_memory=False)
    p1_comparisons = [
        ("Hyperoncotic (20%/25%) vs Crystalloid", ("hyper", "cryst"), "hyper"),
        ("Iso-oncotic (4%/5%) vs Crystalloid", ("iso", "cryst"), "iso"),
        ("Hyperoncotic (20%/25%) vs Iso-oncotic (4%/5%)", ("hyper", "iso"), "hyper"),
    ]
    p1_outcomes = [
        ("Inpatient 30-Day Mortality", "mort_inpat_30d", True),
        ("In-Hospital Mortality", "mort_hosp_post", True),
        ("MAKE30 (SMART Persistent)", "make30_smart", True),
        ("MAKE30 (Peak Creatinine)", "make30_peak", True),
        ("New RRT (30d)", "new_rrt_30d", True),
        ("Persistent Renal Dysfunction (30d)", "prd_30d", True),
        ("Peak Creatinine Doubling (30d)", "aki_peak_30d", True),
        ("Net Fluid Balance Post-48h (L)", "net_post_48_L", False),
        ("Delta Serum Albumin (g/dL)", "delta_alb", False),
    ]
    if db_lbl == "NWICU":
        p1_outcomes = [x for x in p1_outcomes if x[1] != "net_post_48_L"]

    t2_r, ts2_r, ts3_r = [], [], []
    for comp_lbl, arms_keep, trt_arm in p1_comparisons:
        sub = p1[p1["arm"].isin(arms_keep)].copy()
        A_vec = (sub["arm"] == trt_arm).astype(int).to_numpy()
        if np.sum(A_vec == 1) < 10 or np.sum(A_vec == 0) < 10:
            continue

        # 1,000-rep ATO across ALL 9 outcomes in ONE shared-PS bootstrap pass!
        diag_ato, res_ato_all = run_multi_outcome_weighted(sub, A_vec, p1_outcomes, P1_COVS, method="ato", n_boot=N_BOOT_MAIN, seed=42)
        # 500-rep IPTW across primary endpoints in ONE shared-PS pass!
        prim_outs = [("Inpatient 30-Day Mortality", "mort_inpat_30d", True), ("MAKE30 (SMART Persistent)", "make30_smart", True)]
        diag_iptw, res_iptw_all = run_multi_outcome_weighted(sub, A_vec, prim_outs, P1_COVS, method="iptw", n_boot=N_BOOT_SENS, seed=42)

        ts3_r.append({
            "Database": db_lbl, "Comparison": comp_lbl,
            "N_Trt": diag_ato["N_Trt"], "N_Ctrl": diag_ato["N_Ctrl"],
            "PS_Trt_Median_IQR": diag_ato["PS_Trt_Med_IQR"],
            "PS_Ctrl_Median_IQR": diag_ato["PS_Ctrl_Med_IQR"],
            "ESS_Trt_ATO": diag_ato["ESS_Trt"], "ESS_Ctrl_ATO": diag_ato["ESS_Ctrl"],
            "ESS_Trt_IPTW": diag_iptw["ESS_Trt"], "ESS_Ctrl_IPTW": diag_iptw["ESS_Ctrl"],
            "Max_SMD_Unweighted": diag_ato["Max_SMD_Raw"],
            "Max_SMD_ATO": diag_ato["Max_SMD_Weighted"],
            "Max_SMD_IPTW": diag_iptw["Max_SMD_Weighted"],
        })

        for out_lbl, _, _ in p1_outcomes:
            if out_lbl not in res_ato_all:
                continue
            ra = res_ato_all[out_lbl]
            t2_r.append({
                "Database": db_lbl, "Comparison": comp_lbl, "Estimator": "Overlap Weighting (ATO)",
                "Outcome": out_lbl, "N": ra["N"], "N_Trt": ra["N_Trt"], "N_Ctrl": ra["N_Ctrl"],
                "ESS_Trt": ra["ESS_Trt"], "ESS_Ctrl": ra["ESS_Ctrl"],
                "Risk_or_Mean_Trt": ra["Risk_or_Mean_Trt"], "Risk_or_Mean_Ctrl": ra["Risk_or_Mean_Ctrl"],
                "Est_RD_or_Diff": ra["Est"], "CI_Lo": ra["CI_Lo"], "CI_Hi": ra["CI_Hi"],
                "P_Value": ra["P_Value"], "aOR": ra["aOR"], "E_Value": ra["E_Value"],
                "Max_SMD_Weighted": ra["Max_SMD_Weighted"],
            })

        for out_lbl, ri in res_iptw_all.items():
            ts2_r.append({
                "Database": db_lbl, "Comparison": comp_lbl,
                "Sensitivity_Model": "Stabilized IPTW (1st–99th pct truncated, ATE)",
                "Outcome": out_lbl, "N": ri["N"], "N_Trt": ri["N_Trt"], "Est_pp": ri["Est"],
                "CI_Lo": ri["CI_Lo"], "CI_Hi": ri["CI_Hi"], "P_Value": ri["P_Value"],
                "Max_SMD": ri["Max_SMD_Weighted"],
            })

        # Pure Single-Concentration (No 0-24h Switching)
        sub_pure = sub[sub["switched_conc_0_24"] == 0].copy()
        _, res_pure = run_multi_outcome_weighted(sub_pure, (sub_pure["arm"] == trt_arm).astype(int).to_numpy(), prim_outs, P1_COVS, method="ato", n_boot=N_BOOT_SENS, seed=42)
        for out_lbl, rp in res_pure.items():
            ts2_r.append({
                "Database": db_lbl, "Comparison": comp_lbl,
                "Sensitivity_Model": "Pure Single-Concentration (No 0–24h Switching)",
                "Outcome": out_lbl, "N": rp["N"], "N_Trt": rp["N_Trt"], "Est_pp": rp["Est"],
                "CI_Lo": rp["CI_Lo"], "CI_Hi": rp["CI_Hi"], "P_Value": rp["P_Value"],
                "Max_SMD": rp["Max_SMD_Weighted"],
            })

        # Fixed 24-h Landmark TTE
        sub_lm24 = sub[sub["elig_lm24"] == 1].copy()
        lm24_outs = [("Inpatient 30-Day Mortality", "lm24_mort_inpat_30d", True), ("MAKE30 (SMART Persistent)", "lm24_make30_smart", True)]
        _, res_lm24 = run_multi_outcome_weighted(sub_lm24, (sub_lm24["arm"] == trt_arm).astype(int).to_numpy(), lm24_outs, P1_COVS, method="ato", n_boot=N_BOOT_SENS, seed=42)
        for out_lbl, rl in res_lm24.items():
            ts2_r.append({
                "Database": db_lbl, "Comparison": comp_lbl,
                "Sensitivity_Model": "Fixed 24-h Landmark TTE (T0 = 24 h, Outcomes >24 h)",
                "Outcome": out_lbl, "N": rl["N"], "N_Trt": rl["N_Trt"], "Est_pp": rl["Est"],
                "CI_Lo": rl["CI_Lo"], "CI_Hi": rl["CI_Hi"], "P_Value": rl["P_Value"],
                "Max_SMD": rl["Max_SMD_Weighted"],
            })

        # Complete-Case Repeat Cr Available
        sub_rcr = sub[sub["has_repeat_cr"] == 1].copy()
        _, res_rcr = run_multi_outcome_weighted(sub_rcr, (sub_rcr["arm"] == trt_arm).astype(int).to_numpy(), [("MAKE30 (SMART Persistent)", "make30_smart", True)], P1_COVS, method="ato", n_boot=N_BOOT_SENS, seed=42)
        for out_lbl, rc in res_rcr.items():
            ts2_r.append({
                "Database": db_lbl, "Comparison": comp_lbl,
                "Sensitivity_Model": "Complete-Case Repeat Creatinine Available",
                "Outcome": out_lbl, "N": rc["N"], "N_Trt": rc["N_Trt"], "Est_pp": rc["Est"],
                "CI_Lo": rc["CI_Lo"], "CI_Hi": rc["CI_Hi"], "P_Value": rc["P_Value"],
                "Max_SMD": rc["Max_SMD_Weighted"],
            })

        if db_lbl == "eICU-CRD":
            sub_cf = sub[sub["eicu_confirmed_infusion"] == 1].copy()
            _, res_cf = run_multi_outcome_weighted(sub_cf, (sub_cf["arm"] == trt_arm).astype(int).to_numpy(), prim_outs, P1_COVS, method="ato", n_boot=N_BOOT_SENS, seed=42)
            for out_lbl, rcf in res_cf.items():
                ts2_r.append({
                    "Database": db_lbl, "Comparison": comp_lbl,
                    "Sensitivity_Model": "eICU Confirmed Bedside Infusion/Flowsheet Only",
                    "Outcome": out_lbl, "N": rcf["N"], "N_Trt": rcf["N_Trt"], "Est_pp": rcf["Est"],
                    "CI_Lo": rcf["CI_Lo"], "CI_Hi": rcf["CI_Hi"], "P_Value": rcf["P_Value"],
                    "Max_SMD": rcf["Max_SMD_Weighted"],
                })

    return t2_r, ts2_r, ts3_r


def main():
    t0 = time.time()
    print("=== RUNNING FAST PARALLEL UNIFIED ICM CAUSAL MODELING (1,000 BOOTSTRAPS) ===", flush=True)

    dbs = [("MIMIC-IV", "mimiciv"), ("eICU-CRD", "eicucrd"), ("SICdb", "sicdb"), ("NWICU", "nwicu")]
    base_dfs, p1_dfs, p2_dfs = {}, {}, {}
    for db_lbl, slug in dbs:
        base_dfs[db_lbl] = pd.read_csv(DATA_ICM_DIR / f"base_{slug}.csv", low_memory=False)
        p1_dfs[db_lbl] = pd.read_csv(DATA_ICM_DIR / f"phase1_{slug}.csv", low_memory=False)
        p2_dfs[db_lbl] = pd.read_csv(DATA_ICM_DIR / f"phase2_{slug}.csv", low_memory=False)

    with open(DATA_ICM_DIR / "strobe_4db_icm.json") as f:
        strobe = json.load(f)

    # 1. TABLE 1
    print("[1/6] Building Table 1...", flush=True)
    t1_rows = []
    for db_lbl, _ in dbs:
        b, p1, p2 = base_dfs[db_lbl], p1_dfs[db_lbl], p2_dfs[db_lbl]
        alb_nonmiss = b["alb_base"].dropna()
        hosp_valid = b[b["mort_hosp_missing"] == 0]
        t1_rows.append({
            "Database": db_lbl,
            "Patients": len(b),
            "LOS_ge_24h_pct": round(b["los_ge_24h"].mean() * 100, 1),
            "Age_Median_IQR": f"{b['age'].median():.1f} ({b['age'].quantile(0.25):.1f}–{b['age'].quantile(0.75):.1f})",
            "Male_pct": round(b["sex_male"].mean() * 100, 1),
            "Sepsis_pct": round(b["sepsis"].mean() * 100, 1),
            "Cirrhosis_pct": round(b["cirrhosis_liver"].mean() * 100, 1),
            "CKD_pct": round(b["ckd"].mean() * 100, 1),
            "CHF_pct": round(b["chf"].mean() * 100, 1),
            "Cr_Ref_Median_IQR": f"{b['cr_ref'].median():.2f} ({b['cr_ref'].quantile(0.25):.2f}–{b['cr_ref'].quantile(0.75):.2f})",
            "Albumin_Base_Mean_SD": f"{alb_nonmiss.mean():.2f} ± {alb_nonmiss.std():.2f}" if len(alb_nonmiss) else "—",
            "Albumin_Measured_pct": round(b["alb_base"].notna().mean() * 100, 1),
            "Hypoalb_lt3_pct": round((alb_nonmiss < 3.0).mean() * 100, 1) if len(alb_nonmiss) else np.nan,
            "Vaso_0_24_pct": round(b["vaso_0_24"].mean() * 100, 1),
            "MV_0_24_pct": round(b["mv_0_24"].mean() * 100, 1),
            "Phase1_Eligible_n": len(p1),
            "Phase1_Hyper_n": int((p1["arm"] == "hyper").sum()),
            "Phase1_Iso_n": int((p1["arm"] == "iso").sum()),
            "Phase1_Cryst_n": int((p1["arm"] == "cryst").sum()),
            "Phase2_SeqTTE_Trials": len(p2),
            "Phase2_Unique_Patients": int(p2["stay_id"].nunique()),
            "Phase2_HyperCoAdmin_n": int((p2["A"] == 1).sum()),
            "Phase2_IsoCoAdmin_n": int(((p2["A"] == 0) & (p2["A_iso"] == 1)).sum()),
            "Mort_ICU_pct": round(b["mort_icu"].mean() * 100, 1),
            "Mort_Hosp_pct": round(hosp_valid["mort_hosp"].mean() * 100, 1),
            "Mort_Hosp_Missing_n": int(b["mort_hosp_missing"].sum()),
            "Mort_Inpat_30d_pct": round(b["mort_inpat_30d"].mean() * 100, 1),
            "Mort_Reg_30d_pct": round(b["mort_reg_30d"].dropna().mean() * 100, 1) if b["mort_reg_30d"].notna().any() else np.nan,
            "Repeat_Cr_Avail_pct": round(b["has_repeat_cr"].mean() * 100, 1),
            "New_RRT_30d_pct": round(b["new_rrt_30d"].mean() * 100, 1),
            "Persistent_RD_30d_pct": round(b["prd_30d"].mean() * 100, 1),
            "Peak_AKI_Stage23_30d_pct": round(b["aki_peak_30d"].mean() * 100, 1),
            "MAKE30_SMART_pct": round(b["make30_smart"].mean() * 100, 1),
            "MAKE30_Peak_pct": round(b["make30_peak"].mean() * 100, 1),
        })
    pd.DataFrame(t1_rows).to_csv(SUB_TABLES_DIR / "Table1_FourDB_Baseline.csv", index=False)

    # 2. PHASE 1 (4 parallel worker processes — 1 per database!)
    print("[2/6] Running Phase 1 in parallel across 4 databases...", flush=True)
    t2_rows, ts2_rows, ts3_rows = [], [], []
    with ProcessPoolExecutor(max_workers=4) as ex:
        for r2, rs2, rs3 in ex.map(_worker_phase1_db, dbs):
            t2_rows.extend(r2)
            ts2_rows.extend(rs2)
            ts3_rows.extend(rs3)
    pd.DataFrame(t2_rows).to_csv(SUB_TABLES_DIR / "Table2_Phase1_Resuscitation_TTE.csv", index=False)
    pd.DataFrame(ts2_rows).to_csv(SUB_TABLES_DIR / "TableS2_Phase1_Sensitivity_Suite.csv", index=False)
    pd.DataFrame(ts3_rows).to_csv(SUB_TABLES_DIR / "TableS3_Phase1_PerDB_Balance_and_ESS.csv", index=False)
    print(f"  Phase 1 complete at {time.time()-t0:.1f}s", flush=True)

    # 3. PHASE 2 INTERVENTIONAL MEDIATION
    print("[3/6] Running Phase 2 Interventional Mediation (1,000 Cluster-Bootstrap Reps)...", flush=True)
    p2_3db_raw = pd.concat([p2_dfs["MIMIC-IV"], p2_dfs["eICU-CRD"], p2_dfs["SICdb"]], ignore_index=True)
    p2_pool = p2_3db_raw[~((p2_3db_raw["A"] == 0) & (p2_3db_raw["A_iso"] == 1))].copy()
    p2_by_db = {
        k: p2_dfs[k][~((p2_dfs[k]["A"] == 0) & (p2_dfs[k]["A_iso"] == 1))].copy()
        for k in ("MIMIC-IV", "eICU-CRD", "SICdb")
    }
    p2_reg_pool = pd.concat([p2_by_db["MIMIC-IV"], p2_by_db["SICdb"]], ignore_index=True)
    p2_ef24 = p2_pool[p2_pool["event_free_24"] == 1].copy()
    p2_ef48 = p2_pool[p2_pool["event_free_48"] == 1].copy()

    t3_rows = []
    specs_t3 = [
        ("Pooled 3-DB (All Eligible Trials)", p2_pool, "48h Post-Exposure Net Balance (L)", "M48_net_L", False, "MAKE30 (SMART Persistent)", "make30_smart"),
        ("Pooled 3-DB (All Eligible Trials)", p2_pool, "48h Post-Exposure Net Balance (L)", "M48_net_L", False, "MAKE30 (Peak Creatinine)", "make30_peak"),
        ("Pooled 3-DB (All Eligible Trials)", p2_pool, "48h Post-Exposure Net Balance (L)", "M48_net_L", False, "Inpatient 30-Day Mortality", "mort_inpat_30d"),
        ("Pooled 3-DB (All Eligible Trials)", p2_pool, "48h Post-Exposure Net Balance (L)", "M48_net_L", False, "In-Hospital Mortality", "mort_hosp_post"),
        ("Registry-Linked 2-DB (MIMIC-IV + SICdb)", p2_reg_pool, "48h Post-Exposure Net Balance (L)", "M48_net_L", False, "Registry 28-Day All-Cause Mortality", "mort_reg_28d"),
        ("Pooled 3-DB (All Eligible Trials)", p2_pool, "48h Net Negative Balance (<-500 mL, %)", "M48_net_L", True, "MAKE30 (SMART Persistent)", "make30_smart"),
        ("Pooled 3-DB (All Eligible Trials)", p2_pool, "48h Post-Exposure Urine Output (L)", "M48_uo_L", False, "MAKE30 (SMART Persistent)", "make30_smart"),
        ("Strict Non-Overlapping 24h-Mediator Landmark (3-DB)", p2_ef24, "24h Net Balance [T1, T1+24h] (L)", "M24_net_L", False, "Incident Post-24h MAKE30 (SMART)", "post24_make30_smart"),
        ("Strict Non-Overlapping 24h-Mediator Landmark (3-DB)", p2_ef24, "24h Net Balance [T1, T1+24h] (L)", "M24_net_L", False, "Incident Post-24h Inpatient 30d Death", "post24_mort_inpat_30d"),
        ("Strict Non-Overlapping 48h-Mediator Landmark (3-DB)", p2_ef48, "48h Net Balance [T1, T1+48h] (L)", "M48_raw_net_L", False, "Incident Post-48h MAKE30 (SMART)", "post48_make30_smart"),
        ("Strict Non-Overlapping 48h-Mediator Landmark (3-DB)", p2_ef48, "48h Net Balance [T1, T1+48h] (L)", "M48_raw_net_L", False, "Incident Post-48h Inpatient 30d Death", "post48_mort_inpat_30d"),
    ]
    for db_k in ("MIMIC-IV", "eICU-CRD", "SICdb"):
        for out_lbl, o_col in [
            ("MAKE30 (SMART Persistent)", "make30_smart"),
            ("Inpatient 30-Day Mortality", "mort_inpat_30d"),
            ("In-Hospital Mortality", "mort_hosp_post"),
        ]:
            specs_t3.append((db_k, p2_by_db[db_k], "48h Post-Exposure Net Balance (L)", "M48_net_L", False, out_lbl, o_col))

    db_te_make, db_se_make, db_ide_make, db_idese_make = [], [], [], []
    for coh_lbl, df_u, med_lbl, m_col, is_bin, out_lbl, o_col in specs_t3:
        r = run_interventional_mediation(df_u, m_col, o_col, binary_med=is_bin, n_boot=N_BOOT_MAIN, seed=42)
        if r:
            t3_rows.append({"Cohort": coh_lbl, "Mediator": med_lbl, "Outcome": out_lbl, **r})
            if coh_lbl in ("MIMIC-IV", "eICU-CRD", "SICdb") and out_lbl == "MAKE30 (SMART Persistent)":
                db_te_make.append(r["TE_pp"]); db_se_make.append(r["TE_SE"])
                db_ide_make.append(r["IDE_pp"]); db_idese_make.append(r["IDE_SE"])

    q_te, phet_te, i2_te = cochran_q_i2(db_te_make, db_se_make)
    q_ide, phet_ide, i2_ide = cochran_q_i2(db_ide_make, db_idese_make)
    pd.DataFrame(t3_rows).to_csv(SUB_TABLES_DIR / "Table3_Phase2_Causal_Mediation.csv", index=False)

    # ESM Table S4: Individual MAKE30 Components & Sensitivities
    ts4_rows = []
    for comp_out_lbl, comp_col in [
        ("Component 1: Inpatient 30-Day Mortality", "mort_inpat_30d"),
        ("Component 2: Incident New RRT (30d)", "new_rrt_30d"),
        ("Component 3a: Persistent Renal Dysfunction (Final Cr >=2x)", "prd_30d"),
        ("Component 3b: Peak Creatinine Doubling (Peak Cr >=2x)", "aki_peak_30d"),
        ("Strict Post-24h Landmark: Incident New RRT (Day 2–30)", "post24_new_rrt_30d"),
        ("Strict Post-24h Landmark: Incident Persistent Renal Dysfunction", "post24_prd_30d"),
    ]:
        df_use = p2_ef24 if comp_col.startswith("post24_") else p2_pool
        m_use = "M24_net_L" if comp_col.startswith("post24_") else "M48_net_L"
        r = run_interventional_mediation(df_use, m_use, comp_col, n_boot=N_BOOT_SENS, seed=42)
        if r:
            ts4_rows.append({"Analysis": "Pooled 3-DB Component Mediation", "Endpoint": comp_out_lbl, **r})

    p2_rcr = p2_pool[p2_pool["has_repeat_cr"] == 1].copy()
    r_p2_rcr = run_interventional_mediation(p2_rcr, "M48_net_L", "make30_smart", n_boot=N_BOOT_SENS, seed=42)
    if r_p2_rcr:
        ts4_rows.append({"Analysis": "Sensitivity: Complete-Case Repeat Cr Available", "Endpoint": "MAKE30 (SMART Persistent)", **r_p2_rcr})

    p2_12h = p2_3db_raw[~((p2_3db_raw["A_12h"] == 0) & (p2_3db_raw["A_iso_12h"] == 1))].copy()
    p2_12h["A"] = p2_12h["A_12h"]
    r_p2_12h = run_interventional_mediation(p2_12h, "M48_net_L", "make30_smart", n_boot=N_BOOT_SENS, seed=42)
    if r_p2_12h:
        ts4_rows.append({"Analysis": "Sensitivity: Broader +/-12h Co-Administration Window", "Endpoint": "MAKE30 (SMART Persistent)", **r_p2_12h})

    pd.DataFrame(ts4_rows).to_csv(SUB_TABLES_DIR / "TableS4_Phase2_Components_and_Sensitivities.csv", index=False)
    print(f"  Phase 2 primary & component mediation complete at {time.time()-t0:.1f}s", flush=True)

    # 4. SUBGROUP HETEROGENEITY + P_interaction + BH-FDR q
    print("[4/6] Running Subgroup Mediation with Formal P_interaction & BH-FDR...", flush=True)
    subgroup_families = [
        ("Baseline Albumin", [
            ("Severe Hypoalbuminemia (<2.5 g/dL)", p2_pool["alb_pre"] < 2.5),
            ("Moderate Hypoalbuminemia (2.5–3.0 g/dL)", (p2_pool["alb_pre"] >= 2.5) & (p2_pool["alb_pre"] < 3.0)),
            ("Preserved Albumin (>=3.0 g/dL)", p2_pool["alb_pre"] >= 3.0),
        ]),
        ("Sepsis Status", [
            ("Sepsis / Septic Shock", p2_pool["sepsis"] == 1),
            ("Non-Sepsis Critical Illness", p2_pool["sepsis"] == 0),
        ]),
        ("Prior Cumulative Fluid Balance", [
            ("Prior Fluid Overload (>+2.0 L)", p2_pool["prior_net_L"] > 2.0),
            ("No Severe Prior Overload (<=+2.0 L)", p2_pool["prior_net_L"] <= 2.0),
        ]),
        ("Hemodynamic Stabilization at T0", [
            ("Vasopressor Off & No Active Bolus at T0", (p2_pool["vaso_lm"] == 0) & (p2_pool["active_bolus_at_t0"] == 0)),
            ("Active Vasopressor or Bolus at T0", (p2_pool["vaso_lm"] == 1) | (p2_pool["active_bolus_at_t0"] == 1)),
        ]),
        ("Cirrhosis Status", [
            ("No Cirrhosis / Liver Failure", p2_pool["cirrhosis_liver"] == 0),
            ("Cirrhosis / Liver Failure", p2_pool["cirrhosis_liver"] == 1),
        ]),
    ]

    t4_rows = []
    for out_lbl, o_col in [("MAKE30 (SMART Persistent)", "make30_smart"), ("Inpatient 30-Day Mortality", "mort_inpat_30d")]:
        fam_rows_list = []
        fam_pints = []
        for fam_name, strata in subgroup_families:
            s_results = []
            for sg_lbl, mask in strata:
                sub_d = p2_pool[mask].copy()
                r = run_interventional_mediation(sub_d, "M48_net_L", o_col, n_boot=N_BOOT_MAIN, seed=42)
                if r:
                    s_results.append((sg_lbl, r))
            if len(s_results) >= 2:
                ests = [x[1]["TE_pp"] for x in s_results]
                ses = [x[1]["TE_SE"] for x in s_results]
                _, p_int, _ = cochran_q_i2(ests, ses)
            else:
                p_int = np.nan
            fam_pints.append(p_int if not np.isnan(p_int) else 1.0)
            fam_rows_list.append((fam_name, p_int, s_results))

        q_fdrs = bh_fdr(fam_pints)
        for (fam_name, p_int, s_results), q_val in zip(fam_rows_list, q_fdrs):
            for idx_s, (sg_lbl, r) in enumerate(s_results):
                t4_rows.append({
                    "Outcome": out_lbl,
                    "Subgroup_Family": fam_name,
                    "Subgroup": sg_lbl,
                    **r,
                    "P_Interaction": round(p_int, 4) if (idx_s == 0 and not np.isnan(p_int)) else np.nan,
                    "FDR_q_Interaction": round(q_val, 4) if (idx_s == 0 and not np.isnan(p_int)) else np.nan,
                })
    pd.DataFrame(t4_rows).to_csv(SUB_TABLES_DIR / "Table4_Mediation_Subgroups.csv", index=False)

    # 5. HEAD-TO-HEAD & NWICU EMAR
    print("[5/6] Running Head-to-Head & NWICU EMAR...", flush=True)
    ts5_rows = []
    h2h_3db = p2_3db_raw[(p2_3db_raw["A"] == 1) | (p2_3db_raw["A_iso"] == 1)].copy()
    h2h_3_outs = [
        ("MAKE30 (SMART Persistent)", "make30_smart", True),
        ("MAKE30 (Peak Creatinine)", "make30_peak", True),
        ("Inpatient 30-Day Mortality", "mort_inpat_30d", True),
        ("Incident New RRT (30d)", "new_rrt_30d", True),
        ("Persistent Renal Dysfunction (30d)", "prd_30d", True),
        ("48h Post-Exposure Net Balance (L)", "M48_net_L", False),
    ]
    _, res_h2h3 = run_multi_outcome_weighted(h2h_3db, (h2h_3db["A"] == 1).astype(int).to_numpy(), h2h_3_outs, P2_COVS, method="ato", n_boot=N_BOOT_MAIN, cluster_col="pt_uid", seed=42)
    for out_lbl, _, _ in h2h_3_outs:
        if out_lbl in res_h2h3:
            r = res_h2h3[out_lbl]
            ts5_rows.append({
                "Cohort": "Pooled 3-DB (MIMIC-IV + eICU-CRD + SICdb)",
                "Comparison": "Hyperoncotic (20%/25%) + Diuretic vs Iso-oncotic (4%/5%) + Diuretic",
                "Total_Eligible_Trials": len(p2_3db_raw),
                "Analytic_Denominator_Trials": r["N"],
                "N_Trt": r["N_Trt"], "N_Ctrl": r["N_Ctrl"],
                "Outcome": out_lbl, "Risk_or_Mean_Trt": r["Risk_or_Mean_Trt"], "Risk_or_Mean_Ctrl": r["Risk_or_Mean_Ctrl"],
                "Est": r["Est"], "CI_Lo": r["CI_Lo"], "CI_Hi": r["CI_Hi"], "P_Value": r["P_Value"],
                "aOR": r["aOR"], "Max_SMD_Weighted": r["Max_SMD_Weighted"],
            })

    p2_nw_all = p2_dfs["NWICU"]
    nw_covs = ["age", "sex_male", "sepsis", "cirrhosis_liver", "ckd", "chf", "alb_pre", "cr_pre", "lac_pre", "vaso_0_24", "vaso_lm", "mv_pre", "t_diu_h", "lm", "alb_hyper_0_24"]
    p2_nw_prim = p2_nw_all[~((p2_nw_all["A"] == 0) & (p2_nw_all["A_iso"] == 1))].copy()
    p2_nw_h2h = p2_nw_all[(p2_nw_all["A"] == 1) | (p2_nw_all["A_iso"] == 1)].copy()
    nw_outs = [
        ("MAKE30 (SMART Persistent)", "make30_smart", True),
        ("MAKE30 (Peak Creatinine)", "make30_peak", True),
        ("Inpatient 30-Day Mortality", "mort_inpat_30d", True),
        ("Incident New RRT (30d)", "new_rrt_30d", True),
        ("Persistent Renal Dysfunction (30d)", "prd_30d", True),
        ("Delta Serum Albumin (g/dL)", "delta_alb", False),
    ]
    for comp_lbl, sub_nw in [
        ("25% Albumin + Diuretic vs Diuretic Alone (EMAR)", p2_nw_prim),
        ("25% Albumin + Diuretic vs 5% Albumin + Diuretic (EMAR Head-to-Head)", p2_nw_h2h),
    ]:
        _, res_nw = run_multi_outcome_weighted(sub_nw, (sub_nw["A"] == 1).astype(int).to_numpy(), nw_outs, nw_covs, method="ato", n_boot=N_BOOT_MAIN, cluster_col="pt_uid", seed=42)
        for out_lbl, _, _ in nw_outs:
            if out_lbl in res_nw:
                r = res_nw[out_lbl]
                ts5_rows.append({
                    "Cohort": "NWICU (2020–2022 Bar-Coded EMAR)",
                    "Comparison": comp_lbl,
                    "Total_Eligible_Trials": len(p2_nw_all),
                    "Analytic_Denominator_Trials": r["N"],
                    "N_Trt": r["N_Trt"], "N_Ctrl": r["N_Ctrl"],
                    "Outcome": out_lbl, "Risk_or_Mean_Trt": r["Risk_or_Mean_Trt"], "Risk_or_Mean_Ctrl": r["Risk_or_Mean_Ctrl"],
                    "Est": r["Est"], "CI_Lo": r["CI_Lo"], "CI_Hi": r["CI_Hi"], "P_Value": r["P_Value"],
                    "aOR": r["aOR"], "Max_SMD_Weighted": r["Max_SMD_Weighted"],
                })
    pd.DataFrame(ts5_rows).to_csv(SUB_TABLES_DIR / "TableS5_HeadToHead_and_NWICU_EMAR.csv", index=False)

    # 6. GUARDRAILS, IV & PHASE 2 ATO BALANCE
    print("[6/6] Running True Pre-Diuretic KDIGO-0 Non-Oliguric Guardrails & eICU IV Diagnostics...", flush=True)
    ts6_rows = []
    guardrail_specs = [
        (
            "Strict Pre-Diuretic KDIGO-0 & Non-Oliguric (Cr_pre<1.5, dCr<0.3, Pre-12h UO>=0.5L)",
            p2_pool[(p2_pool["kdigo0_pre_t0"] == 1) & (p2_pool["non_oliguric_pre12"] == 1)].copy(),
            "M48_net_L", "make30_smart", "mort_inpat_30d"
        ),
        (
            "Strict Non-Overlapping Post-24h Landmark + Pre-Diuretic KDIGO-0 Non-Oliguric",
            p2_pool[(p2_pool["kdigo0_pre_t0"] == 1) & (p2_pool["non_oliguric_pre12"] == 1) & (p2_pool["event_free_24"] == 1)].copy(),
            "M24_net_L", "post24_make30_smart", "post24_mort_inpat_30d"
        ),
        (
            "Active Physiological De-Resuscitation (Vaso Off, No Bolus, Prior Net Balance >0 L)",
            p2_pool[(p2_pool["vaso_lm"] == 0) & (p2_pool["active_bolus_at_t0"] == 0) & (p2_pool["prior_net_L"] > 0.0)].copy(),
            "M48_net_L", "make30_smart", "mort_inpat_30d"
        ),
        (
            "Severe Hypoalbuminemia (<2.5 g/dL) + Pre-Diuretic KDIGO-0 (Cr_pre<1.5, dCr<0.3)",
            p2_pool[(p2_pool["alb_pre"] < 2.5) & (p2_pool["kdigo0_pre_t0"] == 1)].copy(),
            "M48_net_L", "make30_smart", "mort_inpat_30d"
        ),
        (
            "Non-Cirrhotic + Pre-Diuretic KDIGO-0 Non-Oliguric",
            p2_pool[(p2_pool["cirrhosis_liver"] == 0) & (p2_pool["kdigo0_pre_t0"] == 1) & (p2_pool["non_oliguric_pre12"] == 1)].copy(),
            "M48_net_L", "make30_smart", "mort_inpat_30d"
        ),
    ]
    for g_lbl, g_df, m_col, mk_col, mt_col in guardrail_specs:
        for out_lbl, oc in [("MAKE30 (SMART Persistent)", mk_col), ("Inpatient 30-Day Mortality", mt_col)]:
            r = run_interventional_mediation(g_df, m_col, oc, n_boot=N_BOOT_MAIN, seed=42)
            if r:
                ts6_rows.append({
                    "Analysis_Type": "Pre-Diuretic Reverse-Causality Guardrail (3-DB)",
                    "Stratum": g_lbl, "Outcome": out_lbl, "N": r["N_trials"],
                    "N_Treated_or_Hosp": r["N_coadmin"], "FirstStage_F": np.nan,
                    "TE_or_RD_pp": r["TE_pp"], "CI_Lo": r["TE_Lo"], "CI_Hi": r["TE_Hi"], "P_Value": r["TE_P"],
                    "IIE_pp": r["IIE_pp"], "IIE_Lo": r["IIE_Lo"], "IIE_Hi": r["IIE_Hi"],
                    "IDE_pp": r["IDE_pp"], "IDE_Lo": r["IDE_Lo"], "IDE_Hi": r["IDE_Hi"], "IDE_P": r["IDE_P"],
                    "Notes": f"ΔM={r['Delta_M']:+.2f} L (P={r['Delta_M_P']:.4f})",
                })

    p1_eicu_hc = p1_dfs["eICU-CRD"][p1_dfs["eICU-CRD"]["arm"].isin(["hyper", "cryst"])].copy()
    A_p1_e = (p1_eicu_hc["arm"] == "hyper").astype(int).to_numpy()
    p2_eicu_prim = p2_by_db["eICU-CRD"].copy()
    A_p2_e = p2_eicu_prim["A"].astype(int).to_numpy()

    iv_bal_records = []
    for ph_lbl, df_iv, a_iv, cov_iv in [
        ("Phase 1 (0–24h Hyperoncotic vs Crystalloid)", p1_eicu_hc, A_p1_e, P1_COVS),
        ("Phase 2 (De-Resuscitation Hyperoncotic+Diu vs Diu Alone)", p2_eicu_prim, A_p2_e, P2_COVS),
    ]:
        for out_lbl, oc in [("Inpatient 30-Day Mortality", "mort_inpat_30d"), ("MAKE30 (SMART Persistent)", "make30_smart")]:
            riv = run_hospital_iv_2sri(df_iv, a_iv, oc, cov_iv, n_boot=N_BOOT_SENS, seed=42)
            ts6_rows.append({
                "Analysis_Type": "Exploratory Hospital-Preference IV (2SRI, eICU-CRD)",
                "Stratum": ph_lbl, "Outcome": out_lbl, "N": riv["N"],
                "N_Treated_or_Hosp": riv["N_Hospitals"], "FirstStage_F": riv["FirstStage_F"],
                "TE_or_RD_pp": riv["RD_pp"], "CI_Lo": riv["CI_Lo"], "CI_Hi": riv["CI_Hi"], "P_Value": riv["P_Value"],
                "IIE_pp": np.nan, "IIE_Lo": np.nan, "IIE_Hi": np.nan,
                "IDE_pp": np.nan, "IDE_Lo": np.nan, "IDE_Hi": np.nan, "IDE_P": np.nan,
                "Notes": f"aOR={riv['aOR']:.3f}; Hosp Pref IQR {riv['Hosp_Pref_IQR_pct']}",
            })
            if out_lbl == "MAKE30 (SMART Persistent)":
                for b_rec in riv["IV_Balance"]:
                    iv_bal_records.append({"Phase": ph_lbl, **b_rec})

    pd.DataFrame(ts6_rows).to_csv(SUB_TABLES_DIR / "TableS6_Guardrails_and_IV_Triangulation.csv", index=False)

    p2_ato_diag, p2_ato_res = run_multi_outcome_weighted(
        p2_pool, p2_pool["A"].to_numpy(),
        [("make30_smart", "make30_smart", True), ("mort_inpat_30d", "mort_inpat_30d", True), ("M48_net_L", "M48_net_L", False)],
        P2_COVS, method="ato", n_boot=N_BOOT_MAIN, cluster_col="pt_uid", seed=42
    )
    ts7_bal_rows = [
        {"Covariate": ck, "SMD_Unweighted": rv, "SMD_Overlap_Weighted": p2_ato_diag["SMDs_Weighted"][ck]}
        for ck, rv in p2_ato_diag["SMDs_Raw"].items()
    ]
    pd.DataFrame(ts7_bal_rows).sort_values("SMD_Unweighted", ascending=False).to_csv(SUB_TABLES_DIR / "TableS7_Phase2_Covariate_Balance.csv", index=False)
    pd.DataFrame(iv_bal_records).to_csv(SUB_TABLES_DIR / "TableS8_IV_Instrument_Balance_Diagnostics.csv", index=False)

    master_summary = {
        "strobe": strobe,
        "heterogeneity_phase2_make30": {
            "TE": {"Q": q_te, "P_het": phet_te, "I2_pct": i2_te},
            "IDE": {"Q": q_ide, "P_het": phet_ide, "I2_pct": i2_ide},
        },
        "phase2_ato_verification": {
            "ESS_Trt": p2_ato_diag["ESS_Trt"],
            "ESS_Ctrl": p2_ato_diag["ESS_Ctrl"],
            "Max_SMD_Raw": p2_ato_diag["Max_SMD_Raw"],
            "Max_SMD_ATO": p2_ato_diag["Max_SMD_Weighted"],
            "MAKE30_SMART": {k: p2_ato_res["make30_smart"][k] for k in ("Est", "CI_Lo", "CI_Hi", "P_Value", "aOR", "E_Value")},
            "Mort_Inpat_30d": {k: p2_ato_res["mort_inpat_30d"][k] for k in ("Est", "CI_Lo", "CI_Hi", "P_Value", "aOR")},
            "M48_Net_Balance_L": {k: p2_ato_res["M48_net_L"][k] for k in ("Est", "CI_Lo", "CI_Hi", "P_Value")},
        },
    }
    with open(SUB_TABLES_DIR / "master_icm_summary.json", "w") as f:
        json.dump(master_summary, f, indent=2)

    for fn in os.listdir(SUB_TABLES_DIR):
        if fn.endswith((".csv", ".json")) and not fn.startswith("._"):
            shutil.copy2(SUB_TABLES_DIR / fn, RESULTS_DIR / fn)

    print(f"=== ALL ICM CAUSAL ANALYSES & 1,000-REP BOOTSTRAPS COMPLETED in {time.time()-t0:.1f}s ===", flush=True)


if __name__ == "__main__":
    main()
