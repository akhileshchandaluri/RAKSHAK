"""Shared helpers for the publication experiments.

Every experiment calls the project's own simulation entry points (backend/), unchanged.
Outputs go to research_publication/data/derived_experimental_data/.
"""

import json
import sys
from pathlib import Path

PUB = Path(__file__).resolve().parents[2]
ROOT = PUB.parent
sys.path.insert(0, str(ROOT / "backend"))
DATA = PUB / "data" / "derived_experimental_data"
DATA.mkdir(parents=True, exist_ok=True)

from replay import _state  # noqa: E402
from simulation import ScenarioRequest, SimulationController  # noqa: E402

CALIBRATED_GAIN = 0.15          # leave-one-event-out fit (backend/calibration.py)
POLICY_LABEL = {"none": "No protection", "ufls": "AUFLS only", "rakshak": "Threshold heuristic",
                "edge": "Edge relays", "np_mrd": "NP-MRD", "hybrid": "Hybrid (pre-armed)"}
CAMPUS_BASE = dict(campus=True, campus_aufls_stage1=True, generation_loss=0.05, grid_inertia_h=3.0,
                   mechanical_gain=CALIBRATED_GAIN, t_recover=60.0, seed=42)


def run_traced(fields, duration=270.0, initial_hz=None, every=1):
    """Run one scenario; record frequency, RoCoF, load, campus power and states each step."""
    sc = ScenarioRequest(**fields)
    sim = SimulationController(sc)
    if initial_hz is not None:
        sim.grid.reset(loss=sc.generation_loss, t_rec=sc.t_recover, disturbance=sc.disturbance,
                       initial_frequency_hz=initial_hz)
    fleet, grid = sim.fleet, sim.grid
    # Construction sites and canopies have no electrical load; like the app, they are not counted.
    campus = [b for b in fleet.campus_buildings if b.campus["use"] not in ("construction", "shelter")]
    trace = {k: [] for k in ("t", "f", "rocof", "load_pu", "campus_kw", "campus_essential_kw",
                             "campus_supplied", "campus_paused", "campus_dark", "campus_backup")}
    step = 0
    while grid.t < duration and not sim.complete:
        sim.step(measure_nilm=False)
        step += 1
        if step % every:
            continue
        now = max(0.0, grid.t - grid.dt)
        trace["t"].append(round(grid.t, 3))
        trace["f"].append(round(grid.f, 5))
        trace["rocof"].append(round(grid.compute_rocof(), 4))
        trace["load_pu"].append(round(grid.load_pu, 5))
        if campus:
            states = [_state(b, grid.collapsed) for b in campus]
            kw = sum((b.get_total_power_w(now) if b.energized and not grid.collapsed else
                      (b.critical_w if b.on_backup else 0.0)) for b in campus) / 1000
            ess = sum(b.critical_w for b in campus
                      if (b.energized and not grid.collapsed) or b.on_backup) / 1000
            trace["campus_kw"].append(round(kw, 2))
            trace["campus_essential_kw"].append(round(ess, 2))
            for name, code in (("campus_supplied", 0), ("campus_paused", 1), ("campus_dark", 2), ("campus_backup", 3)):
                trace[name].append(states.count(code))
    snap = sim.snapshot()
    return trace, snap["metrics"], sim


def frequency_metrics(trace, t_event=5.0, band_hz=0.1):
    """Nadir, time to nadir, max |RoCoF|, and settling time into 50 +/- band (stays inside)."""
    t, f, r = trace["t"], trace["f"], trace["rocof"]
    after = [i for i, x in enumerate(t) if x >= t_event]
    i_min = min(after, key=lambda i: f[i])
    settle = None
    for i in reversed(range(len(t))):
        if abs(f[i] - 50.0) > band_hz:
            settle = round(t[i + 1] - t_event, 2) if i + 1 < len(t) else None
            break
    return {"nadir_hz": round(f[i_min], 4), "time_to_nadir_s": round(t[i_min] - t_event, 2),
            "max_abs_rocof_hz_s": round(max(abs(r[i]) for i in after), 3),
            "max_deviation_hz": round(50.0 - f[i_min], 4),
            "settling_time_s": settle, "final_hz": round(f[-1], 4)}


def save_json(name, obj):
    path = DATA / name
    path.write_text(json.dumps(obj, indent=1))
    return path
