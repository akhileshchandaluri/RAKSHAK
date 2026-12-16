"""Tests for the research core: SFR prediction, NP-MRD selection, thermal states, parity."""

import hashlib
import itertools
import json
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

import numpy as np

from config import GridConfig
from grid_engine import GridEngine
from nadir_predictor import SFRObserver, SFRParameters, nadir_hz, predicted_minimum_hz
from policies.np_mrd import NadirPredictivePolicy
from simulation import ScenarioRequest, run_scenario
from thermal import THERMAL_SPECS, ThermalState

LEGACY = json.loads((Path(__file__).parent / "fixtures" / "legacy_parity.json").read_text())


def simulated_nadir(cfg, loss):
    grid = GridEngine(cfg)
    grid.reset(loss=loss, t_trip=0)
    lowest = grid.f
    while grid.t < 80:
        grid.step(1.0)
        lowest = min(lowest, grid.f)
    return lowest


class PredictorTests(unittest.TestCase):
    def test_anderson_mirheydar_closed_form_matches_integrated_plant(self):
        for H in (2.0, 3.0, 5.0):          # overdamped, near-critical and underdamped cases
            for loss in (0.05, 0.18):
                with self.subTest(H=H, loss=loss):
                    cfg = GridConfig(H=H, governor_deadband_hz=0, up_reserve_pu=10, down_reserve_pu=10, f_collapse=0)
                    params = SFRParameters.from_config(cfg)
                    self.assertAlmostEqual(nadir_hz(params, loss), simulated_nadir(cfg, loss), places=3)

    def test_superposition_of_relief_step(self):
        cfg = GridConfig(H=4, governor_deadband_hz=0, up_reserve_pu=10, down_reserve_pu=10, f_collapse=0)
        params = SFRParameters.from_config(cfg)
        grid = GridEngine(cfg)
        grid.reset(loss=0.15, t_trip=0)
        lowest = 50.0
        while grid.t < 60:
            grid.step(1.0 if grid.t < 1.0 - 1e-9 else 0.95)
            lowest = min(lowest, grid.f)
        predicted = predicted_minimum_hz(params, [(0.0, 0.15), (1.0, -0.05)], 0.0, horizon_s=60)
        self.assertAlmostEqual(predicted, lowest, delta=0.002)

    def test_observer_prediction_includes_reserve_limit(self):
        cfg = GridConfig(H=5)
        observer = SFRObserver(cfg)
        observer.set_equilibrium(50.0)
        grid = GridEngine(cfg)
        grid.reset(loss=0.10, t_trip=0)
        for _ in range(10):
            grid.step(1.0)
        observer.update(grid.t, grid.f, grid.compute_rocof())
        observer.y = grid.pg   # isolate prediction from estimation
        predicted = float(observer.predict_minimum(0.0, horizon_s=40, deficit=0.10)[0])
        lowest = grid.f
        while grid.t < 60:
            grid.step(1.0)
            lowest = min(lowest, grid.f)
        self.assertLess(abs(predicted - lowest), 0.01)


class SelectionTests(unittest.TestCase):
    def test_covering_knapsack_is_optimal_on_small_instance(self):
        class Device:
            def __init__(self, w):
                self.base_w, self.thermal, self.lockout_duration = w, None, 0

        class Building:
            def __init__(self, idx):
                self.idx = idx

        rng = np.random.default_rng(4)
        candidates = [(Building(int(rng.integers(0, 4))), Device(float(rng.choice([2000, 3300, 1500])))) for _ in range(9)]
        policy = NadirPredictivePolicy()
        policy.event_households = set()
        target = 6000.0
        chosen = policy._select(candidates, target, 0.0)
        self.assertGreaterEqual(sum(d.base_w for _, d in chosen), target)
        best = min(len({b.idx for b, _ in subset})
                   for r in range(1, len(candidates) + 1)
                   for subset in itertools.combinations(candidates, r)
                   if sum(d.base_w for _, d in subset) >= target)
        self.assertEqual(len({b.idx for b, _ in chosen}), best)


    def test_large_fleet_selection_matches_exact_customer_count(self):
        class Device:
            def __init__(self, w, lock):
                self.base_w, self.thermal, self.lockout_duration = w, None, lock

        class Building:
            def __init__(self, idx):
                self.idx = idx

        rng = np.random.default_rng(7)
        candidates = []
        for b in range(1500):
            for _ in range(int(rng.integers(1, 4))):
                candidates.append((Building(b), Device(float(rng.choice([1000, 2000, 3300, 7400])),
                                                       float(rng.choice([0, 180, 600])))))
        self.assertGreater(len(candidates), NadirPredictivePolicy.EXACT_LIMIT)
        for already in (set(), {0, 1, 2}):
            policy = NadirPredictivePolicy()
            policy.event_households = set(already)
            target = 0.2 * sum(d.base_w for _, d in candidates)
            chosen = policy._select(candidates, target, 0.0)
            self.assertGreaterEqual(sum(d.base_w for _, d in chosen), target)
            power = {}
            for b, d in candidates:
                power[b.idx] = power.get(b.idx, 0.0) + d.base_w
            covered = sum(power[h] for h in already)
            best = 0
            for p in sorted((v for h, v in power.items() if h not in already), reverse=True):
                if covered >= target:
                    break
                covered += p
                best += 1
            new = {b.idx for b, _ in chosen} - already
            self.assertEqual(len(new), best)


class ThermalTests(unittest.TestCase):
    def test_etp_curtailed_room_follows_exponential(self):
        spec = THERMAL_SPECS["ac"]
        state = ThermalState(spec, ambient_c=32.0)
        for _ in range(600):
            state.step(0.5, running=False, now=0)
        expected = 32.0 + (24.0 - 32.0) * math.exp(-300 / spec.tau_s)
        self.assertAlmostEqual(state.temperature_c, expected, places=9)


class OutcomeTests(unittest.TestCase):
    def test_np_mrd_prevents_aufls_with_fewer_customers(self):
        ufls = run_scenario(ScenarioRequest(mode="ufls", generation_loss=0.10))
        heuristic = run_scenario(ScenarioRequest(mode="rakshak", generation_loss=0.10))
        npmrd = run_scenario(ScenarioRequest(mode="np_mrd", generation_loss=0.10))
        self.assertGreater(ufls["ufls_stages_tripped"], 0)
        self.assertEqual(npmrd["ufls_stages_tripped"], 0)
        self.assertEqual(npmrd["critical_energy_not_served_wh"], 0)
        self.assertLess(npmrd["customers_interrupted"], heuristic["customers_interrupted"])
        self.assertLess(npmrd["customers_interrupted"], ufls["customers_interrupted"])

    def test_legacy_two_lag_heuristic_results_unchanged(self):
        cases = {"0.35-1.0-generation_loss-True": dict(generation_loss=0.35, participation=1.0,
                                                       disturbance="generation_loss", dynamic_demand=True),
                 "0.1-0.25-feeder_fault-False": dict(generation_loss=0.1, participation=0.25,
                                                     disturbance="feeder_fault", dynamic_demand=False)}
        for key, fields in cases.items():
            for expected in LEGACY[key]:
                with self.subTest(key=key, mode=expected["mode"]):
                    result = run_scenario(ScenarioRequest(mode=expected["mode"], plant="two_lag", seed=3, **fields))
                    trace = result.pop("trace")
                    self.assertEqual(hashlib.sha256(json.dumps(trace, sort_keys=True).encode()).hexdigest(),
                                     expected["trace_sha256"])
                    for metric, value in expected.items():
                        if metric not in ("trace_sha256",):
                            self.assertEqual(result[metric], value, metric)


if __name__ == "__main__":
    unittest.main()


class CampusTests(unittest.TestCase):
    def test_campus_agents_follow_inventory_and_meter(self):
        from campus import load_campus, load_equipment
        from simulation import SimulationController
        data = load_campus()
        items = load_equipment()
        sim = SimulationController(ScenarioRequest(campus=True))
        campus = [b for b in data["buildings"] if b["campus"]]
        self.assertEqual(len(sim.fleet.campus_buildings), len(campus))
        for agent in sim.fleet.campus_buildings:
            b = agent.campus
            # Every inventory line has a rated, sourced equipment type, and the agent's
            # devices add up to the building's average demand.
            for it in b["inventory"]:
                self.assertIn(it["key"], items)
                self.assertTrue(items[it["key"]]["source"])
                self.assertEqual(it["watts"], items[it["key"]]["watts"])
            total = sum(d.base_w for d in agent.devices.values())
            self.assertAlmostEqual(total / 1000, b["average_kw"], delta=0.02)
            # Essential equipment is on the protected tier; flexible equipment is tier 2.
            for d in agent.devices.values():
                if d.spec.get("evidence_kind") and d.tier == 2:
                    self.assertTrue(d.control)
        # RVCE's average demand reproduces the April 2024 BESCOM bill.
        meter = data["facts"]["meter"]
        rvce = [b for b in campus if b.get("institution") == "RVCE" and b["use"] != "tenant"]
        self.assertAlmostEqual(sum(b["average_kw"] for b in rvce), meter["campus_consumption_kwh"] / meter["hours"], delta=1.0)
        # Tenants (post office, bank) reproduce the LT sub-meter on the same bill.
        tenants = [b for b in campus if b["use"] == "tenant"]
        self.assertAlmostEqual(sum(b["average_kw"] for b in tenants), meter["lt_tenant_kwh"] / meter["hours"], delta=0.05)

    def test_documented_counts_and_protection(self):
        from campus import load_campus
        from simulation import SimulationController
        data = load_campus()
        ict = data["facts"]["ict"]
        rvce = [b for b in data["buildings"] if b["campus"] and b["institution"] == "RVCE"]
        count = lambda key: sum(it["count"] for b in rvce for it in b["inventory"] if it["key"] == key)
        self.assertEqual(count("smart_board"), ict["smart_boards"])
        self.assertEqual(count("projector"), ict["led_projectors"])
        self.assertEqual(count("wifi_ap"), ict["wifi_access_points"])
        self.assertEqual(count("server"), ict["data_centre_servers"])
        self.assertEqual(sum(b["rooms"].get("classrooms", 0) for b in rvce), ict["classrooms"])
        # The health centre exists, is protected, and is never in an AUFLS stage block.
        sim = SimulationController(ScenarioRequest(campus=True, campus_aufls_stage1=True))
        health = [a for a in sim.fleet.campus_buildings if a.essential_building]
        self.assertEqual(len(health), 1)
        self.assertTrue(all(d.tier == 0 for d in health[0].devices.values()))
        self.assertFalse(any(health[0] in group for group in sim.fleet.stage_blocks))
        # RVCE is one 11 kV feeder: stage 1 is the whole campus except the health centre, and
        # every RVCE building is the same customer and enrolled.
        feeder = sim.fleet.stage_blocks[0]
        self.assertEqual(set(feeder), set(sim.fleet.campus_buildings) - set(health))
        rvce = [a for a in sim.fleet.campus_buildings if a.campus["use"] not in ("tenant", "shop")]
        self.assertEqual({a.customer_id for a in rvce}, {"rvce"})
        self.assertTrue(all(a.enrolled for a in rvce))

    def test_campus_feeder_trip_gives_scheme_relief(self):
        # Locally the whole RVCE feeder opens; for frequency the stage delivers its 5 % share.
        from simulation import SimulationController
        sim = SimulationController(ScenarioRequest(campus=True, campus_aufls_stage1=True, mode="ufls",
                                                   generation_loss=0.05, grid_inertia_h=3.0, mechanical_gain=0.15))
        while sim.grid.t < 20 and not sim.fleet.ufls_feeder_tripped[0]:
            sim.step(measure_nilm=False)
        self.assertTrue(sim.fleet.ufls_feeder_tripped[0])
        self.assertTrue(all(not b.energized for b in sim.fleet.stage_blocks[0]))
        quota = sim.fleet.cfg.ufls_relief[0] * sim.fleet.baseline_macro_w
        self.assertAlmostEqual(sim.fleet.ufls_relief_w[0], quota, delta=0.02 * quota)
        # Essential circuits of the cut buildings stay on backup.
        self.assertTrue(any(b.on_backup for b in sim.fleet.stage_blocks[0]))

    def test_campus_equipment_backup_areas_and_solar(self):
        from campus import load_campus
        from simulation import SimulationController
        data = load_campus()
        rvce = [b for b in data["buildings"] if b["campus"] and b["institution"] == "RVCE"]
        sim = SimulationController(ScenarioRequest(campus=True))
        # Smart boards are essential and every campus building with essential load has backup.
        for a in sim.fleet.campus_buildings:
            if "smart_board" in a.devices:
                self.assertEqual(a.devices["smart_board"].tier, 0)
            if a.critical_w > 0:
                self.assertGreater(a.backup_wh, 0)
        campus = [b for b in data["buildings"] if b["campus"]]
        # Floor areas used for sharing counts match the documented RVCE totals (NAAC SSR).
        self.assertAlmostEqual(sum(b.get("energy_floor_area_m2", 0) for b in rvce if b["use"] != "hostel"), 67721, delta=5)
        self.assertAlmostEqual(sum(b.get("energy_floor_area_m2", 0) for b in rvce if b["use"] == "hostel"), 38659, delta=5)
        # The 500 kW rooftop PV sits on the eight buildings named in the BESCOM report.
        hosts = [b for b in campus if b.get("solar_kwp")]
        self.assertEqual(len(hosts), 8)
        self.assertAlmostEqual(sum(b["solar_kwp"] for b in hosts), 500, delta=0.5)


class PauseResendTests(unittest.TestCase):
    """Lost pause commands are repeated while their relief is still counted as in flight."""

    def _policy_after_event(self, loss):
        from simulation import SimulationController
        scenario = ScenarioRequest(mode="np_mrd", grid_inertia_h=3, generation_loss=0.05, seed=0,
                                   mechanical_gain=0.15, comm_latency_s=0.25, comm_jitter_s=0.1, comm_loss=loss)
        sim = SimulationController(scenario)
        while sim.grid.t < 20.0:
            sim.step(measure_nilm=False)
        return sim, sim.fleet._policy

    def test_lossy_channel_resends_pauses_within_the_window(self):
        sim, policy = self._policy_after_event(0.4)
        self.assertGreater(sim.fleet.shed_count, 0)
        self.assertGreater(policy.resent_commands, 0)
        # Nothing is still scheduled for re-sending long after the event.
        self.assertTrue(all(until <= sim.grid.t for _, _, until in policy.resend.values()))

    def test_lossless_channel_sends_each_pause_once(self):
        _, policy = self._policy_after_event(0.0)
        self.assertEqual(policy.resent_commands, 0)
