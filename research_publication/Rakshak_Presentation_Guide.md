# Rakshak: Complete Presentation Guide

**Project:** Rakshak, pausing appliances instead of feeders
**Team:** Naga Venkata Akhilesh Chandaluri (1RV24CI073), P Sai Lekhya (1RV24CS181), Naga Sathya Kalisetty (1RV24CS117), Ananya K R (1RV24CD007)
**Mentor:** Prof. Gowtham Prasad M E, Department of Civil Engineering, RVCE
**Programme:** Experiential Learning, V semester, 2026-27, SDG 11

This guide covers everything, from the basics to the details: the physics, the controllers, the data, the software, **every view and scenario in the twin and exactly what happens in it**, the nine experiments, and the questions you will be asked.

- `Rakshak_Presentation_Script.md` is the short talk you speak. This guide is what you study so that you can answer anything.
- Every number in this guide comes either from the experiment files (`paper/results.tex`) or from replaying the twin's scenarios (seed 42). If asked "where does this number come from?", the answer is "the scripts in the repository generate it".
- Screenshots are in `research_publication/guide_img/`.

---

## Contents

1. The project in one minute
2. The basics: grid frequency and load shedding
3. The problem and our idea
4. How Rakshak works
5. What is inside the digital twin
6. How the software is built
7. The twin's screen, piece by piece
8. Every scenario and what happens
9. The experiments and results (E1 to E9)
10. Novelty, limitations, SDG 11, outputs, future work
11. Running the demo
12. Questions and answers
13. Cheat sheet and glossary

---

## 1. The project in one minute

When a big power station trips, grid frequency falls. If it reaches 49.4 Hz, relays called **AUFLS** switch off whole distribution feeders, and every home, clinic and college on them loses power.

**Rakshak** acts first. Within half a second it **predicts how low frequency will fall** and asks for the **smallest amount of relief** that keeps it above 49.4 Hz. That relief comes from a few consenting households' **flexible appliances** (air conditioners, water heaters, EV chargers), which are paused for a few minutes. It chooses them so that the **fewest customers** are touched. A second mode, the **hybrid**, arms appliances in advance so they switch off on their own, which keeps it working when the network is slow.

We show it on a **3D digital twin of the RVCE campus** and test it in nine experiments.

**Headline:** the predictive controller interrupted **1.1 customers per event**, against **11.1 with AUFLS** (9.7 times fewer). AUFLS operated in **0 of 270** runs with Rakshak, against 150 of 270 without it.

---

## 2. The basics

### 2.1 Grid frequency

All large generators in India spin in step at **50 Hz**. Picture one huge wheel: generators push it and demand brakes it. When push equals brake, frequency stays at 50 Hz.

- **Generation lost** means the push drops, so the wheel slows and **frequency falls**.
- **Load lost** means the brake drops, so **frequency rises**.

The Indian Grid Code's normal band is **49.90 to 50.05 Hz**.

### 2.2 What decides how far frequency falls

| Quantity | Meaning | In our model |
|---|---|---|
| **Inertia, H** (seconds) | Stored spinning energy. A heavier wheel slows more slowly. Solar and wind add almost none, so the grid is getting "lighter". | H = 2, 3 or 5 s in the experiments (1.5–8 s in Explore) |
| **RoCoF** (Hz/s) | Rate of change of frequency: how steeply it falls. It is the **first thing you can measure** after a trip. | Measured over 0.2 s (appliances) or 1 s (central) |
| **Governor response** | Power stations sense the fall and open their throttles. This takes seconds and is limited by reserves and dead bands. | Droop R = 5 %, dead band 30 mHz, reserve +15 % / −30 % |
| **Nadir** | The **lowest frequency** reached before it recovers. Our whole project is about the nadir. | Predicted 20 s ahead |

The basic law is the **swing equation**: `2H × df/dt = (power from generators) − (power lost) − (damping)`.

### 2.3 AUFLS (automatic under-frequency load shedding)

Relays in substations watch frequency. When it stays at or below a setting for 100 ms, they open pre-assigned feeders:

| Stage | Frequency | Load disconnected |
|---|---|---|
| 1 | 49.4 Hz | 5 % |
| 2 | 49.2 Hz | 6 % |
| 3 | 49.0 Hz | 7 % |
| 4 | 48.8 Hz | 7 % |

Below **47.5 Hz**, generators are allowed to disconnect (CEA connectivity standards), and the grid collapses into a **blackout**.

### 2.4 Why AUFLS is a blunt tool

- **It cuts whole feeders.** A feeder is a whole neighbourhood. The relay cannot tell a water heater from a clinic or a water pump.
- **It is imprecise.** After Khavda (13 May 2026), Western Region stage 1 shed about 1,476 MW against 3,640 MW planned, because relief depends on how loaded the feeders happen to be. (Verify these two numbers against the WRPC report before quoting them.)
- **It sheds in big blocks.** A full 5 % step for a smaller shortfall pushes frequency **above 50 Hz** afterwards.

### 2.5 Real events

| Event | Loss | Frequency |
|---|---|---|
| Rajasthan, 15 May 2023 | about 7,120 MW of renewables | 49.98 → 49.40 Hz, stage 1 operated |
| Khavda, 13 May 2026 | 8,963 MW | 49.95 → 49.39 Hz, stage 1 operated |
| Great Britain, 9 Aug 2019 | | about 1.1 million customers disconnected |

As inertia falls, these stages will be reached more often.

---

## 3. The problem and our idea

### 3.1 Pause appliances, not feeders

Air conditioners and water heaters store heat or cold. Switched off for 3–4 minutes, a room barely changes. India's cooling demand is expected to grow about eight-fold between 2017-18 and 2037-38 (India Cooling Action Plan). So instead of cutting a feeder, Rakshak:

- pauses a few flexible appliances,
- only in homes that **opted in**,
- only for a few minutes.

**Never touched:** medical equipment, vaccine fridges, lighting and essential campus equipment.

| Appliance | Longest pause | Other rules |
|---|---|---|
| Room AC | 4 min (240 s) | 3 min compressor lockout before restart; 1.5× start-up surge |
| Water heater | 5 min (300 s) | |
| EV charger | 10 min (600 s) | |

### 3.2 The two hard questions

1. **How much?** Too little and AUFLS trips anyway. Too much and frequency overshoots above 50 Hz, and you have disturbed many homes for nothing.
2. **How fast?** Commands over the internet or smart meters arrive late or get lost. The Oyefeso et al. (2024) testbed found that delay and packet loss affected control more than anything else.

Rakshak answers the first with **prediction plus optimisation (NP-MRD)** and the second with **pre-arming (the hybrid)**.

---

## 4. How Rakshak works

### 4.1 The grid model and calibration

The model is the **reheat System Frequency Response (SFR) model** of Anderson and Mirheydar (1990): the swing equation plus a reheat steam governor.

- **Parameters:** T_R = 8 s, F_H = 0.3, R = 0.05, D = 1.
- **Our additions:** the 30 mHz dead band and reserve limits.
- **Simulation step:** RK4 at 50 ms.

**Calibration.** With textbook governor strength (K_m = 0.95), the model says the Rajasthan and Khavda events should have stopped near 49.7–49.8 Hz. In reality both reached about 49.4 Hz, so the textbook is wrong by **0.32–0.43 Hz**.

We fitted K_m on one event and tested it on the other, and the reverse (leave one out), under several assumptions about system size and inertia.

- **Result:** **K_m = 0.15**, held-out nadir error **≤ 0.007 Hz**.
- **Meaning:** much less governor help arrives in the first seconds than textbooks assume.
- **Caveat:** both events were stopped by AUFLS, so 0.15 is an **upper bound** on the real response. Experiment E8 tests stronger values.

### 4.2 NP-MRD: nadir-predictive minimum-relief dispatch (the central controller)

Every **0.5 s** it does four things.

1. **Measure and estimate the shortfall.** Average frequency and RoCoF over 1 s, then solve the swing equation backwards to get the missing power.
2. **Predict and size.** Run the model 20 s ahead for different amounts of relief, and find the **smallest relief** whose predicted nadir is **≥ 49.45 Hz** (49.4 plus a 0.05 Hz margin).
3. **Choose who supplies it (covering knapsack).** Select appliances whose kW add up to at least the requirement, ranked as follows:
   1. **fewest newly affected customers** (taking a second appliance from a home already paused costs nothing extra; this is the SAIFI view);
   2. then **least guaranteed deferred energy** (power × minimum off-time);
   3. then **most comfort slack** (room or tank temperature margin).

   It is solved exactly with **HiGHS** (open-source MILP) within 0.5 s. Above 2,000 appliances it sorts homes by flexible power, which still gives the exact fewest homes.
4. **Restore.** First, while reserves are still on the way, it holds frequency just above the line with the least relief. Once frequency is back in the normal band (≥ 49.90 Hz), it reconnects appliances only while the predicted dip, restart surge included, stays within 0.10 Hz of the band; one appliance per step is always allowed. The most comfort-urgent rooms go first.

**Bookkeeping fixes (found by testing):**
- Relief "in flight" is counted until the 1 s average has absorbed it, so it is not asked for twice.
- If no amount reaches the target, it asks for the least relief that reaches the best possible minimum, instead of everything.
- On lossy links, pause commands are **re-sent** until their effect should be visible. A paused appliance ignores repeats.

### 4.3 The hybrid: arm in advance, trip locally

Central control can act only after its next cycle **plus** the network delay. The hybrid works like fire sprinklers, which are set in advance and open on their own when they feel heat.

1. **Arming.** Every 60 s, with the grid normal, it asks: "If 1 % of generation were lost, which appliances would we need? 2 %? … 30 %?" That gives a **ladder of 30 nested sets**. Each appliance is sent a **RoCoF trigger**: "switch off if frequency falls faster than X Hz/s." Bigger events fall faster, so they trip more rungs. Arming is re-sent every 1 s.
2. **During the event.** Each appliance measures RoCoF itself over 0.2 s and trips within a fraction of a second. **No message is needed.**
3. **Then** NP-MRD refines centrally (adds or returns relief).

**Supervision: not fooled by short circuits.** An appliance trips only if:
- its own frequency is **≤ 49.95 Hz**;
- the steep fall is seen on **two readings in a row**;
- it has **not** seen f > 50.05 Hz, or voltage below 0.8 pu, in the last **5 s**.

Those are the fingerprints of a fault, not a lost generator.

### 4.4 The communication channel and the 5-second rules

Every central command goes through a channel with **latency**, **jitter** and **packet loss**, and carries the time it was sent.

- A **pause** older than **5 s** is ignored: it was computed from frequency that is no longer current.
- A **restore** older than **5 s** is obeyed only once the appliance itself measures **≥ 49.90 Hz**. Late restores once caused a second dip.
- **Arming messages never expire.**

### 4.5 What happens after the event

- Reserves (secondary control, AGC) arrive from **60 s**.
- Feeders opened by AUFLS reclose only after frequency has been **≥ 49.90 Hz for 10 s**, in steps of at most **1 % of load every 2 s**. RVCE's feeder closes **last**.
- After any outage, AC compressors restart after their 180 s lockout plus up to 120 s of random delay (3–5 min), so they don't all start at once.

### 4.6 The methods we compare

AUFLS always stays underneath every method as the backstop.

| In the twin | In the paper | What it does |
|---|---|---|
| AUFLS only | AUFLS | Today's practice: fixed 4-stage relays |
| Adaptive AUFLS | Adaptive AUFLS (Terzija 2006) | Estimates the disturbance from the first RoCoF and spreads it over the 4 stages; still cuts whole feeders |
| Fixed threshold rule | Threshold heuristic | Our Phase-2 rule: pause appliances when f < 49.6 Hz, in proportion to the frequency drop |
| Local frequency relays | Edge relays | Each appliance trips at its own random setting between 49.45 and 49.80 Hz |
| Rakshak predictive | NP-MRD | Section 4.2 |
| Rakshak hybrid | Hybrid | Section 4.3 |
| No protection | (twin only) | Nothing disconnects anything; shows why protection exists |

---

## 5. What is inside the digital twin

### 5.1 The campus

- **67 buildings** on the RV campus site: 61 RVCE and 6 RV University. Each building records its institution. 63 draw power; the other four are three blocks under construction and one canopy.
- **Geometry:** outlines, names, floors, roads, metro line and river come from **OpenStreetMap**, checked against the architects' key plan in RVCE's NAAC submission. Buildings OSM misses come from **Microsoft footprints**. The OSM outline covers the whole RV educational campus (about 49 acres); RVCE's own documents give 16.85 acres.
- **Equipment:** RVCE's documented counts from the NAAC report (122 classrooms, 95 smart boards, 27 projectors, 155 labs including 73 computer labs with 2,499 desktops, a data centre, 140 Wi-Fi points, 9 lifts, 1,280 hostel rooms) are shared by floor area. Lighting follows the lumen method. **Every rating cites a source** (EESL programmes, datasheets, utility values).
- **Calibration to the bill:** one **usage factor, 0.228**, makes RVCE's equipment reproduce its **April 2024 BESCOM bill**: 432 kW average. That is 262,800 kWh imported, minus 3,230 kWh for sub-metered tenants, plus 51,680 kWh of rooftop solar.
- **Essential supply:** these run on UPS and the **980 kVA generators** (92 kW connected):
  - smart boards, projectors, servers, network, lifts and water pumps;
  - exit signs, CCTV and research freezers;
  - the whole **Medical Centre**.
- **Medical Centre:** never cut and never paused.
- **Solar:** **500 kW** of rooftop PV on the eight buildings named in the BESCOM commissioning report.
- **Feeder:** RVCE is one **11 kV connection**, modelled as **one feeder on AUFLS stage 1**. This is an assumption, and it can be turned off in Explore. A stage-1 trip therefore takes **the whole campus** off grid together.
- **Customers:** RVCE counts as **one customer**, one meter. The stationery shop, and the post office with the bank, are separate tenant customers and are never paused.
- **Unit by unit:** each building's running ACs and geysers are simulated as separate units. Each has its own relay setting (edge), pre-armed trigger (hybrid), restart delay and temperature.
- **Validation:** replaying Rajasthan 2023 and Khavda 2026 with the campus included reproduces the recorded nadirs within **3 mHz**, with stage 1 operating.

### 5.2 The neighbourhood (simulated, not surveyed)

**500 buildings** are placed on real footprints near the campus: 466 houses, 25 apartment blocks, 6 clinics, 1 shop, a vaccine cold store and a water pumping station. Appliance ownership is drawn from these shares:

| Appliance | Homes that own one |
|---|---|
| AC | 55 % |
| Water heater | 50 % |
| EV charger | 8 % |

They are counted in the numbers but **not coloured** in the 3D view. About 1,780 other buildings are drawn grey for context.

---

## 6. How the software is built

### 6.1 Data flow

```
Browser (three.js twin)  --HTTP-->  FastAPI server (backend/main.py)
                                         |
                       SimulationController (backend/simulation.py)
                       ├─ grid_engine.py     SFR plant, AUFLS relays, AGC, reclosing
                       ├─ fleet_simulator.py buildings, appliances, consent, lockouts
                       ├─ campus.py          RVCE buildings from data/rvce/campus.json
                       ├─ policies/          np_mrd, hybrid, edge, heuristic, adaptive_ufls, comms
                       ├─ nadir_predictor.py observer + 20 s prediction
                       └─ thermal.py         room / tank temperature (ETP model)
                                         |
                       replay.py: records a frame every 0.5 s for 360 s
                       (frequency, RoCoF, building states, campus kW, decisions)
                       cached in var/replays, keyed by the code version
                                         |
Browser: player.js rebuilds every building's state at any time; the scrubber can jump anywhere
```

### 6.2 Files to know

| File | Role |
|---|---|
| `run_sim.py` | Starts the server on http://127.0.0.1:8000 |
| `backend/main.py` | API: `/api/campus`, `/api/replay?preset=…`, `POST /api/replay` (Explore), `/api/paper-results`, `/api/network-results`, `/api/calibration`, `/api/tiles3d`, `/api/imagery/…` |
| `backend/replay.py` | The 7 story presets and the recorder |
| `frontend/app/main.js` | Views, panels, building card, directory, Compare, Explore |
| `frontend/app/story.js` | The 7 story scenes (text, camera, time window) |
| `frontend/app/explain.js` | Decision explainer |
| `frontend/app/world.js` | 3D scene, photoreal tiles, imagery, sun, streetlights |
| `frontend/app/results.js`, `methods.js` | Results and Methods pages |
| `benchmarks/paper_experiments.py` | E1–E5, E8 |
| `benchmarks/network_validation.py` | E6 (IEEE 39-bus, ANDES) |
| `benchmarks/hil_channel.py` | E7 |
| `benchmarks/scalability.py` | E9 |
| `backend/calibration.py` | Leave-one-event-out calibration |
| `paper/figures.py` | Draws every figure and writes `paper/results.tex` (all numbers) |
| `tests/` | 50 automated tests |
| `benchmarks/building_audit.py`, `validate_twin.py` | Per-building audit, bill and event validation |

### 6.2a Other parts of the repository (optional, not in the paper)

These come from Phase 2 and are kept for history. Know that they exist, but don't present them as results.

| Part | What it is | What to say if asked |
|---|---|---|
| `firmware/` (ESP32) | A low-voltage bench sketch. The board receives simulated frequency and RoCoF over USB serial. In Hybrid mode it holds a **pre-armed RoCoF value** and opens its relay **locally**, reporting `local_trip`, without waiting for a command. Its screen was the old street view, which has been removed, so it is not part of the demo | "It shows the local trigger fits on a cheap microcontroller. It is fed simulated frequency, not a real grid, and we have not run a field trial." |
| NILM demo (`backend/nilm_engine.py`) | Non-intrusive load monitoring: guessing which appliances are running from a building's total power | "Phase 2 work; the current controllers do not depend on it." |
| Evidence register (`evidence.html`) | RVCE's source documents with links (the April 2024 bill, the NAAC report, the solar reports), the grid rules, and the source of every equipment rating. Linked at the bottom of Methods | "Every number in the twin has a source; here they are." |
| `docs/whats_new.md` | What changed since Phase 2, in one page | Read it once before the viva |

**Phase 2 in one line:** a swing-equation simulator with a fixed 49.6 Hz threshold rule on 12 illustrative buildings. **Now:** a calibrated SFR model, NP-MRD and the hybrid, nine experiments, and a sourced twin of the real campus.

**Stack:** Python 3, NumPy, SciPy (HiGHS), FastAPI, ANDES; three.js, Google Photorealistic 3D Tiles (through Cesium ion) and Esri imagery; pytest and Playwright; LaTeX.

### 6.3 Running it

```bash
python -m pip install -r backend/requirements.txt
```

```bash
python run_sim.py
```

Then open http://127.0.0.1:8000.

- **Photoreal view:** set `RAKSHAK_CESIUM_TOKEN` on the server.
- **Satellite ground in Model view:** set `RAKSHAK_ARCGIS_KEY`.
- **Without the keys or internet:** the twin falls back to the drawn model, which still works fully.
- **First load:** each scenario simulates once (a few seconds) and is then cached.

---

## 7. The twin's screen, piece by piece

![Campus, photoreal](guide_img/01-story-campus.jpg)

| Part | Where | What it shows |
|---|---|---|
| **Views** | Top bar | **Story** (guided, 7 scenes), **Compare** (two scenarios side by side), **Explore** (your own scenario), **Results**, **Methods** |
| **Frequency pill** | Top right | Live area frequency. Neutral in the normal band; amber below 49.90 Hz; red at or below 49.4 Hz (AUFLS); highlighted above 50.05 Hz; "Blackout" at 47.5 Hz |
| **Theme** | Top right | Cycles system → light → dark |
| **Campus power bar** | Top centre | Buildings supplied / paused / cut with essentials on UPS-DG / cut with no supply, and kW now against normal. 691 kW is every powered building on the site, including RV University; RVCE's own share is the bill-calibrated 432 kW |
| **Alert banner** | Under the power bar | "AUFLS opened feeders", "Restoring", "Frequency above the normal band", "No protection is acting", "Blackout" |
| **3D view** | Centre | Drag to orbit, scroll to zoom, right-drag to pan. Click a building to open its card |
| **Building labels** | Above buildings | "Appliances paused", "Power cut · essentials on UPS/DG", "Protected · Medical Centre" |
| **Photoreal / Model** | Bottom tools | Photoreal: Google's aerial 3D mesh of the real campus. Model: our OSM buildings on Esri satellite imagery, or on drawn ground if there is no key |
| **3D / Plan** | Bottom tools | Bird's-eye orbit view or top-down plan |
| **Time of day** | Bottom tools | Moves the sun (NOAA equations); streetlights switch on at civil twilight. It changes lighting only, not demand |
| **Buildings** | Bottom tools | Directory of every campus building with a live status dot and kW, plus a filter |
| **Legend** | Bottom tools | Green supplied · amber appliances paused · red power cut · red with violet windows: cut, essentials on UPS/DG · grey outside RVCE or no load |
| **Timeline** | Bottom | Play/pause, frequency sparkline with the red dashed 49.4 Hz line, a scrubber, the time, and speed 1×/2×/4×/10× |
| **Decision markers** | On the timeline | One dot per decision: appliance relief, reconnection, AUFLS trip, pre-armed local trip, adaptive sizing. **Click one to open the explainer** |

**Model view** (drawn ground here because no imagery key was set):

![Model view](guide_img/02-model-view.jpg)

### 7.1 The decision explainer (right drawer)

| Decision | Steps shown |
|---|---|
| **Appliance relief** | ① Measure (frequency, RoCoF) ② Estimate the shortfall (kW, % of demand) ③ Predict 20 s (chart: predicted without action, predicted with relief, and what actually happened) ④ Minimum relief asked and delivered ⑤ Who supplies it (table of appliances: kW, new or already-paused customer, kWh, comfort) ⑥ What it avoided (which AUFLS stages and how many feeder blocks) |
| **Pre-armed local trip** | Armed before the event → measured RoCoF locally → tripped without waiting (table of appliances and their armed RoCoF) → then refined centrally |
| **AUFLS feeder trip** | Fixed setting → whole feeders open (RVCE: all 62 buildings, 688 kW) → restoration rules |
| **Adaptive AUFLS sizing** | Steepest RoCoF → estimated deficit → % each stage will open |
| **Reconnection** | How many appliances returned, and the predicted minimum with their restart surge |

Use the ‹ › buttons to step through decisions.

### 7.2 The building card

Click any building, or pick it in **Buildings**. The card shows:
- **Status line**, for example "Grid supplied · 1 of 1 running ACs paused".
- **kW now**, normal kW, installed kW and the essential kW.
- **Institution, use, floors and height** (with their source) and **spaces** (classrooms, labs).
- **Rooftop solar** share, if any.
- **"How it responds in this run":** its flexible units and **the exact setting each acts on** in the loaded scenario. That is the relay Hz (edge), the armed RoCoF (hybrid), the 49.6 Hz rule (threshold), or the 49.45 Hz predicted-dip target (NP-MRD), plus what happens to its feeder.
- **Equipment table:** each item with count, rating, **source link**, and its state now: On / Off / On · UPS/DG / paused / restarting.
- **Usage factor and bill note.**

The neighbourhood homes are not drawn, but their numbers are included in "customers affected".

---

## 8. Every scenario and what happens

All presets use the same event:
- **5 % generation lost at t = 5 s**;
- inertia **H = 3 s**, calibrated governor **K_m = 0.15**;
- campus on the stage-1 feeder, reserves from 60 s, random seed 42;
- replays run for **6 minutes** of grid time.

### 8.1 Summary of the presets (used by Story and Compare)

| Preset (twin label) | Lowest frequency | AUFLS | Customers affected | RVCE buildings | Highest after | Key moment |
|---|---|---|---|---|---|---|
| AUFLS only | 49.389 Hz | Stage 1 at 7.05 s | **3** (RVCE + 2 tenants) | **62 off grid** 7.5 s → 122 s | 50.072 Hz | Feeder opens 2 s after the trip |
| Fixed threshold rule | 49.510 Hz | none | **31** | 2 paused | **50.428 Hz** (overshoot) | Sheds 112.9 kW (32 appliances) at 6.5 s |
| Rakshak predictive | 49.478 Hz | none | **1** (RVCE) | up to 11 paused | 50.012 Hz | 16 appliances, 33.8 kW at 5.5 s |
| Rakshak hybrid | 49.484 Hz | none | **2** (RVCE + 1 apartment block) | up to 6 paused | 50.012 Hz | 8 appliances trip locally at 5.2 s |
| Rakshak predictive · slow network | 49.389 Hz | Stage 1 at 7.05 s | 3 | 62 off grid 7.5 s → 122 s | 50.072 Hz | Commands arrive too late |
| Rakshak hybrid · slow network | 49.475 Hz | none | 2 | up to 6 paused | 50.012 Hz | 7 appliances trip locally at 5.2 s |
| No protection | **49.090 Hz** | none (nothing acts) | 0 | none cut | 50.012 Hz | Frequency sits far below 49.4 Hz: dangerous |

"Slow network" means about 1.5 s delay (±0.75 s jitter) with 40 % of commands lost.

### 8.2 Story view, scene by scene

Press **Next** to move on. Each scene loads its replay, flies the camera, and plays its time window. The KPI boxes update live.

#### Scene 1/7 · The twin (t = 0)
![Scene 1](guide_img/01-story-campus.jpg)
- **On screen:** the campus slowly orbits. All 63 powered buildings are green, and the Medical Centre is labelled "Protected". The power bar shows 63 supplied.
- **Say:** "This is RVCE as a living model. Every building has its real equipment list, with sources, and the whole campus matches our April 2024 electricity bill. Green means supplied, amber means appliances paused, red means power cut."
- **Show if asked:** **Buildings** → click a building → equipment table with source links.

#### Scene 2/7 · The event (t = 4 → 6.6 s, real time)
![Scene 2](guide_img/03-story-trip.jpg)
- **On screen:** at 5 s, 5 % of generation trips. The frequency pill turns amber. KPIs at 6.6 s: **49.51 Hz, falling at 0.26 Hz/s**.
- **Say:** "A plant the size of the Khavda loss trips. Supply is short, so frequency falls. The emergency brake is AUFLS at 49.4 Hz."

#### Scene 3/7 · Today: AUFLS (t = 6.6 → 130 s)
![Scene 3](guide_img/04-story-aufls.jpg)
- **What happens:**
  - Frequency reaches 49.4 Hz, stays there 100 ms, and at **7.05 s stage 1 opens the RVCE 11 kV feeder**.
  - **62 campus buildings (688 kW) lose the grid at once.** They turn red with violet windows, because their essentials run on UPS/DG.
  - The Medical Centre stays green.
  - Lowest frequency **49.389 Hz**. The 5 % block is more than needed, so frequency **overshoots to 50.07 Hz**.
- **KPIs:** lowest 49.389 Hz · 1 AUFLS stage · 62 campus buildings off grid · 3 customers. The 3 customers are RVCE, the stationery shop, and the post office with the bank.
- **Banner:** "AUFLS opened feeders… stays cut until reserves arrive (60 s)", then "Restoring".
- **Recovery:** reserves arrive from 60 s, and the region's shed load is reclosed in 1 % steps. **RVCE's feeder closes last, at about 122 s**, two minutes after the trip, and the campus turns green. ACs then restart over 3–5 min.

  ![Restoring](guide_img/05-story-aufls-restoring.jpg)
- **Say:** "The relay only sees frequency. It cannot tell a geyser from a server room. The whole college goes dark for two minutes."

#### Scene 4/7 · A simple fix: the fixed threshold rule (t = 4 → 40 s)
![Scene 4](guide_img/06-story-threshold.jpg)
- **What happens:**
  - At **6.5 s** frequency crosses 49.6 Hz. The rule sheds **112.9 kW in 32 appliances**, in proportion to the frequency error.
  - **AUFLS never operates**, and the lowest frequency is 49.510 Hz.
  - But **31 customers** are paused (mostly homes, plus 2 campus buildings), and frequency **overshoots to 50.43 Hz**: too much was taken.
- **Say:** "This was our Phase-2 rule. It saves the feeder but never asks *how much* is needed, so it disturbs 31 customers and overshoots."

#### Scene 5/7 · Rakshak predictive (t = 4 → 7 s, then the explainer opens)
![Scene 5](guide_img/07-story-npmrd-explainer.jpg)
- **The first decision, at 5.5 s** (half a second after the trip):
  1. Measured **49.808 Hz**, falling at **0.366 Hz/s**.
  2. Estimated shortfall **81 kW (5.14 % of demand)**.
  3. Predicted minimum **49.064 Hz with no action**, which would open AUFLS stages 1 and 2 (112 feeder blocks). With relief: **49.452 Hz**.
  4. Minimum relief **33.8 kW** (33.9 kW delivered).
  5. Chosen from 322 eligible appliances in 207 consenting customers (717 kW): **16 appliances, all in 1 customer (RVCE)**.
- **Outcome:**
  - No AUFLS. Lowest frequency **49.478 Hz**, just above the line.
  - **1 customer affected.** Up to 11 RVCE buildings turn amber; every building stays on the grid.
- **Afterwards:**
  - Until reserves arrive (60 s), small reconnections keep frequency at about 49.50 Hz.
  - Once frequency is back in the band, the last ACs return at **185.5–186 s**, right after their 180 s pause window.
  - The 11 reconnection markers on the timeline show each step (the explainer counts 12 decisions: 1 relief + 11 reconnections).
- **Say:** read the explainer top to bottom. This is the single most important slide of the demo.

#### Scene 6/7 · Real networks (split screen, t = 4 → 30 s)
![Scene 6](guide_img/08-story-comms.jpg)
- **Setup:** commands take about 1.5 s and 40 % are lost.
- **Left (Rakshak predictive · slow network):**
  - It computes almost the same relief at 5.5 s (31.3 kW), but the commands arrive too late or not at all.
  - **Stage 1 opens at 7.05 s.** 62 campus buildings go red until about 122 s.
  - 3 customers, 1 stage.
- **Right (Rakshak hybrid · slow network):**
  - At **5.2 s, 7 pre-armed appliances (13.7 kW) trip locally**, with no message needed. The central controller then adds 3.5 kW.
  - Lowest frequency 49.475 Hz, **0 stages, 2 customers**.
- **KPIs:** Left 3 customers, 1 stage · Right 2 customers, 0 stages.
- **Say:** "Same event, same slow network. The difference is that the hybrid decided in advance."

#### Scene 7/7 · Evidence
![Scene 7](guide_img/09-story-evidence.jpg)
- **KPIs from the 1,620-run experiment:**
  - **1.1** customers per event with Rakshak, against **11.1** with AUFLS alone.
  - **0.00** AUFLS stages with Rakshak.
  - **0.00** stages for the hybrid on any slow or lossy network tested.
- **"Explore yourself"** jumps to Explore.

### 8.3 Compare view

Pick any two presets (Left, Right) and an **Event**: the 5 % story event or a large 15 % trip. Both sides play in lock-step on a split screen, with:
- a label over each half showing the policy and that side's frequency right now (or "Blackout");
- a table of customers affected, buildings off grid now, AUFLS stages, lowest frequency and highest frequency (the better value is highlighted; overshoot only counts above 50.05 Hz);
- a frequency chart over 0–90 s with the 49.4 Hz line (a side that collapses ends its line at the 47.5 Hz blackout line);
- a note under the pickers when the event is large or "No protection" is chosen.

The default is **AUFLS only vs Rakshak hybrid** at 5 %: 3 vs 2 customers, 1 vs 0 stages, 49.389 vs 49.484 Hz. During the dip AUFLS takes 62 campus buildings off grid; the hybrid takes none.

![Compare](guide_img/12-compare.jpg)

**Why "No protection" switches the event to 15 %.** Without protection nothing is ever switched off, so the grid only shows harm when it collapses. In the 5 % event it rides through at 49.09 Hz (below the 49.4 Hz AUFLS setting, but above the 47.5 Hz limit generators must ride through), so every building stays green. Even at 10 % and 12 % it only reaches 48.18 and 47.82 Hz. At 15 % it reaches 47.5 Hz at 9.0 s and the whole area blacks out. Choosing "No protection" therefore moves the event to 15 %; you can set it back to 5 % and the note explains what you see.

**What each preset shows (end of the 6-minute run):**

| Preset | 5 % event: customers · stages · lowest · highest | 15 % event: customers · stages · lowest · highest |
|---|---|---|
| AUFLS only | 3 · 1 · 49.389 · 50.072 | 49 · 2 · 49.139 · 50.002 |
| Fixed threshold rule | 31 · 0 · 49.510 · 50.428 | 75 · 0 · 49.423 · 50.532 |
| Rakshak predictive | 1 · 0 · 49.478 · 50.012 | 6 · 0 · 49.423 · 50.002 |
| Rakshak hybrid | 2 · 0 · 49.484 · 50.012 | 5 · 0 · 49.480 · 50.002 |
| Rakshak predictive · slow network | 3 · 1 · 49.389 · 50.072 | 49 · 2 · 49.139 · 50.002 |
| Rakshak hybrid · slow network | 2 · 0 · 49.475 · 50.012 | 5 · 1 · 49.381 · 50.000 |
| No protection | 0 · 0 · 49.090 · 50.012 | 503 · 0 · Blackout at 9.0 s · 50.000 |

At 15 %, AUFLS cuts RVCE's feeder from 6.0 s to 269.5 s. The hybrid on a slow network lets stage 1 trip once, so the campus is off grid from 6.5 s to 150.5 s, but it still affects only 5 customers.

**Good pairs to show:**

| Left vs right | Event | Point it makes |
|---|---|---|
| AUFLS only vs Rakshak predictive | 5 % | Same event: whole campus off grid vs 1 customer paused |
| Fixed threshold rule vs Rakshak predictive | 5 % | Both avoid AUFLS; 31 vs 1 customers; overshoot 50.43 vs 50.01 Hz |
| Rakshak predictive · slow network vs Rakshak hybrid · slow network | 5 % | Pre-arming beats delay (Story scene 6) |
| No protection vs AUFLS only | 15 % | Why AUFLS exists: blackout of 503 customers vs 49 customers and 2 stages |
| No protection vs Rakshak hybrid | 15 % | Blackout vs 5 customers, no AUFLS stage |
| AUFLS only vs Rakshak hybrid | 15 % | A large event: 49 customers and the campus off grid for about 4.4 minutes vs 5 customers |

### 8.4 Explore view: your own scenario

![Explore](guide_img/13-explore-default.jpg)

**Controls:**

| Control | Range | Meaning |
|---|---|---|
| Control policy | 7 options | Rakshak hybrid, Rakshak predictive, local frequency relays, fixed threshold rule, AUFLS only, adaptive AUFLS, no protection |
| Generation lost | 1–20 % | Size of the trip at t = 5 s |
| Grid inertia H | 1.5–8 s | Lower means a faster fall |
| Governor response | Calibrated 0.15 / Textbook 0.95 | Textbook shows how optimistic textbooks are |
| Households participating | 0–100 % | Share of neighbourhood homes enrolled (the campus is always enrolled) |
| Command delay | 0–2 s | Jitter is set to half the delay |
| Packets lost | 0–60 % | Share of commands dropped |
| Campus on AUFLS stage-1 feeder | on/off | The demonstration assumption |

**Simulate** runs 6 minutes of grid time on the server, a few seconds the first time. The KPI list shows:
- lowest frequency (or "Blackout");
- AUFLS stages;
- customers affected;
- buildings off grid now;
- appliances paused now;
- critical energy lost;
- deferred energy.

When Explore first opens, it shows the **Rakshak hybrid** preset.

**What happens in each setting** (all from the twin, seed 42; "campus on feeder" is ticked unless noted):

| Setting | Outcome |
|---|---|
| **No protection, 15 % loss** | **Blackout:** frequency reaches 47.5 Hz, generators disconnect, every building goes red, 503 customers, 1,361 Wh of critical energy lost. Only UPS/DG essentials stay on. See the screenshot below |
| No protection, 5 % | Nothing is cut, but frequency sits at 49.09 Hz with the warning banner |
| AUFLS only, 10 % | Stages 1 and 2 (5.9 s and 6.9 s); 49 customers; lowest 49.19 Hz; overshoot to 50.32 Hz; campus back at about 168 s |
| AUFLS only, 15 % | Stages 1 and 2; lowest 49.14 Hz; campus back only at about 270 s |
| AUFLS only, 20 % | Stages 1, 2 and 3; 118 customers; lowest 48.96 Hz; campus not back within 6 minutes |
| Rakshak predictive, 10 % | No AUFLS; **1 customer**; 57 appliances, 116.9 kW; lowest 49.50 Hz. It predicted 48.13 Hz without action (all 4 stages, 248 feeder blocks) |
| Rakshak hybrid, 10 % | No AUFLS; 2 customers; 17 appliances (47.3 kW) trip locally at RoCoF −0.61 Hz/s |
| Rakshak predictive, 15 % | No AUFLS; 6 customers; lowest 49.42 Hz: above the relay but below its own 49.45 target, so it is near its limit |
| Rakshak hybrid, 15 % / 20 % | No AUFLS; 5 / 17 customers; lowest 49.48 Hz |
| Fixed threshold, 10 % | No AUFLS but 65 customers; overshoot to 50.30 Hz |
| Local relays, 5 % / 10 % | No AUFLS but 32 / 63 customers; at 5 %, overshoot to 50.11 Hz |
| Adaptive AUFLS, 5 % | On campus, the same as AUFLS (the RVCE feeder is one whole stage-1 block): 62 buildings off, 3 customers. Its first decision: "RoCoF −0.404 Hz/s → deficit 4.8 % → each of 4 stages opens about 1.21 %" |
| Adaptive vs plain AUFLS, 5 %, **feeder unticked** | Neighbourhood feeders only. Adaptive: 9 customers, lowest 49.30 Hz, no overshoot. Plain: 40 customers (40 feeder blocks, 81 kW), overshoot to 50.10 Hz, 4.4 Wh of critical energy lost. Adaptive cuts fewer but lets frequency go lower, and still cuts whole feeders |
| **Textbook governor**, 5 %, any policy | Lowest frequency 49.72 Hz, so nothing happens at all. "Textbooks say this event is harmless, yet Rajasthan and Khavda both hit 49.4. That is why we calibrated." |
| Inertia 1.5 s, AUFLS only | Faster fall: stage 1 at 6.0 s (1 s after the trip); lowest 49.37 Hz |
| Inertia 1.5 s, Rakshak predictive | Still no AUFLS; 1 customer; 40.8 kW |
| Inertia 8 s, AUFLS only | Slower fall: stage 1 at 10.8 s; heavy inertia buys time but not safety |
| **Rakshak predictive, 2 s delay** | Same as AUFLS only: stage 1 at 7.05 s, campus off grid. Commands are too late |
| **Rakshak hybrid, 2 s delay (and 60 % loss)** | No AUFLS; 2 customers; lowest 49.47–49.48 Hz. Local triggers need no messages |
| Rakshak predictive, 1 s delay, 60 % loss | Stage 1 at 7.3 s, then overshoot to 50.32 Hz |
| Households participating 0 % | Rakshak predictive still works using **RVCE alone** (87 eligible appliances, 158 kW): 1 customer, no AUFLS |

![Blackout](guide_img/14-explore-blackout.jpg)

### 8.5 Buildings directory and building card

![Directory](guide_img/10-buildings-directory.jpg)

The directory lists every campus building. Cut buildings come first, and each row has a status dot and live kW. Type in the box to filter by name or use, for example "hostel".

![Building card](guide_img/11-building-card.jpg)

**Example: Civil Department during Rakshak predictive at 20 s.**
- Status: "Grid supplied · 1 of 1 running ACs paused".
- Power: 18.4 kW now, 21.1 kW normal, 92 kW installed, 6.6 kW essential.
- Spaces: 4 floors, 14 m; 11 classrooms, 1 seminar hall, 4 computer labs.
- "How it responds": "1 AC unit (2.73 kW) … candidate for the central controller, which pauses the fewest units that keep the predicted dip above 49.45 Hz."
- Equipment table: LED tubes, fans, desktops, and so on, each with its source and its state now.

### 8.6 Results page

![Results](guide_img/15-results.jpg)

**Headline boxes:**
- 1.1 customers per event with Rakshak, against 11.1 with AUFLS;
- 0.00 AUFLS stages, against 0.56;
- 0.0 Wh critical energy lost, against 1.73 Wh;
- on the IEEE 39-bus grid, AUFLS operated in 0 of 18 generator losses with Rakshak, against 12 of 18.

**Tables and charts:**
- **Average per event:** every method's customers affected, AUFLS stages and critical energy lost;
- customers per event for every method, by inertia and event size;
- AUFLS stages against command delay, with 40 % of commands lost;
- the **IEEE 39-bus table**: generator losses where AUFLS operated and the lowest frequency, for AUFLS, adaptive AUFLS and both Rakshak modes.

The paired statistics, the safety-margin sweep and the calibration fit are in the paper, not on this page.

### 8.7 Methods page

![Methods](guide_img/16-methods.jpg)

It covers:
- what is new;
- every frequency threshold and its source;
- what happens after the event;
- every model with its citation;
- the RVCE campus data (bill, NAAC counts, solar, backup, maps);
- the main assumptions.

Use it when an examiner asks "where does this come from?". The link at the bottom opens the **evidence register**, with links to RVCE's documents and the source of every equipment rating.

---

## 9. The experiments and results

### 9.1 Test set-up

- The neighbourhood of 500 buildings described in 5.2.
- **E1:** **1,620 paired runs**: 6 methods × 27 cases × 10 seeds.
  - The 27 cases cross inertia (H = 5, 3, 2 s), loss (2, 3.5, 5 %) and participation (25, 50, 100 %).
  - "Paired" means a seed fixes who owns and uses which appliance, so every method faces exactly the same homes.
- **Total:** 2,556 single-area runs (E1–E5, E8), plus the 39-bus study (E6), the measured channel (E7) and the scaling test (E9).

| No. | Experiment | Runs |
|---|---|---|
| E1 | Main comparison | 1,620 |
| E2 | Command delay 0–2 s × loss 0/20/40 % | 300 |
| E3 | Safety margin 0–0.3 Hz | 70 |
| E4 | Inertia estimate error ±30 % | 50 |
| E5 | Textbook governor, 10 % and 18 % losses | 120 |
| E6 | IEEE 39-bus network (ANDES) | 18 losses per method + 24 non-loss disturbances + 24 recovery runs |
| E7 | Testbed-measured channel (~18 s delay) | 10 per case |
| E8 | Governor strength 0.15–0.95 | 396 |
| E9 | 1,000 to 200,000 appliances | 6 sizes |

### 9.2 E1: main result

| Method | Customers per event | AUFLS stages | Lowest frequency |
|---|---|---|---|
| AUFLS only | 11.1 | 0.56 | 49.475 Hz |
| Adaptive AUFLS | 2.7 | 0.56 | 49.453 Hz |
| Threshold heuristic | 12.4 | 0 | 49.603 Hz |
| Edge relays | 15.1 | 0 | 49.753 Hz |
| **NP-MRD** | **1.1** | **0** | 49.548 Hz |
| **Hybrid** | **1.4** | **0** | 49.552 Hz |

- **Fewer customers:** NP-MRD interrupts 9.7× fewer customers than AUFLS, 2.4× fewer than adaptive AUFLS and 10.9× fewer than the heuristic.
- **AUFLS operated:** in 150 of 270 runs alone, and in 150 with adaptive AUFLS. It operated in **0 of 270** with NP-MRD and 0 of 270 with the hybrid.
- **Statistics:** the paired change against AUFLS is −10.0 customers (95 % CI −11.1 to −8.8), Wilcoxon p = 4.1 × 10⁻²⁸. Against adaptive AUFLS: −1.5 (−1.8 to −1.3), p = 6.5 × 10⁻²⁷.
- **Message:** the heuristic and the edge relays also avoid AUFLS, but only by pausing many more homes. **Prediction is what lets you stop at the minimum.**

### 9.3 E2: delay and packet loss

The loss is at 40 s, after arming has completed, as in E7.

| Delay | NP-MRD |
|---|---|
| 0–0.5 s | Never AUFLS, at any loss rate |
| 1 s | 0 / 0.2 / 0.4 stages at 0 / 20 / 40 % loss |
| 2 s | Always 1 stage, about 22 customers |

**The hybrid never let AUFLS operate**: at most 2.5 customers, lowest frequency ≥ 49.486 Hz.

**Honest disclosure:** our first run had the loss at 5 s, before arming had finished. In 3 of 150 hybrid runs at 2 s delay, frequency dipped 2–4 mHz below 49.4 Hz.

### 9.4 E3–E5: sensitivity

- **E3, margin:**
  - with no margin, the nadir was 49.455 Hz, too close to the relay;
  - a 0.3 Hz margin interrupted 3.4 customers instead of 2.0;
  - we use 0.05 Hz.
- **E4, inertia estimate:**
  - overestimating inertia by up to 30 % was harmless;
  - a 30 % underestimate let AUFLS operate in 2 of 10 seeds, so a deployment needs a reasonable inertia estimate.
- **E5, textbook governor with 10 % and 18 % losses:**
  - both controllers still avoided AUFLS, with several times fewer customers than the heuristic;
  - at 18 % they deferred more energy, because the knapsack prefers a few large appliances such as EV chargers;
  - adaptive AUFLS operated in every E5 run.

### 9.5 E6: the IEEE 39-bus network (ANDES)

**Set-up:** 10 machines with governors, exciters and stabilisers, and voltage-dependent loads. Every bus has its own frequency. The predictor was fitted on **other** disturbance locations. 18 losses per method: 3.5, 5 and 6.5 % at 3 buses, with H = 3 and 5 s.

| Method | AUFLS events | Lowest bus | Above 50.05 Hz | Relief / ideal | Acted on non-losses |
|---|---|---|---|---|---|
| AUFLS only | 12 / 18 | 49.334 Hz | 0 | – | 0 |
| Adaptive AUFLS | 12 / 18 | 49.193 Hz | 0 | – | 0 |
| NP-MRD, first design | 2 / 18 | 49.346 Hz | 6 | 3.72× | – |
| **NP-MRD** | **0 / 18** | 49.446 Hz | 0 | 1.35× | 0 |
| Hybrid, unsupervised | 0 / 18 | 49.471 Hz | 0 | 1.43× | 18 |
| **Hybrid** | **0 / 18** | 49.519 Hz | 0 | 1.69× | 4 |

- **The first NP-MRD design failed.** It counted relief twice, asked for everything when the target was out of reach, and read lagging load-bus frequency (about 50 mHz behind). The fixes: count relief until the window absorbs it, ask for the least relief to the best possible minimum, and measure at the generator buses (PMUs).
- **Faults, line trips, a 0.3 s load spike and 10 mHz noise:**
  - AUFLS, adaptive AUFLS and NP-MRD never acted.
  - **Unsupervised**, the hybrid tripped on every fault, up to 7.2 % of load, and frequency then shot up to 51.14 Hz.
  - **Supervised**, it tripped only under the load spike (a real, brief shortfall), at most 0.4 % of load.
- **Recovery** (90 s with AGC and 1 % reclosing steps): 0 AUFLS re-trips in 24 runs, and frequency stayed above 49.73 Hz.

### 9.6 E7: the testbed's extreme channel

Delays matched to the measured N(18, 3) s (uniform: 12.8 s plus up to 10.4 s), with 5–10 % packet loss.

- Every central command arrived 13–23 s late and expired. **NP-MRD was no better than AUFLS alone** (stage 1 in all 10 runs).
- The **hybrid avoided AUFLS in every run** at both 3.5 % and 5 % losses, interrupting 1.0 and 2.0 customers, with a lowest frequency ≥ 49.460 Hz.
- **First design:** it failed in half of the 5 % runs, because late restores caused a second dip. This is fixed by correct accounting plus the restore rule.

### 9.7 E8: stronger governors (K_m 0.15 → 0.95, predictor kept at 0.15)

- **No AUFLS** under NP-MRD or the hybrid at any gain, with either predictor.
- **A stronger plant makes them over-act, not fail.**
  - At 5 % loss and K_m ≥ 0.35, AUFLS alone was never reached, yet NP-MRD still paused 1–2 homes.
  - Told the true gain, NP-MRD paused 2.1 customers instead of 3.5, and the hybrid 2.4 instead of 4.6.
- **At 10 % loss:** AUFLS alone interrupted 20–52 customers, adaptive AUFLS 7.7–20.8, and NP-MRD 4.7–7.8.
- **Conclusion:** erring towards a weak governor is the safe side.

### 9.8 E9: does it scale?

| Appliances | Homes | Selection time | Customers chosen | Exact minimum | Greedy (biggest first) | Arming plan |
|---|---|---|---|---|---|---|
| 1,000 | 397 | 0.11 s | 57 | 57 | 102 | 2.1 s |
| 2,000 | 795 | 0.42 s | 114 | 114 | 202 | 4.4 s |
| 10,000 | 4,003 | 0.01 s | 557 | 557 | 989 | 1.0 s |
| 50,000 | 19,960 | 0.06 s | 2,745 | 2,745 | 4,947 | 1.4 s |
| 100,000 | 40,022 | 0.14 s | 5,511 | 5,511 | 9,846 | 2.2 s |
| 200,000 | 80,060 | 0.30 s | 11,007 | 11,007 | 19,718 | 3.3 s |

- At 10,000 appliances, the MILP stopped at its time limit with 989 customers (557 are enough) after 1.8 s. So above 2,000 we sort homes by flexible power, which is exact for the first objective.
- Greedy selection needs about 80 % more customers.
- The relief search takes 45 ms whatever the fleet size.

---

## 10. Novelty, limitations, SDG 11, outputs, future work

### 10.1 What is new

1. **Minimum relief from a predicted nadir.** The prediction is limiter-aware: dead band and reserves.
2. **Customer-first selection.** A covering knapsack: customers (the SAIFI view), then deferred energy, then comfort, with consent and lockouts respected.
3. **A pre-armed nested ladder with RoCoF triggers.** The special-protection-scheme idea applied to household appliances, with supervision against faults.
4. **Calibration to Indian events.** It shows that textbook governor response is far too optimistic (0.95 vs about 0.15).
5. **Three-level evaluation, including our failures.** Paired simulation, a 39-bus network with a held-out predictor plus faults and recovery, and a measured testbed channel.
6. **An explainable campus twin.** Every pause is shown with its reason, on a sourced and bill-calibrated model of our own campus.

**Not new (say so):**
- frequency-responsive appliances (Short 2007, Molina-García 2011);
- the SFR model (1990);
- swing-equation disturbance estimation (Terzija 2006);
- appliances supporting UFLS in general (Wang 2016).

Our contribution is the **combination**.

### 10.2 Limitations (say them before you are asked)

- **Simulation only.** No field trial.
- **Model scope:** the neighbourhood is a single point of the grid, and the 39-bus study has no distribution feeders.
- **Calibration:** two events, both stopped by AUFLS, so the gain is an upper bound.
- **Network measurements:** on a network, central NP-MRD needs generator-bus (PMU) frequency.
- **Hybrid supervision cost:** it trips slightly later and takes more relief; a load spike can still trip a few appliances.
- **Ownership shares** (55 % AC) describe a well-off area; nationally about 17 % of urban homes have an AC (BEE–CLASP 2026).
- **Campus inputs:** the inventory is partly estimated; the usage factor is fitted to one month; the feeder assignment is an assumption.

### 10.3 Why SDG 11

SDG 11 asks for cities whose basic services survive shocks (targets 11.5 and 11.b). A feeder trip cuts clinics and water pumps along with everything else. Rakshak keeps the feeder on by asking a few consenting homes for a few minutes of patience. On our campus, the Medical Centre is never touched, and every decision is shown with its reason.

### 10.4 What we produced

- **IEEE papers:** a 13-page journal version (13 figures, 8 tables, 49 references) and a **6-page conference version**.
- **EL report:** 44 pages, on the RVCE template.
- **A2 poster.**
- **Open-source software:** simulator, controllers, experiment scripts that regenerate every number and figure, and the campus twin, with 50 automated tests, a per-building audit, and bill and event validation.

### 10.5 Future work

- A small physical fleet of smart plugs and ACs linked to the twin.
- Distribution feeders inside the network model.
- Multi-bus measurements for the central loop.
- Faster re-arming.
- A pilot discussion with BESCOM and RVCE maintenance.

---

## 11. Running the demo

### 11.1 Before you start

1. Start the server: `python run_sim.py`. Open http://127.0.0.1:8000 and **click through all 7 Story scenes once**, so every replay is cached and instant.
2. Keep tabs open: the twin, `paper/conference.pdf`, and the poster PDF.
3. Backup screenshots: `research_publication/guide_img/` and `docs/screenshots/twin-1` … `twin-5`.

### 11.2 A 5-minute demo order

1. **Story 1:** the campus. Open **Buildings** → click one building → show its sources (30 s).
2. **Story 2–3:** the trip and AUFLS. Point at the red campus and the "Restoring" banner (60 s).
3. **Story 4:** the threshold rule. "31 customers and an overshoot" (30 s).
4. **Story 5:** Rakshak. Read the explainer: measure → shortfall → prediction chart → 33.8 kW → 16 appliances, 1 customer (90 s).
5. **Story 6:** the split screen, slow network (45 s).
6. **Story 7 → Results:** 1.1 vs 11.1, and the 39-bus table (30 s).
7. **If time:** Explore → No protection, 15 % → **Blackout**. Or Rakshak predictive at 2 s delay against hybrid at 2 s delay.

### 11.3 If something goes wrong

- **Photoreal is blank or blurry:** click **Model**, which works offline.
- **A scenario is slow the first time:** that is the server simulating 6 minutes of grid time. Talk over it, or use the screenshots.
- **The app won't start:** use the screenshots and the paper figures. Don't apologise for long; just carry on.

### 11.4 Suggested split for four speakers

| Speaker | Parts | Time |
|---|---|---|
| 1 | Sections 1–3 (basics, problem, idea) | 5 min |
| 2 | Section 4 (how it works) and 5 (twin data) | 5 min |
| 3 | Sections 7–8 (live demo) | 5 min |
| 4 | Section 9 (results) and 10, closing | 5 min |

---

## 12. Questions and answers

1. **Is it tested on hardware?** No, it is all simulation. We used real Indian event data, a full-dynamics network model, and delays measured on someone else's physical testbed. A field trial is next.
2. **Why not edge relays? They need no communication.** They avoid AUFLS, but trip at fixed settings whatever the event size: 15.1 customers against 1.1. In the twin: 32 customers against 1.
3. **Why 49.45 Hz?** Stage 1 is 49.4 Hz, plus a 0.05 Hz margin for measurement and model error. E3 shows the trade-off.
4. **Why minimise customers rather than energy?** An interruption is what a household feels, and utilities report SAIFI, which counts customers. The cost: more deferred energy sometimes (E5). A utility could swap the order.
5. **Why is the calibrated gain 0.15 when the textbook value is 0.95?** In the first seconds, many units are at limits, inside dead bands or slow to respond. The textbook model cannot reproduce two real events that reached 49.4 Hz. Ours is an upper bound, and E8 tests stronger values.
6. **What if the appliance layer fails or is hacked?** AUFLS stays underneath, so the grid is no worse than today. Authenticated arming would be needed in a real deployment; we did not study cyber security.
7. **How does an appliance measure frequency?** A smart plug or inverter AC measures it from the voltage waveform. We model up to 15 mHz of error and RoCoF over 0.2 s.
8. **What if armed appliances are off when the event comes?** The plan is refreshed every 60 s, and arming is re-sent every 1 s. The ladder has spare rungs, and the central loop tops up within a second on a normal channel. Even on the 18 s channel, the hybrid avoided AUFLS in every run.
9. **Why did the first NP-MRD fail on the 39-bus system?** Double-counting relief, asking for everything when the target was unreachable, and lagging load-bus frequency. Section 9.5 has the fixes.
10. **Why the 39-bus system and not India's grid?** India's dynamic model is not public. The 39-bus system is the standard benchmark, and ANDES is open source, so anyone can reproduce our results.
11. **What is the oracle?** For each event, the least uniform relief applied 0.25 s after the event that just avoids AUFLS, found by bisection. It knows the future, so it is a lower bound: NP-MRD used 1.35× of it and the hybrid 1.69×.
12. **How is this different from Oyefeso et al.?** They track a balancing signal over minutes with a physical AC testbed. We act in the seconds after a contingency. From them we took AC lockout and surge, the physical-plus-virtual fleet idea, and their measured delays, and we credit them.
13. **Is it statistically significant?** Yes, within the model: paired runs, 95 % CI −11.1 to −8.8 customers, p = 4.1 × 10⁻²⁸. The intervals describe model variation, not field uncertainty.
14. **Privacy and consent?** Only opted-in homes take part; medical, vaccine and lighting loads are excluded; pauses are capped (AC 4 min, heater 5 min, EV 10 min); every pause is logged with its reason.
15. **How long does the optimisation take?** 0.11 s for 1,000 appliances and 0.30 s for 200,000, on one core, giving the exact fewest customers (E9).
16. **Does everything coming back cause a second dip?** It could. Rakshak restores only while the predicted dip, restart surge included, stays safe; ACs have a 3-minute lockout; the most uncomfortable rooms go first. In the twin, the last ACs return at about 186 s with frequency in the normal band.
17. **Could this replace AUFLS?** No. AUFLS is the last line of defence; Rakshak is a layer in front of it.
18. **Why does the hybrid need the central loop?** Local trips cover the first second; NP-MRD then refines the amount and manages restoration.
19. **How was the campus validated?** NAAC equipment counts and datasheets; one usage factor matches the April 2024 bill (432 kW); the Rajasthan and Khavda replays match within 3 mHz; a per-building audit checks every building in every frame.
20. **Why does AUFLS on campus show only 3 customers while the paper says 11.1?** In the twin, the stage-1 block is RVCE's own feeder: one customer (the college) plus two tenants, but 62 buildings and 688 kW. The paper's 11.1 is the average over the 500-home neighbourhood experiments.
21. **Why does adaptive AUFLS look the same as AUFLS on campus?** RVCE's feeder is one whole stage-1 block, so any stage-1 action opens all of it. Untick "Campus on AUFLS stage-1 feeder" in Explore to see the difference: 9 customers against 40.
22. **What happens with no protection?** At 5 % nothing is cut, but frequency sits at 49.09 Hz, far outside safe limits. At 15 % it reaches 47.5 Hz and the grid collapses: a blackout.
23. **What surprised you?** How weak real governor response is compared with textbooks, and how a small bookkeeping error plus a lagging measurement broke a reasonable controller on a real network.
24. **Is the paper published?** Not yet. It is prepared in IEEE format, in journal and conference versions.

---

## 13. Cheat sheet and glossary

### 13.1 Numbers

| Item | Value |
|---|---|
| AUFLS stages | 49.4 / 49.2 / 49.0 / 48.8 Hz → 5 / 6 / 7 / 7 % |
| Normal band | 49.90–50.05 Hz; blackout at 47.5 Hz |
| Rakshak target | 49.45 Hz (49.4 + 0.05) |
| NP-MRD | every 0.5 s; 20 s prediction; 1 s measurement window |
| Hybrid | plan every 60 s; 30 rungs; RoCoF over 0.2 s; trips only at ≤ 49.95 Hz, 2 readings in a row, not within 5 s of f > 50.05 Hz or V < 0.8 pu |
| Command rules | pause older than 5 s ignored; restore older than 5 s waits for ≥ 49.90 Hz |
| Governor gain | textbook 0.95 (error 0.32–0.43 Hz) → calibrated 0.15 (≤ 0.007 Hz) |
| Campus | 67 buildings (61 RVCE, 6 RVU); usage factor 0.228; 432 kW average (April 2024); 500 kW solar; 980 kVA DG; feeder 688 kW |
| Twin story event | 5 % loss at 5 s, H = 3 s; AUFLS at 7.05 s; RVCE back at about 122 s |
| Twin NP-MRD decision | 49.808 Hz, −0.366 Hz/s → 81 kW short → 49.064 Hz without action → 33.8 kW → 16 appliances, 1 customer |
| E1 | 1,620 runs; customers 11.1 / 2.7 / 12.4 / 15.1 / **1.1** / 1.4; AUFLS 150 / 150 / 0 / 0 / **0** / 0 of 270 |
| E2 | NP-MRD safe up to 0.5 s; 2 s → 1 stage, about 22 customers; hybrid never (≤ 2.5 customers) |
| E6 | AUFLS 12/18; NP-MRD 0/18, 1.35× oracle; hybrid 0/18, 1.69×; recovery 0 re-trips |
| E7 | NP-MRD = AUFLS (10/10); hybrid 0 AUFLS |
| E8 | no AUFLS at any gain; told the true gain, 2.1 vs 3.5 customers |
| E9 | 200,000 appliances in 0.30 s, exact minimum |
| Tests | 50 automated |

### 13.2 Glossary

- **AUFLS / UFLS:** automatic under-frequency load shedding.
- **Feeder:** a distribution line that supplies a whole area.
- **Inertia H:** stored rotating energy, in seconds.
- **RoCoF:** rate of change of frequency (Hz/s).
- **Nadir:** the lowest frequency reached.
- **Governor:** a power plant's speed control; **droop** is its strength; **dead band** is the range it ignores.
- **SFR model:** a simple model of system frequency after an imbalance.
- **Swing equation:** 2H·df/dt = power imbalance.
- **Covering knapsack:** pick items that cover at least a requirement at the least cost.
- **Lexicographic:** optimise the first goal fully, then use the next only to break ties.
- **SAIFI:** an index counting how many customers are interrupted.
- **Special protection scheme:** actions decided in advance, triggered locally.
- **AGC / secondary control:** slow control that restores 50 Hz over minutes.
- **PMU / COI frequency:** phasor measurement unit; centre-of-inertia (inertia-weighted) frequency.
- **Oracle:** an ideal controller that knows the future; used as a lower bound.
- **ETP model:** the thermal model of a room or water tank.
- **ANDES:** an open-source power-system simulator.
- **HIL:** hardware-in-the-loop.
- **Digital twin:** a live simulated copy of a real place.
