# Project Rakshak

Rakshak is a simulation-based digital twin of the RV College of Engineering campus inside a modelled grid area. It is also the research testbed for a paper on **nadir-predictive, consent-constrained appliance relief beneath under-frequency load shedding (AUFLS)** in the Indian grid.

When a large generator trips, AUFLS opens whole feeders and interrupts everyone on them. Rakshak asks a narrower question: what is the **smallest** set of consenting households' flexible appliances whose curtailment keeps frequency above the first AUFLS stage? And does the answer survive slow or lossy communication?

## Results at a glance

All numbers come from `benchmarks/results/paper/summary.json`. The main comparison is 1,620 paired runs (six methods, 27 events, 10 seeds) with the governor gain calibrated to Indian events.

| Policy | Customers interrupted per event | AUFLS stages | Critical energy not served (Wh) |
|---|---|---|---|
| AUFLS only | 11.1 | 0.56 | 1.73 |
| Adaptive AUFLS (sized from RoCoF) | 2.7 | 0.56 | 3.38 |
| Original heuristic | 12.4 | 0 | 0 |
| Edge relays | 15.1 | 0 | 0 |
| **NP-MRD** | **1.1** | **0** | **0** |
| **Hybrid (pre-armed)** | **1.4** | **0** | **0** |

- **NP-MRD against AUFLS only:** 10.0 fewer customers interrupted per event (95 % CI 8.8–11.1, Wilcoxon p ≈ 4 × 10⁻²⁸).
- **NP-MRD against adaptive AUFLS:** 2.4 times fewer customers (1.5 fewer per event, 95 % CI 1.3–1.8, p ≈ 7 × 10⁻²⁷).
- **Communication (E2):** central NP-MRD kept AUFLS from operating up to 0.5 s latency at any loss rate; at 2 s it always operated one stage. The pre-armed hybrid operated none in any tested latency and loss combination.
- **IEEE 39-bus network (E6):** in ANDES with ten governed machines, AUFLS operated in 12 of 18 loss events and NP-MRD and the hybrid in none. Over 24 faults, line trips and load spikes NP-MRD never acted; the supervised hybrid tripped a few appliances only under the brief load spikes.
- **Measured channel (E7):** with the ~18 s delays measured on a physical testbed, central commands arrive too late and NP-MRD is no better than AUFLS; the pre-armed hybrid avoided AUFLS in every run.
- **Stronger governors (E8):** NP-MRD and the hybrid kept AUFLS from operating at every governor gain from 0.15 to 0.95; when the plant is much stronger than predicted they pause one or two homes that were not needed.
- **Scale (E9):** selection for 200,000 appliances takes 0.30 s on one core and finds the exact minimum number of customers.
- **Calibration:** the governor gain is fitted to the Rajasthan (2023) and Khavda (2026) events, leaving one event out each time. The test-event nadir error is at most 0.007 Hz; the textbook value is off by 0.32–0.43 Hz.
- **Trade-offs reported:** with textbook governor response at 18 % loss, NP-MRD defers more energy than the heuristic. With a 30 % underestimate of inertia, AUFLS operated in 2 of 10 seeds.

## What is new, and what is not

**Established and cited:** frequency-responsive loads, staggered restoration, the SFR model, AUFLS, demand response programmes. Tata Power–AutoGrid, for example, does peak reduction over minutes to hours.

**Rakshak's contribution:**
1. **NP-MRD.** Minimum relief computed from a predicted nadir, including governor limits. Appliances are chosen by a lexicographic knapsack: customers interrupted first, then guaranteed deferred energy, then thermal slack.
2. **Hybrid.** Nested minimum-relief sets are pre-armed for a ladder of contingency sizes and triggered locally by RoCoF, in the style of a special protection scheme. Central refinement then works over an impaired channel.
3. **Calibration and experiments.** A calibrated Indian-event study with paired experiments, plus an open campus twin.

See [docs/literature_review.md](docs/literature_review.md) for what prior work already covers and [docs/methods.md](docs/methods.md) for every model's source, the declared assumptions, and the items still to verify before submission.

## Run

```bash
python -m pip install -r backend/requirements.txt
```

```bash
python run_sim.py
```

Then open http://127.0.0.1:8000. The app has five views:

- **Story:** a seven-step guided demonstration: the twin, a generator trip, AUFLS cutting feeders, the fixed-threshold rule, Rakshak's predictive relief, the pre-armed hybrid under bad communication, and the evidence.
- **Compare:** two policies replayed side by side on the same event (the 5 % story trip or a large 15 % trip), with a frequency chart and outcome table. Choosing "No protection" switches to the 15 % trip, where it blacks out; in the 5 % trip it rides through at 49.09 Hz with nothing switched off.
- **Explore:** run your own scenario (policy, event size, inertia, participation, latency, packet loss).
- **Results:** the paper's experiments and calibration.
- **Methods:** every model's source and assumptions.

After updating (`git pull`), stop the server (Ctrl+C) and start it again so the new simulation code is loaded. The page gives every app file a versioned address, so a normal reload picks up the new code; if a browser still shows an older page from before this change, reload once with Ctrl+Shift+R.

Every replay records the controller's decisions. Click a marker on the timeline to open the decision explainer: what was measured, what was predicted, how much relief was needed, and why those appliances were chosen.

The 3D scene has two looks, switchable from the **Photoreal / Model** chip:

- **Photoreal:** Google Photorealistic 3D Tiles (via Cesium ion), with the simulation state drawn as translucent colours on the real buildings.
- **Model:** our own building models on Esri World Imagery, with roads, the metro viaduct and the Vrishabhavati river from OpenStreetMap. This view needs no 3D-tile access.

Both online layers need keys on the server, never in the browser bundle:

```bash
export RAKSHAK_CESIUM_TOKEN=...   # free Cesium ion Community token
export RAKSHAK_ARCGIS_KEY=...     # free ArcGIS Location Platform key (basemaps)
```

Without them, or offline, the twin falls back to the drawn model. The credits line at the bottom right says which is in use: "Drawn ground (satellite imagery unavailable…)" means the ArcGIS key is missing or has expired (ArcGIS keys carry an expiry date; renew it in the ArcGIS Location Platform dashboard), and a greyed-out **Photoreal** button means the Cesium token is missing or the tiles could not be reached.

Colours in the 3D view: **green** supplied, **amber** flexible appliances paused by Rakshak, **red** grid supply cut (violet windows: essential circuits on UPS/generator), **grey** outside RVCE or no load. Only campus buildings are coloured; the neighbourhood's homes are simulated and counted but drawn grey.

The original street view is at `/street.html`. The appliance request and review pages are at `/appliances.html` and `/reviewer.html`; the server prints the reviewer credential on start.

## Reproduce

```bash
python -m pip install -r backend/requirements-dev.txt
```

```bash
python -B -m unittest discover -s tests -v
```

```bash
python -B backend/calibration.py
```

```bash
python -B benchmarks/paper_experiments.py --workers 4
```

```bash
python -B paper/figures.py
```

`paper/figures.py` writes `paper/results.tex`, so every number in `paper/main.tex` comes from the data. Compile with `pdflatex main && bibtex main && pdflatex main && pdflatex main`, or upload `paper/` to Overleaf.

## Campus data

`python tools/build_campus.py` rebuilds `data/rvce/campus.json`. Sources, in precedence order:

1. `data/rvce/overrides.json`: corrections you confirm on campus.
2. **OpenStreetMap** (ODbL): the campus outline, 51 named buildings, floor counts where tagged, roads, the metro line and the river. This agrees with the architects' campus key plan in RVCE's NAAC submission, registered to satellite imagery (`data/rvce/source/keyplan_registration.json`).
3. **Microsoft Global ML Building Footprints** (ODbL): buildings that OSM does not map.

Documented facts in `data/rvce/facts.json`, each with its source URL:

- **Equipment:** every building has an inventory. RVCE's documented counts (122 classrooms, 95 smart boards, 27 projectors, 73 computer labs with 2,499 desktops, data centre, 140 Wi-Fi points, 9 lifts, 1,280 hostel rooms) are shared out by floor area, lighting follows the lumen method, and every rating cites a source (`data/rvce/equipment.json`).
- **Energy:** one usage factor (0.228) makes the inventory reproduce RVCE's April 2024 BESCOM bill (432 kW average with solar, sub-metered tenants removed).
- **Essential supply:** smart boards, projectors, servers, network, lifts, water pumps, exit signs, CCTV, research freezers and the Medical Centre are on the UPS/generator-backed circuit (92 kW connected against 980 kVA of generators). The Medical Centre is never cut. RVCE is modelled as one 11 kV feeder on AUFLS stage 1, so a stage-1 trip takes the whole campus off grid together.
- **Validation:** `python -B benchmarks/validate_twin.py` checks the counts, the generator margin and the bill, and replays the Rajasthan 2023 and Khavda 2026 events with the campus included (nadirs within 0.003 Hz of the records).
- **Every building:** `python -B benchmarks/building_audit.py` replays every policy at 2–20 % loss and checks each RVCE building frame by frame (colour against paused units, cut load, protected Medical Centre, tenants never paused, relay settings reached). It writes [`docs/buildings.md`](docs/buildings.md): each building's equipment, flexible units, unit settings and behaviour per scenario.
- **Solar:** the 500 kW rooftop PV is placed on the eight buildings named in the BESCOM commissioning report, shared by roof area.

The OSM outline covers the whole RV educational campus (about 49 acres, including RV University and other RV institutions). RVCE's own documents give 16.85 acres; each building carries its institution.

## Repository

| Path | Contents |
|---|---|
| `backend/grid_engine.py` | SFR plant (Anderson–Mirheydar), RK4 at 50 ms |
| `backend/nadir_predictor.py` | Closed-form and exact nadir, operator-side observer and predictor |
| `backend/policies/` | `np_mrd.py`, `hybrid.py`, `edge.py`, `heuristic.py` (original), `comms.py` |
| `backend/thermal.py` | ETP thermal states and EV laxity |
| `backend/campus.py`, `tools/build_campus.py`, `data/rvce/` | Campus model |
| `backend/calibration.py` | Leave-one-event-out calibration |
| `benchmarks/paper_experiments.py` | Experiments E1–E5 and E8 |
| `benchmarks/network_validation.py` | E6: IEEE 39-bus system in ANDES, including faults, line trips and reclosing |
| `benchmarks/hil_channel.py` | E7: channels measured on a physical testbed |
| `benchmarks/scalability.py` | E9: selection and arming time up to 200,000 appliances |
| `paper/` | IEEE conference draft, figures, generated results |
| `frontend/index.html`, `frontend/app/` | Twin application |
| `firmware/` | Optional ESP32 bench prototype (not part of the paper) |

## Limitations

- **Model scope:** the main study is single-area; the network check (E6) uses one test system, the IEEE 39-bus, with aggregated load buses and no distribution feeders.
- **Calibration:** only two field events, both arrested by AUFLS.
- **Simplified inputs:** communication is an abstraction, and campus loads are benchmark estimates.
- **No field trial.** Results describe the model, not RVCE or a utility network.

[docs/whats_new.md](docs/whats_new.md) explains what changed since Phase 2, the novelty, a demo talk track and likely evaluator questions. Earlier documents in `docs/` describe the first version and are kept for history.

## Credits

Experiential Learning project, RV College of Engineering, Bengaluru. Original project lead: [Nagasathya](https://github.com/nagasathya-06).
