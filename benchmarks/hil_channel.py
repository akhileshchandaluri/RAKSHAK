"""E7  Communication conditions of a hardware-in-the-loop air-conditioner testbed.

Oyefeso, Geller, Granitsas, Callaway and Mathieu ("A hardware-in-the-loop experimental
testbed using air conditioners for grid balancing," arXiv:2411.11893, 2024) ran their
aggregator against 20 physical and 523 virtual air conditioners under a "nominal"
channel (no delay, no loss) and an "extreme" channel: command delays normally
distributed with mean 18 s and standard deviation 3 s, and packet loss uniformly
distributed between 5 % and 10 %. They found communication to be the factor with the
largest effect on tracking and named delay-aware control as future work.

This experiment replays both channels on the frequency-containment task. The command
channel of ``policies/comms.py`` draws delay = latency + U(0, jitter); the extreme
channel uses the uniform distribution with the same mean and standard deviation
(latency 18 - 3*sqrt(3) s, jitter 6*sqrt(3) s) and a per-seed loss rate drawn from
U(5 %, 10 %). The contingency occurs at t = 40 s instead of 5 s, for every policy, so
that pre-event arming messages of the hybrid can arrive as they would in steady
operation; the reserve recovery is shifted with it.

    python -B benchmarks/hil_channel.py --workers 4
"""

import argparse
import csv
import json
import math
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from simulation import DURATION, ScenarioRequest, SimulationController   # noqa: E402

GAIN = 0.15
T_TRIP = 40.0
EXTREME = (18.0 - 3.0 * math.sqrt(3.0), 6.0 * math.sqrt(3.0))
METRICS = ("nadir", "ufls_stages_tripped", "customers_interrupted", "households_curtailed",
           "households_disconnected", "total_unserved_wh", "comfort_violation_degmin", "shed_count")
OUT = ROOT / "benchmarks" / "results" / "hil_channel"


def run(job):
    policy, H, loss, seed, channel = job
    fields = dict(ScenarioRequest().model_dump(), mode=policy, grid_inertia_h=H, generation_loss=loss,
                  seed=seed, mechanical_gain=GAIN, participation=1.0, t_recover=T_TRIP + 40.0)
    if channel == "extreme":
        rate = float(np.random.default_rng(10_000 + seed).uniform(0.05, 0.10))
        fields.update(comm_latency_s=EXTREME[0], comm_jitter_s=EXTREME[1], comm_loss=rate)
    scenario = ScenarioRequest.model_construct(**fields)
    sim = SimulationController(scenario, None)
    sim.grid.t_trip = T_TRIP
    started = time.time()
    while sim.grid.t < DURATION:
        sim.step(measure_nilm=False)
    metrics = sim.snapshot()["metrics"]
    row = {"policy": policy, "H": H, "loss": loss, "seed": seed, "channel": channel,
           "comm_loss": fields.get("comm_loss", 0.0), "runtime_s": round(time.time() - started, 2)}
    row.update({k: metrics.get(k) for k in METRICS})
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--seeds", type=int, default=10)
    args = parser.parse_args()
    jobs = []
    for loss in (0.035, 0.05):
        for seed in range(args.seeds):
            for policy in ("ufls", "rakshak", "edge"):
                jobs.append((policy, 3.0, loss, seed, "local"))
            for policy in ("np_mrd", "hybrid"):
                for channel in ("nominal", "extreme"):
                    jobs.append((policy, 3.0, loss, seed, channel))
    OUT.mkdir(parents=True, exist_ok=True)
    with Pool(args.workers) as pool:
        rows = pool.map(run, jobs)
    with open(OUT / "E7.csv", "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = {"extreme_latency_s": EXTREME[0], "extreme_jitter_s": EXTREME[1], "t_trip_s": T_TRIP, "groups": []}
    for loss in (0.035, 0.05):
        for policy, channel in (("ufls", "local"), ("rakshak", "local"), ("edge", "local"),
                                ("np_mrd", "nominal"), ("np_mrd", "extreme"), ("hybrid", "nominal"), ("hybrid", "extreme")):
            sel = [r for r in rows if r["loss"] == loss and r["policy"] == policy and r["channel"] == channel]
            summary["groups"].append({"loss": loss, "policy": policy, "channel": channel, "runs": len(sel),
                                      **{k: round(float(np.mean([r[k] for r in sel])), 4) for k in METRICS}})
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
