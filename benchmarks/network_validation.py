"""E6  Network validation on the IEEE 39-bus system (ANDES time-domain simulation).

In the main experiments the controller's predictor and the simulated plant share the
Anderson-Mirheydar structure, and every customer sees one system frequency. This
experiment removes both simplifications. The plant is the 10-machine IEEE 39-bus
system (G. Bills et al. data as distributed with ANDES: GENROU machines, TGOV1N
governors, IEEEX1 exciters, IEEEST stabilisers) simulated with ANDES (H. Cui, F. Li,
K. Tomsovic, IEEE Trans. Power Syst., 36(2), 2021). Each load bus has its own
frequency measurement (BusFreq), and the controllers are the same decision rules as
``policies/np_mrd.py`` and ``policies/hybrid.py``, driven through ANDES's per-step
callback.

Plant adaptation (stated in the paper):
  * inertia constants scaled uniformly so that the stored kinetic energy on the load
    base equals H in {5, 3} s, the range of the main experiments;
  * governor droops scaled so that the steady-state primary response per MW of load,
    sum(1/R_i) / P_load, equals K_m / R = 0.15 / 0.05, the response calibrated to the
    two Indian events (benchmarks/results/calibration.json);
  * ZIP loads: active power 40 % constant power, 30 % constant current, 30 % constant
    impedance; reactive power constant impedance.
The operator does not know this plant. Its predictor keeps the reheat SFR structure and
default parameters; only the mechanical gain K_m is fitted, leave-one-location-out, to
uncontrolled responses of the network, mirroring the leave-one-event-out calibration
used for the Indian grid.

Contingency: a step in net demand (loss of supply) of 3.5, 5.0 or 6.5 % of system load at
bus 3, 16 or 23, at t = 1 s. Policies: none, AUFLS only (bus-local relays, 49.4/49.2/
49.0/48.8 Hz, 5/6/7/7 % of each bus's load, 0.1 s dwell), NP-MRD (central, measurement =
mean of bus frequencies, 0.5 s dispatch, 0.5 s command latency, AUFLS as backup), hybrid
(pre-armed ladder, local RoCoF at each bus, central refinement as NP-MRD), and an oracle
that knows the event and applies the smallest uniform relief, 0.25 s after it, that
prevents any AUFLS operation.

    python -B benchmarks/network_validation.py --workers 2
    python -B benchmarks/network_validation.py --quick
"""

import argparse
import csv
import json
import sys
import time
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from config import GridConfig            # noqa: E402
from nadir_predictor import SFRObserver   # noqa: E402

F0 = 50.0
INDIAN_GAIN = 0.15
STAGES_HZ = tuple(GridConfig().ufls_stages)
STAGE_RELIEF = tuple(GridConfig().ufls_relief)
RELAY_DWELL_S = GridConfig().ufls_delay_s
DISPATCH_S = GridConfig().dispatch_interval_s
SAMPLE_S = 0.05
FLEX_SHARE = 0.10          # enrolled, running flexible load as a share of every bus's load
LATENCY_S = 0.5
MARGIN_HZ = 0.05
DETECTION_S = 0.25
T_EVENT = 1.0
HORIZON_S = 30.0
LEVELS = tuple(round(0.01 * k, 2) for k in range(1, 31))
SIZES = (0.035, 0.05, 0.065)
BUSES = (3, 16, 23)
INERTIA = (5.0, 3.0)
ZIP_P = (0.4, 0.3, 0.3)
OUT = ROOT / "benchmarks" / "results" / "network"


# --------------------------------------------------------------------------- plant
class Network:
    """ANDES IEEE 39-bus case with the adaptations above and a controllable load model."""

    def __init__(self, H, bus, size):
        import andes
        andes.config_logger(stream_level=50)
        ss = andes.load(andes.get_case("ieee39/ieee39_full.xlsx"), setup=False, no_output=True,
                        default_config=True)
        load_buses = sorted(set(ss.PQ.bus.v))
        have = set(ss.BusFreq.bus.v)
        for b in load_buses:
            if b not in have:
                ss.add("BusFreq", {"bus": b})
        vn = ss.Bus.Vn.v[ss.Bus.idx.v.index(bus)]
        ss.add("PQ", {"idx": "DIST", "name": "DIST", "bus": bus, "Vn": vn, "p0": 0.0, "q0": 0.0})
        ss.setup()
        cfg = ss.PQ.config
        cfg.p2p, cfg.p2i, cfg.p2z = ZIP_P
        cfg.q2q, cfg.q2i, cfg.q2z = 0.0, 0.0, 1.0
        p_load = float(sum(p for i, p in zip(ss.PQ.idx.v, ss.PQ.p0.v) if i != "DIST"))
        # Same steady-state primary response per MW of load as the calibrated Indian model:
        # sum(1/R_i) on the load base equals K_m / R = 0.15 / 0.05.
        response = float((1.0 / ss.TGOV1N.R.v).sum()) / p_load
        ss.TGOV1N.R.v[:] = ss.TGOV1N.R.v * response / (INDIAN_GAIN / GridConfig().governor_droop)
        ss.PFlow.run()
        ss.GENROU.M.v[:] = ss.GENROU.M.v * (2 * H * p_load / ss.GENROU.M.v.sum())
        ss.TDS.config.tf = HORIZON_S
        ss.TDS.config.tstep = 0.025
        ss.TDS.config.criteria = 0
        ss.TDS.config.no_tqdm = 1
        self.ss, self.H, self.bus, self.size, self.p_load = ss, H, bus, size, p_load
        self.loads = np.array([i != "DIST" for i in ss.PQ.idx.v])
        self.dist = int(np.nonzero(~self.loads)[0][0])
        self.load_bus = np.array(ss.PQ.bus.v)[self.loads]
        bf_bus = list(ss.BusFreq.bus.v)
        self.bf_index = np.array([bf_bus.index(b) for b in self.load_bus])
        self.base = None
        self.shed = np.zeros(self.loads.sum())    # fraction of each load bus switched off

    def capture(self):
        pq = self.ss.PQ
        self.base = {k: getattr(pq, k).v[self.loads].copy() for k in ("Ppf", "Ipeq", "Req", "Qpf", "Iqeq", "Xeq")}
        self.share = self.base["Ppf"] / self.base["Ppf"].sum()

    def apply(self):
        pq, keep = self.ss.PQ, 1.0 - np.minimum(self.shed, 1.0)
        for k, v in self.base.items():
            getattr(pq, k).v[self.loads] = v * keep
        self.ss.TDS.custom_event = True

    def disturb(self):
        pq = self.ss.PQ
        pq.Ppf.v[self.dist] = self.size * self.base["Ppf"].sum() / ZIP_P[0]
        self.ss.TDS.custom_event = True

    def coi_hz(self):
        g = self.ss.GENROU
        m = g.M.v * g.ue.v
        return float((m * g.omega.v).sum() / m.sum()) * F0

    def bus_hz(self):
        return self.ss.BusFreq.f.v[self.bf_index] * F0


# ---------------------------------------------------------------- controllers
def predictor_cfg(H, gain, reheat_s=None):
    if reheat_s is None:
        return GridConfig(H=H, mechanical_gain=gain)
    return GridConfig(H=H, mechanical_gain=gain, reheat_time_constant=reheat_s)


class Central:
    """NP-MRD decision rule of policies/np_mrd.py on aggregate relief (pu of system load)."""

    def __init__(self, cfg, capacity):
        self.obs = SFRObserver(cfg)
        self.capacity = capacity
        self.threshold = STAGES_HZ[0]
        self.delay = LATENCY_S
        self.event_t = self.f_start = None
        self.in_flight, self.commands = [], []
        self.seen_aufls = 0.0
        self.next_dispatch = 0.0
        self.committed = 0.0

    def pending(self, now):
        self.in_flight = [(t, p) for t, p in self.in_flight if t > now]
        return sum(p for _, p in self.in_flight)

    def _relief(self, target, max_pu, deficit):
        lo, hi = 0.0, max_pu
        for _ in range(3):
            grid = np.linspace(lo, hi, 33)
            minima = self.obs.predict_minimum(-grid, delay_s=self.delay, deficit=deficit)
            ok = np.nonzero(minima >= target)[0]
            if len(ok) == 0:
                return max_pu
            j = ok[0]
            lo, hi = (grid[j - 1] if j > 0 else 0.0), grid[j]
            if hi - lo <= 2e-4:
                break
        return float(hi)

    def dispatch(self, now, f, rocof, aufls_pu, used_pu):
        obs = self.obs
        if self.event_t is None:
            if self.f_start is None:
                self.f_start = f
                obs.set_equilibrium(f)
            if f < self.f_start - 0.02 or rocof < -0.05:
                self.event_t = now
                obs.p_net_history = []
        if aufls_pu > self.seen_aufls + 1e-9:
            obs.update(now, f, rocof)
            obs.reset_estimate(obs.deficit() - (aufls_pu - self.seen_aufls))
            self.seen_aufls = aufls_pu
        obs.update(now, f, rocof)
        if self.event_t is None:
            return 0.0
        available = max(0.0, self.capacity - used_pu - self.committed)
        deficit = obs.deficit() + self.pending(now)
        effective_target = min(self.threshold + MARGIN_HZ, f - 0.01)
        base = float(obs.predict_minimum(0.0, delay_s=self.delay, deficit=deficit)[0])
        if base >= effective_target or available <= 1e-6:
            return 0.0
        max_pu = max(min(available, max(deficit, 0.0) + 0.01), 1e-6)
        relief = min(self._relief(effective_target, max_pu, deficit), available)
        self.in_flight.append((now + self.delay, -relief))
        self.commands.append((now + LATENCY_S, relief))
        self.committed += relief
        return relief

    def due(self, now):
        ready = [r for t, r in self.commands if t <= now + 1e-9]
        self.commands = [(t, r) for t, r in self.commands if t > now + 1e-9]
        self.committed -= sum(ready)
        return sum(ready)


def hybrid_plan(cfg, capacity):
    """Nested increments (trigger RoCoF, relief pu) exactly as HybridPolicy._plan."""
    obs = SFRObserver(cfg)
    obs.set_equilibrium(cfg.f0)
    obs.update(0.0, cfg.f0, 0.0)
    target = STAGES_HZ[0] + MARGIN_HZ
    plan, armed, previous = [], 0.0, 0.0
    for level in LEVELS:
        obs.p_net_history = [(0.0, level)]
        relief, _, _ = obs.minimum_relief(target, max(capacity, 1e-6), delay_s=DETECTION_S)
        trajectory = obs.trajectory(level, 0.25)
        rocof = (trajectory[4] - trajectory[0]) / 0.2
        trigger, previous = previous, rocof
        need = min(relief, capacity) - armed
        if need > 1e-9:
            plan.append((trigger, need))
            armed += need
        if armed >= capacity - 1e-9:
            break
    return plan


# ------------------------------------------------------------------------ run
def run(policy, H, bus, size, gain=None, oracle_relief=None, trace=False, reheat_s=None):
    net = Network(H, bus, size)
    ss = net.ss
    n = int(net.loads.sum())
    cfg = predictor_cfg(H, gain, reheat_s) if gain is not None else None
    use_aufls = policy != "none"
    central = Central(cfg, FLEX_SHARE) if policy in ("np_mrd", "hybrid") else None
    plan = hybrid_plan(cfg, FLEX_SHARE) if policy == "hybrid" else []
    armed = np.ones((n, len(plan)), dtype=bool)
    relief = np.zeros(n)            # appliance relief, fraction of each bus's load
    aufls = np.zeros(n)
    stage_done = np.zeros((n, len(STAGES_HZ)), dtype=bool)
    below_since = np.full((n, len(STAGES_HZ)), np.nan)
    state = {"next": 0.0, "event": False, "oracle": False, "f_hist": [], "bus_hist": [],
             "coi_min": F0, "bus_min": F0, "coi_max": F0, "rocof_spread": None, "local_trips": 0, "first_trip": None}
    rows = []

    def total_pu(fraction):
        return float((fraction * net.share).sum())

    def pert(t, system):
        if net.base is None:
            net.capture()
        if not state["event"] and t >= T_EVENT:
            state["event"] = True
            net.disturb()
        if t + 1e-9 < state["next"]:
            return
        now = round(state["next"], 4)
        state["next"] = now + SAMPLE_S
        changed = False
        fb = net.bus_hz()
        f_sys = float(fb.mean())
        coi = net.coi_hz()
        if t > T_EVENT:
            state["coi_min"] = min(state["coi_min"], coi)
            state["coi_max"] = max(state["coi_max"], coi)
            state["bus_min"] = min(state["bus_min"], float(fb.min()))
        state["f_hist"].append(f_sys)
        state["bus_hist"].append(fb.copy())
        state["f_hist"], state["bus_hist"] = state["f_hist"][-5:], state["bus_hist"][-5:]
        rocof_sys = (state["f_hist"][-1] - state["f_hist"][0]) / 0.2 if len(state["f_hist"]) == 5 else 0.0
        local_rocof = (state["bus_hist"][-1] - state["bus_hist"][0]) / 0.2 if len(state["bus_hist"]) == 5 else None
        if state["rocof_spread"] is None and local_rocof is not None and now >= T_EVENT + 0.2:
            state["rocof_spread"] = (float(local_rocof.min()), float(local_rocof.max()), float(rocof_sys))
        # AUFLS relays at every load bus on the local frequency.
        if use_aufls:
            for k, th in enumerate(STAGES_HZ):
                low = (fb < th) & ~stage_done[:, k]
                below_since[:, k] = np.where(low & np.isnan(below_since[:, k]), now, below_since[:, k])
                below_since[:, k] = np.where(~low, np.nan, below_since[:, k])
                fire = low & (now - below_since[:, k] >= RELAY_DWELL_S - 1e-9)
                if fire.any():
                    stage_done[fire, k] = True
                    aufls[fire] += STAGE_RELIEF[k]
                    changed = True
        # Oracle: uniform relief 0.25 s after the event.
        if oracle_relief is not None and not state["oracle"] and t >= T_EVENT + DETECTION_S:
            state["oracle"] = True
            relief[:] = oracle_relief
            changed = True
        # Hybrid: local RoCoF triggers (5-sample window), within 3 s of central detection.
        if plan and local_rocof is not None and (central.event_t is None or now - central.event_t <= 3.0):
            for j, (trigger, inc) in enumerate(plan):
                hit = armed[:, j] & (local_rocof < trigger)
                if hit.any():
                    armed[hit, j] = False
                    relief[hit] += inc
                    state["local_trips"] += int(hit.sum())
                    state["first_trip"] = state["first_trip"] or now
                    changed = True
        # Central NP-MRD (also the hybrid's refinement layer).
        if central is not None:
            central.obs.track(now, f_sys)
            delivered = central.due(now)
            if delivered > 0:
                room = np.maximum(FLEX_SHARE - relief, 0.0)
                weight = room * net.share
                if weight.sum() > 0:
                    relief[:] = relief + np.minimum(room, delivered * weight / weight.sum() / net.share)
                    changed = True
            if now + 1e-9 >= central.next_dispatch:
                central.next_dispatch = now + DISPATCH_S
                central.dispatch(now, f_sys, rocof_sys, total_pu(aufls), total_pu(relief))
        if changed:
            net.shed = np.minimum(relief + aufls, 1.0)
            net.apply()
        if trace:
            rows.append((now, coi, f_sys, float(fb.min()), float(fb.max()), total_pu(relief), total_pu(aufls)))

    ss.TDS.callpert = pert
    started = time.time()
    ok = ss.TDS.run()
    return {
        "policy": policy, "H": H, "bus": bus, "size": size, "gain": gain, "ok": bool(ok),
        "t_end": float(ss.dae.t), "coi_nadir": round(state["coi_min"], 4), "bus_nadir": round(state["bus_min"], 4),
        "coi_peak": round(state["coi_max"], 4), "reheat_s": reheat_s,
        "final_hz": round(net.coi_hz(), 4), "relief_pu": round(total_pu(relief), 5),
        "aufls_pu": round(total_pu(aufls), 5), "aufls_ops": int(stage_done.sum()),
        "aufls_buses": int(stage_done.any(axis=1).sum()), "local_trips": state["local_trips"],
        "first_trip_s": None if state["first_trip"] is None else round(state["first_trip"] - T_EVENT, 3),
        "rocof_min": None if state["rocof_spread"] is None else round(state["rocof_spread"][0], 4),
        "rocof_max": None if state["rocof_spread"] is None else round(state["rocof_spread"][1], 4),
        "rocof_mean": None if state["rocof_spread"] is None else round(state["rocof_spread"][2], 4),
        "oracle_relief": oracle_relief, "runtime_s": round(time.time() - started, 2),
        "path": [row[1] for row in rows if row[0] >= T_EVENT - 1e-9] if trace else None,
        "trace": rows if trace else None,
    }


def predicted_nadir(H, gain, size, reheat_s=None):
    obs = SFRObserver(predictor_cfg(H, gain, reheat_s))
    obs.set_equilibrium(F0)
    obs.update(0.0, F0, 0.0)
    obs.p_net_history = [(0.0, size)]
    return float(obs.predict_minimum(0.0, horizon_s=29.0)[0])


@lru_cache(maxsize=None)
def predicted_path(H, gain, reheat_s, size, horizon_s=29.0):
    """Predicted frequency (Hz) every 0.05 s after a step deficit, from equilibrium."""
    obs = SFRObserver(predictor_cfg(H, gain, reheat_s))
    obs.set_equilibrium(F0)
    obs.update(0.0, F0, 0.0)
    return np.array(obs.trajectory(size, horizon_s))


def fit_trajectory(rows):
    """Two-parameter (K_m, T_R) least-squares fit to recorded event trajectories (COI
    frequency every 0.05 s after the event), the identification an operator can do from
    PMU records of past events."""
    best = None
    for reheat in (1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0):
        for gain in np.round(np.arange(0.05, 1.001, 0.01), 2):
            err = 0.0
            for r in rows:
                rec = np.array(r["path"])
                pred = predicted_path(r["H"], float(gain), reheat, r["size"])[:len(rec)]
                err += float(((pred - rec[:len(pred)]) ** 2).mean())
            if best is None or err < best[0]:
                best = (err, float(gain), reheat)
    return best[1], best[2]


def fit_gain(rows):
    """Single-parameter K_m fit (minimax nadir error), as for the Indian events."""
    grid = np.round(np.arange(0.05, 1.501, 0.01), 2)
    errors = [max(abs(predicted_nadir(r["H"], g, r["size"]) - r["coi_nadir"]) for r in rows) for g in grid]
    return float(grid[int(np.argmin(errors))])


def oracle(job):
    H, bus, size = job
    lo, hi = 0.0, FLEX_SHARE
    probe = run("aufls", H, bus, size, oracle_relief=hi)
    if probe["aufls_ops"] > 0:
        return {"H": H, "bus": bus, "size": size, "oracle_relief": None}
    first = run("aufls", H, bus, size, oracle_relief=0.0)
    if first["aufls_ops"] == 0:
        return {"H": H, "bus": bus, "size": size, "oracle_relief": 0.0}
    for _ in range(7):
        mid = (lo + hi) / 2
        if run("aufls", H, bus, size, oracle_relief=mid)["aufls_ops"] == 0:
            hi = mid
        else:
            lo = mid
    return {"H": H, "bus": bus, "size": size, "oracle_relief": round(hi, 5)}


def _run(args):
    policy, H, bus, size, gain, trace, reheat_s, calibration = args
    out = run(policy, H, bus, size, gain=gain, trace=trace, reheat_s=reheat_s)
    out["calibration"] = calibration
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--quick", action="store_true")
    args = parser.parse_args()
    inertia = (3.0,) if args.quick else INERTIA
    sizes = (0.035,) if args.quick else SIZES
    buses = BUSES
    events = [(H, b, s) for H in inertia for b in buses for s in sizes]
    OUT.mkdir(parents=True, exist_ok=True)
    started = time.time()
    focus = (3.0, 16, 0.05)
    with Pool(args.workers) as pool:
        uncontrolled = pool.map(_run, [("none", H, b, s, None, True, None, "-") for H, b, s in events])
        gains, fits = {}, {}
        for H in inertia:
            for b in buses:
                train = [r for r in uncontrolled if r["H"] == H and r["bus"] != b]
                gains[(H, b)] = fit_gain(train)
                fits[(H, b)] = fit_trajectory(train)
        jobs = [("aufls", H, b, s, None, (H, b, s) == focus, None, "-") for H, b, s in events]
        for p in ("np_mrd", "hybrid"):
            for H, b, s in events:
                jobs.append((p, H, b, s, gains[(H, b)], (H, b, s) == focus, None, "nadir"))
                jobs.append((p, H, b, s, fits[(H, b)][0], (H, b, s) == focus, fits[(H, b)][1], "trajectory"))
        controlled = pool.map(_run, jobs)
        oracles = pool.map(oracle, events)
    traces = {}
    for r in uncontrolled:
        if (r["H"], r["bus"], r["size"]) == focus:
            traces["none"] = r["trace"]
    for r in controlled:
        if r["trace"] is not None:
            traces[r["policy"] + ("" if r["calibration"] == "-" else "_" + r["calibration"])] = r["trace"]
    ora = {(o["H"], o["bus"], o["size"]): o["oracle_relief"] for o in oracles}
    rows = []
    for r in uncontrolled + controlled:
        r = {k: v for k, v in r.items() if k not in ("trace", "path")}
        r["oracle_relief"] = ora.get((r["H"], r["bus"], r["size"]))
        if r["policy"] == "none":
            gain = gains[(r["H"], r["bus"])]
            r["gain"] = gain
            r["predicted_nadir"] = round(predicted_nadir(r["H"], gain, r["size"]), 4)
            g2, tr2 = fits[(r["H"], r["bus"])]
            r["predicted_nadir_traj"] = round(predicted_nadir(r["H"], g2, r["size"], tr2), 4)
        rows.append(r)
    with open(OUT / "E6.csv", "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=sorted({k for r in rows for k in r}))
        writer.writeheader()
        writer.writerows(rows)
    summary = {"gains": {f"H{H}_bus{b}": g for (H, b), g in gains.items()},
               "trajectory_fits": {f"H{H}_bus{b}": {"K_m": g, "T_R": t} for (H, b), (g, t) in fits.items()},
               "flex_share": FLEX_SHARE, "latency_s": LATENCY_S, "zip_p": ZIP_P, "governor_scale": INDIAN_GAIN,
               "events": len(events), "runtime_min": round((time.time() - started) / 60, 1)}
    groups = [("none", "-"), ("aufls", "-"), ("np_mrd", "nadir"), ("np_mrd", "trajectory"),
              ("hybrid", "nadir"), ("hybrid", "trajectory")]
    for policy, calibration in groups:
        sel = [r for r in rows if r["policy"] == policy and r.get("calibration", "-") == calibration]
        if not sel:
            continue
        ok_oracle = [r for r in sel if r["oracle_relief"] not in (None, 0.0) and r["aufls_ops"] == 0]
        summary[policy if calibration == "-" else f"{policy}_{calibration}"] = {
            "runs": len(sel), "converged": sum(r["ok"] for r in sel),
            "mean_bus_nadir": round(float(np.mean([r["bus_nadir"] for r in sel])), 4),
            "min_bus_nadir": round(float(np.min([r["bus_nadir"] for r in sel])), 4),
            "max_peak": round(float(np.max([r["coi_peak"] for r in sel])), 4),
            "runs_peak_above_50_05": sum(r["coi_peak"] > 50.05 for r in sel),
            "runs_with_aufls": sum(r["aufls_ops"] > 0 for r in sel),
            "mean_aufls_pu": round(float(np.mean([r["aufls_pu"] for r in sel])), 5),
            "mean_relief_pu": round(float(np.mean([r["relief_pu"] for r in sel])), 5),
            "relief_over_oracle": round(float(np.mean([r["relief_pu"] / r["oracle_relief"] for r in ok_oracle])), 3)
            if ok_oracle else None,
        }
    for key, col in (("nadir", "predicted_nadir"), ("trajectory", "predicted_nadir_traj")):
        errors = [abs(r[col] - r["coi_nadir"]) for r in rows if r["policy"] == "none"]
        summary[f"calibration_test_error_hz_{key}"] = {"max": round(max(errors), 4), "mean": round(float(np.mean(errors)), 4)}
    summary["oracle_relief"] = {f"H{H}_bus{b}_{s}": v for (H, b, s), v in ora.items()}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    (OUT / "traces_H3_bus16_5pct.json").write_text(json.dumps(
        {p: [list(map(lambda v: round(v, 5), row)) for row in tr] for p, tr in traces.items()}))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
