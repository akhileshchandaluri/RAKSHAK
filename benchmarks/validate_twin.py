"""Verification of the RVCE twin and a replay of two recorded Indian grid events.

    python -B benchmarks/validate_twin.py      -> benchmarks/results/twin_validation.json

Part A checks the campus model against RVCE's own documents:
  * every documented count (NAAC SSR 2024) is reproduced exactly by the inventory;
  * every equipment rating carries a source;
  * the essential (UPS / DG-backed) load fits the documented 980 kVA of generators;
  * the energy fit to the April 2024 BESCOM bill, and what it implies (usage factor,
    energy intensity against the BEE benchmark, load factor against the recorded maximum
    demand). The fit is one parameter on one month: a calibration, not a validation.

Part B replays the Rajasthan (15 May 2023) and Khavda (13 May 2026) generation-loss
events with the whole campus in the model, using the governor gain calibrated by
leave-one-event-out (backend/calibration.py) and the declared system base and inertia of
that calibration. For each event it compares the simulated nadir with the recorded one,
checks that AUFLS stage 1 operates as it did in both events, and compares what the campus
experiences under AUFLS alone, Rakshak predictive (NP-MRD) and the pre-armed hybrid.
"""

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from campus import load_campus, load_equipment  # noqa: E402
from field_check import EVENTS  # noqa: E402
from replay import _state  # noqa: E402
from simulation import ScenarioRequest, SimulationController  # noqa: E402

BASE_MW, H_S, KM = 200_000, 4.0, 0.15        # calibration.py declared base / inertia; fitted gain
DURATION = 90.0


def part_a():
    data = load_campus()
    facts, items = data["facts"], load_equipment()
    campus = [b for b in data["buildings"] if b["campus"]]
    rvce = [b for b in campus if b["institution"] == "RVCE"]
    count = Counter()
    for b in rvce:
        for it in b["inventory"]:
            count[it["key"]] += it["count"]
    ict = facts["ict"]
    rooms = Counter()
    for b in rvce:
        rooms.update(b.get("rooms", {}))
    documented = {
        "smart_board": (count["smart_board"], ict["smart_boards"]),
        "projector": (count["projector"], ict["led_projectors"]),
        "server": (count["server"], ict["data_centre_servers"]),
        "hpc": (count["hpc"], ict["hpc_servers"]),
        "wifi_ap": (count["wifi_ap"], ict["wifi_access_points"]),
        "lift": (count["lift"], facts["other"]["lifts"]),
        "classrooms": (rooms["classrooms"], ict["classrooms"]),
        "seminar_halls": (rooms["seminar_halls"], ict["seminar_halls"]),
        "laboratories": (rooms["computer_labs"] + rooms["other_labs"], ict["laboratories"]),
        "computer_labs": (rooms["computer_labs"], ict["computer_labs"]),
        "lab_desktops": (sum(it["count"] for b in rvce if b["use"] == "academic" for it in b["inventory"]
                             if it["key"] == "desktop"), ict["desktops"]),
        "hostel_rooms": (rooms["hostel_rooms"], facts["hostels"]["boys"]["rooms"] + facts["hostels"]["girls_on_campus"]["rooms"]),
    }
    cal = data["summary"]["calibration"]
    meter = facts["meter"]
    dg_kw = facts["backup"]["generators_kva"] * 0.8        # 0.8 rated power factor of DG sets
    area = facts["campus"]["built_up_m2"] + facts["hostels"]["boys"]["area_m2"]
    implied_epi = meter["campus_consumption_kwh"] * 12 / area
    grid_average_kw = (meter["ht_import_kwh"] - meter["lt_tenant_kwh"]) / meter["hours"]
    by_evidence = Counter(items[k]["evidence"] for b in campus for k in (it["key"] for it in b["inventory"]))
    return {
        "documented_counts": {k: {"model": m, "documented": d, "match": m == d} for k, (m, d) in documented.items()},
        "ratings_with_source": all(v.get("source") for v in items.values()),
        "inventory_lines_by_evidence": dict(by_evidence),
        "essential_connected_kw": cal["rvce_essential_connected_kw"],
        "generator_capacity_kw": dg_kw,
        "essential_fits_generators": cal["rvce_essential_connected_kw"] <= dg_kw,
        "meter_fit": {
            "target_average_kw": cal["target_average_kw"], "model_average_kw": cal["model_average_kw"],
            "usage_factor": cal["usage_factor"], "connected_kw": cal["rvce_connected_kw"],
            "contract_demand_kva": meter["contract_demand_kva"], "recorded_max_demand_kva": meter["recorded_max_demand_kva"],
            "grid_load_factor": round(grid_average_kw / (meter["recorded_max_demand_kva"] * meter["power_factor"]), 2),
            "connected_to_contract_ratio": round(cal["rvce_connected_kw"] / meter["contract_demand_kva"], 2),
            "implied_annualised_epi_kwh_m2": round(implied_epi, 1),
            "bee_institute_benchmark_kwh_m2": 129,
            "note": "Annualised from one month (April 2024). RVCE uses about a third of the BEE institute benchmark, so the earlier benchmark-based load was about three times too high; the inventory model replaces it.",
        },
    }


def replay_event(event, mode):
    sc = ScenarioRequest(mode=mode, generation_loss=event["loss_mw"] / BASE_MW, grid_inertia_h=H_S,
                         mechanical_gain=KM, campus=True, campus_aufls_stage1=True, seed=42)
    sim = SimulationController(sc)
    sim.grid.reset(loss=sc.generation_loss, t_rec=sc.t_recover, disturbance=sc.disturbance,
                   initial_frequency_hz=event["initial_hz"])
    campus = [b for b in sim.fleet.campus_buildings if b.campus["use"] not in ("construction", "shelter")]   # no-load sites excluded
    worst = Counter()
    paused_peak = 0
    essential_lost = False
    protected_ok = True
    next_sample = 0.0
    while sim.grid.t < DURATION and not sim.complete:
        sim.step(measure_nilm=False)
        if sim.grid.t >= next_sample:
            states = [_state(b, sim.grid.collapsed) for b in campus]
            worst = max(worst, Counter(states), key=lambda c: c[2] + c[3])
            paused_peak = max(paused_peak, states.count(1))
            for b, s in zip(campus, states):
                if getattr(b, "essential_building", False) and s != 0:
                    protected_ok = False
                if s == 2 and b.critical_w > 0:
                    essential_lost = True
            next_sample += 0.5
    m = sim.snapshot()["metrics"]
    return {
        "mode": mode, "nadir_hz": m["nadir"], "aufls_stages": m["ufls_stages_tripped"],
        "customers_interrupted": m["customers_interrupted"],
        "campus_off_grid_peak": worst[2] + worst[3], "campus_on_backup_peak": worst[3],
        "campus_dark_peak": worst[2], "campus_buildings_with_appliances_paused_peak": paused_peak,
        "medical_centre_always_supplied": protected_ok,
        "essential_circuits_never_lost": not essential_lost,
    }


def part_b():
    out = []
    for event in EVENTS:
        runs = [replay_event(event, mode) for mode in ("ufls", "np_mrd", "hybrid")]
        aufls = runs[0]
        out.append({
            "event": event["name"], "loss_mw": event["loss_mw"], "recorded_nadir_hz": event["nadir_hz"],
            "source": event["source"],
            "simulated_nadir_aufls_hz": aufls["nadir_hz"],
            "nadir_error_hz": round(aufls["nadir_hz"] - event["nadir_hz"], 3),
            "recorded_aufls_operated": True, "simulated_aufls_operated": aufls["aufls_stages"] > 0,
            "runs": runs,
        })
    return out


if __name__ == "__main__":
    result = {"assumptions": {"system_base_mw": BASE_MW, "inertia_s": H_S, "governor_gain": KM,
                              "note": "Base and inertia are the declared values of the calibration; the gain is the leave-one-event-out fit."},
              "campus": part_a(), "events": part_b()}
    target = ROOT / "benchmarks" / "results" / "twin_validation.json"
    target.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=1))
