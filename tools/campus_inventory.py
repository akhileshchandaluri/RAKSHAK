"""Equipment inventory for every RVCE campus building, calibrated to the April 2024 bill.

Counts, in order of evidence:
  * documented totals from the NAAC SSR 2024 (facts.json "ict"): 122 classrooms,
    95 smart boards, 27 projectors, 14 seminar halls, 155 laboratories (73 computer labs),
    2,499 desktops, 11 servers + 1 HPC server, 140 Wi-Fi access points, 9 lifts,
    1,185 boys' hostel rooms and 95 girls' hostel rooms;
    these are shared out between buildings by floor area (largest-remainder rounding),
    with computer labs weighted towards buildings whose names say so;
  * lighting from the lumen method (equipment.json "lighting");
  * declared densities for items with no public count (equipment.json
    "declared_densities"), flagged as assumptions.

Ratings come from data/rvce/equipment.json, each with its source.

Calibration (one fitted number): the April 2024 campus consumption (HT import minus
sub-metered tenants plus rooftop solar used on campus, facts.json "meter") equals
720 h x (always-on load + u x every other connected load) over RVCE buildings.
u is the average fraction of installed equipment running. The fit assumes the hostels
are on the same HT connection.
"""

import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EQUIPMENT = json.loads((ROOT / "data" / "rvce" / "equipment.json").read_text())
ITEMS = EQUIPMENT["items"]
DENS = EQUIPMENT["declared_densities"]
LIGHT = EQUIPMENT["lighting"]
# Equipment that runs around the clock: the usage factor does not apply to it.
ALWAYS_ON = {"server", "hpc", "wifi_ap", "vaccine_fridge", "fridge", "patient_monitor",
             "exit_sign", "cctv_camera", "ult_freezer"}
COMPUTING = re.compile(r"comput|\bcs\b|cs lab|aiml|information|lab", re.I)


def apportion(total, weights):
    """Integer shares of `total` proportional to `weights` (largest remainder)."""
    s = sum(weights)
    if total <= 0 or s <= 0:
        return [0] * len(weights)
    raw = [total * w / s for w in weights]
    out = [math.floor(r) for r in raw]
    order = sorted(range(len(raw)), key=lambda i: raw[i] - out[i], reverse=True)
    for i in order[: total - sum(out)]:
        out[i] += 1
    return out


def lamps(area, use):
    lux = LIGHT["illuminance_lux"].get(use, 200)
    per_lamp = ITEMS["led_tube"]["lumens"] * LIGHT["utilisation_factor"] * LIGHT["maintenance_factor"]
    return math.ceil(lux * area / per_lamp)


def area_of(b):
    return b.get("energy_floor_area_m2", b["floor_area_m2"])


def add(inv, key, count, basis):
    if count <= 0:
        return
    for it in inv:
        if it["key"] == key:
            it["count"] += int(count)
            it["basis"] += "; " + basis
            return
    inv.append({"key": key, "count": int(count), "basis": basis})


def assign(buildings, facts):
    """Adds ``inventory`` and ``rooms`` to campus buildings; returns the calibration record."""
    ict = facts["ict"]
    campus = [b for b in buildings if b["campus"] and b["use"] not in ("construction", "shelter")]
    # Tenants (post office, bank) are sub-metered on LT and removed from RVCE's bill.
    rvce = [b for b in campus if b["institution"] == "RVCE" and b["use"] != "tenant"]
    acad = [b for b in rvce if b["use"] == "academic"]
    for b in buildings:
        if b["campus"]:
            b["inventory"], b["rooms"] = [], {}

    # --- documented teaching and computing spaces, shared by floor area ---------------
    w_area = [area_of(b) for b in acad]
    w_comp = [area_of(b) * (4 if COMPUTING.search(b["name"] or "") else 1) for b in acad]
    shares = {
        "classrooms": apportion(ict["classrooms"], w_area),
        "seminar_halls": apportion(ict["seminar_halls"], w_area),
        "computer_labs": apportion(ict["computer_labs"], w_comp),
        "other_labs": apportion(ict["laboratories"] - ict["computer_labs"], w_area),
    }
    smart = apportion(ict["smart_boards"], shares["classrooms"])
    desktops = apportion(ict["desktops"], shares["computer_labs"])
    doc = "RVCE NAAC SSR 2024 count, shared by floor area"
    for k, b in enumerate(acad):
        b["rooms"] = {name: shares[name][k] for name in shares}
        add(b["inventory"], "smart_board", smart[k], doc)
        add(b["inventory"], "projector", shares["classrooms"][k] - smart[k], doc + " (classrooms without a smart board)")
        add(b["inventory"], "desktop", desktops[k], doc + " (computer labs, 1:2 computer-student ratio)")
        add(b["inventory"], "split_ac", shares["seminar_halls"][k] * DENS["ac_per_seminar_hall"]
            + shares["computer_labs"][k] * DENS["ac_per_computer_lab"], "Declared: per seminar hall and computer lab")

    # Data centre: 11 servers + 1 HPC (SSR), placed in the largest Central Computing Hub.
    hubs = [b for b in rvce if re.search(r"central computing", b["name"] or "", re.I)] or acad
    hub = max(hubs, key=area_of)
    add(hub["inventory"], "server", ict["data_centre_servers"], "RVCE NAAC SSR 2024: data centre (location: Central Computing Hub, assumed)")
    add(hub["inventory"], "hpc", ict["hpc_servers"], "RVCE NAAC SSR 2024: data centre")
    add(hub["inventory"], "split_ac", DENS["ac_data_centre"], "Declared: data centre cooling")
    hub["rooms"]["data_centre"] = 1

    # Wi-Fi access points (140, SSR) over all RVCE buildings; 9 lifts (SSR) in the largest
    # buildings of three or more floors.
    for b, n in zip(rvce, apportion(ict["wifi_access_points"], [area_of(b) for b in rvce])):
        add(b["inventory"], "wifi_ap", n, doc)
    tall = sorted((b for b in rvce if b["floors"] >= 3), key=area_of, reverse=True)[: facts["other"]["lifts"]]
    for b in tall:
        add(b["inventory"], "lift", 1, "RVCE: 9 lifts (website / SSR); placed in the largest multi-storey blocks (assumed)")

    # --- hostels ------------------------------------------------------------------------
    hostels = [b for b in rvce if b["use"] == "hostel"]
    girls = [b for b in hostels if re.search(r"jubli|jubilee", b["name"] or "", re.I)]
    boys = [b for b in hostels if b not in girls]
    rooms = dict(zip(map(id, boys), apportion(facts["hostels"]["boys"]["rooms"], [area_of(b) for b in boys])))
    rooms.update(dict(zip(map(id, girls), apportion(facts["hostels"]["girls_on_campus"]["rooms"], [area_of(b) for b in girls]))))
    for b in hostels:
        n = rooms[id(b)]
        b["rooms"]["hostel_rooms"] = n
        add(b["inventory"], "ceiling_fan", n * DENS["hostel_fans_per_room"], "Hostel rooms (SSR), one fan per room (declared)")
        add(b["inventory"], "geyser", b["floors"] * DENS["hostel_geysers_per_floor"], "Declared: two backup geysers per floor (solar water heaters are primary)")
        add(b["inventory"], "water_pump", DENS["hostel_pumps_per_block"], "Declared: one supply pump per hostel block")

    # --- everything else, and lighting and fans everywhere ------------------------------
    for b in campus:
        a, use = area_of(b), b["use"]
        add(b["inventory"], "led_tube", lamps(a, use), "Lumen method at the recommended illuminance (equipment.json)")
        if use not in ("hostel",):
            add(b["inventory"], "ceiling_fan", round(a / DENS["fan_floor_area_m2"]), "Declared: one fan per 10 m2 of floor")
        if use == "admin":
            add(b["inventory"], "split_ac", round(a / DENS["ac_admin_floor_area_m2"]), "Declared: offices, one AC per 60 m2")
            add(b["inventory"], "desktop", round(a / 40), "Declared: one office computer per 40 m2")
        if use == "library":
            add(b["inventory"], "split_ac", round(a / DENS["ac_library_floor_area_m2"]), "Declared: reading halls, one AC per 150 m2")
        if use == "food":
            add(b["inventory"], "fridge", max(1, round(a / DENS["fridge_food_floor_area_m2"])), "Declared: one refrigerator per 120 m2")
            add(b["inventory"], "microwave", DENS["microwave_per_food_outlet"], "Declared: per food outlet")
        if use == "residential":
            homes = max(1, round(a / DENS["staff_quarters_floor_area_per_home_m2"]))
            b["rooms"]["homes"] = homes
            add(b["inventory"], "geyser", homes, "Declared: one geyser per staff home")
        if use == "tenant":
            add(b["inventory"], "desktop", max(2, round(a / 40)), "Declared: counters and offices, one computer per 40 m2")
        # Essential safety equipment in every building: exit signage and CCTV.
        add(b["inventory"], "exit_sign", b["floors"] * DENS["exit_signs_per_floor"], "Declared: two exit signs per floor (NBC egress signage)")
        add(b["inventory"], "cctv_camera", max(1, round(a / DENS["cctv_floor_area_m2"])), "Declared: one camera per 400 m2 of floor")
        for name, n in DENS["ult_freezers"].items():
            if (b["name"] or "") == name and b is max((x for x in campus if x["name"] == name), key=area_of):
                add(b["inventory"], "ult_freezer", n, "Declared: research sample freezers in this department")
        if use == "health":
            for key, n in (("vaccine_fridge", 1), ("o2_concentrator", 1), ("patient_monitor", 2), ("split_ac", 1)):
                add(b["inventory"], key, n, "Declared: campus health centre minimum equipment")
        # RV University and other institutions share the campus but not RVCE's documented
        # counts or meter: transfer RVCE's per-square-metre densities.
    rvce_acad_area = sum(area_of(b) for b in acad)
    # RVCE's air conditioners in teaching buildings: seminar halls and computer labs.
    rvce_acad_acs = ict["seminar_halls"] * DENS["ac_per_seminar_hall"] + ict["computer_labs"] * DENS["ac_per_computer_lab"]
    for b in campus:
        if b["institution"] != "RVCE" and b["use"] == "academic":
            ratio = area_of(b) / rvce_acad_area
            for key, total in (("smart_board", ict["smart_boards"]), ("projector", ict["led_projectors"]),
                               ("desktop", ict["desktops"]), ("wifi_ap", ict["wifi_access_points"]),
                               ("split_ac", rvce_acad_acs)):
                add(b["inventory"], key, round(total * ratio), "RV University: RVCE density per m2 transferred (no public count)")
            if b["floors"] >= 4:
                add(b["inventory"], "lift", 1, "Declared: one passenger lift per RV University block of four or more floors (count not published)")

    # --- calibration to the April 2024 bill ---------------------------------------------
    meter = facts["meter"]
    target_kw = meter["campus_consumption_kwh"] / meter["hours"]
    always = other = 0.0
    for b in rvce:
        for it in b["inventory"]:
            w = it["count"] * ITEMS[it["key"]]["watts"]
            if it["key"] in ALWAYS_ON:
                always += w
            else:
                other += w
    u = (target_kw * 1000 - always) / other
    # Tenants: their own factor, fitted to the LT sub-meter reading on the same bill.
    tenants = [b for b in campus if b["use"] == "tenant"]
    t_all = sum(it["count"] * ITEMS[it["key"]]["watts"] for b in tenants for it in b["inventory"] if it["key"] not in ALWAYS_ON)
    t_on = sum(it["count"] * ITEMS[it["key"]]["watts"] for b in tenants for it in b["inventory"] if it["key"] in ALWAYS_ON)
    u_tenant = max(0.0, (meter["lt_tenant_kwh"] / meter["hours"] * 1000 - t_on) / t_all) if t_all else u
    # The health centre is protected: its equipment is assumed always available (u = 1
    # would overstate use; it shares the campus factor except always-on medical items).
    for b in (x for x in buildings if x["campus"]):
        b["essential_building"] = b["use"] == "health"
        if b["use"] == "shelter":
            b["inventory"] = []
        conn = ess = avg = ess_avg = 0.0
        for it in b["inventory"]:
            spec = ITEMS[it["key"]]
            frac = 1.0 if it["key"] in ALWAYS_ON else (u_tenant if b["use"] == "tenant" else u)
            it.update(watts=spec["watts"], essential=bool(spec["essential"] or b["essential_building"]),
                      flexible=bool(spec["flexible"] and not b["essential_building"]),
                      running=round(it["count"] * frac, 3))
            conn += it["count"] * spec["watts"]
            avg += it["running"] * spec["watts"]
            if it["essential"]:
                ess += it["count"] * spec["watts"]
                ess_avg += it["running"] * spec["watts"]
        b["connected_kw"] = round(conn / 1000, 2)
        b["essential_kw"] = round(ess / 1000, 2)
        b["essential_average_kw"] = round(ess_avg / 1000, 2)
        b["average_kw"] = round(avg / 1000, 2)
        b["annual_kwh"] = round(avg / 1000 * 8760)
        b["energy_basis"] = ("Equipment inventory x rating x usage factor fitted to the LT sub-meter (bank, post office, BSNL) on RVCE's April 2024 bill"
                             if b["use"] == "tenant" else
                             "Equipment inventory x rating x usage factor fitted to RVCE's April 2024 BESCOM bill"
                             if b["institution"] == "RVCE" else
                             "Equipment inventory (RVCE densities) x usage factor fitted to RVCE's bill; not on RVCE's meter")
    rvce_avg = sum(b["average_kw"] for b in rvce)
    return {
        "usage_factor": round(u, 4),
        "tenant_usage_factor": round(u_tenant, 4),
        "target_average_kw": round(target_kw, 1),
        "model_average_kw": round(rvce_avg, 1),
        "always_on_kw": round(always / 1000, 1),
        "rvce_connected_kw": round(sum(b["connected_kw"] for b in rvce), 1),
        "rvce_essential_connected_kw": round(sum(b["essential_kw"] for b in rvce), 1),
        "rvce_essential_average_kw": round(sum(b["essential_average_kw"] for b in campus if b["institution"] == "RVCE"), 1),
        "contract_demand_kva": meter["contract_demand_kva"],
        "recorded_max_demand_kva": meter["recorded_max_demand_kva"],
        "dg_kva": facts["backup"]["generators_kva"],
        "basis": "u fitted so that 720 h x (always-on + u x rest) equals April 2024 campus consumption "
                 f"({meter['campus_consumption_kwh']:,} kWh = HT import - LT tenants + solar used on campus)",
    }
