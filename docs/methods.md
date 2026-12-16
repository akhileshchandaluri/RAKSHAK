# Methods, sources and open verification items

This file lists every model in Rakshak v2, the source it comes from, and what is a declared assumption. No formula in the code is original to this project: the contributions are how published models are combined (minimum relief from a predicted nadir, lexicographic customer-first selection, pre-armed graded relief with local RoCoF triggers) and the experiments.

## Models and their sources

| Component | Code | Source |
|---|---|---|
| Frequency dynamics: reheat System Frequency Response model | `backend/grid_engine.py` (`plant="sfr_reheat"`) | P. M. Anderson, M. Mirheydar, IEEE TPWRS 5(3), 1990 |
| Closed-form nadir and exact step response | `backend/nadir_predictor.py` | Same paper; state-space matrix exponential for the overdamped case |
| Governor dead band, reserve limits | `GridConfig` | Standard limiters (Kundur 1994) |
| Deficit estimate from the swing equation | `SFRObserver.update` | Kundur 1994; Inoue et al., IEEE TPWRS 12(1), 1997 |
| 20 samples/s frequency stream | `NadirPredictivePolicy.on_step` | IEEE C37.118.1-2011 permitted reporting rates |
| Covering 0/1 knapsack, HiGHS | `policies/np_mrd.py` | Kellerer, Pferschy, Pisinger, *Knapsack Problems*, 2004 |
| Customers interrupted as first objective | same | Customer count of SAIFI, IEEE Std 1366-2022 |
| Thermal slack ordering | same, `thermal.py` | Priority stack, N. Lu, IEEE TSG 3(3), 2012 |
| EV laxity | `thermal.py` | Xu, Pan, Tong, IEEE TAC 61(12), 2016 |
| First-order ETP thermal model, C and R | `thermal.py` | Callaway 2009; Mathieu, Koch, Callaway, IEEE TPWRS 28(1), 2013 |
| Pre-armed relief, local trigger | `policies/hybrid.py` | Special protection schemes, Anderson & LeReverend, IEEE TPWRS 11(3), 1996 |
| Decentralised relays (baseline) | `policies/edge.py` | Molina-García, Bouffard, Kirschen, IEEE TPWRS 26(1), 2011; Short et al. 2007 |
| Adaptive AUFLS (baseline): stages sized from the initial RoCoF, $2H|\dot f|/f_0$ split equally | `policies/adaptive_ufls.py` | V. V. Terzija, IEEE TPWRS 21(3), 2006 |
| Supervised local trips: f ≤ 49.95 Hz, two successive samples, 5 s block after f > 50.05 Hz or V < 0.8 pu | `policies/hybrid.py`, `benchmarks/network_validation.py` | Usual RoCoF-relay supervision; the settings are our assumptions |
| Relief in flight counted until the 1 s deficit average has absorbed it; least relief reaching the best attainable minimum when the target is out of reach | `policies/np_mrd.py` | Design rules of this project (fixes found in the 39-bus study) |
| Restore commands older than 5 s obeyed only at ≥ 49.90 Hz | `policies/np_mrd.py` | Design rule; threshold is the IEGC normal band |
| Secondary control and staged reclosing on the 39-bus system | `benchmarks/network_validation.py` | Integral control with bias D + K_m/R (Kundur 1994, ch. 11); 1 % steps every 2 s are our assumption |
| Flexible-appliance ownership context | `fleet_simulator.py` | BEE and CLASP, *Residential Energy Consumption Patterns and Appliance Ownership in India*, May 2026 (AC in 53 % of upper-class, 17 % of urban homes) |
| AUFLS stages and relief | `GridConfig` | SRPC task-force report, 27 March 2024 |
| Normal frequency band 49.90–50.05 Hz | UI, restoration | CERC IEGC |
| Fairness | `simulation.service_metrics` | Jain, Chiu, Hawe, DEC-TR-301, 1984 |
| Building energy | `tools/build_campus.py` | BEE/UNDP-GEF *Energy benchmarks for Commercial Buildings*, Moderate zone |
| Campus outline, names, floors, roads, rail, river | `data/rvce/source/osm_rvce_area.json` | OpenStreetMap contributors, ODbL 1.0 (campus way 55685638) |
| Campus layout check | `data/rvce/source/keyplan_registration.json` | ACE Group Architects key plan, RVCE NAAC SSR Criterion 4.1.1 |
| Unmapped footprints | `data/rvce/source/` | Microsoft Global ML Building Footprints, release 2026-02-03, ODbL 1.0 |
| Documented campus facts | `data/rvce/facts.json` | RVCE NAAC SSR (built-up 67,721 m², hostels 38,659 m²), BESCOM SRTPV report (500 kW, 8 buildings), RVCE website |
| Photoreal scene | `frontend/app/world.js` | Google Photorealistic 3D Tiles via Cesium ion (asset 2275207); not stored |
| Satellite ground | `backend/main.py` `/api/imagery` | Esri World Imagery (Maxar, Earthstar Geographics); streamed, not stored |
| Sun position | `frontend/app/solar.js` | NOAA GML general solar position equations; azimuth by Meeus, eq. 13.5 |

## Campus equipment and calibration

`tools/campus_inventory.py` builds each building's equipment list. `data/rvce/equipment.json` holds every rating with its source and evidence kind.

| Item | Rating | Source (evidence kind) |
|---|---|---|
| LED tube light | 20 W, 2000 lm | EESL UJALA (programme); GeM specification for lumens |
| Ceiling fan, 1200 mm, BEE 5-star | 50 W | EESL National Energy Efficient Fan Programme (programme) |
| 75-inch smart board | 150 W typical | Dahua LPH75-ST420 datasheet (datasheet) |
| Classroom projector | 260 W | Epson EB-L210W electrical specification (datasheet) |
| Desktop with monitor | 150 W | MePDCL consumption calculator (utility) |
| Split AC | 2000 W | MePDCL (utility) |
| Water heater | 2000 W | MePDCL (utility) |
| Water pump | 750 W | MePDCL (utility) |
| Wi-Fi access point | 20.8 W | HPE Aruba AP-515 datasheet (datasheet) |
| Lift, 544 kg, 1 m/s | 4.45 kW | Traction sizing relation, CIBSE Guide D (engineering; inputs declared) |
| Server / HPC node | 500 W / 2 kW | Declared: no public rating for RVCE's machines |
| Medical equipment | as in the clinic model | WHO PQS, UNICEF, manufacturer pages |
| Emergency exit sign | 5 W | ENERGY STAR exit sign criteria (programme) |
| CCTV IP camera | 6.5 W | Hikvision DS-2CD2143G2-I datasheet |
| -80 °C research freezer | 390 W average | Thermo Scientific TDE factsheet, 9.4 kWh/day (datasheet) |

**Names.** 52 buildings are named in OpenStreetMap. Four more come from OpenStreetMap evidence: points inside the footprint (R V Vidyanikethan Post Office and Kotak Mahindra Bank, which are the LT tenants on the bill; a stationery shop), amenity=library, and building=roof (a canopy with no load). The remaining 11 have no public name and are labelled by location (`docs/unnamed_buildings.png`).

**Counts.**
- **Documented (NAAC SSR 2024):** 122 classrooms, 95 smart boards, 27 projectors, 14 seminar halls, 155 labs (73 computer labs), 2,499 desktops, 11 servers + 1 HPC, 140 Wi-Fi access points, 9 lifts, and 1,185 + 95 hostel rooms. These are shared between buildings by floor area, with computer labs weighted towards computing-named buildings.
- **Lighting:** the lumen method, at NBC recommended illuminance (classrooms 300 lux; values for other spaces declared), UF 0.6 and MF 0.8.
- **Declared densities**, each shown as "Declared" in the twin: fans per 10 m², ACs in seminar halls, computer labs, offices and library, two geysers per hostel floor, one pump per hostel block. RV University blocks (not on RVCE's meter) take RVCE's per-m² densities for teaching equipment and ACs, plus one declared lift per block of four or more floors.
- **Flexible equipment unit by unit.** Each building's ACs and geysers are simulated as individual units, one per running unit of the calibrated average (54 installed ACs × usage factor 0.23 ≈ 12 running units). Each unit has its own controller: its own under-frequency relay setting (edge, spread over 49.45–49.80 Hz), its own pre-armed RoCoF (hybrid), its own restart delay and thermal state. A controller can therefore pause some of a building's units and not others; the building card shows how many are paused or restarting and each unit's setting.

**Essential circuit.**
- **Always on the UPS/generator-backed circuit:** smart boards, projectors, servers, Wi-Fi, lifts, water pumps, emergency exit signs and CCTV in every building, research freezers (Biotechnology, Chemical Engineering), and everything in the Medical Centre (OSM way 695545711).
- **Sizing check:** RVCE documents 980 kVA of generators (784 kW at 0.8 pf); the essential connected load is 92 kW (33 kW running on average).
- **Protected feeder:** the Medical Centre is never placed in an AUFLS block.

**Calibration to the meter.** RVCE's BESCOM bill for April 2024 (NAAC Cr. 7.1.2 File 2) gives:
- HT import 262,800 kWh;
- sub-metered tenants 3,230 kWh (removed);
- rooftop solar used on campus 51,680 kWh;
- contract demand 740 kVA, recorded maximum demand 566 kVA.

The campus consumed 311,250 kWh, a 432 kW average. One usage factor u = 0.228 (the average fraction of installed equipment running; servers, network, fridges, exit signs, CCTV and research freezers run all the time) makes the inventory reproduce it. It is one parameter fitted to one month, so it is a calibration, not a validation.

The implied intensity is about 35 kWh/m²/yr, a third of the BEE institute benchmark that the earlier version used. We assume the hostels are on the same HT connection.

**Checks** (`python -B benchmarks/validate_twin.py` writes `benchmarks/results/twin_validation.json`):
- All 12 documented counts are reproduced exactly.
- Every rating has a source.
- The essential load fits the generators.
- **Recorded Indian events.** Replaying Rajasthan 15 May 2023 and Khavda 13 May 2026 with the campus included gives:
  - simulated nadirs of 49.398 and 49.393 Hz, against recorded 49.40 and 49.39 Hz;
  - AUFLS stage 1 operating, as recorded;
  - under AUFLS alone, the whole RVCE feeder trips: all non-protected buildings lose grid supply and keep only their essential circuits on the generators;
  - under NP-MRD and the hybrid, no campus block loses supply;
  - the Medical Centre supplied in every case.
- **Every building, every frame** (`python -B benchmarks/building_audit.py`, table in `docs/buildings.md`): for six policies at five loss sizes, each RVCE building is amber only while one of its units is paused, draws only its essential circuits when cut, and is never more paused than it has units; tenants are never paused, the Medical Centre is never interrupted, and an edge unit trips only if frequency reached its setting.

## Frequency thresholds and recovery

| Frequency | Meaning in the model | Source |
|---|---|---|
| 49.90–50.05 Hz | Normal band; restoration only above 49.90 Hz | CERC IEGC |
| 49.60 Hz | Fixed-threshold heuristic starts shedding | Project baseline |
| 49.45 Hz | Rakshak target (49.40 + 0.05 Hz margin) | Margin swept in E3 |
| 49.4 / 49.2 / 49.0 / 48.8 Hz | AUFLS stages 1–4 (5/6/7/7 % of load), 100 ms dwell | SRPC task force 2024 |
| 47.5 Hz | Generator ride-through limit; below it the grid collapses (blackout) | CEA Technical Standards for Connectivity to the Grid, Part II B2(2) |

With no protection nothing disconnects any load, so every building stays supplied while frequency is below 49.4 Hz; only at 47.5 Hz do generators trip and everything goes dark.

**Reserves and restoration (SFR plant).**
- **Reserves:** the tripped generation stays out. From the reserve deployment time (`t_recover`), secondary control is an integral controller on frequency error. Its parameters: bias β = D + K_m/R, time constant 20 s, ramp limit equal to the lost generation per 30 s (`GridConfig.secondary_*`). The 270 s window compresses the minutes over which secondary reserves act; the first-minute dynamics are unchanged.
- **Operator restoration** of AUFLS feeders (`FleetSimulator._restore_staged`):
  - waits until reserves are deployed and frequency has been ≥ 49.90 Hz with |RoCoF| < 0.1 Hz/s for 10 s;
  - recloses in steps of ≤ 1 % of load every 2 s, last stage first, pausing below 49.90 Hz.
- **RVCE feeder:** the region's stage-1 share is restored step by step, and the RVCE breaker closes last, once the whole share is back. RVCE's load at the trip is held while its air conditioners restart after their compressor lockout, so neither the reclosure nor the restart moves frequency. At grid scale one campus is negligible; counting its restart at the twin's scale (where the campus is about 40 % of the modelled area) would mimic a new disturbance.
- **Rakshak restoration (NP-MRD, hybrid):** while reserves are still on their way, the controller keeps frequency just above AUFLS with the least relief (floor 49.40 + m + 0.05 Hz). Once frequency has returned to the normal band (≥ 49.90 Hz), it reconnects appliances only while frequency is in the band, keeping the predicted dip (restart surge included) within 0.10 Hz of it. At least one appliance is allowed per step, so large single loads are not stranded.
- **Replay length:** the twin's replays run for 360 s, against 270 s in the experiments, so the full recovery is visible. Paused air conditioners may only restart after their 180 s lockout.
- **Restart dispersion:** after a supply interruption, compressor appliances restart after their lockout plus a per-building delay of up to 120 s (3–5 min in total).
- **Parity:** the `two_lag` plant keeps the original open-loop recovery and all-at-once restoration, for bit-for-bit parity with the Phase 2 simulator.

## Declared assumptions (swept or flagged)

- Governor gain K_m = 0.15 from leave-one-event-out calibration (`benchmarks/results/calibration.json`). Both events were arrested by AUFLS, so this is an upper bound, not an identified value. K_m = 0.95 is reported as sensitivity (experiment E5).
- System base 200 or 250 GW and H = 4 or 5 s in calibration; H swept over 2–5 s in experiments.
- Protection margin 0.05 Hz above AUFLS stage 1 (swept in E3); restore hysteresis 0.05 Hz.
- Hybrid ladder 0.01–0.30 pu in 0.01 steps; 0.25 s local detection; arming resent every 1 s, re-planned every 60 s.
- Communication: latency, jitter and loss are abstract parameters (E2), not a model of a specific network.
- Campus: floors not tagged in OSM use a per-use default; 3.5 m per floor; use is classified from the building name; energy floor area is scaled to the NAAC totals (factor about 0.54 for non-hostel RVCE buildings, 2.14 for hostels, because OSM floor tags undercount hostel storeys); AC is 30 % of average demand; streetlight spacing is illustrative.
- Building demand uses the April 2024 average; time of day changes only the lighting shown in the twin.
- RVCE has one 11 kV HT connection, modelled as one feeder on AUFLS stage 1 (declared; Explore: "Campus on AUFLS stage-1 feeder"). The Medical Centre is assumed to be on a protected supply.
- Frequency coupling of the feeder trip: locally the whole RVCE feeder (about 600 kW) opens, but nationally stage 1 sheds 5 % of load spread over many feeders. The part of the RVCE feeder above the area's 5 % share stays in the power balance (`feeder_excess_w`), so the frequency sees the scheme's relief. RVCE counts as one customer (one HT consumer) and enrols its flexible equipment; tenants (post office, bank, shop) are separate customers and not enrolled.

## To verify before submission

1. Exact titles, dates and URLs of the SRPC, NERPC and ERPC event documents (`paper/references.bib`, entries marked VERIFY).
2. A Grid-India frequency-response-characteristic report for one of the events, to cite next to the calibration.
3. Page numbers of all journal references.
4. BEE water-heater standby-loss figure used for the geyser time constant (`backend/thermal.py`).
5. BEE default AC temperature notification (24 °C) reference.
6. RVCE campus: floor counts not tagged in OSM, the declared equipment densities, server ratings, and more months of billing to confirm the usage factor across seasons.
7. A systematic related-work search (IEEE Xplore, Scopus) for "nadir-constrained demand response", "AUFLS appliance", "pre-armed load shedding demand side", to confirm novelty claims.

## Overrides format

`data/rvce/overrides.json` maps a building key (`way/<id>`, `relation/<id>` or `msb/<n>`, stored as `key` in `campus.json`) to verified data:

```json
{
  "way/132994721": {"name": "Administrative Block", "use": "admin", "floors": 4, "campus": true},
  "msb/242": {"floors": 5}
}
```

Uses: `academic`, `library`, `admin`, `hostel`, `canteen`, `health`, `other`. Then run `python tools/build_campus.py`.
