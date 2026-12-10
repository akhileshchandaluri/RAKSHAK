"""E2. Frequency stability across disturbance size and inertia.

Modelled area of 500 buildings (the configuration of the paper's main comparison),
calibrated K_m = 0.15. Generation loss 2-10 %, H in {2, 3, 5} s, policies AUFLS only,
NP-MRD and hybrid, seeds 0-2. Metrics: nadir, time to nadir, max |RoCoF|, settling time
into 50 +/- 0.1 Hz, AUFLS stages, customers interrupted. Traces (0.1 s) kept for H = 3 s.

    python -B research_publication/scripts/experiments/e2_frequency_stability.py --workers 4
"""

import argparse
from multiprocessing import Pool

from common import CALIBRATED_GAIN, frequency_metrics, run_traced, save_json

LOSSES = (0.02, 0.035, 0.05, 0.07, 0.10)
INERTIA = (2.0, 3.0, 5.0)
POLICIES = ("ufls", "np_mrd", "hybrid")
SEEDS = (0, 1, 2)


def job(args):
    loss, H, policy, seed = args
    trace, m, sim = run_traced(dict(mode=policy, generation_loss=loss, grid_inertia_h=H,
                                    mechanical_gain=CALIBRATED_GAIN, seed=seed), every=2)
    row = {"loss": loss, "H": H, "policy": policy, "seed": seed, **frequency_metrics(trace),
           "aufls_stages": m["ufls_stages_tripped"], "customers_interrupted": m["customers_interrupted"],
           "flexible_deferred_wh": m["flexible_unserved_wh"]}
    keep = H == 3.0 and seed == 0
    return row, ({"t": trace["t"], "f": trace["f"]} if keep else None)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    jobs = [(l, H, p, s) for l in LOSSES for H in INERTIA for p in POLICIES for s in SEEDS]
    with Pool(a.workers) as pool:
        out = pool.map(job, jobs)
    rows = [r for r, _ in out]
    traces = {f"{r['policy']}_{r['loss']}": tr for r, tr in out if tr}
    save_json("e2_runs.json", rows)
    save_json("e2_traces_H3.json", traces)
    for l in LOSSES:
        for p in POLICIES:
            sel = [r for r in rows if r["loss"] == l and r["policy"] == p and r["H"] == 3.0]
            print(l, p, "nadir", round(sum(r["nadir_hz"] for r in sel) / len(sel), 3),
                  "stages", sum(r["aufls_stages"] for r in sel) / len(sel),
                  "cust", sum(r["customers_interrupted"] for r in sel) / len(sel))
