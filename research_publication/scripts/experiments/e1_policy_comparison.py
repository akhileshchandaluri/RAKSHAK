"""E1. AUFLS versus Rakshak (NP-MRD, hybrid) and baselines on the RVCE campus scenario.

Identical disturbance for every policy: 5 % generation loss at t = 5 s, H = 3 s,
calibrated governor gain K_m = 0.15, secondary control (AGC) from 60 s with staged AUFLS restoration, campus twin with RVCE
on the AUFLS stage-1 feeder. Ten seeds (household ownership/enrolment/usage variation).
Traces at 0.05 s resolution are kept for seed 42.

    python -B research_publication/scripts/experiments/e1_policy_comparison.py --workers 4
"""

import argparse
from multiprocessing import Pool

import numpy as np

from common import CAMPUS_BASE, frequency_metrics, run_traced, save_json

POLICIES = ("none", "ufls", "rakshak", "edge", "np_mrd", "hybrid")
SEEDS = range(10)


def job(args):
    policy, seed = args
    trace, m, _ = run_traced(dict(CAMPUS_BASE, mode=policy, seed=seed))
    dt = trace["t"][1] - trace["t"][0]
    base_kw = trace["campus_kw"][0]
    served_kwh = sum(trace["campus_kw"]) * dt / 3600
    row = {"policy": policy, "seed": seed, **frequency_metrics(trace),
           "aufls_stages": m["ufls_stages_tripped"], "customers_interrupted": m["customers_interrupted"],
           "households_curtailed": m["households_curtailed"], "households_disconnected": m["households_disconnected"],
           "critical_energy_not_served_wh": m["critical_energy_not_served_wh"],
           "flexible_deferred_wh": m["flexible_unserved_wh"], "comfort_violation_degmin": m["comfort_violation_degmin"],
           "campus_off_grid_peak": max(a + b for a, b in zip(trace["campus_dark"], trace["campus_backup"])),
           "campus_dark_peak": max(trace["campus_dark"]), "campus_paused_peak": max(trace["campus_paused"]),
           "campus_energy_not_served_kwh": round(base_kw * trace["t"][-1] / 3600 - served_kwh, 2),
           "campus_min_kw": round(min(trace["campus_kw"]), 1), "campus_base_kw": base_kw}
    return row, (trace if seed == 42 or (seed == 0 and policy == "none") else None)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    jobs = [(p, s) for p in POLICIES for s in list(SEEDS) + [42]]
    with Pool(a.workers) as pool:
        out = pool.map(job, jobs)
    rows = [r for r, _ in out if r["seed"] != 42]
    traces = {r["policy"]: tr for r, tr in out if r["seed"] == 42}
    summary = {}
    for p in POLICIES:
        sel = [r for r in rows if r["policy"] == p]
        summary[p] = {k: {"mean": round(float(np.mean([r[k] for r in sel])), 4),
                          "std": round(float(np.std([r[k] for r in sel], ddof=1)), 4)}
                      for k in sel[0] if k not in ("policy", "seed") and all(r[k] is not None for r in sel)}
    save_json("e1_runs.json", rows)
    save_json("e1_summary.json", summary)
    save_json("e1_traces_seed42.json", traces)
    for p in POLICIES:
        s = summary[p]
        print(p, {k: s[k]["mean"] for k in ("nadir_hz", "aufls_stages", "customers_interrupted", "campus_off_grid_peak",
                                            "campus_energy_not_served_kwh", "settling_time_s") if k in s})
