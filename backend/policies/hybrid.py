"""Hybrid policy: pre-armed graded appliance relief with local RoCoF triggering,
refined by central NP-MRD.

Structure follows special protection / remedial action schemes, in which the control
centre arms load-shedding actions in advance and local devices execute them on a
measured trigger without waiting for communication:
  P. M. Anderson and B. K. LeReverend, "Industry experience with special protection
  schemes," IEEE Trans. Power Syst., 11(3), pp. 1166-1179, 1996.

Arming (central, periodic, before any event, over the impaired channel):
  for a ladder of contingency sizes P_k the controller computes, with the same SFR
  predictor used by NP-MRD, the minimum relief R_k that keeps the predicted nadir at or
  above AUFLS stage 1 + margin when relief starts after the local detection delay. The
  appliance sets are nested (level k adds to level k-1) and chosen by the same covering
  knapsack. The set added at level k is needed for every contingency larger than
  P_(k-1), so each appliance stores the RoCoF the model predicts for P_(k-1),
  measured over the same first 0.2 s window the appliance uses.
Triggering (local): an armed appliance trips when its own RoCoF measurement is at or
  below its armed value, i.e. when the observed contingency is at least as large. As in
  RoCoF relays, the trip is supervised: the local frequency must also be at least
  ``supervision_hz`` (50 mHz) below nominal and the RoCoF condition must hold on two
  consecutive 50 ms samples, so measurement noise and short transients do not trip
  appliances. Each level is planned for the delay this supervision implies. Trips are
  also blocked for ``block_s`` (5 s) after a fault signature: local frequency above
  nominal + 50 mHz (on the network model, also a bus voltage below 0.8 pu), because the
  governor swing after a cleared fault would otherwise look like a loss of generation.
Refinement (central): NP-MRD continues as usual; it restores surplus relief and adds
  more if needed, subject to channel latency and loss.
"""

import numpy as np

from nadir_predictor import SFRObserver
from policies.base import customer
from policies.np_mrd import NadirPredictivePolicy

LEVELS_PU = tuple(round(0.01 * k, 2) for k in range(1, 31))   # 0.01 ... 0.30


def trip_delay(observer, level, detection_s, supervision_hz, step_s=0.05):
    """Time after a contingency of ``level`` pu at which supervised local triggers act: the
    predicted frequency must first fall ``supervision_hz`` below nominal, plus one sample of
    persistence; never earlier than the detection delay."""
    if supervision_hz <= 0:
        return detection_s
    path = np.asarray(observer.trajectory(level, 5.0, step_s))
    below = np.nonzero(path <= observer.f0 - supervision_hz)[0]
    if len(below) == 0:
        return 5.0
    return max(detection_s, float(below[0]) * step_s + step_s)


class HybridPolicy(NadirPredictivePolicy):
    name = "hybrid"

    def __init__(self, arm_period_s=60.0, resend_period_s=1.0, detection_s=0.25, supervision_hz=0.05,
                 persistence=2, block_s=5.0, **options):
        super().__init__(**options)
        self.arm_period_s, self.resend_period_s, self.detection_s = arm_period_s, resend_period_s, detection_s
        self.supervision_hz, self.persistence, self.block_s = supervision_hz, persistence, block_s

    def reset(self, fleet, cfg):
        super().reset(fleet, cfg)
        self.cfg = cfg
        self.pairs = [(b, d) for b in fleet.macro_fleet if b.enrolled
                      for d in b.devices.values() if d.tier == 2 and d.control and d.consent]
        self.index = {id(d): i for i, (_, d) in enumerate(self.pairs)}
        self.armed_rocof = np.full(len(self.pairs), -np.inf)     # -inf = not armed
        self.offset = np.array([b.local_freq_offset for b, _ in self.pairs])
        self.history = []
        self.streak = np.zeros(len(self.pairs), dtype=int)
        self.blocked_until = -np.inf
        self.next_arm = 0.0
        self.next_resend = 0.0
        self.plan = {}
        self.local_trips = 0

    # ---------------------------------------------------------------- arming
    def _plan(self, fleet, now):
        observer = SFRObserver(self.model_cfg, inertia_error=self.inertia_error)
        observer.set_equilibrium(self.cfg.f0)
        observer.update(0.0, self.cfg.f0, 0.0)
        target = self.threshold_hz + self.margin_hz
        candidates = [(b, d) for b, d in self.pairs if b.energized and d.is_on and d.eligible(now)]
        chosen_ids, armed_w, plan = set(), 0.0, {}
        previous_rocof = 0.0
        for level in LEVELS_PU:
            max_pu = sum(d.base_w for _, d in candidates) / fleet.baseline_macro_w
            observer.p_net_history = [(0.0, level)]
            delay = trip_delay(observer, level, self.detection_s, self.supervision_hz)
            relief_pu, _, _ = observer.minimum_relief(target, max(max_pu, 1e-6), delay_s=delay)
            need_w = relief_pu * fleet.baseline_macro_w - armed_w
            trajectory = observer.trajectory(level, 0.25)
            rocof = (trajectory[4] - trajectory[0]) / 0.2   # first 0.2 s window, as measured locally
            trigger, previous_rocof = previous_rocof, rocof
            if need_w > 0:
                pool = [(b, d) for b, d in candidates if id(d) not in chosen_ids]
                if not pool:
                    break
                extra = pool if sum(d.base_w for _, d in pool) <= need_w else self._select(pool, need_w, now)
                for b, d in extra:
                    chosen_ids.add(id(d))
                    plan[id(d)] = (b, d, trigger)
                    armed_w += d.base_w
        return plan

    def _arm(self, fleet, now):
        """Broadcast the cached plan; lost messages are repaired by the next resend."""
        plan = self.plan
        for i, (b, d) in enumerate(self.pairs):
            entry = plan.get(id(d))
            self._send(fleet, now, "arm", b, d, entry[2] if entry else -np.inf)

    def _send(self, fleet, now, action, building, device, value=None):
        if action != "arm":
            return super()._send(fleet, now, action, building, device)
        if self.channel.ideal:
            self.armed_rocof[self.index[id(device)]] = value
        else:
            self.channel.send(now, ("arm", building, device, value))

    def on_step(self, fleet, now, frequency):
        self.observer.track(now, frequency)
        self.local_hz = frequency
        for payload in self.channel.due(now):
            if payload[0] == "arm":
                self.armed_rocof[self.index[id(payload[2])]] = payload[3]
            else:
                self._apply(fleet, now, *payload)
        # Local measurement: RoCoF over a 0.2 s window (five 50 ms samples).
        self.history.append(frequency)
        self.history = self.history[-5:]
        if len(self.history) < 5 or self.event_t is not None and now - self.event_t > 3.0:
            return
        local_rocof = (self.history[-1] - self.history[0]) / 0.2
        if self.supervision_hz > 0 and frequency > self.cfg.f0 + self.supervision_hz:
            self.blocked_until = now + self.block_s
        hit = ((local_rocof < self.armed_rocof) & (frequency <= self.cfg.f0 - self.supervision_hz)
               & (now >= self.blocked_until))
        self.streak = np.where(hit, self.streak + 1, 0)
        trip = np.nonzero(self.streak >= self.persistence)[0]
        armed_value = self.armed_rocof.copy()
        count = 0
        tripped = []
        for i in trip:
            building, device = self.pairs[i]
            self.armed_rocof[i] = -np.inf
            if not (building.energized and device.is_on and device.eligible(now)):
                continue
            device.turn_off(now)
            device.absorbing = False
            if device.user_wants:
                device.shed_at = now
                device.restore_at = now + device.lockout_duration
            device.reason = "Hybrid: pre-armed local RoCoF trigger"
            self.event_households.add(customer(building))
            tripped.append({"building": building.idx, "appliance": device.name,
                            "kw": round(device.base_w / 1000, 2), "armed_rocof": round(float(armed_value[i]), 3)})
            count += 1
        if count:
            self.local_trips += count
            fleet.shed_count += count
            fleet.power_dirty = True
            fleet.first_shed_at = now if fleet.first_shed_at is None else fleet.first_shed_at
            fleet._event(now, "shed", f"{count} pre-armed appliances tripped locally (RoCoF {local_rocof:.3f} Hz/s)",
                         trigger="pre-armed local")
            fleet.decisions.append({
                "t": round(now, 2), "kind": "local_trip", "policy": self.name, "f": round(frequency, 4),
                "rocof": round(local_rocof, 3), "chosen": tripped,
                "summary": (f"{count} appliance(s) measured RoCoF {local_rocof:.3f} Hz/s, below the value they were "
                            f"armed with before the event, and switched off locally. No command was needed, so "
                            f"communication delay or loss could not slow them down."),
            })

    def dispatch(self, fleet, now, frequency, rocof, supply, available, load, allow_absorption):
        if self.event_t is None:
            if now + 1e-9 >= self.next_arm:
                self.next_arm = now + self.arm_period_s
                self.plan = self._plan(fleet, now)
            if now + 1e-9 >= self.next_resend:
                self.next_resend = now + self.resend_period_s
                self._arm(fleet, now)
        super().dispatch(fleet, now, frequency, rocof, supply, available, load, allow_absorption)
