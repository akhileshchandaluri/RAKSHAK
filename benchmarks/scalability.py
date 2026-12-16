"""E9  Scalability of the dispatch computations with fleet size.

Times, on one CPU core, the parts of NP-MRD and the hybrid whose cost grows with the number
of enrolled appliances:
  * customer-first selection for a relief request of 3 % of load. Up to
    NadirPredictivePolicy.EXACT_LIMIT appliances this is the covering knapsack (fewest
    customers, then least locked energy, then most comfort slack; scipy.optimize.milp / HiGHS
    with a 0.5 s limit). Above it, the fewest customers are found exactly by sorting customers
    by flexible power, and appliances within them greedily (NadirPredictivePolicy._select_large);
  * the hybrid's arming plan (30 nested levels, one selection per level).
The nadir prediction and relief search do not depend on fleet size and are timed once.
Appliances are synthetic: 1-4 per customer, drawn from the sizes of the flexible appliances
in the catalogue (1.0-2.0 kW air conditioners, 2.0 kW water heaters, 3.3 / 7.4 kW EV chargers).
Each selection is checked against the exact minimum number of customers (computed
independently by sorting) and, up to 10,000 appliances, compared with the full MILP.

    python -B benchmarks/scalability.py
"""

import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from config import GridConfig                       # noqa: E402
from nadir_predictor import SFRObserver              # noqa: E402
from policies.np_mrd import NadirPredictivePolicy   # noqa: E402
from policies.hybrid import LEVELS_PU, trip_delay   # noqa: E402

SIZES = (1_000, 2_000, 10_000, 50_000, 100_000, 200_000)
KINDS = ((1000, 900), (1500, 900), (2000, 900), (2000, 1800), (3300, 600), (7400, 600))   # (W, lockout s)
OUT = ROOT / "benchmarks" / "results" / "scalability"


def fleet(n, seed=0):
    rng = np.random.default_rng(seed)
    candidates, customer = [], 0
    while len(candidates) < n:
        b = SimpleNamespace(idx=customer, customer_id=customer)
        for _ in range(int(rng.integers(1, 5))):
            w, lock = KINDS[int(rng.integers(len(KINDS)))]
            candidates.append((b, SimpleNamespace(base_w=float(w), lockout_duration=float(lock), thermal=None)))
        customer += 1
    return candidates[:n]


def lp_bound(candidates, target_w):
    """LP relaxation of 'fewest customers': lower bound on the integer optimum."""
    customers = sorted({b.idx for b, _ in candidates})
    power = {}
    for b, d in candidates:
        power[b.idx] = power.get(b.idx, 0.0) + d.base_w
    p = np.array([power[c] for c in customers])
    res = milp(np.ones(len(p)), constraints=[LinearConstraint(p[None, :], [target_w], [np.inf])],
               bounds=Bounds(0, 1))
    return float(res.fun)


def exact_customers(candidates, target_w):
    """Fewest customers whose flexible power covers the target (no customer interrupted yet)."""
    power = {}
    for b, d in candidates:
        power[b.idx] = power.get(b.idx, 0.0) + d.base_w
    total, k = 0.0, 0
    for p in sorted(power.values(), reverse=True):
        if total >= target_w:
            break
        total += p
        k += 1
    return k


def greedy(candidates, target_w):
    chosen, total = set(), 0.0
    for b, d in sorted(candidates, key=lambda c: -c[1].base_w):
        if total >= target_w:
            break
        chosen.add(b.idx)
        total += d.base_w
    return len(chosen)


def main():
    cfg = GridConfig(H=3.0, mechanical_gain=0.15)
    policy = NadirPredictivePolicy()
    policy.event_households = set()
    rows = []
    full = NadirPredictivePolicy()
    full.event_households = set()
    full.EXACT_LIMIT = 10 ** 9                          # always the MILP, for comparison
    for n in SIZES:
        cand = fleet(n)
        load_w = sum(d.base_w for _, d in cand) / 0.10      # flexible load = 10 % of total
        target = 0.03 * load_w
        started = time.perf_counter()
        chosen = policy._select(cand, target, 0.0)
        t_select = time.perf_counter() - started
        customers = len({b.idx for b, _ in chosen})
        delivered = sum(d.base_w for _, d in chosen)
        milp_s = milp_customers = None
        if n <= 10_000:
            started = time.perf_counter()
            res = full._select(cand, target, 0.0)
            milp_s = round(time.perf_counter() - started, 3)
            milp_customers = len({b.idx for b, _ in res})
        # Arming plan: one knapsack per level, on the appliances not yet armed.
        observer = SFRObserver(cfg)
        observer.set_equilibrium(cfg.f0)
        observer.update(0.0, cfg.f0, 0.0)
        started = time.perf_counter()
        armed_w, armed, levels = 0.0, set(), 0
        for level in LEVELS_PU:
            observer.p_net_history = [(0.0, level)]
            delay = trip_delay(observer, level, 0.25, 0.05)
            relief, _, _ = observer.minimum_relief(49.45, 0.10, delay_s=delay)
            need = relief * load_w - armed_w
            if need <= 0:
                continue
            pool = [c for c in cand if id(c[1]) not in armed]
            if not pool:
                break
            extra = pool if sum(d.base_w for _, d in pool) <= need else policy._select(pool, need, 0.0)
            for _, d in extra:
                armed.add(id(d))
                armed_w += d.base_w
            levels += 1
        t_plan = time.perf_counter() - started
        row = {"appliances": n, "customers": len({b.idx for b, _ in cand}), "knapsack_s": round(t_select, 3),
               "method": "milp" if n <= policy.EXACT_LIMIT else "sort",
               "customers_chosen": customers, "exact_min_customers": exact_customers(cand, target),
               "full_milp_s": milp_s, "full_milp_customers": milp_customers,
               "relief_ratio": round(delivered / target, 4),
               "greedy_customers": greedy(cand, target), "lp_bound_customers": round(lp_bound(cand, target), 2),
               "arming_plan_s": round(t_plan, 2), "armed_levels": levels}
        rows.append(row)
        print(json.dumps(row), flush=True)
    observer = SFRObserver(cfg)
    observer.set_equilibrium(cfg.f0)
    observer.update(0.0, cfg.f0, 0.0)
    observer.p_net_history = [(0.0, 0.05)]
    started = time.perf_counter()
    for _ in range(20):
        observer.minimum_relief(49.45, 0.10, delay_s=0.5)
    t_relief = (time.perf_counter() - started) / 20
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {"rows": rows, "relief_search_s": round(t_relief, 4), "cpu": "one core of the 4-core test machine"}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
