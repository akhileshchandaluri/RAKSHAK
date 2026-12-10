"""Per-building audit of the RVCE twin: every campus building, every frame, every policy and loss size.

    python -B benchmarks/building_audit.py   -> benchmarks/results/building_audit.json and docs/buildings.md

For each policy (none, AUFLS, fixed rule, edge, NP-MRD, hybrid) and generation loss (2-20 %),
it replays the AUFLS preset and checks, for every RVCE building at every frame:
  * amber (paused) only while at least one of its flexible units is paused, green with none;
  * never more units paused than it has; tenants and shops never paused;
  * cut (red) draws nothing, or only its essential circuits when they are on UPS/DG;
  * the Medical Centre is never paused or cut by AUFLS;
  * no-load sites (construction, canopy) draw nothing;
  * a supplied building below half its normal load has units restarting after an outage;
  * the RVCE feeder opens only after frequency reaches AUFLS stage 1;
  * every fixed-rule shed meets one of its triggers, and every edge relay that trips had its
    setting reached.
docs/buildings.md lists each building's equipment, its flexible units, each unit's setting and
what the building does in each scenario.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from replay import PRESETS, build_replay  # noqa: E402
from simulation import ScenarioRequest  # noqa: E402

MODES = [("none", "No protection"), ("ufls", "AUFLS only"), ("rakshak", "Fixed rule"),
         ("edge", "Edge relays"), ("np_mrd", "NP-MRD"), ("hybrid", "Hybrid")]
LOSSES = [0.02, 0.05, 0.10, 0.15, 0.20]
TABLE_LOSSES = [0.05, 0.10, 0.20]


def lowest(frames):
    """Lowest frequency, including dips recorded between frames."""
    return min(min(x["f"], x["m"][1]) if "m" in x else x["f"] for x in frames)


def audit(r, campus, mode):
    """Check one replay; return issues and per-building results."""
    ids = r["campus_ids"]
    kidx = {cid: k for k, cid in enumerate(ids)}
    camp = {b["i"]: b for b in r["buildings"] if "campus_id" in b}
    frames, dt, rules = r["frames"], r["frame_dt"], r["rules"]
    stage1 = r["aufls_stages_hz"][0]
    nadir = lowest(frames)
    issues = []
    per = {cid: {"paused_max": 0, "paused_s": 0.0, "cut_s": 0.0} for cid in ids}
    if mode == "rakshak":
        for d in r["decisions"]:
            if d["kind"] == "shed" and not (d["f"] <= rules["rule_hz"] + 1e-6 or (d["rocof"] <= rules["rule_rocof"] and d["f"] < rules["reconnect_hz"])):
                issues.append(f"rule shed at {d['f']} Hz, RoCoF {d['rocof']}: neither trigger met")
    state, paused, restarting = {}, {}, {}
    for fi, f in enumerate(frames):
        for i, c in f["c"]:
            state[i] = c
        for k, n, *rest in f.get("q", []):
            paused[k] = n
            restarting[k] = rest[0] if rest else 0
        for i, b in camp.items():
            cid = b["campus_id"]
            k = kidx[cid]
            s, n, kw = state.get(i, 0), paused.get(k, 0), f["k"][k]
            cb, p, where = campus[cid], per[cid], f"t={f['t']} {campus[cid]['name'] or cid}"
            if b.get("no_load"):
                if kw > 0:
                    issues.append(f"{where}: no-load site draws {kw} kW")
                continue
            if s == 1 and n == 0:
                issues.append(f"{where}: amber but no unit paused")
            if s == 0 and n > 0:
                issues.append(f"{where}: green with {n} units paused")
            if n > len(b["units"]):
                issues.append(f"{where}: {n} paused of {len(b['units'])} units")
            if s in (2, 3) and abs(kw - (b["essential_kw"] if s == 3 else 0)) > 0.02:
                issues.append(f"{where}: cut but draws {kw} kW")
            if s == 2 and b["essential_kw"] > 0 and not f.get("x"):
                issues.append(f"{where}: cut with essential circuits not on UPS/DG")
            if b.get("essential_building") and s in (1, 2):
                issues.append(f"{where}: Medical Centre in state {s}")
            if cb["use"] in ("tenant", "shop") and n:
                issues.append(f"{where}: non-enrolled customer paused")
            if s == 0 and fi and kw < 0.5 * frames[0]["k"][k] - 0.05 and not restarting.get(k):
                issues.append(f"{where}: supplied at {kw} of {frames[0]['k'][k]} kW with nothing restarting")
            if n:
                p["paused_max"] = max(p["paused_max"], n)
                p["paused_s"] += dt
                trips = [u["trip_hz"] for u in b["units"] if "trip_hz" in u]
                if mode == "edge" and trips and nadir > max(trips) + 0.0151:   # 0.015 Hz: local measurement offset
                    issues.append(f"{where}: edge unit paused though frequency never reached its setting")
            if s in (2, 3):
                p["cut_s"] += dt
    first_cut = next((f for f in frames if any(c in (2, 3) for _, c in f["c"])), None)
    if first_cut and not first_cut.get("x") and nadir > stage1 + 1e-6:
        issues.append(f"a feeder opened although frequency never reached {stage1} Hz")
    return issues, per


def main():
    data = json.loads((ROOT / "data" / "rvce" / "campus.json").read_text())
    campus = {b["id"]: b for b in data["buildings"] if b["campus"]}
    results, units, rules, edge_band = [], {}, {}, []
    for mode, _ in MODES:
        for loss in LOSSES:
            r = build_replay(ScenarioRequest.model_validate(dict(PRESETS["aufls"], mode=mode, generation_loss=loss)))
            issues, per = audit(r, campus, mode)
            frames = r["frames"]
            results.append({"mode": mode, "loss": loss, "f_min": lowest(frames), "f_end": frames[-1]["f"],
                            "blackout": any(x.get("x") for x in frames), "issues": issues, "buildings": per})
            if (mode, loss) in (("edge", 0.05), ("hybrid", 0.10)):
                units[mode] = {b["campus_id"]: b.get("units", []) for b in r["buildings"] if "campus_id" in b}
            if mode == "hybrid":
                rules.update(r["rules"], aufls_stage1_hz=r["aufls_stages_hz"][0])
            if mode == "edge":
                edge_band = r["rules"]["edge_band_hz"]
            print(f"{mode:8} {loss:.2f}  f_min {results[-1]['f_min']:.3f}  "
                  f"paused {sum(1 for p in per.values() if p['paused_max']):2}  cut {sum(1 for p in per.values() if p['cut_s']):2}  "
                  f"issues {len(issues)}", flush=True)
            for i in issues[:5]:
                print("    ", i)
    out = ROOT / "benchmarks" / "results" / "building_audit.json"
    rules["edge_band_hz"] = edge_band
    out.write_text(json.dumps({"rules": rules, "runs": results}, indent=1))
    (ROOT / "docs" / "buildings.md").write_text(table(campus, results, units, rules))
    bad = sum(len(x["issues"]) for x in results)
    print(f"{len(results)} runs, {len(campus)} buildings, {bad} issues -> {out.relative_to(ROOT)}, docs/buildings.md")
    return 1 if bad else 0


def table(campus, results, units, rules):
    by = {(x["mode"], x["loss"]): x for x in results}
    kinds = {"ac": ("split_ac", "ACs"), "heater": ("geyser", "geysers")}

    def cell(mode, loss, cid):
        x = by[(mode, loss)]
        p = x["buildings"][cid]
        if p["cut_s"]:
            return "blackout" if x["blackout"] else f"cut {p['cut_s']:.0f} s"
        return f"{p['paused_max']} paused" if p["paused_max"] else "on"

    lines = [
        "# RVCE buildings: equipment, settings and behaviour",
        "",
        "Generated by `python -B benchmarks/building_audit.py` from `data/rvce/campus.json` and the AUFLS preset "
        "(6-minute run, loss at t = 5 s). Do not edit by hand.",
        "",
        f"- **Fixed rule:** acts at {rules['rule_hz']} Hz, or RoCoF ≤ {rules['rule_rocof']} Hz/s below {rules['reconnect_hz']} Hz.",
        f"- **Edge relays:** each unit trips at its own setting in {rules['edge_band_hz'][0]}–{rules['edge_band_hz'][1]} Hz "
        f"(fixed per device) and reconnects after frequency holds above {rules['reconnect_hz']} Hz.",
        f"- **NP-MRD:** pauses the fewest units that keep the predicted lowest frequency at or above {rules['npmrd_floor_hz']} Hz.",
        "- **Hybrid:** units are pre-armed with a RoCoF value before the event (shown for the 10 % run); NP-MRD acts as well.",
        f"- **AUFLS:** stage 1 ({rules['aufls_stage1_hz']} Hz) opens RVCE's 11 kV feeder; essential circuits stay on UPS/DG; "
        "the Medical Centre is on a protected supply.",
        "",
        "**Flexible units** are the ACs or geysers running at a typical moment (installed count × usage factor, at least one). "
        "Only running units can be paused. Scenario cells: the most units paused at once, seconds off grid, or `on` "
        "(never interrupted).",
        "",
    ]
    head = ["Building", "Use", "Running kW", "Essential kW", "Flexible units", "Edge settings (Hz)", "Hybrid armed"]
    head += [f"{label} {round(loss * 100)} %" for _, label in MODES for loss in TABLE_LOSSES]
    lines += ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for b in sorted(campus.values(), key=lambda b: (b["institution"] != "RVCE", b["use"], b["name"] or "~", b["id"])):
        cid = b["id"]
        name = (b["name"] or f"Unnamed ({b['id']})") + ("" if b["institution"] == "RVCE" else " (RV University)")
        if not b.get("inventory"):
            lines.append(f"| {name} | {b['use']} | 0 | 0 | no load | – | – | " + " | ".join("–" for _ in MODES for _ in TABLE_LOSSES) + " |")
            continue
        eu, hu = units["edge"].get(cid, []), units["hybrid"].get(cid, [])
        installed = {i["key"]: i["count"] for i in b["inventory"] if i["flexible"]}
        if b.get("essential_building"):
            flex = "none (protected)"
        elif b["use"] in ("tenant", "shop"):
            flex = "none (not enrolled)"
        elif eu:
            key, label = kinds.get(eu[0]["type"], (eu[0]["type"], eu[0]["type"]))
            flex = f"{len(eu)} of {installed.get(key, '?')} {label}"
        else:
            flex = "none"
        trips = sorted(u["trip_hz"] for u in eu if "trip_hz" in u)
        trip = "–" if not trips else f"{trips[0]:.2f}" if len(trips) == 1 else f"{trips[0]:.2f}–{trips[-1]:.2f}"
        armed = sum(1 for u in hu if u.get("armed_rocof") is not None)
        row = [name, b["use"], f"{b['average_kw']:.1f}", f"{b.get('essential_average_kw', 0):.1f}", flex, trip,
               f"{armed} of {len(hu)}" if hu else "–"]
        row += [cell(m, loss, cid) for m, _ in MODES for loss in TABLE_LOSSES]
        lines.append("| " + " | ".join(row) + " |")
    lines += ["", "## Runs", "", "| Policy | Loss | Lowest f (Hz) | f at end (Hz) | Buildings paused | Buildings cut | Blackout | Check failures |",
              "|---|---|---|---|---|---|---|---|"]
    label = dict(MODES)
    for x in results:
        per = x["buildings"].values()
        lines.append(f"| {label[x['mode']]} | {round(x['loss'] * 100)} % | {x['f_min']:.3f} | {x['f_end']:.3f} | "
                     f"{sum(1 for p in per if p['paused_max'])} | {sum(1 for p in per if p['cut_s'])} | "
                     f"{'yes' if x['blackout'] else 'no'} | {len(x['issues'])} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
