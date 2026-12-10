"""
Project Rakshak - Global Configuration & Simulation Constants
Aligned with SDG 11: Sustainable Cities and Communities
"""

import json
from pathlib import Path

from pydantic import BaseModel


class GridConfig(BaseModel):
    # Nominal Grid Parameters
    f0: float = 50.0                # Nominal frequency (Hz)
    H: float = 5.0                  # Grid inertia constant (seconds)
    D: float = 1.0                  # Load damping factor
    # Plant model. "sfr_reheat" is the low-order System Frequency Response model of
    # P. M. Anderson and M. Mirheydar, "A low-order system frequency response model,"
    # IEEE Trans. Power Syst., vol. 5, no. 3, pp. 720-729, 1990. Defaults for T_R,
    # F_H and K_m are the typical reheat-unit values reported in that paper.
    # "two_lag" is the earlier Rakshak governor + turbine lag model, kept for parity.
    plant: str = "sfr_reheat"
    reheat_time_constant: float = 8.0   # T_R (s), Anderson & Mirheydar 1990
    hp_fraction: float = 0.3            # F_H, high-pressure turbine power fraction
    mechanical_gain: float = 0.95       # K_m, mechanical power gain factor
    governor_droop: float = 0.05    # Governor speed regulation (5%)
    governor_time_constant: float = 0.5  # Governor valve lag (s)
    turbine_time_constant: float = 0.4
    governor_deadband_hz: float = 0.03
    up_reserve_pu: float = 0.15
    down_reserve_pu: float = 0.30
    f_collapse: float = 47.5        # Numerical study cutoff; not a universal generator trip setting

    # Protection & Shedding Thresholds
    threshold_smart_shed: float = 49.60   # Rakshak primary shedding threshold (Hz)
    threshold_rocof_severe: float = -0.50 # RoCoF (Hz/s) for predictive early trip
    threshold_recover: float = 49.90      # Grid frequency considered recovered (Hz)

    # UFLS (Under-Frequency Load Shedding) Feeder Stages
    ufls_stages: list[float] = [49.4, 49.2, 49.0, 48.8]

    ufls_relief: list[float] = [0.05, 0.06, 0.07, 0.07]
    ufls_delay_s: float = 0.10  # Illustrative relay dwell
    reference_profile: str = "SRPC task force 2024-03-27, scaled reference-demand emulator"

    # Staggered Restoration Parameters
    restore_spread: float = 40.0   # Max delay spread (seconds) for randomized MAC hashing
    # Secondary frequency control (AGC) and operator restoration, used with the SFR plant.
    # The "two_lag" plant keeps the original open-loop recovery for bit-for-bit parity.
    # Reserves are deployed from t_recover; an integral controller on frequency error
    # (time constant T_I, bias beta = D + K_m/R) replaces the lost generation, ramp-limited
    # to (loss / 30 s). The 270 s window compresses the minutes over which secondary
    # reserves act in practice; the first-minute dynamics are unaffected.
    secondary_control: bool = True
    secondary_time_constant_s: float = 20.0
    # Shed feeders are restored by the operator in steps of at most this share of the
    # area's load, one step every restore_step_s, only while f >= threshold_recover.
    restore_step_pu: float = 0.01
    restore_step_s: float = 2.0
    # After a supply interruption, appliances with a restart lockout (AC compressors) come back
    # after lockout + a per-building delay spread uniformly over this window, so restart
    # delays range over 3-5 min for a 180 s lockout (anti-short-cycle timers differ by unit).
    outage_restart_spread_s: float = 120.0
    restore_hold_s: float = 3.0
    restore_guard_hz: float = 49.85
    dispatch_interval_s: float = 0.5


# Canonical catalog used by Python and the standalone browser demo.
_catalog = Path(__file__).resolve().parents[1] / "frontend" / "appliance-catalog.js"
APPLIANCE_CATALOG = json.loads(
    _catalog.read_text(encoding="utf-8-sig").strip()
    .removeprefix("const APPLIANCE_CATALOG = ").removesuffix(";")
)
