"""Nadir-Predictive Minimum-Relief Dispatch (NP-MRD).

Decision rule, every dispatch interval:

1. Detect the contingency and estimate the net power deficit from the swing equation
   solved for the imbalance, P = P_m - D*dw - 2H (df/dt)/f0 (Kundur 1994, eq. 3.208;
   the RoCoF-based estimate of Inoue et al. 1997), using an operator-side copy of the
   plant (``nadir_predictor.SFRObserver``) for the unmeasured governor state.
2. Predict the frequency trajectory by integrating the Anderson-Mirheydar (1990) SFR
   model with the same governor dead band and reserve limits as the plant.
3. Find, by a vectorised grid refinement, the smallest additional relief that keeps the
   predicted minimum frequency at or above the first AUFLS stage plus a margin. AUFLS is therefore not triggered when the
   eligible flexible load is sufficient.
4. Choose which appliances supply that relief with a covering 0/1 knapsack
   (Kellerer, Pferschy, Pisinger, "Knapsack Problems", Springer 2004) solved by
   HiGHS through ``scipy.optimize.milp``. The objective is lexicographic:
   first minimise the number of customers newly interrupted (the customer count
   underlying SAIFI, IEEE Std 1366-2022); then minimise the guaranteed deferred energy
   P x L, where L is the appliance's minimum off time (compressor restart lockout),
   an exact lower bound on the energy a curtailment defers; then prefer appliances
   with the most thermal or charging slack (priority stack, Lu 2012; least laxity,
   Xu et al. 2016).
5. Restore curtailed appliances when the predicted minimum frequency including the
   restart pickup (rated power x inrush ratio, conservatively held) stays above the
   protection target plus a hysteresis. Appliances that have left their comfort
   band are considered first.

Over an impaired channel every curtailment command carries its send time, and the
appliance discards an "off" command older than ``command_ttl_s`` (5 s). A curtailment
computed from frequency measured that long ago arrives after the nadir it was meant to
contain; without acknowledgements, applying it late only adds relief the controller has
already re-planned around. A restore command older than the TTL is obeyed only while the
appliance's own frequency reading is in the normal band (>= 49.90 Hz).

Critical (tier 0) and essential (tier 1) loads are never candidates; only enrolled,
consenting, supported flexible (tier 2) appliances can be curtailed.
"""

import numpy as np
from scipy import sparse
from scipy.optimize import Bounds, LinearConstraint, milp

from nadir_predictor import SFRObserver
from policies.base import customer, DispatchPolicy
from policies.comms import CommandChannel
from policies.heuristic import manage_absorption


class NadirPredictivePolicy(DispatchPolicy):
    name = "np_mrd"
    uses_ufls = True
    dispatches = True

    def __init__(self, margin_hz=0.05, restore_hysteresis_hz=0.05, actuation_delay_s=0.0,
                 inertia_error=0.0, detect_hz=0.02, comm_latency_s=0.0, comm_jitter_s=0.0,
                 comm_loss=0.0, seed=0, command_ttl_s=5.0, predictor_gain=None):
        self.comm = (comm_latency_s, comm_jitter_s, comm_loss, seed)
        self.predictor_gain = predictor_gain    # operator's K_m if it differs from the plant's
        self.command_ttl_s = command_ttl_s
        self.margin_hz = margin_hz
        self.restore_hysteresis_hz = restore_hysteresis_hz
        self.actuation_delay_s = actuation_delay_s
        self.inertia_error = inertia_error      # fractional error in the operator's H estimate
        self.detect_hz = detect_hz

    # ------------------------------------------------------------------ state
    def reset(self, fleet, cfg):
        latency, jitter, loss, seed = self.comm
        self.channel = CommandChannel(latency, jitter, loss, seed)
        # The controller plans with the nominal (mean) delivery delay.
        self.actuation_delay_s = max(self.actuation_delay_s, latency + jitter / 2)
        self.model_cfg = cfg if self.predictor_gain is None else cfg.model_copy(
            update={"mechanical_gain": self.predictor_gain})
        self.observer = SFRObserver(self.model_cfg, inertia_error=self.inertia_error)
        self.threshold_hz = cfg.ufls_stages[0]
        self.event_t = None
        self.f_start = None
        self.in_flight = []          # (effective time, deficit change pu) not yet applied
        self.event_households = set()
        self.last_prediction = None
        self.seen_ufls_w = 0.0
        self.normal_band_hz = cfg.threshold_recover      # 49.90 Hz, lower edge of the IEGC band
        self.went_low = self.back_in_band = False
        self.expired_commands = 0
        self.held_restores = 0
        self.resend = {}             # id(device) -> (building, device, resend until): pauses not yet confirmed
        self.resent_commands = 0

    def _pending(self, now):
        """Commanded change not yet visible in the observer's 1 s averaged deficit: all of
        it before the expected delivery, then the share of the averaging window that still
        holds samples taken before delivery (otherwise it would be counted twice)."""
        window = self.observer.window_s
        self.in_flight = [(t, p) for t, p in self.in_flight if t + window > now]
        return sum(p * min(1.0, (t + window - now) / window) for t, p in self.in_flight)

    # ----------------------------------------------------------------- policy
    def dispatch(self, fleet, now, frequency, rocof, supply, available, load, allow_absorption):
        observer = self.observer
        if self.event_t is None:
            if self.f_start is None:
                self.f_start = frequency
                observer.set_equilibrium(frequency)
            if frequency < self.f_start - self.detect_hz or rocof < -0.05:
                self.event_t = now
                observer.p_net_history = []
                self.went_low = self.back_in_band = False
        if self.event_t is not None:
            # Two phases: holding frequency just above AUFLS until reserves act, then recovery.
            # Once frequency has come back into the normal band, restoration must keep it there.
            self.went_low = self.went_low or frequency < self.normal_band_hz
            self.back_in_band = self.back_in_band or (self.went_low and frequency >= self.normal_band_hz)
        ufls_w = sum(fleet.ufls_relief_w)
        if ufls_w > self.seen_ufls_w + 1e-9:
            # AUFLS operated since the last tick: subtract its known relief.
            observer.update(now, frequency, rocof)
            observer.reset_estimate(observer.deficit() - (ufls_w - self.seen_ufls_w) / fleet.baseline_macro_w)
            self.seen_ufls_w = ufls_w
        observer.update(now, frequency, rocof)

        enrolled = [
            (building, device) for building in fleet.macro_fleet
            if building.enrolled and building.energized
            for device in building.devices.values() if device.tier == 2 and device.control and device.consent
        ]
        if self.event_t is None:
            manage_absorption(fleet, now, frequency, supply, load, enrolled, allow_absorption)
            fleet.audit = {"reason": "Monitoring frequency", "target_w": 0, "available_flexible_w": 0,
                           "policy": self.name}
            return

        self._resend_pauses(fleet, now)
        candidates = [(b, d) for b, d in enrolled if d.is_on and d.eligible(now) and not d.absorbing
                      and id(d) not in self.resend]
        available_w = sum(d.base_w for _, d in candidates)
        deficit = observer.deficit() + self._pending(now)
        target = self.threshold_hz + self.margin_hz
        # If frequency is already below the target, the best achievable objective is to
        # arrest the decline at the present value.
        effective_target = min(target, frequency - 0.01)
        base = float(observer.predict_minimum(0.0, delay_s=self.actuation_delay_s, deficit=deficit)[0])
        relief_pu = 0.0
        if base < effective_target:
            # Relief beyond the estimated deficit cannot raise the nadir further without
            # creating a surplus (swing-equation balance), so it is capped there.
            max_pu = max(min(available_w / fleet.baseline_macro_w, max(deficit, 0.0) + 0.01), 1e-6)
            relief_pu, _, _ = self._relief(effective_target, max_pu, deficit)
        self.last_prediction = {"time": round(now, 2), "predicted_min_hz": round(base, 3),
                                "target_hz": round(target, 3),
                                "disturbance_estimate_pu": round(deficit, 4)}
        fleet.audit = {
            "reason": "Predicted nadir below AUFLS stage 1 + margin" if relief_pu > 0 else "Prediction within limits",
            "policy": self.name, "target_w": round(relief_pu * fleet.baseline_macro_w),
            "available_flexible_w": round(available_w), **self.last_prediction,
        }
        if relief_pu > 1e-6:
            self._context = {"f": frequency, "rocof": rocof, "deficit": deficit, "base": base,
                             "target": target, "effective_target": effective_target,
                             "available_w": available_w, "relief_pu": relief_pu}
            delivered = self._shed(fleet, now, frequency, candidates, relief_pu * fleet.baseline_macro_w)
            if self.actuation_delay_s == 0:
                observer.reset_estimate(observer.deficit() - delivered / fleet.baseline_macro_w)
        elif base >= target + self.restore_hysteresis_hz:
            picked = self._restore(fleet, now, frequency, enrolled, deficit)
            if picked and self.actuation_delay_s == 0:
                observer.reset_estimate(observer.deficit() + picked / fleet.baseline_macro_w)
        if (frequency >= 49.9 and abs(rocof) < 0.01 and not self.in_flight
                and not any(d.shed_at is not None for _, d in enrolled)):
            self.event_t = None   # event over; resume monitoring
            self.f_start = None
        fleet._update_recovery(now, [d for _, d in enrolled if d.shed_at is not None])

    def _relief(self, target, max_pu, deficit):
        lo, hi = 0.0, max_pu
        for _ in range(3):
            grid = np.linspace(lo, hi, 33)
            minima = self.observer.predict_minimum(-grid, delay_s=self.actuation_delay_s, deficit=deficit)
            ok = np.nonzero(minima >= target)[0]
            if len(ok) == 0:
                # Target out of reach (relief arrives too late to lift the minimum that far):
                # stop where more relief no longer raises the predicted minimum.
                target = float(minima[-1]) - 1e-3
                ok = np.nonzero(minima >= target)[0]
            j = ok[0]
            lo, hi = (grid[j - 1] if j > 0 else 0.0), grid[j]
            if hi - lo <= 2e-4:
                break
        return float(hi), None, None

    EXACT_LIMIT = 2000   # appliances; above this, the customer count is solved by sorting (see _select_large)

    def _select(self, candidates, target_w, now):
        """Covering knapsack: min new customers interrupted, then thermal/charging slack."""
        n = len(candidates)
        if n > self.EXACT_LIMIT:
            return self._select_large(candidates, target_w, now)
        households = sorted({customer(b) for b, _ in candidates}, key=str)
        index = {h: j for j, h in enumerate(households)}
        m = len(households)
        risk = np.array([d.thermal.comfort_risk(now) if getattr(d, "thermal", None) else 0.5
                         for _, d in candidates])
        locked = np.array([d.base_w * d.lockout_duration for _, d in candidates])
        locked = locked / locked.max() if locked.max() > 0 else locked
        # Strict lexicographic weights: each lower objective sums to < one unit of the next.
        e1 = 1.0 / (n + 1)
        e2 = e1 / (n + 1)
        household_cost = np.array([0.0 if h in self.event_households else 1.0 for h in households])
        c = np.concatenate([e1 * locked + e2 * risk, household_cost])
        power = np.array([d.base_w for _, d in candidates])
        cover = sparse.csr_matrix(np.concatenate([power, np.zeros(m)])[None, :])
        # x_i <= y_customer(i): sparse, two non-zeros per appliance (scales to 10^5 appliances).
        cols = np.array([index[customer(b)] for b, _ in candidates]) + n
        link = sparse.csr_matrix((np.tile([1.0, -1.0], n), (np.repeat(np.arange(n), 2),
                                  np.column_stack([np.arange(n), cols]).ravel())), shape=(n, n + m))
        constraints = [LinearConstraint(cover, [target_w], [np.inf]),
                       LinearConstraint(link, -np.inf, 0.0)]
        result = milp(c, constraints=constraints, integrality=np.ones(n + m),
                      bounds=Bounds(0, 1), options={"time_limit": 0.5})
        if result.x is not None and result.status in (0, 1):
            return [candidates[i] for i in range(n) if result.x[i] > 0.5]
        # Fallback: greedy by power density then slack.
        chosen, total = [], 0.0
        for i in sorted(range(n), key=lambda i: (-power[i], locked[i], risk[i])):
            if total >= target_w:
                break
            chosen.append(candidates[i])
            total += power[i]
        return chosen

    def _select_large(self, candidates, target_w, now):
        """Large fleets. The first objective, the fewest new customers, is solved exactly: once a
        customer is interrupted its other appliances cost nothing in that objective, so the
        least number of new customers is the smallest k for which the customers already
        interrupted plus the k new customers with the most flexible power cover the target.
        Within the chosen customers, appliances are taken in order of guaranteed deferred
        energy per watt (then comfort risk) and surplus appliances are dropped; this second
        step is a greedy heuristic, not the exact lexicographic optimum."""
        power = np.array([d.base_w for _, d in candidates])
        locked = np.array([d.base_w * d.lockout_duration for _, d in candidates])
        risk = np.array([d.thermal.comfort_risk(now) if getattr(d, "thermal", None) else 0.5
                         for _, d in candidates])
        owner = [customer(b) for b, _ in candidates]
        per_customer = {}
        for i, h in enumerate(owner):
            per_customer[h] = per_customer.get(h, 0.0) + power[i]
        free = {h for h in per_customer if h in self.event_households}
        covered = sum(per_customer[h] for h in free)
        chosen_customers = set(free)
        for h in sorted((h for h in per_customer if h not in free), key=lambda h: (-per_customer[h], str(h))):
            if covered >= target_w:
                break
            chosen_customers.add(h)
            covered += per_customer[h]
        pool = [i for i in range(len(candidates)) if owner[i] in chosen_customers]
        pool.sort(key=lambda i: (locked[i] / max(power[i], 1e-9), risk[i]))
        picked, total = [], 0.0
        for i in pool:
            if total >= target_w:
                break
            picked.append(i)
            total += power[i]
        # Every new customer must keep at least one appliance, or a smaller cover would exist;
        # drop other surplus appliances, the most deferred energy first.
        count = {}
        for i in picked:
            count[owner[i]] = count.get(owner[i], 0) + 1
        keep = set(picked)
        for i in sorted(picked, key=lambda i: -locked[i]):
            if total - power[i] >= target_w and (owner[i] in free or count[owner[i]] > 1):
                keep.discard(i)
                total -= power[i]
                count[owner[i]] -= 1
        return [candidates[i] for i in picked if i in keep]

    def _shed(self, fleet, now, frequency, candidates, target_w):
        if not candidates:
            return 0.0
        if sum(d.base_w for _, d in candidates) <= target_w:
            chosen = candidates
        else:
            chosen = self._select(candidates, target_w, now)
        relief_w = 0.0
        reasons = []
        for building, device in chosen:
            reasons.append({
                "building": building.idx, "appliance": device.name, "kw": round(device.base_w / 1000, 2),
                "new_customer": customer(building) not in self.event_households,
                "customer": str(customer(building)),
                "min_off_s": device.lockout_duration,
                "deferred_kwh_bound": round(device.base_w * device.lockout_duration / 3.6e6, 3),
                "comfort_risk": round(device.thermal.comfort_risk(now), 3) if getattr(device, "thermal", None) else None,
            })
            relief_w += device.base_w
            self._send(fleet, now, "off", building, device)
            self.event_households.add(customer(building))
        self._record_shed(fleet, now, candidates, target_w, relief_w, reasons)
        if self.actuation_delay_s > 0:
            self.in_flight.append((now + self.actuation_delay_s, -relief_w / fleet.baseline_macro_w))
        if self.channel.loss > 0:
            until = now + self.actuation_delay_s + self.observer.window_s
            for building, device in chosen:
                self.resend[id(device)] = (building, device, until)
        fleet.shed_count += len(chosen)
        fleet.power_dirty = True
        if fleet.first_shed_at is None:
            fleet.first_shed_at = now
        fleet.audit["actual_relief_w"] = round(relief_w)
        fleet.largest_relief_shortfall_w = max(fleet.largest_relief_shortfall_w, target_w - relief_w)
        fleet._event(now, "shed",
                     f"NP-MRD shed {len(chosen)} loads in {len({customer(b) for b, _ in chosen})} customers "
                     f"({relief_w / 1000:.1f} kW) at {frequency:.2f} Hz; predicted nadir "
                     f"{self.last_prediction['predicted_min_hz']:.3f} Hz",
                     target_w=round(target_w), delivered_w=round(relief_w), trigger="predicted nadir")
        return relief_w

    def _record_shed(self, fleet, now, candidates, target_w, relief_w, reasons):
        ctx = getattr(self, "_context", None)
        if ctx is None:
            return
        base_pu = fleet.baseline_macro_w
        delivered_pu = relief_w / base_pu
        with_min = float(self.observer.predict_minimum(-delivered_pu, delay_s=self.actuation_delay_s,
                                                       deficit=ctx["deficit"])[0])
        stages = [k for k, thr in enumerate(fleet.cfg.ufls_stages)
                  if ctx["base"] <= thr and not fleet.ufls_feeder_tripped[k]]
        blocks = sum(len(fleet.stage_blocks[k]) for k in stages)
        avoided = (f"Without action the model predicted a minimum of {ctx['base']:.3f} Hz, so AUFLS stage"
                   f"{'s' if len(stages) > 1 else ''} {', '.join(str(k + 1) for k in stages)} would open "
                   f"{blocks} feeder blocks.") if stages else (
                   f"Without action the model predicted {ctx['base']:.3f} Hz, below the {ctx['target']:.2f} Hz target.")
        new_customers = len({r["customer"] for r in reasons if r["new_customer"]})
        fleet.decisions.append({
            "t": round(now, 2), "kind": "shed", "policy": self.name,
            "f": round(ctx["f"], 3), "rocof": round(ctx["rocof"], 3),
            "deficit_pu": round(ctx["deficit"], 4), "deficit_kw": round(ctx["deficit"] * base_pu / 1000, 1),
            "target_hz": round(ctx["target"], 3), "predicted_min_without": round(ctx["base"], 3),
            "predicted_min_with": round(with_min, 3),
            "relief_requested_kw": round(target_w / 1000, 2), "relief_delivered_kw": round(relief_w / 1000, 2),
            "eligible_kw": round(ctx["available_w"] / 1000, 1), "eligible_appliances": len(candidates),
            "eligible_customers": len({customer(b) for b, _ in candidates}),
            "chosen": reasons, "delay_s": self.actuation_delay_s,
            "traj_step_s": 0.25,
            "traj_without": self.observer.trajectory_series(ctx["deficit"], 0.0, 0.0),
            "traj_with": self.observer.trajectory_series(ctx["deficit"], -delivered_pu, self.actuation_delay_s),
            "counterfactual": avoided,
            "summary": (f"Asked for the smallest relief keeping the predicted minimum at or above "
                        f"{ctx['target']:.2f} Hz: {target_w / 1000:.1f} kW. Chose {len(reasons)} appliance(s) in "
                        f"{len({r['customer'] for r in reasons})} customer(s) ({new_customers} newly affected; RVCE counts as one) out of "
                        f"{len(candidates)} eligible, preferring fewest new customers, then least guaranteed "
                        f"deferred energy, then most comfort slack."),
        })
        self._context = None

    def _restore(self, fleet, now, frequency, enrolled, deficit):
        pending = [(b, d) for b, d in enrolled if d.shed_at is not None]
        if not pending:
            return 0.0
        ready = [(b, d) for b, d in pending if now >= d.restore_at and d.can_turn_on(now)]
        if not ready:
            return 0.0
        ready.sort(key=lambda pair: (
            -(pair[1].thermal.must_restore() if getattr(pair[1], "thermal", None) else False),
            -(pair[1].thermal.comfort_risk(now) if getattr(pair[1], "thermal", None) else 0.5),
            pair[1].shed_at, pair[0].idx))
        # Restart pickup held at rated power x inrush ratio (conservative).
        pickups = np.cumsum([d.base_w * d.inrush_ratio for _, d in ready]) / fleet.baseline_macro_w
        minima = self.observer.predict_minimum(pickups, delay_s=self.actuation_delay_s, deficit=deficit)
        floor = self.threshold_hz + self.margin_hz + self.restore_hysteresis_hz
        band_phase = self.back_in_band
        if band_phase:
            # Recovery phase: reconnect only while frequency is in the normal band (CERC IEGC
            # 49.90-50.05 Hz), and only as much as keeps the predicted dip within 0.10 Hz of it,
            # so restored appliances do not drag frequency back down while reserves ramp up.
            if frequency < self.normal_band_hz:
                fleet.recovery["blocked"] = len(ready)
                return 0.0
            protection_floor, floor = floor, max(floor, self.normal_band_hz - 0.10)
        count = int(np.argmin(minima >= floor)) if not np.all(minima >= floor) else len(ready)
        single = False
        if band_phase and count == 0 and minima[0] >= protection_floor:
            count = 1     # always allow one appliance per step, so large single loads are not stranded
            single, floor = True, protection_floor
        if count == 0:
            fleet.recovery["blocked"] = len(ready)
            return 0.0
        restored = 0
        picked_w = 0.0
        for building, device in ready[:count]:
            if getattr(device, "restore_sent", None) is not None and now - device.restore_sent < 2.0:
                continue
            self.in_flight.append((now + self.actuation_delay_s, device.base_w / fleet.baseline_macro_w))
            device.restore_sent = now
            self._send(fleet, now, "on", building, device)
            restored += 1
            picked_w += device.base_w
        if restored:
            fleet.restore_count += restored
            fleet.last_restore_at = now
            fleet._event(now, "restore", f"NP-MRD reconnect command for {restored} loads at {frequency:.2f} Hz")
            fleet.decisions.append({
                "t": round(now, 2), "kind": "restore", "policy": self.name, "f": round(frequency, 3),
                "count": restored, "kw": round(picked_w / 1000, 2),
                "predicted_min_with_pickup": round(float(minima[count - 1]), 3), "floor_hz": round(floor, 3),
                "buildings": [b.idx for b, _ in ready[:count]],
                "summary": (f"Reconnected {restored} appliance(s) ({picked_w / 1000:.1f} kW). With their restart surge "
                            f"the predicted minimum stays at {float(minima[count - 1]):.3f} Hz, above the "
                            + (f"{floor:.2f} Hz protection floor (one appliance per step is always allowed "
                               f"once frequency is back in the normal band, so large loads are not stranded)"
                               if single else f"{floor:.2f} Hz restoration floor")
                            + "; the most comfort-urgent go first."),
            })
        return picked_w

    # ------------------------------------------------------------- actuation
    def _resend_pauses(self, fleet, now):
        """The channel has no acknowledgement, so a lost pause would only show up once the
        relief it was counted for failed to appear in the averaged deficit. Each cycle, pauses
        whose relief is still counted as in flight are therefore sent again; a pause is
        idempotent (an appliance already off ignores it), so a duplicate does no harm."""
        if not self.resend:
            return
        self.resend = {k: v for k, v in self.resend.items() if v[2] > now}
        for building, device, _ in self.resend.values():
            self.channel.send(now, ("off", building, device, now))
            self.resent_commands += 1

    def _send(self, fleet, now, action, building, device):
        if self.channel.ideal:
            self._apply(fleet, now, action, building, device)
        else:
            self.channel.send(now, (action, building, device, now))

    def on_step(self, fleet, now, frequency):
        self.observer.track(now, frequency)
        self.local_hz = frequency
        for action, building, device, sent in self.channel.due(now):
            self._apply(fleet, now, action, building, device, sent)

    def _apply(self, fleet, now, action, building, device, sent=None):
        fleet.power_dirty = True
        if action == "off":
            if sent is not None and now - sent > self.command_ttl_s:
                self.expired_commands += 1     # stale curtailment: the appliance ignores it
                return
            if not (building.energized and device.is_on and device.eligible(now)):
                return
            device.turn_off(now)
            device.absorbing = False
            device.reason = "NP-MRD: minimum relief to keep predicted nadir above AUFLS stage 1"
            if device.user_wants:
                device.shed_at = now
                device.restore_at = now + device.lockout_duration
            return
        device.restore_sent = None
        if (sent is not None and now - sent > self.command_ttl_s
                and getattr(self, "local_hz", self.normal_band_hz) < self.normal_band_hz):
            # A stale reconnection is obeyed only if the appliance's own frequency reading is
            # back in the normal band; otherwise it could land during the dip it was not
            # meant for. The appliance stays paused and the controller re-sends later.
            self.held_restores += 1
            return
        if device.shed_at is None or not building.energized or not device.can_turn_on(now):
            return
        if device.turn_on(now):
            device.reason = "NP-MRD: restored; predicted frequency stays above protection target"
            device.longest_pause_s = max(device.longest_pause_s, now - device.shed_at)
            device.shed_seconds += now - device.shed_at
            device.shed_at = None
            device.edge_tripped = False

