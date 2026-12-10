"""Scenario-level checks of what the twin shows: protection, blackout, restoration, recovery.

These guard the behaviours an audience sees in the demo:
  * no protection: nothing is disconnected (no relay acts) while frequency sits below the
    AUFLS setting; generators ride through down to 47.5 Hz (CEA connectivity standards);
  * a loss large enough to reach 47.5 Hz collapses the grid: blackout, only backed-up
    essential circuits stay on;
  * AUFLS trips the RVCE feeder, keeps it out until reserves arrive, then the operator
    recloses it without a re-trip or an over-frequency excursion;
  * every policy recovers to the normal band after reserves arrive;
  * appliances waiting out their restart lockout after an outage are not shown as paused.
"""

import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from replay import PRESETS, build_replay  # noqa: E402
from simulation import ScenarioRequest  # noqa: E402

_cache = {}


def replay(name, **override):
    key = (name, tuple(sorted(override.items())))
    if key not in _cache:
        _cache[key] = build_replay(ScenarioRequest.model_validate(dict(PRESETS[name], **override)))
    return _cache[key]


def campus_states(r):
    """Per-frame counts of campus building states (0 supplied, 1 paused, 2 dark, 3 on backup)."""
    camp = {b["i"] for b in r["buildings"] if "campus_id" in b and not b.get("no_load")}
    state, out = {}, []
    for f in r["frames"]:
        for i, c in f["c"]:
            state[i] = c
        out.append((f["t"], f["f"], Counter(state.get(i, 0) for i in camp)))
    return out


class ScenarioTests(unittest.TestCase):
    def test_no_protection_keeps_everyone_connected_below_threshold(self):
        r = replay("none")
        self.assertLess(r["nadir"], 49.4)                       # below the AUFLS setting
        self.assertEqual(r["metrics"]["ufls_stages_tripped"], 0)
        self.assertEqual(r["metrics"]["customers_interrupted"], 0)
        self.assertFalse(any(f.get("x") for f in r["frames"]))   # no collapse at 5 %
        for _, _, c in campus_states(r):
            self.assertEqual(c[2] + c[3], 0)                     # nothing disconnected
        self.assertTrue(49.9 <= r["frames"][-1]["f"] <= 50.05)   # recovers once reserves arrive

    def test_large_loss_without_protection_is_a_blackout(self):
        r = replay("none", generation_loss=0.18)
        collapsed = [f for f in r["frames"] if f.get("x")]
        self.assertTrue(collapsed)
        self.assertAlmostEqual(min(f["f"] for f in r["frames"]), 47.5, places=3)
        t, _, c = campus_states(r)[-1]
        self.assertEqual(c[0] + c[1], 0)                         # no campus building on grid supply
        self.assertGreater(c[3], 0)                              # essentials on UPS / generators

    def test_aufls_trips_campus_then_recloses_without_retrip(self):
        r = replay("aufls")
        trips = [e for e in r["events"] if e["action"] == "feeder_trip"]
        restores = [e for e in r["events"] if e["action"] == "feeder_restore"]
        self.assertEqual(len(trips), 1)                          # no re-trip after reclosing
        self.assertEqual(len(restores), 1)
        self.assertGreaterEqual(restores[0]["time"], r["scenario"]["t_recover"])   # only after reserves arrive
        series = campus_states(r)
        during = [c for t, _, c in series if trips[0]["time"] + 1 < t < restores[0]["time"]]
        self.assertTrue(all(c[0] == 1 and c[2] == 0 for c in during))   # only the Medical Centre on grid
        after = [c for t, _, c in series if t > restores[0]["time"] + 1]
        self.assertTrue(all(c[2] + c[3] == 0 for c in after))   # whole campus back
        self.assertLessEqual(max(f["f"] for f in r["frames"]), 50.1)
        self.assertTrue(49.9 <= r["frames"][-1]["f"] <= 50.05)

    def test_campus_restart_after_reclosing_is_not_a_new_disturbance(self):
        # RVCE's air conditioners restart 3-5 min after reclosing (compressor lockout). At grid scale
        # one campus is negligible, so once the feeder is back frequency stays in the normal band.
        r = replay("aufls")
        reclosed = next(e["time"] for e in r["events"] if e["action"] == "feeder_restore")
        after = [f["f"] for f in r["frames"] if f["t"] > reclosed + 5]
        self.assertTrue(after)
        self.assertGreaterEqual(min(after), 49.9)
        self.assertLessEqual(max(after), 50.05)

    def test_every_policy_recovers_without_large_overshoot(self):
        for name in ("npmrd", "hybrid", "threshold", "hybrid_comms"):
            with self.subTest(name=name):
                r = replay(name)
                self.assertEqual(r["metrics"]["ufls_stages_tripped"], 0)
                self.assertLessEqual(max(f["f"] for f in r["frames"]), 50.5)
                self.assertTrue(49.9 <= r["frames"][-1]["f"] <= 50.05)

    def test_rakshak_pauses_appliances_but_keeps_campus_on_grid(self):
        r = replay("npmrd")
        series = campus_states(r)
        self.assertTrue(any(c[1] > 0 for _, _, c in series))     # appliances paused in campus buildings
        self.assertTrue(all(c[2] + c[3] == 0 for _, _, c in series))   # no campus building off grid

    def test_restart_lockout_is_not_shown_as_paused(self):
        # Under AUFLS only, no policy pauses anything: after reclosing, ACs still in their
        # restart lockout must count as supplied, not paused.
        series = campus_states(replay("aufls"))
        self.assertTrue(all(c[1] == 0 for _, _, c in series))


if __name__ == "__main__":
    unittest.main()
