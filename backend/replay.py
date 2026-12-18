"""Deterministic, scrubbable replays of a scenario for the story, compare and explainer views.

A replay runs the same ``SimulationController`` as the live view and the experiments and
records, every 0.5 s of simulated time:
  t, frequency, RoCoF, demand, generation, the controller's predicted minimum (if any),
  campus building demand (kW), and building state changes, encoded as
  0 supplied, 1 flexible appliance curtailed, 2 feeder open, 3 protected load on backup.
It also returns the complete event log, the decision records written by the policies and
AUFLS, and the final service metrics. Results are cached in var/replays.
"""

import hashlib
import json
import threading
from pathlib import Path

import numpy as np

from simulation import ScenarioRequest, SimulationController

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "var" / "replays"
FRAME_DT = 0.5
# The twin's replays run past the 270 s experiment window so the whole recovery is visible:
# paused air conditioners may only restart after their 180 s lockout, and secondary control
# then needs a minute or two to absorb them after large events.
REPLAY_DURATION = 360.0

STORY_BASE = dict(campus=True, campus_aufls_stage1=True, generation_loss=0.05, grid_inertia_h=3.0,
                  mechanical_gain=0.15, t_recover=60.0, seed=42)
COMM = dict(comm_latency_s=1.5, comm_jitter_s=0.75, comm_loss=0.4)
PRESETS = {
    "aufls": dict(STORY_BASE, mode="ufls"),
    "threshold": dict(STORY_BASE, mode="rakshak"),
    "npmrd": dict(STORY_BASE, mode="np_mrd"),
    "hybrid": dict(STORY_BASE, mode="hybrid"),
    "npmrd_comms": dict(STORY_BASE, mode="np_mrd", **COMM),
    "hybrid_comms": dict(STORY_BASE, mode="hybrid", **COMM),
    "none": dict(STORY_BASE, mode="none"),
}
# Event sizes the Compare view offers: the story event and a large one. Without protection the
# grid rides through 5 % (lowest 49.09 Hz, nothing switched off) but collapses at 15 %.
EVENT_LOSSES = (0.05, 0.15)

_locks = {}
_guard = threading.Lock()


def _code_digest():
    digest = hashlib.sha256()
    for path in sorted((ROOT / "backend").rglob("*.py")):
        digest.update(path.read_bytes())
    digest.update((ROOT / "data" / "rvce" / "campus.json").read_bytes())
    return digest.hexdigest()[:12]


# Taken once, when the server loads the code: replays are filed under the code that built them,
# so a server left running while files change never serves its replays as the new version's.
_CODE_VERSION = _code_digest()


def code_version():
    """Changes whenever model or policy code changes, so stale replays are never served."""
    return _CODE_VERSION


def _state(building, collapsed):
    if building.on_backup:
        return 3
    if not building.energized or collapsed:
        return 2
    for device in building.devices.values():
        # Paused by a control policy. Appliances waiting out their compressor restart delay
        # after a supply interruption (outage_pending) are not paused: they restart by themselves.
        if device.tier == 2 and device.shed_at is not None and not device.outage_pending:
            return 1
    return 0


def _unit_counts(building):
    """Flexible units of a building (paused by the control policy, the same rule as state 1;
    waiting out their compressor restart delay after a supply interruption)."""
    paused = restarting = 0
    for d in building.devices.values():
        if d.tier == 2 and d.shed_at is not None:
            if d.outage_pending:
                restarting += 1
            else:
                paused += 1
    return paused, restarting


def _unit_triggers(fleet):
    """Each campus flexible unit's own trigger, as armed just before the event: the local
    under-frequency relay setting (edge) or the pre-armed RoCoF (hybrid; None = not armed)."""
    policy = fleet._policy
    out = {}
    layer = getattr(policy, "layer", None)
    if layer is not None and getattr(layer, "pairs", None):
        for (b, d), hz in zip(layer.pairs, layer.threshold):
            out[id(d)] = {"trip_hz": round(float(hz), 3)}
    armed = getattr(policy, "armed_rocof", None)
    if armed is not None and getattr(policy, "pairs", None):
        for (b, d), r in zip(policy.pairs, armed):
            out[id(d)] = {"armed_rocof": round(float(r), 3) if np.isfinite(r) else None}
    return out


def build_replay(scenario, inventory=None):
    sim = SimulationController(scenario, inventory)
    sim.horizon = REPLAY_DURATION
    fleet, grid = sim.fleet, sim.grid
    previous = [None] * len(fleet.macro_fleet)
    previous_q = [(0, 0)] * len(fleet.campus_buildings)
    frames = []
    next_frame = 0.0
    triggers = None
    low = None          # lowest frequency between frames: a nadir that falls between two frames
    prev_f = None
    while True:
        if triggers is None and grid.t + 1e-9 >= grid.t_trip - 0.5:
            triggers = _unit_triggers(fleet)
        if grid.t + 1e-9 >= next_frame:
            changes = []
            for i, building in enumerate(fleet.macro_fleet):
                code = _state(building, grid.collapsed)
                if code != previous[i]:
                    changes.append([i, code])
                    previous[i] = code
            paused = []
            for k, building in enumerate(fleet.campus_buildings):
                n = _unit_counts(building)
                if n != previous_q[k]:
                    paused.append([k, *n])
                    previous_q[k] = n
            now = max(0.0, grid.t - grid.dt)
            prediction = getattr(fleet._policy, "last_prediction", None)
            frames.append({
                "t": round(grid.t, 2), "f": round(grid.f, 4), "r": round(grid.compute_rocof(), 3),
                "l": round(grid.load_pu, 4), "g": round(grid.generation_pu, 4),
                "p": prediction["predicted_min_hz"] if prediction and abs(prediction["time"] - grid.t) <= FRAME_DT else None,
                "k": [round((b.get_total_power_w(now) if b.energized and not grid.collapsed else
                             (b.critical_w if b.on_backup else 0.0)) / 1000, 2)
                      for b in fleet.campus_buildings],
                "c": changes,
                **({"q": paused} if paused else {}),         # campus: [k, units paused, units restarting]
                **({"x": 1} if grid.collapsed else {}),    # grid collapsed: blackout
                "ps": round(grid.p_sec, 4),                  # secondary control (AGC) output, pu
            })
            f_now = round(grid.f, 4)
            if low and prev_f is not None and low[1] < min(prev_f, f_now) - 0.0005:
                frames[-1]["m"] = [round(low[0], 2), round(low[1], 4)]   # [t, f] of a dip between frames
            low, prev_f = None, f_now
            next_frame += FRAME_DT
        if sim.complete:
            break
        sim.step(measure_nilm=False)
        if not grid.collapsed and (low is None or grid.f < low[1]):
            low = (grid.t, grid.f)
    snapshot = sim.snapshot()
    index = []
    for b in fleet.macro_fleet:
        entry = {"i": b.idx, "type": b.b_type, "critical": b.critical_w > 0, "enrolled": b.enrolled}
        if getattr(b, "campus", None):
            entry["campus_id"] = b.campus["id"]
            entry["essential_building"] = bool(getattr(b, "essential_building", False))
            entry["no_load"] = b.campus["use"] in ("construction", "shelter")
            entry["customer"] = str(getattr(b, "customer_id", b.idx))   # RVCE buildings share one connection
            entry["essential_kw"] = round(b.critical_w / 1000, 2)
            entry["units"] = [{"key": d.key, "type": d.spec.get("catalog_key", d.key), "kw": round(d.base_w / 1000, 2),
                               **(triggers or {}).get(id(d), {})}
                              for d in b.devices.values() if d.tier == 2 and d.control]
        index.append(entry)
    return {
        "scenario": scenario.model_dump(), "frame_dt": FRAME_DT, "duration": REPLAY_DURATION,
        "frames": frames, "events": fleet.event_log, "decisions": fleet.decisions,
        "metrics": snapshot["metrics"], "nadir": snapshot["metrics"]["nadir"],
        "buildings": index, "campus_ids": [b.campus["id"] for b in fleet.campus_buildings],
        "aufls_stages_hz": grid.cfg.ufls_stages, "baseline_kw": round(fleet.baseline_macro_w / 1000, 1),
        # Settings each policy acts on, for the building card.
        "rules": {"rule_hz": grid.cfg.threshold_smart_shed, "rule_rocof": grid.cfg.threshold_rocof_severe, "reconnect_hz": grid.cfg.threshold_recover,
                  "npmrd_floor_hz": round(grid.cfg.ufls_stages[0] + getattr(fleet._policy, "margin_hz", 0.0), 3),
                  "edge_band_hz": list(getattr(getattr(fleet._policy, "layer", None), "band_hz", ()) or [])},
    }


def get_replay(fields, inventory=None):
    scenario = ScenarioRequest.model_validate(fields)
    payload = {"scenario": scenario.model_dump(), "inventory": inventory or {"revision": 0, "items": []}}
    key = hashlib.sha256((json.dumps(payload, sort_keys=True) + code_version()).encode()).hexdigest()[:20]
    path = CACHE / f"{key}.json"
    with _guard:
        lock = _locks.setdefault(key, threading.Lock())
    with lock:
        if path.exists():
            return json.loads(path.read_text())
        data = build_replay(scenario, inventory)
        CACHE.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, separators=(",", ":")))
        tmp.replace(path)
        return data


def preset_fields(preset, loss=None):
    """Scenario fields of a preset, optionally at another of the Compare view's event sizes."""
    fields = PRESETS[preset]
    if loss is None:
        return fields
    match = next((x for x in EVENT_LOSSES if abs(x - loss) < 1e-9), None)
    if match is None:
        raise ValueError(f"event size must be one of {EVENT_LOSSES}")
    return dict(fields, generation_loss=match)


def precompute(inventory=None):
    for fields in PRESETS.values():
        get_replay(fields, inventory)
    for preset in PRESETS:                       # then the Compare view's large event
        for loss in EVENT_LOSSES[1:]:
            get_replay(preset_fields(preset, loss), inventory)
