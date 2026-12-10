"""RVCE campus buildings as simulation agents (opt-in, ``ScenarioRequest.campus``).

Each campus building in data/rvce/campus.json carries an equipment inventory built by
tools/campus_inventory.py: documented counts from the NAAC SSR (classrooms, smart boards,
projectors, computer labs, desktops, data centre, Wi-Fi, lifts, hostel rooms), lighting by
the lumen method, and declared densities where no count is published. Every rating comes
from data/rvce/equipment.json with its source. One usage factor, fitted to RVCE's April
2024 BESCOM bill, turns installed equipment into average running units.

Each inventory line becomes one device:
  * essential equipment (teaching displays, data centre, network, lifts, water pumps,
    and everything in the health centre) is tier 0: it sits on the UPS / DG-backed
    circuit, so it stays supplied when a feeder opens (RVCE has 980 kVA of generators);
  * flexible equipment (split ACs, geysers) is tier 2, using the catalog's control rules;
  * everything else (lights, fans, computers, kitchen equipment) is tier 3 base load.
The health centre is on a protected feeder that AUFLS never opens.
"""

import json
from functools import lru_cache
from pathlib import Path

from config import APPLIANCE_CATALOG

ROOT = Path(__file__).resolve().parents[1]
CAMPUS_FILE = ROOT / "data" / "rvce" / "campus.json"
EQUIPMENT_FILE = ROOT / "data" / "rvce" / "equipment.json"
DG_HOURS = 8.0      # declared diesel autonomy for the 980 kVA sets (fuel tank size not published)


@lru_cache(maxsize=1)
def load_campus():
    return json.loads(CAMPUS_FILE.read_text()) if CAMPUS_FILE.exists() else None


@lru_cache(maxsize=1)
def load_equipment():
    return json.loads(EQUIPMENT_FILE.read_text())["items"]


def device_spec(item, building):
    """Simulator spec for one inventory line."""
    ref = load_equipment()[item["key"]]
    tier = 0 if item["essential"] else 2 if item["flexible"] else 3
    base = dict(APPLIANCE_CATALOG.get(ref.get("catalog_key") or "", APPLIANCE_CATALOG["reception"]))
    base.update(name=ref["name"], power_w=ref["watts"], tier=tier, room=building["name"] or "Building",
                source=ref["url"] or ref["source"], basis=ref["source"], evidence_kind=ref["evidence"],
                catalog_key=ref.get("catalog_key") if tier == 2 else "campus_" + item["key"], medical=building.get("essential_building", False) and tier == 0)
    if tier != 2:
        base.update(control="", lockout_s=0, inrush_ratio=1, min_on_s=0)
    return base


def add_campus(fleet, BuildingAgent, SimulatedDevice, ac_share=None):
    """Adds one agent per campus building. ``ac_share`` is kept for API compatibility:
    AC numbers now come from the inventory."""
    data = load_campus()
    if not data:
        return []
    added = []
    start = len(fleet.macro_fleet)
    for k, b in enumerate(x for x in data["buildings"] if x["campus"]):
        idx = start + k
        agent = BuildingAgent(idx, "campus", idx % 4, False, 1.0, fleet.seed, fleet.participation)
        agent.campus = b
        agent.devices = {}
        for item in b.get("inventory", []):
            if item["running"] <= 0:
                continue
            spec = device_spec(item, b)
            if spec["tier"] != 2:
                agent.devices[item["key"]] = SimulatedDevice(item["key"], item["running"], user_wants=True, spec=spec)
                continue
            # Flexible equipment (split ACs, geysers) is modelled unit by unit: one device per
            # running unit (the calibrated average, so a building with 12.4 ACs running has 12
            # units of 1.03 each), each with its own controller: its own trip threshold, restart
            # delay and thermal state. A controller can then pause some of a building's units
            # rather than all of them. Keys carry the catalog key ("ac_01", "heater_03") and the
            # spec keeps catalog_key, so the thermal model and comfort ordering still apply.
            units = max(1, round(item["running"]))
            for u in range(units):
                key = f"{spec['catalog_key']}_{u + 1:02d}"
                agent.devices[key] = SimulatedDevice(key, item["running"] / units, user_wants=True, spec=spec)
        agent.essential_building = bool(b.get("essential_building"))
        # One HT connection: every RVCE building is the same customer, and the institution
        # enrols its flexible equipment. Tenants and shops are separate and not enrolled.
        private = b["use"] in ("tenant", "shop")
        agent.customer_id = f"tenant-{b['id']}" if private else "rvce"
        agent.enrolled = not private
        agent.is_medical = agent.essential_building
        fleet.macro_fleet.append(agent)
        added.append(agent)
    return added


def campus_backup_wh(agent):
    """Energy the UPS / DG can give the building's protected circuit."""
    return agent.critical_w * DG_HOURS
