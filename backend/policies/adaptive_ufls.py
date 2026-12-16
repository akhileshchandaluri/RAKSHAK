"""Adaptive under-frequency load shedding (feeder level), a published-baseline comparator.

Follows the idea of V. V. Terzija, "Adaptive underfrequency load shedding based on the
magnitude of the disturbance estimation," IEEE Trans. Power Syst., 21(3), 2006: the
disturbance is estimated from the swing equation at its onset,

    dP = 2 H |df/dt| / f0,

with the operator's inertia H and the steepest RoCoF in the first 0.3 s after the event is
detected, and the total shed equals that estimate, split equally over the four existing
stage thresholds (49.4 / 49.2 / 49.0 / 48.8 Hz, 100 ms dwell). The scheme still opens
whole feeder blocks: it differs from conventional AUFLS only in how much each stage sheds.
Opened feeders are reclosed by the same staged operator procedure as AUFLS.
"""

from policies.base import DispatchPolicy


class AdaptiveUFLS(DispatchPolicy):
    name = "adaptive_ufls"
    uses_ufls = True
    dispatches = False

    def __init__(self, detect_hz=0.02, window_s=0.3):
        self.detect_hz, self.window_s = detect_hz, window_s

    def reset(self, fleet, cfg):
        self.cfg = cfg
        self.history = []
        self.onset = None
        self.rocof_min = 0.0
        self.estimate_pu = None

    def on_step(self, fleet, now, frequency):
        if self.estimate_pu is not None:
            return
        self.history = (self.history + [frequency])[-5:]
        if len(self.history) < 5:
            return
        rocof = (self.history[-1] - self.history[0]) / 0.2
        if self.onset is None and (frequency < self.cfg.f0 - self.detect_hz or rocof < -0.05):
            self.onset = now
        if self.onset is None:
            return
        self.rocof_min = min(self.rocof_min, rocof)
        if now - self.onset + 1e-9 < self.window_s:
            return
        self.estimate_pu = 2 * self.cfg.H * max(-self.rocof_min, 0.0) / self.cfg.f0
        if any(fleet.ufls_feeder_tripped):
            return          # too late to re-assign blocks; conventional quanta apply
        n = len(self.cfg.ufls_stages)
        fleet.partition_stages([self.estimate_pu / n] * n)
        fleet.decisions.append({
            "t": round(now, 2), "kind": "adaptive_ufls", "policy": self.name, "f": round(frequency, 4),
            "rocof": round(self.rocof_min, 3), "estimate_pu": round(self.estimate_pu, 4),
            "summary": (f"Steepest RoCoF {self.rocof_min:.3f} Hz/s gives an estimated deficit of "
                        f"{self.estimate_pu * 100:.1f} % of load; each of the {n} stages will open about "
                        f"{self.estimate_pu * 100 / n:.2f} % in whole feeder blocks."),
        })

    def dispatch(self, fleet, now, frequency, rocof, supply, available, load, allow_absorption):
        return None
