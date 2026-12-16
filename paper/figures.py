"""Generate paper figures and results.tex (LaTeX macros) from experiment outputs.

    python -B paper/figures.py

Inputs (each optional except E1-E5):
    benchmarks/results/paper/summary.json         E1-E5 (paper_experiments.py)
    benchmarks/results/calibration.json           leave-one-event-out calibration
    benchmarks/results/network/                   E6 (network_validation.py)
    benchmarks/results/hil_channel/               E7 (hil_channel.py)

Every number quoted in main.tex comes from a macro written here, so the text cannot
drift from the data. Figures use two accent colours for the proposed methods and greys
for the baselines; identity is also carried by line style, markers and direct labels.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

import matplotlib
import matplotlib.text
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from config import GridConfig
from field_check import EVENTS
from nadir_predictor import SFRObserver
from simulation import ScenarioRequest, run_scenario

OUT = Path(__file__).resolve().parent / "figures"
RES = ROOT / "benchmarks" / "results"

POLICY = {"ufls": "AUFLS only", "adaptive_ufls": "Adaptive AUFLS", "rakshak": "Threshold heuristic",
          "edge": "Edge relays", "np_mrd": "NP-MRD", "hybrid": "Hybrid (pre-armed)"}
SHORT = {"ufls": "AUFLS", "adaptive_ufls": "Adaptive", "rakshak": "Heuristic", "edge": "Edge", "np_mrd": "NP-MRD",
         "hybrid": "Hybrid"}
INK, INK2 = "#1f1f1f", "#5c5c5c"
BLUE, ORANGE = "#257de0", "#e0621b"
COLORS = {"ufls": "#3d3d3d", "adaptive_ufls": "#6e6e6e", "rakshak": "#8a8a8a", "edge": "#b9b9b9",
          "np_mrd": BLUE, "hybrid": ORANGE}
STYLE = {"ufls": "-", "adaptive_ufls": (0, (5, 1.5)), "rakshak": "-.", "edge": ":", "np_mrd": "-", "hybrid": "--"}
HATCH = {"ufls": "", "adaptive_ufls": "xxxx", "rakshak": "////", "edge": "....", "np_mrd": "", "hybrid": ""}

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["DejaVu Serif"], "font.size": 7.5,
    "axes.linewidth": 0.5, "axes.edgecolor": INK2, "axes.labelcolor": INK, "axes.titlesize": 7.5,
    "axes.titleweight": "normal", "axes.titlelocation": "left", "axes.spines.top": False, "axes.spines.right": False,
    "xtick.color": INK2, "ytick.color": INK2, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
    "xtick.major.size": 2.5, "ytick.major.size": 2.5, "lines.linewidth": 1.1,
    "axes.grid": True, "grid.linewidth": 0.3, "grid.color": "#d9d9d9", "legend.frameon": False,
    "legend.fontsize": 6.5, "figure.dpi": 220, "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
    "pdf.fonttype": 42,
})
COL = 3.45  # IEEE single-column width (in)
PLAIN_MODE = False  # set by --plain


WORDS = {"0": "Zero", "1": "One", "2": "Two", "3": "Three", "4": "Four", "5": "Five", "6": "Six",
         "7": "Seven", "8": "Eight", "9": "Nine"}


def macro(name, value):
    name = "".join(WORDS.get(c, c) for c in name)   # TeX control words take letters only
    return f"\\newcommand{{\\{name}}}{{{value}}}\n"


def save(fig, name):
    fig.savefig(OUT / f"{name}.pdf")
    fig.savefig(OUT / f"{name}.png", dpi=300)
    plt.close(fig)


def stage_lines(ax, x_right, stages=(49.4,), label=True):
    for k, y in enumerate(stages):
        ax.axhline(y, color=INK2, lw=0.6, ls=(0, (4, 2)))
        if label:
            ax.text(x_right, y - 0.012, f"AUFLS stage {k + 1} ({y:.1f} Hz)", ha="right", va="top",
                    color=INK2, fontsize=6)


# ---------------------------------------------------------------- method figures
def observer_at_event(H, gain, deficit):
    cfg = GridConfig(H=H, mechanical_gain=gain)
    obs = SFRObserver(cfg)
    obs.set_equilibrium(cfg.f0)
    obs.update(0.0, cfg.f0, 0.0)
    obs.p_net_history = [(0.0, deficit)]
    return cfg, obs


def fig_predict(gain):
    """Predicted trajectories for no relief, the minimum relief and twice the minimum."""
    H, deficit, delay = 3.0, 0.05, 0.5
    cfg, obs = observer_at_event(H, gain, deficit)
    target = 49.40 + 0.05
    relief, base, reached = obs.minimum_relief(target, 0.2, delay_s=delay)
    t = np.arange(0, 20.0001, 0.05)
    fig, ax = plt.subplots(figsize=(COL, 1.95))
    cases = [(0.0, "no relief", INK2, "-"), (relief, f"minimum relief $R^*$ = {relief * 100:.2f} %", BLUE, "-"),
             (2 * relief, f"$2R^*$ (over-relief)", ORANGE, "--")]
    for r, label, color, ls in cases:
        path = obs.trajectory_series(deficit, extra=-r, delay_s=delay, horizon_s=20.0, step_s=0.05)
        ax.plot(t[:len(path)], path, color=color, ls=ls, label=label)
    ax.axhline(target, color=BLUE, lw=0.5, ls=":")
    ax.text(19.6, target + 0.006, "target 49.45 Hz (stage 1 + margin $m$)", ha="right", va="bottom", color=INK2, fontsize=6)
    stage_lines(ax, 19.6)
    ax.axvline(delay, color="#bdbdbd", lw=0.5)
    ax.text(delay + 0.15, 49.98, "relief\napplied", va="top", fontsize=6, color=INK2)
    ax.set_xlim(0, 20); ax.set_ylim(49.02, 50.03)
    ax.set_xlabel("time after the contingency (s)"); ax.set_ylabel("predicted frequency (Hz)")
    if PLAIN_MODE:
        ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, fontsize=6)
    else:
        ax.legend(loc="upper right", bbox_to_anchor=(1.0, 0.86))
    save(fig, "predict")
    return {"PredRelief": f"{relief * 100:.2f}", "PredBase": f"{base:.3f}", "PredReached": f"{reached:.3f}"}


def fig_ladder(gain):
    """Minimum relief and trigger RoCoF for each rung of the pre-arming ladder."""
    H = 3.0
    levels = np.round(np.arange(0.01, 0.301, 0.01), 2)
    relief, rocof, feasible = [], [], []
    for level in levels:
        cfg, obs = observer_at_event(H, gain, float(level))
        r, _, reached = obs.minimum_relief(49.45, 0.4, delay_s=0.25)
        traj = obs.trajectory(float(level), 0.25)
        relief.append(r)
        feasible.append(reached >= 49.45 - 1e-3)
        rocof.append((traj[4] - traj[0]) / 0.2)
    trigger = [0.0] + rocof[:-1]
    feasible = np.array(feasible)
    last = levels[feasible][-1]
    fig, axes = plt.subplots(1, 2, figsize=(COL, 1.55))
    ax = axes[0]
    ax.step(levels[feasible] * 100, np.array(relief)[feasible] * 100, where="post", color=BLUE)
    ax.plot(levels * 100, levels * 100, color="#bdbdbd", lw=0.6, ls=":")
    ax.text(10, 17, "relief = loss", fontsize=5.5, color=INK2, ha="center", rotation=33)
    ax.set_ylim(0, 31)
    ax.set_xlabel("contingency $P_k$ (% of load)"); ax.set_ylabel("armed relief (% of load)")
    ax.set_title("(a) nested relief sets")
    ax = axes[1]
    ax.step(levels * 100, trigger, where="post", color=ORANGE)
    ax.set_xlabel("contingency $P_k$ (% of load)"); ax.set_ylabel("trigger RoCoF (Hz/s)")
    ax.set_title("(b) local trigger setting")
    for ax in axes:
        ax.axvspan(last * 100 + 0.5, 30.5, color="#ededed", lw=0, zorder=0)
        ax.set_xlim(0.5, 30.5)
    axes[0].text(last * 100 + 1.2, 2, "not containable\nafter 0.25 s", fontsize=5.2, color=INK2, va="bottom")
    fig.tight_layout(w_pad=1.2)
    save(fig, "ladder")
    first = next(i for i, r in enumerate(relief) if r > 0)
    return {"LadderFirstLevel": f"{levels[first] * 100:.0f}", "LadderMaxFeasible": f"{last * 100:.0f}",
            "LadderReliefMax": f"{relief[int(np.nonzero(feasible)[0][-1])] * 100:.1f}",
            "LadderRocofFive": f"{rocof[4]:.2f}"}


def fig_calibration(calibration, gain):
    """Replay of the two Indian events with the calibrated and the textbook gain."""
    fig, axes = plt.subplots(1, 2, figsize=(COL, 1.75), sharey=True)
    base_mw, H = 200_000, 4.0
    for ax, event, tag in zip(axes, EVENTS, ("(a)", "(b)")):
        for km, color, ls, label in ((0.95, INK2, "--", "textbook $K_m$ = 0.95"),
                                     (gain, BLUE, "-", f"calibrated $K_m$ = {gain:g}")):
            r = run_scenario(ScenarioRequest(mode="ufls", generation_loss=event["loss_mw"] / base_mw,
                                             grid_inertia_h=H, mechanical_gain=km),
                             duration=40, initial_frequency_hz=event["initial_hz"])
            t, f = np.array(r["trace"]["time"]), np.array(r["trace"]["frequency"])
            keep = (t >= 4) & (t <= 40)
            ax.plot(t[keep] - 5, f[keep], color=color, ls=ls, label=label)
        ax.axhline(event["nadir_hz"], color=ORANGE, lw=0.6, ls=":")
        ax.text(14.5, event["nadir_hz"] - 0.012, f"reported nadir {event['nadir_hz']:.2f} Hz", ha="right",
                va="top", fontsize=5.5, color=INK2)
        place, date = event["name"].split(" · ")
        ax.set_title(f"{tag} {place}, {date}\n{event['loss_mw']:,} MW lost", fontsize=6.5)
        ax.set_xlabel("time after event (s)")
        ax.set_xlim(-1, 15); ax.set_ylim(49.28, 50.08)
    axes[0].set_ylabel("frequency (Hz)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.tight_layout(w_pad=0.8, rect=(0, 0.07, 1, 1))
    fig.legend(handles, labels, loc="lower center", ncol=2, fontsize=6, bbox_to_anchor=(0.5, -0.02))
    save(fig, "calibration")


# ---------------------------------------------------------------- results figures
def fig_trajectories(gain):
    fig, ax = plt.subplots(figsize=(COL, 2.15))
    nadirs = {}
    for policy in ("ufls", "rakshak", "np_mrd", "hybrid"):
        r = run_scenario(ScenarioRequest(mode=policy, grid_inertia_h=3, generation_loss=0.05, seed=0,
                                         mechanical_gain=gain))
        t, f = np.array(r["trace"]["time"]), np.array(r["trace"]["frequency"])
        keep = t <= 75
        ax.plot(t[keep], f[keep], color=COLORS[policy], ls=STYLE[policy], label=POLICY[policy])
        nadirs[policy] = r["nadir"]
    stage_lines(ax, 74, (49.4, 49.2))
    ax.axhspan(49.90, 50.05, color="#eeeeee", lw=0, zorder=0)
    ax.text(74, 50.06, "IEGC band", ha="right", va="bottom", fontsize=6, color=INK2)
    ax.set_xlabel("time (s)"); ax.set_ylabel("frequency (Hz)")
    ax.set_xlim(0, 75); ax.set_ylim(49.12, 50.28)
    ax.legend(ncol=2, loc="lower center", bbox_to_anchor=(0.5, 1.0), columnspacing=1.4, handlelength=2.4)
    save(fig, "trajectories")
    return nadirs


def fig_customers(summary):
    rows = [r for r in summary["E1_means"] if r["enrollment"] == 1.0]
    cases = sorted({(r["H"], r["loss"]) for r in rows}, key=lambda k: (-k[0], k[1]))
    policies = list(POLICY)
    fig, ax = plt.subplots(figsize=(COL * 2.05, 1.95))
    width = 0.82 / len(policies)
    for j, p in enumerate(policies):
        vals = [next((r["customers_interrupted"] for r in rows if (r["H"], r["loss"]) == c and r["policy"] == p), 0)
                for c in cases]
        ax.bar(np.arange(len(cases)) + (j - (len(policies) - 1) / 2) * width, vals, width * 0.86,
               color=COLORS[p], hatch=HATCH[p], edgecolor="white", linewidth=0.3, label=POLICY[p])
    ax.set_xticks(range(len(cases)), [f"$H$ = {h:g} s\n{l * 100:g} % loss" for h, l in cases], fontsize=6.3)
    ax.set_ylabel("customers interrupted")
    ax.grid(axis="x", visible=False)
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0), columnspacing=1.2, handlelength=1.6)
    save(fig, "customers")


def fig_comm(summary):
    rows = summary["E2_means"]
    losses = sorted({r["comm_loss"] for r in rows})
    fig, axes = plt.subplots(1, 2, figsize=(COL * 2.05, 1.95))
    markers = ["o", "s", "^"]
    for metric, ax, label, tag in (("customers_interrupted", axes[0], "customers interrupted", "(a)"),
                                   ("ufls_stages_tripped", axes[1], "AUFLS stages operated", "(b)")):
        for p in ("np_mrd", "hybrid"):
            for k, loss in enumerate(losses):
                pts = sorted((r["comm_latency_s"], r[metric]) for r in rows if r["policy"] == p and r["comm_loss"] == loss)
                ax.plot(*zip(*pts), STYLE[p], color=COLORS[p], marker=markers[k], ms=3, mfc="white", mew=0.7,
                        alpha=1 - 0.22 * k, label=f"{SHORT[p]}, {loss * 100:g} % packet loss")
        ax.set_xlabel("one-way command latency (s)"); ax.set_ylabel(label)
        ax.set_title(f"{tag} {label}")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, ncol=3, fontsize=5.8, loc="lower center", bbox_to_anchor=(0.5, 0.0))
    fig.tight_layout(w_pad=1.5, rect=(0, 0.15, 1, 1))
    save(fig, "communication")


def fig_margin(summary):
    rows = sorted(summary["E3_means"], key=lambda r: r["margin_hz"])
    m = [r["margin_hz"] for r in rows]
    fig, axes = plt.subplots(1, 2, figsize=(COL, 1.5))
    axes[0].plot(m, [r["customers_interrupted"] for r in rows], "o-", ms=3, color=BLUE)
    axes[0].set_ylabel("customers interrupted"); axes[0].set_title("(a) cost")
    axes[1].plot(m, [r["nadir"] for r in rows], "s-", ms=3, color=INK2)
    axes[1].axhline(49.4, color=INK2, lw=0.5, ls=(0, (4, 2)))
    axes[1].set_ylabel("nadir (Hz)"); axes[1].set_title("(b) security")
    for ax in axes:
        ax.set_xlabel("margin $m$ above 49.40 Hz (Hz)")
    fig.tight_layout(w_pad=1.2)
    save(fig, "margin")


def fig_hil(hil):
    """E7: nominal vs extreme channel of the HIL testbed."""
    groups = hil["groups"]
    order = [("ufls", "local"), ("rakshak", "local"), ("edge", "local"), ("np_mrd", "nominal"),
             ("np_mrd", "extreme"), ("hybrid", "nominal"), ("hybrid", "extreme")]
    labels = ["AUFLS", "Heuristic", "Edge", "NP-MRD\nnominal", "NP-MRD\nextreme", "Hybrid\nnominal", "Hybrid\nextreme"]
    fig, axes = plt.subplots(1, 2, figsize=(COL * 2.05, 1.7))
    x = np.arange(len(order))
    for ax, metric, ylabel, title, tag in ((axes[0], "customers_interrupted", "customers", "customers interrupted", "(a)"),
                                           (axes[1], "households_disconnected", "households",
                                            "households disconnected by AUFLS", "(b)")):
        for k, loss in enumerate((0.035, 0.05)):
            vals = [next(g[metric] for g in groups if g["loss"] == loss and (g["policy"], g["channel"]) == o)
                    for o in order]
            colors = [COLORS[p] for p, _ in order]
            ax.bar(x + (k - 0.5) * 0.4, vals, 0.36, color=colors, alpha=0.55 if k == 0 else 1.0,
                   hatch=["////" if c == "extreme" else "" for _, c in order], edgecolor="white", linewidth=0.3)
        ax.set_xticks(x, labels, fontsize=5.0 if PLAIN_MODE else 5.8)
        ax.set_ylabel(ylabel); ax.set_title(f"{tag} {title}")
        ax.grid(axis="x", visible=False)
    from matplotlib.patches import Patch
    axes[0].legend(handles=[Patch(color="#9a9a9a", alpha=0.55, label="3.5 % loss"), Patch(color="#3d3d3d", label="5 % loss"),
                            Patch(facecolor="white", edgecolor=INK2, hatch="////", label="extreme channel")],
                   loc="upper left", fontsize=5.8)
    fig.tight_layout(w_pad=1.5)
    save(fig, "hil_channel")


def fig_network(traces, rows):
    """E6: COI frequency for the focus case and calibration of the predictor."""
    fig, axes = plt.subplots(1, 2, figsize=(COL * 2.05, 2.05), gridspec_kw={"width_ratios": [1.35, 1]})
    ax = axes[0]
    spec = [("none", "no action, no protection", "#b0b0b0", "-", -0.02),
            ("aufls", "AUFLS only", COLORS["ufls"], "-", 0.03),
            ("np_mrd_first_published", "NP-MRD, first design", "#9cc3ef", (0, (1.2, 1.2)), 0.03),
            ("np_mrd_trajectory", "NP-MRD", BLUE, "-", 0.012),
            ("hybrid_trajectory", "Hybrid", ORANGE, "--", 0.03)]
    for key, label, color, ls, dy in spec:
        if key not in traces:
            continue
        tr = np.array(traces[key])
        ax.plot(tr[:, 0] - 1.0, tr[:, 1], color=color, ls=ls)
        if label:
            end = tr[tr[:, 0] <= 29.0][-1, 1]
            ax.text(28.6, end + dy, label, ha="right", va="bottom" if dy >= 0 else "top", fontsize=6, color=INK)
    stage_lines(ax, 28.6, label=False)
    ax.text(9.0, 49.4 - 0.015, "AUFLS stage 1, 49.4 Hz", va="top", fontsize=5.8, color=INK2)
    ax.set_xlim(-0.5, 29); ax.set_ylim(48.98, 50.9)
    ax.set_xlabel("time after the contingency (s)"); ax.set_ylabel("COI frequency (Hz)")
    ax.set_title("(a) IEEE 39-bus, $H$ = 3 s, 5 % loss at bus 16")
    ax = axes[1]
    sizes = sorted({r["size"] for r in rows})
    for key, label, color, marker in (("predicted_nadir", "nadir-fitted", INK2, "o"),
                                      ("predicted_nadir_traj", "trajectory-fitted", BLUE, "s")):
        sel = [r for r in rows if r["policy"] == "none"]
        ax.scatter([r["coi_nadir"] for r in sel], [r[key] for r in sel], s=9, marker=marker,
                   facecolor="white", edgecolor=color, linewidth=0.7, label=label)
    lo = min(r["coi_nadir"] for r in rows if r["policy"] == "none") - 0.03
    ax.plot([lo, 50], [lo, 50], color="#bdbdbd", lw=0.6)
    ax.set_xlim(lo, 49.6); ax.set_ylim(lo, 49.6)
    ax.set_xlabel("simulated COI nadir, held-out location (Hz)"); ax.set_ylabel("predicted nadir (Hz)")
    ax.set_title("(b) predictor calibration")
    ax.legend(loc="upper left", fontsize=5.8)
    fig.tight_layout(w_pad=1.5)
    save(fig, "network")


def fig_gain(summary):
    """E8: customers interrupted and AUFLS stages vs the plant's governor gain, with the
    operator's predictor kept at the calibrated gain (solid) or set to the plant's (dotted)."""
    rows = summary.get("E8_means")
    if not rows:
        return
    cal = summary["protocol"]["calibrated_mechanical_gain"]
    losses = sorted({r["generation_loss"] for r in rows})
    fig, axes = plt.subplots(1, len(losses), figsize=(COL * 2.05, 2.0), sharey=False)
    axes = np.atleast_1d(axes)
    for ax, loss, tag in zip(axes, losses, "abcd"):
        for p in ("ufls", "adaptive_ufls", "rakshak", "np_mrd", "hybrid"):
            pts = sorted((r["mechanical_gain"], r["customers_interrupted"]) for r in rows
                         if r["policy"] == p and r["generation_loss"] == loss and abs(r["predictor_gain"] - cal) < 1e-9)
            if pts:
                ax.plot(*zip(*pts), ls=STYLE[p], color=COLORS[p], marker="o", ms=2.6, mfc="white", mew=0.6,
                        label=SHORT[p])
            if p in ("np_mrd", "hybrid"):
                m = sorted((r["mechanical_gain"], r["customers_interrupted"]) for r in rows
                           if r["policy"] == p and r["generation_loss"] == loss
                           and abs(r["predictor_gain"] - r["mechanical_gain"]) < 1e-9)
                if m:
                    ax.plot(*zip(*m), ls=":", color=COLORS[p], lw=0.9,
                            label=f"{SHORT[p]}, predictor knows $K_m$")
        ax.set_xlabel("plant governor gain $K_m$")
        ax.set_ylabel("customers interrupted")
        ax.set_title(f"({tag}) {loss * 100:g} % generation loss, $H$ = 3 s")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, ncol=4, fontsize=5.8, loc="lower center", bbox_to_anchor=(0.5, 0.0))
    fig.tight_layout(w_pad=1.5, rect=(0, 0.15, 1, 1))
    save(fig, "gain_sweep")


def fig_recovery(traces):
    """E6 recovery: COI frequency over 90 s with secondary control and staged reclosing."""
    if not traces:
        return
    fig, ax = plt.subplots(figsize=(COL * 2.05, 1.75))
    spec = [("aufls", "AUFLS only", COLORS["ufls"], "-"), ("adaptive_ufls", "Adaptive AUFLS", COLORS["adaptive_ufls"],
                                                             STYLE["adaptive_ufls"]),
            ("np_mrd", "NP-MRD", BLUE, "-"), ("hybrid", "Hybrid", ORANGE, "--")]
    for key, label, color, ls in spec:
        if key not in traces:
            continue
        tr = np.array(traces[key])
        ax.plot(tr[:, 0] - 1.0, tr[:, 1], color=color, ls=ls, label=label)
    stage_lines(ax, 88, label=False)
    ax.axhline(49.9, color=INK2, lw=0.4, ls=(0, (1, 2)))
    ax.text(88, 49.9 - 0.008, "49.90 Hz: reclosing allowed", ha="right", va="top", fontsize=5.6, color=INK2)
    ax.text(88, 49.4 - 0.012, "AUFLS stage 1", ha="right", va="top", fontsize=5.6, color=INK2)
    ax.set_xlim(-1, 89); ax.set_ylim(49.25, 50.08)
    ax.set_xlabel("time after the contingency (s)"); ax.set_ylabel("COI frequency (Hz)")
    ax.legend(ncol=4, loc="lower center", bbox_to_anchor=(0.5, 1.0), fontsize=6)
    save(fig, "recovery")


# ---------------------------------------------------------------- macros
def read_csv(path):
    with open(path) as fh:
        return list(csv.DictReader(fh))


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def write_macros(summary, calibration, extra):
    e1 = summary["E1_means"]

    def mean_over(policy, metric, sel=None):
        vals = [r[metric] for r in (sel or e1) if r["policy"] == policy]
        return float(np.mean(vals)) if vals else float("nan")

    names = {"ufls": "Aufls", "adaptive_ufls": "Adaptive", "rakshak": "Heur", "edge": "Edge", "np_mrd": "Npmrd",
             "hybrid": "Hybrid"}
    text = "% Generated by paper/figures.py. Do not edit.\n"
    text += macro("RunsMain", sum(r["n"] for r in e1))
    text += macro("SeedsMain", max(r["n"] for r in e1))
    text += macro("CalibratedGain", summary["protocol"]["calibrated_mechanical_gain"])
    full = [r for r in e1 if r["enrollment"] == 1.0]
    for p, n in names.items():
        text += macro(f"Cust{n}", f"{mean_over(p, 'customers_interrupted'):.1f}")
        text += macro(f"CustFull{n}", f"{mean_over(p, 'customers_interrupted', full):.1f}")
        text += macro(f"Stages{n}", f"{mean_over(p, 'ufls_stages_tripped'):.2f}")
        text += macro(f"Ens{n}", f"{mean_over(p, 'critical_energy_not_served_wh'):.2f}")
        text += macro(f"Unserved{n}", f"{mean_over(p, 'total_unserved_wh') / 1000:.2f}")
        text += macro(f"Nadir{n}", f"{mean_over(p, 'nadir'):.3f}")
        text += macro(f"Comfort{n}", f"{mean_over(p, 'comfort_violation_degmin'):.1f}")
        text += macro(f"Disc{n}", f"{mean_over(p, 'households_disconnected'):.1f}")
        text += macro(f"Prot{n}", f"{mean_over(p, 'protected_sites_interrupted'):.2f}")
    e1csv = RES / "paper" / "E1.csv"
    if e1csv.exists():
        rows = read_csv(e1csv)
        for p, n in names.items():
            text += macro(f"StageCases{n}", sum(num(r["ufls_stages_tripped"]) > 0 for r in rows if r["mode"] == p))
    text += macro("CasesMain", len({(r["H"], r["loss"], r["enrollment"]) for r in e1}))
    text += macro("CasesMainRuns", sum(r["n"] for r in e1 if r["policy"] == "np_mrd"))
    ratio = mean_over("ufls", "customers_interrupted") / max(mean_over("np_mrd", "customers_interrupted"), 1e-9)
    text += macro("RatioAuflsNp", f"{ratio:.1f}")
    ratio = mean_over("rakshak", "customers_interrupted") / max(mean_over("np_mrd", "customers_interrupted"), 1e-9)
    text += macro("RatioHeurNp", f"{ratio:.1f}")
    ratio = mean_over("adaptive_ufls", "customers_interrupted") / max(mean_over("np_mrd", "customers_interrupted"), 1e-9)
    text += macro("RatioAdaptiveNp", f"{ratio:.1f}")
    for name, key in (("NpVsAufls", "np_mrd_vs_ufls"), ("NpVsHeur", "np_mrd_vs_rakshak"),
                      ("NpVsAdaptive", "np_mrd_vs_adaptive_ufls"), ("AdaptiveVsAufls", "adaptive_ufls_vs_ufls"),
                      ("HyVsAufls", "hybrid_vs_ufls"), ("HyVsHeur", "hybrid_vs_rakshak"), ("HyVsEdge", "hybrid_vs_edge")):
        r = summary["E1_paired"].get(key, {}).get("customers_interrupted")
        if r:
            text += macro(f"Cust{name}", f"{r['mean_difference']:.1f}")
            text += macro(f"Cust{name}Lo", f"{r['ci95'][0]:.1f}")
            text += macro(f"Cust{name}Hi", f"{r['ci95'][1]:.1f}")
            p = r["wilcoxon_p"]
            if p is None:
                text += macro(f"Cust{name}P", "n/a")
            else:
                mant, exp = f"{p:.1e}".split("e")
                text += macro(f"Cust{name}P", f"{mant}\\times10^{{{int(exp)}}}")
    e2 = summary["E2_means"]
    lat_max, loss_max = max(x["comm_latency_s"] for x in e2), max(x["comm_loss"] for x in e2)
    for r in e2:
        if r["comm_latency_s"] == lat_max and r["comm_loss"] == loss_max:
            n = "Np" if r["policy"] == "np_mrd" else "Hy"
            text += macro(f"WorstStages{n}", f"{r['ufls_stages_tripped']:.2f}")
            text += macro(f"WorstCust{n}", f"{r['customers_interrupted']:.1f}")
    text += macro("WorstLatency", f"{lat_max:g}")
    text += macro("WorstLoss", f"{loss_max * 100:g}")
    hy_stages = max(r["ufls_stages_tripped"] for r in e2 if r["policy"] == "hybrid")
    text += macro("HyMaxStagesComm", f"{hy_stages:.2f}")
    text += macro("HyMaxCustComm", f"{max(r['customers_interrupted'] for r in e2 if r['policy'] == 'hybrid'):.1f}")
    np_first = min((r["comm_latency_s"] for r in e2 if r["policy"] == "np_mrd" and r["ufls_stages_tripped"] > 0), default=None)
    text += macro("NpFirstStageLatency", "none" if np_first is None else f"{np_first:g}")
    # Latency from which NP-MRD trips AUFLS whatever the packet loss, and the
    # exceptions below it (combinations where only some seeds tripped).
    lats = sorted({r["comm_latency_s"] for r in e2})
    np_rows = [r for r in e2 if r["policy"] == "np_mrd"]
    np_all = next((L for L in lats if all(r["ufls_stages_tripped"] > 0 for r in np_rows if r["comm_latency_s"] == L)), None)
    text += macro("NpAllStageLatency", "none" if np_all is None else f"{np_all:g}")
    safe = [L for L in lats if all(r["ufls_stages_tripped"] == 0 for r in np_rows if r["comm_latency_s"] == L)]
    safe_max = max((L for L in safe if all(x in safe for x in lats if x <= L)), default=None)
    if safe_max is not None:
        text += macro("NpSafeLatency", f"{safe_max:g}")
        nxt = min((L for L in lats if L > safe_max), default=None)
        if nxt is not None:
            st = [r["ufls_stages_tripped"] for r in np_rows if r["comm_latency_s"] == nxt]
            text += macro("NpNextLatency", f"{nxt:g}")
            text += macro("NpNextStagesMax", f"{max(st):.1f}")
            text += macro("NpNextCleanLoss", f"{max(r['comm_loss'] for r in np_rows if r['comm_latency_s'] == nxt and r['ufls_stages_tripped'] == 0) * 100:g}" if any(r['ufls_stages_tripped'] == 0 for r in np_rows if r['comm_latency_s'] == nxt) else "none")
    text += macro("HyMaxNadirMinComm", f"{min(r['nadir'] for r in e2 if r['policy'] == 'hybrid'):.3f}")
    below = [r for r in np_rows if (np_all is None or r["comm_latency_s"] < np_all) and r["ufls_stages_tripped"] > 0]
    text += macro("NpBelowStageCombos", str(len(below)))
    if np_all is not None:
        text += macro("NpBelowMaxLatency", f"{max(L for L in lats if L < np_all):g}")
    if below:
        b = max(below, key=lambda r: r["ufls_stages_tripped"])
        text += macro("NpBelowLatency", f"{b['comm_latency_s']:g}")
        text += macro("NpBelowLoss", f"{b['comm_loss'] * 100:g}")
        text += macro("NpBelowStages", f"{b['ufls_stages_tripped']:.1f}")
    e3 = sorted(summary["E3_means"], key=lambda r: r["margin_hz"])
    text += macro("MarginCustLo", f"{e3[0]['customers_interrupted']:.1f}")
    text += macro("MarginCustHi", f"{e3[-1]['customers_interrupted']:.1f}")
    text += macro("MarginMax", f"{e3[-1]['margin_hz']:g}")
    text += macro("MarginZeroNadir", f"{e3[0]['nadir']:.3f}")
    text += macro("MarginZeroStages", f"{e3[0]['ufls_stages_tripped']:.1f}")
    for r in summary["E4_means"]:
        tag = {-0.3: "MinusThirty", -0.15: "MinusFifteen", 0.0: "Zero", 0.15: "PlusFifteen", 0.3: "PlusThirty"}.get(r["inertia_error"])
        if tag:
            text += macro(f"Inertia{tag}Stages", f"{r['ufls_stages_tripped']:.1f}")
            text += macro(f"Inertia{tag}Cust", f"{r['customers_interrupted']:.1f}")
            text += macro(f"Inertia{tag}Nadir", f"{r['nadir']:.3f}")
    e4csv = RES / "paper" / "E4.csv"
    if e4csv.exists():
        rows = read_csv(e4csv)
        bad = [r for r in rows if num(r["inertia_error"]) == -0.3 and num(r["ufls_stages_tripped"]) > 0]
        text += macro("InertiaMinusThirtySeedsAufls", len(bad))
    for r in summary["E5_means"]:
        tag = f"{SHORT[r['policy']].replace('-', '').replace(' ', '')}H{int(r['grid_inertia_h'])}L{int(round(r['generation_loss'] * 100))}"
        text += macro(f"Tb{tag}Cust", f"{r['customers_interrupted']:.1f}")
        text += macro(f"Tb{tag}Stages", f"{r['ufls_stages_tripped']:.1f}")
        text += macro(f"Tb{tag}Energy", f"{r['total_unserved_wh'] / 1000:.1f}")
    test_errors = [abs(r["test_nadir_error_hz"]) for r in calibration]
    default_errors = [abs(r["default_gain_test_error_hz"]) for r in calibration]
    gains = [r["fitted_mechanical_gain"] for r in calibration]
    text += macro("CalTestErrMax", f"{max(test_errors):.3f}")
    text += macro("CalDefaultErrMin", f"{min(default_errors):.2f}")
    text += macro("CalDefaultErrMax", f"{max(default_errors):.2f}")
    text += macro("CalGainMax", f"{max(gains):.2f}")
    text += macro("CalGainMin", f"{min(gains):.2f}")
    for k, v in extra.items():
        text += macro(k, v)
    (Path(__file__).resolve().parent / "results.tex").write_text(text)


def flex_macros():
    from fleet_simulator import FleetSimulator
    out = {}
    for tag, share in (("Quarter", 0.25), ("Half", 0.5), ("Full", 1.0)):
        vals = []
        for seed in range(3):
            f = FleetSimulator(participation=share, seed=seed)
            flex = sum(d.base_w for b in f.macro_fleet if b.enrolled for d in b.devices.values()
                       if d.tier == 2 and d.control and d.consent and d.is_on)
            vals.append(flex / f.baseline_macro_w)
        out[f"FlexShare{tag}"] = f"{np.mean(vals) * 100:.0f}"
    return out


def network_macros(net, rows):
    out = {}
    s = net
    out["NetEvents"] = s["events"]
    out["NetRuns"] = len(rows)
    for key, tag in (("none", "None"), ("aufls", "Aufls"), ("np_mrd_nadir", "NpNadir"), ("np_mrd_trajectory", "NpTraj"),
                     ("hybrid_nadir", "HyNadir"), ("hybrid_trajectory", "HyTraj")):
        g = s.get(key)
        if not g:
            continue
        out[f"Net{tag}Runs"] = g["runs"]
        out[f"Net{tag}Aufls"] = g["runs_with_aufls"]
        out[f"Net{tag}Peak"] = f"{g['max_peak']:.2f}"
        out[f"Net{tag}Over"] = g["runs_peak_above_50_05"]
        out[f"Net{tag}MinNadir"] = f"{g['min_bus_nadir']:.3f}"
        out[f"Net{tag}MeanNadir"] = f"{g['mean_bus_nadir']:.3f}"
        out[f"Net{tag}Relief"] = f"{g['mean_relief_pu'] * 100:.2f}"
        out[f"Net{tag}AuflsPu"] = f"{g['mean_aufls_pu'] * 100:.2f}"
        out[f"Net{tag}Oracle"] = "n/a" if g["relief_over_oracle"] is None else f"{g['relief_over_oracle']:.2f}"
    for key, tag in (("nadir", "Nadir"), ("trajectory", "Traj")):
        e = s.get(f"calibration_test_error_hz_{key}")
        if e:
            out[f"NetCalErr{tag}Max"] = f"{e['max']:.3f}"
            out[f"NetCalErr{tag}Mean"] = f"{e['mean']:.3f}"
    gains = list(s["gains"].values())
    out["NetGainMin"], out["NetGainMax"] = f"{min(gains):.2f}", f"{max(gains):.2f}"
    tk = [v["K_m"] for v in s["trajectory_fits"].values()]
    tr = [v["T_R"] for v in s["trajectory_fits"].values()]
    out["NetTrajGainMin"], out["NetTrajGainMax"] = f"{min(tk):.2f}", f"{max(tk):.2f}"
    out["NetTrajTrMin"], out["NetTrajTrMax"] = f"{min(tr):g}", f"{max(tr):g}"
    none = [r for r in rows if r["policy"] == "none"]
    spread = [num(r["rocof_max"]) - num(r["rocof_min"]) for r in none if num(r["rocof_min"]) is not None]
    out["NetRocofSpreadMax"] = f"{max(spread):.2f}" if spread else "n/a"
    ratio = [num(r["rocof_min"]) / num(r["rocof_max"]) for r in none if num(r["rocof_max"]) not in (None, 0.0)]
    out["NetRocofRatioMax"] = f"{max(ratio):.1f}" if ratio else "n/a"
    out["NetUncNadirMin"] = f"{min(num(r['bus_nadir']) for r in none):.3f}"
    trips = [num(r["first_trip_s"]) for r in rows if r.get("variant") in ("hybrid_nadir", "hybrid_trajectory")
             and num(r["first_trip_s"]) is not None]
    out["NetFirstTripMax"] = f"{max(trips):.2f}" if trips else "n/a"
    out["NetFirstTripMean"] = f"{np.mean(trips):.2f}" if trips else "n/a"
    oracle = [v for v in s["oracle_relief"].values() if v]
    out["NetOracleCases"] = len(oracle)
    return out


def network_extra_macros(s):
    """E6 ablation, false-trip and recovery macros."""
    out = {}
    for key, tag in (("adaptive_ufls", "Adaptive"), ("np_mrd_first_published", "NpFirst"),
                     ("np_mrd_load_mean", "NpLoadMean"), ("hybrid_unsupervised", "HyUnsup"), ("hybrid_noise", "HyNoise")):
        g = s.get(key)
        if not g:
            continue
        out[f"Net{tag}Runs"] = g["runs"]
        out[f"Net{tag}Aufls"] = g["runs_with_aufls"]
        out[f"Net{tag}Over"] = g["runs_peak_above_50_05"]
        out[f"Net{tag}Peak"] = f"{g['max_peak']:.2f}"
        out[f"Net{tag}MinNadir"] = f"{g['min_bus_nadir']:.3f}"
        out[f"Net{tag}MeanNadir"] = f"{g['mean_bus_nadir']:.3f}"
        out[f"Net{tag}Relief"] = f"{g['mean_relief_pu'] * 100:.2f}"
        out[f"Net{tag}AuflsPu"] = f"{g['mean_aufls_pu'] * 100:.2f}"
        out[f"Net{tag}Oracle"] = "n/a" if g["relief_over_oracle"] is None else f"{g['relief_over_oracle']:.2f}"
    words = {"fault": "Fault", "line": "Line", "spike": "Spike", "noise": "Noise"}
    tags = {"aufls": "Aufls", "adaptive_ufls": "Adaptive", "np_mrd": "Np", "hybrid": "Hy", "hybrid_unsupervised": "HyUnsup"}
    ft = s.get("false_trips", {})
    total_sup = total_unsup = runs_sup = runs_unsup = 0
    for key, g in ft.items():
        event, variant = key.split("_", 1)
        tag = f"Ft{words[event]}{tags[variant]}"
        out[f"{tag}Runs"] = g["runs"]
        out[f"{tag}TripRuns"] = g["runs_with_appliance_trips"]
        out[f"{tag}MaxTrip"] = f"{g['max_tripped_pu'] * 100:.1f}"
        out[f"{tag}Central"] = g["runs_with_central_relief"]
        out[f"{tag}Aufls"] = g["runs_with_aufls"]
        out[f"{tag}Peak"] = f"{g['max_peak']:.2f}"
        if variant == "hybrid":
            total_sup += g["runs_with_appliance_trips"]; runs_sup += g["runs"]
        if variant == "hybrid_unsupervised":
            total_unsup += g["runs_with_appliance_trips"]; runs_unsup += g["runs"]
    if ft:
        out["FtRuns"] = runs_sup
        out["FtHyTripRuns"] = total_sup
        out["FtHyUnsupTripRuns"] = total_unsup
        out["FtAllRuns"] = sum(g["runs"] for g in ft.values())
        out["FtAuflsAny"] = sum(g["runs_with_aufls"] for g in ft.values())
    rec = s.get("recovery", {})
    for key, tag in (("aufls", "Aufls"), ("adaptive_ufls", "Adaptive"), ("np_mrd", "Np"), ("hybrid", "Hy")):
        g = rec.get(key)
        if not g:
            continue
        out[f"Rec{tag}Runs"] = g["runs"]
        out[f"Rec{tag}FeederMin"] = f"{g['mean_feeder_pu_min'] * 100:.2f}"
        out[f"Rec{tag}ApplMin"] = f"{g['mean_appliance_pu_min'] * 100:.2f}"
        out[f"Rec{tag}MinHz"] = f"{g['min_hz_during_reclosing']:.3f}"
        out[f"Rec{tag}Retrips"] = g["aufls_after_reclosing"]
        out[f"Rec{tag}Done"] = "n/a" if g["mean_all_restored_s"] is None else f"{g['mean_all_restored_s']:.0f}"
        out[f"Rec{tag}DoneRuns"] = g["all_restored_runs"]
    if rec:
        out["RecMinHz"] = f"{min(g['min_hz_during_reclosing'] for g in rec.values()):.3f}"
        out["RecRetrips"] = sum(g["aufls_after_reclosing"] for g in rec.values())
        out["RecRuns"] = sum(g["runs"] for g in rec.values())
    out["NetAllRuns"] = s.get("runs", "n/a")
    out["NetRuntime"] = s.get("runtime_min", "n/a")
    return out


def gain_macros(summary):
    """E8: governor-gain sweep."""
    rows = summary.get("E8_means")
    if not rows:
        return {}
    cal = summary["protocol"]["calibrated_mechanical_gain"]
    out = {"GainRuns": sum(r["n"] for r in rows)}
    gains = sorted({r["mechanical_gain"] for r in rows})
    out["GainMin"], out["GainMax"] = f"{min(gains):.2f}", f"{max(gains):.2f}"
    for p in ("ufls", "adaptive_ufls", "rakshak", "np_mrd", "hybrid"):
        sel = [r for r in rows if r["policy"] == p and abs(r["predictor_gain"] - cal) < 1e-9]
        if not sel:
            continue
        tag = SHORT[p].replace("-", "")
        out[f"Gain{tag}Stages"] = f"{max(r['ufls_stages_tripped'] for r in sel):.2f}"
        out[f"Gain{tag}CustMax"] = f"{max(r['customers_interrupted'] for r in sel):.1f}"
        out[f"Gain{tag}CustMin"] = f"{min(r['customers_interrupted'] for r in sel):.1f}"
        out[f"Gain{tag}CustMean"] = f"{np.mean([r['customers_interrupted'] for r in sel]):.1f}"
    for p in ("np_mrd", "hybrid"):
        sel = [r for r in rows if r["policy"] == p and abs(r["predictor_gain"] - r["mechanical_gain"]) < 1e-9
               and r["mechanical_gain"] != cal]
        if sel:
            tag = SHORT[p].replace("-", "")
            out[f"Gain{tag}MatchedCustMean"] = f"{np.mean([r['customers_interrupted'] for r in sel]):.1f}"
            out[f"Gain{tag}MatchedStages"] = f"{max(r['ufls_stages_tripped'] for r in sel):.2f}"
            mis = [r for r in rows if r["policy"] == p and abs(r["predictor_gain"] - cal) < 1e-9 and r["mechanical_gain"] != cal]
            out[f"Gain{tag}MisCustMean"] = f"{np.mean([r['customers_interrupted'] for r in mis]):.1f}"
    worst = max((r for r in rows if r["policy"] in ("np_mrd", "hybrid")), key=lambda r: r["ufls_stages_tripped"])
    out["GainWorstStages"] = f"{worst['ufls_stages_tripped']:.2f}"
    return out


def scal_macros(path):
    if not path.exists():
        return {}
    s = json.loads(path.read_text())
    fmt = lambda v: f"{v:,}".replace(",", "{,}")
    out = {"ScalReliefMs": f"{s['relief_search_s'] * 1000:.0f}"}
    names = {1000: "OneK", 2000: "TwoK", 10000: "TenK", 50000: "FiftyK", 100000: "HundredK", 200000: "TwoHundredK"}
    for r in s["rows"]:
        tag = names.get(r["appliances"])
        if not tag:
            continue
        out[f"Scal{tag}Select"] = f"{r['knapsack_s']:.2f}"
        out[f"Scal{tag}Plan"] = f"{r['arming_plan_s']:.1f}"
        out[f"Scal{tag}Cust"] = fmt(r["customers_chosen"])
        out[f"Scal{tag}Exact"] = fmt(r["exact_min_customers"])
        out[f"Scal{tag}Greedy"] = fmt(r["greedy_customers"])
        out[f"Scal{tag}Lp"] = f"{r['lp_bound_customers']:.1f}"
        out[f"Scal{tag}Customers"] = fmt(r["customers"])
        if r.get("full_milp_s") is not None:
            out[f"Scal{tag}Milp"] = f"{r['full_milp_s']:.1f}"
            out[f"Scal{tag}MilpCust"] = fmt(r["full_milp_customers"])
    small, big = s["rows"][0], s["rows"][-1]
    out["ScalSmallN"] = fmt(small["appliances"])
    out["ScalMaxN"] = fmt(big["appliances"])
    out["ScalMaxSelect"] = f"{big['knapsack_s']:.2f}"
    out["ScalMaxPlan"] = f"{big['arming_plan_s']:.1f}"
    out["ScalMaxCust"] = fmt(big["customers_chosen"])
    out["ScalAllExact"] = "all" if all(r["customers_chosen"] == r["exact_min_customers"] for r in s["rows"]) else "not all"
    exact = [r for r in s["rows"] if r["method"] == "milp"]
    out["ScalExactLimit"] = fmt(max(r["appliances"] for r in exact)) if exact else "n/a"
    return out


def hil_macros(hil):
    out = {"HilLatency": f"{hil['extreme_latency_s']:.1f}", "HilJitter": f"{hil['extreme_jitter_s']:.1f}"}
    for g in hil["groups"]:
        tag = f"{SHORT[g['policy']].replace('-', '')}{g['channel'].capitalize()}L{'Five' if g['loss'] == 0.05 else 'Three'}"
        out[f"Hil{tag}Cust"] = f"{g['customers_interrupted']:.1f}"
        out[f"Hil{tag}Stages"] = f"{g['ufls_stages_tripped']:.1f}"
        out[f"Hil{tag}Disc"] = f"{g['households_disconnected']:.1f}"
        out[f"Hil{tag}Nadir"] = f"{g['nadir']:.3f}"
    return out


def hil_run_macros(rows):
    """Per-run counts for E7: runs with an AUFLS operation and the nadir range."""
    out = {}
    for r in rows:
        for k in ("loss", "nadir", "ufls_stages_tripped"):
            r[k] = num(r[k])
    for policy in ("np_mrd", "hybrid"):
        for loss, ltag in ((0.035, "Three"), (0.05, "Five")):
            sel = [r for r in rows if r["policy"] == policy and r["channel"] == "extreme" and abs(r["loss"] - loss) < 1e-9]
            if not sel:
                continue
            tag = f"{SHORT[policy].replace('-', '')}ExtremeL{ltag}"
            out[f"Hil{tag}AuflsRuns"] = str(sum(r["ufls_stages_tripped"] > 0 for r in sel))
            out[f"Hil{tag}Runs"] = str(len(sel))
            out[f"Hil{tag}NadirMin"] = f"{min(r['nadir'] for r in sel):.3f}"
            out[f"Hil{tag}NadirMax"] = f"{max(r['nadir'] for r in sel):.3f}"
            tripped = [r["nadir"] for r in sel if r["ufls_stages_tripped"] > 0]
            if tripped:
                out[f"Hil{tag}TripNadirMin"] = f"{min(tripped):.3f}"
                out[f"Hil{tag}TripNadirMax"] = f"{max(tripped):.3f}"
    return out


PLAIN = [("NP-MRD\nnominal", "Predictive\nnominal"), ("NP-MRD\nextreme", "Predictive\nextreme"),
         ("Hybrid\nnominal", "Pre-armed\nnominal"), ("Hybrid\nextreme", "Pre-armed\nextreme"),
         ("minimum relief $R^*$", "minimum relief"), ("$2R^*$ (over-relief)", "twice the minimum"),
         ("target 49.45 Hz (stage 1 + margin $m$)", "target 49.45 Hz"),
         ("textbook $K_m$ = 0.95", "textbook governor response"),
         ("calibrated $K_m$ = 0.15", "calibrated to the Indian events"),
         ("margin $m$ above 49.40 Hz (Hz)", "safety margin (Hz)"),
         ("nadir-fitted", "fitted to lowest frequency"), ("trajectory-fitted", "fitted to whole curve"),
         ("Hybrid (pre-armed)", "Rakshak pre-armed"), ("NP-MRD (both predictors)", "Rakshak predictive"),
         ("NP-MRD", "Rakshak predictive"), ("Hybrid", "Rakshak pre-armed"),
         ("Threshold heuristic", "Simple threshold rule"), ("Heuristic", "Threshold"),
         ("simulated COI nadir", "simulated lowest frequency"), ("predicted nadir", "predicted lowest frequency"),
         ("reported nadir", "reported lowest"), ("nadir", "lowest frequency"), ("COI frequency", "frequency"),
         ("IEGC band", "normal band"), ("contingency $P_k$", "generation lost"),
         ("trigger RoCoF", "trip setting: rate of fall"), ("stage 1 + margin $m$", "stage 1 + safety margin"),
         ("margin $m$", "safety margin")]


def plain_labels():
    """Swap research terms for everyday ones in every text drawn (labels, legends, ticks, notes)."""
    global OUT, PLAIN_MODE
    PLAIN_MODE = True
    OUT = OUT / "plain"
    OUT.mkdir(parents=True, exist_ok=True)
    SHORT.update(rakshak="Threshold", np_mrd="Predictive", hybrid="Pre-armed")
    set_text = matplotlib.text.Text.set_text

    def plain(self, s):
        if isinstance(s, str):
            for a, b in PLAIN:
                s = s.replace(a, b)
        return set_text(self, s)
    matplotlib.text.Text.set_text = plain


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", default=str(RES / "paper"))
    parser.add_argument("--skip-sim", action="store_true", help="skip figures that rerun the simulator")
    parser.add_argument("--plain", action="store_true",
                        help="plain-language labels for the EL report and poster, written to figures/plain")
    args = parser.parse_args()
    if args.plain:
        plain_labels()
    OUT.mkdir(exist_ok=True)
    summary = json.loads((Path(args.results) / "summary.json").read_text())
    calibration = json.loads((RES / "calibration.json").read_text())
    gain = summary["protocol"]["calibrated_mechanical_gain"]
    extra = {}
    extra.update(flex_macros())
    extra.update(fig_predict(gain))
    extra.update(fig_ladder(gain))
    if not args.skip_sim:
        fig_calibration(calibration, gain)
        nadirs = fig_trajectories(gain)
        for p, v in nadirs.items():
            extra[f"Traj{SHORT[p].replace('-', '')}Nadir"] = f"{v:.3f}"
    fig_customers(summary)
    fig_gain(summary)
    extra.update(gain_macros(summary))
    extra.update(scal_macros(RES / "scalability" / "summary.json"))
    fig_comm(summary)
    fig_margin(summary)
    net_dir = RES / "network"
    if (net_dir / "summary.json").exists():
        net = json.loads((net_dir / "summary.json").read_text())
        rows = read_csv(net_dir / "E6.csv")
        for r in rows:
            for k in ("coi_nadir", "predicted_nadir", "predicted_nadir_traj", "size"):
                if k in r:
                    r[k] = num(r[k])
        traces = json.loads((net_dir / "traces_H3_bus16_5pct.json").read_text())
        fig_network(traces, rows)
        extra.update(network_macros(net, rows))
        extra.update(network_extra_macros(net))
        ft_csv = net_dir / "E6_false_trips.csv"
        if ft_csv.exists():
            acted = {}
            for r in read_csv(ft_csv):
                hit = num(r["aufls_ops"]) > 0 or num(r["relief_pu"]) > 0 or num(r["tripped_pu"]) > 0
                acted.setdefault(r["variant"], []).append(hit)
            tags = {"aufls": "Aufls", "adaptive_ufls": "Adaptive", "np_mrd": "Np", "hybrid": "Hy",
                    "hybrid_unsupervised": "HyUnsup"}
            for variant, hits in acted.items():
                if variant in tags:
                    extra[f"FtAct{tags[variant]}"] = sum(hits)
                    extra["FtActRuns"] = len(hits)
        rec = net_dir / "recovery_traces_H3_bus16_5pct.json"
        if rec.exists():
            fig_recovery(json.loads(rec.read_text()))
    hil_dir = RES / "hil_channel"
    if (hil_dir / "summary.json").exists():
        hil = json.loads((hil_dir / "summary.json").read_text())
        fig_hil(hil)
        extra.update(hil_macros(hil))
        extra.update(hil_run_macros(read_csv(hil_dir / "E7.csv")))
    if args.plain:
        print("plain figures written to", OUT)
        return
    write_macros(summary, calibration, extra)
    print("figures and results.tex written")


if __name__ == "__main__":
    main()
