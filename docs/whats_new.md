# What changed since Phase 2, and what is new

This is the briefing for the EL demo and the paper. The website deliberately does not label "Phase 2" or "Phase 3"; use this page to explain the difference when asked.

## Phase 2 in one paragraph

Phase 2 (commit `3b181bc`) was a resilience simulator with these parts:
- **Grid model:** a single-area swing equation with a governor.
- **Comparison:** four modes (unmanaged, reference AUFLS, AUFLS plus a staggered frequency-threshold rule, and a bulk-restart ablation).
- **Display:** a street of 12 illustrative buildings.
- **Supporting pieces:** a NILM demo, an appliance-request and reviewer workflow, and an optional ESP32 hardware-in-the-loop prototype.

Its control rule switched appliances off in proportion to how far frequency had fallen below 49.6 Hz. It never asked how much relief protection actually needed, and the campus was not real.

## What changed

### 1. Research core (the paper)

| Area | Phase 2 | Now | Backing |
|---|---|---|---|
| Frequency model | Swing equation with a simple governor | Reheat System Frequency Response model, closed-form and exact nadir | Anderson & Mirheydar, IEEE TPWRS 1990; Kundur 1994 |
| Disturbance estimate | None | Shortfall from RoCoF via the swing equation | Kundur; Inoue 1997; Terzija, IEEE TPWRS 2006 |
| Decision | Fixed threshold, proportional | **NP-MRD**: smallest relief that keeps the *predicted* nadir above AUFLS stage 1 plus a margin | AUFLS stages: SRPC task force 2024 |
| Who is paused | Order of the list | Lexicographic covering knapsack (HiGHS MILP): customers first, then deferred energy, then comfort slack | SAIFI, IEEE Std 1366; Lu, IEEE TSG 2012; Xu et al., IEEE TAC 2016 |
| Comfort | None | ETP room-temperature model and EV laxity | Mathieu et al., IEEE TPWRS 2013 |
| Bad communication | Not modelled | Latency, jitter and packet loss; a **pre-armed hybrid** that triggers locally on RoCoF | Special protection schemes: Anderson & LeReverend 1996 |
| Fair baselines | None | Decentralised frequency relays and adaptive AUFLS sized from RoCoF | Molina-García et al., IEEE TPWRS 2011; Terzija, IEEE TPWRS 2006 |
| Calibration | Textbook constants | Governor gain fitted to the Rajasthan (2023) and Khavda (2026) events, leaving one out each time; test error ≤ 0.007 Hz | Grid-India and RPC event reports |
| Evidence | 600 paired runs of the threshold rule | Nine experiments: 2,556 single-area runs (E1–E5, E8; 10 seeds, paired Wilcoxon tests), an IEEE 39-bus network study (E6), a measured testbed channel (E7) and a scaling test (E9) | ANDES; Oyefeso et al. 2024 |
| Paper | None | 6-page IEEE conference paper and a 13-page journal version, every number generated from data | `paper/` |

### 2. Digital twin (the EL showcase)

| Area | Phase 2 | Now |
|---|---|---|
| Place | 12 illustrative buildings | The real RVCE campus and the neighbourhood around it |
| Geometry | Hand-placed boxes | **Photoreal:** Google photorealistic 3D tiles of the actual campus. **Model:** OpenStreetMap buildings, names, floors, roads, metro viaduct and river on Esri satellite imagery |
| Building data | Assumed | Energy is floor area × BEE benchmark, calibrated to RVCE's NAAC built-up area (67,721 m²) and hostel area (38,659 m²). The 500 kW rooftop PV sits on the 8 buildings named in the BESCOM report |
| Explanation | Live charts only | Seven-step guided **Story**; side-by-side **Compare**; a **decision explainer** showing what the controller measured, predicted and chose, and why |
| Look | Dashboard | Full-screen 3D, light and dark themes, sun position by NOAA equations, streetlights at civil twilight |
| Reproducibility | Live only | Deterministic replays cached by scenario and code version |

### 3. Every building powered, with sourced equipment

- **Inventories:** all 67 campus buildings have equipment lists. RVCE's documented classrooms, smart boards, projectors, computer labs, desktops, data centre, Wi-Fi and lifts are reproduced exactly, and every rating cites a datasheet, programme or utility source.
- **Calibration:** one usage factor reproduces RVCE's real April 2024 electricity bill. The old benchmark-based estimate was about three times too high.
- **Visibility:** green means a building is supplied, amber that flexible appliances are paused, red that its grid supply is cut (violet windows: essential circuits on UPS/generator). Only RVCE's buildings are coloured; buildings outside the campus (including the simulated neighbourhood homes) are grey. A campus power bar, a **Buildings** directory and a per-building equipment table show live status.
- **Whole-campus feeder:** RVCE is one 11 kV feeder, so when AUFLS stage 1 operates the whole campus loses the grid together; essentials stay on the generators.
- **Protection:** the Medical Centre is protected and never loses power. Smart boards, servers, network, lifts, pumps, exit signs, CCTV and research freezers are always supplied.
- **Unit by unit:** each building's running ACs and geysers are simulated as separate units, each with its own relay setting (edge), pre-armed trigger (hybrid), restart delay and room temperature. A building's card says how many of its units are paused or restarting and lists each unit's setting in the loaded scenario.
- **Per-building check:** `benchmarks/building_audit.py` replays all six policies at 2–20 % loss and checks every RVCE building frame by frame; [`docs/buildings.md`](buildings.md) tabulates each building's equipment, settings and behaviour.
- **Validation:** the Rajasthan 2023 and Khavda 2026 events, replayed with the campus included, match the recorded nadirs within 0.003 Hz.

### 4. Hardware

The ESP32 firmware now holds a pre-armed RoCoF trigger. It is the bench version of the hybrid's local trigger. It is optional and not part of the paper.

## Latest update: tougher tests

These changes answer the weaknesses found in the review of the paper.

- **Adaptive AUFLS baseline (E1, E6):** sizes its steps from the first rate of fall (Terzija 2006). It interrupts 2.7 customers per event instead of 11.1, but still operates in the same 150 runs; NP-MRD interrupts 2.4 times fewer.
- **Network predictor fixed (E6):** relief in flight is counted until the 1 s measurement window has absorbed it, and when no amount reaches the target NP-MRD asks for the least relief that reaches the best predicted minimum. The first design's over-relief and 51.16 Hz peak are reported.
- **False trips (E6):** faults, line trips, load spikes and measurement noise. Supervision (trip only below 49.95 Hz, two samples in a row, blocked after over-frequency or a voltage dip) stops the hybrid tripping on faults.
- **Reclosing (E6):** feeders and paused appliances come back in steps of at most 1 % of load, above 49.90 Hz.
- **Lossy channel (E2):** NP-MRD now re-sends pause commands until their effect should be visible; a paused appliance ignores repeats. E2 now trips at 40 s, like E7, so arming has finished. The first run, with the trip at 5 s, let AUFLS operate in 3 of 150 hybrid runs by 2–4 mHz; this is disclosed in the papers.
- **Governor sweep (E8):** the plant's gain from 0.15 to 0.95 with the predictor left at 0.15.
- **Scale (E9):** 1,000 to 200,000 appliances; above 2,000 the selection sorts homes by flexible power, which is exact for the first objective.
- **Twin:** the Results page shows the 39-bus table; Explore and Compare offer adaptive AUFLS.

## Latest update: a simpler website

- **Results** now shows the headline numbers, a one-row-per-method table, customers by event, the slow-network chart and the IEEE 39-bus table. The paired statistics, the safety-margin sweep and the calibration fit stay in the paper.
- **Methods** keeps what is new, the frequency rules, every model and data source, and the main assumptions.
- **Evidence register** (`evidence.html`) links RVCE's own documents (the April 2024 bill, the NAAC report, the solar reports), the grid rules and the source of every equipment rating.
- **Compare** can run the 5 % story trip or a large 15 % trip, so "No protection" shows its blackout.
- **Compare** no longer lists the two slow-network presets; that comparison stays in Story scene 6 and the Results chart.
- **Removed:** the Phase-2 street view and the appliance request and reviewer pages. They only worked with the street view; nothing in the twin showed an approved appliance. The request API remains in the backend for its tests.

## The novelty, in three sentences

1. Existing schemes either cut whole feeders (AUFLS) or curtail appliances by a fixed frequency rule. **Rakshak computes the minimum appliance relief from a predicted frequency nadir and picks the fewest consenting customers to supply it**, so AUFLS never operates while far fewer homes are touched.
2. Because central commands can arrive too late, **Rakshak pre-arms nested relief sets for a ladder of contingency sizes and lets appliances trigger locally on RoCoF**. The result is robust to 2 s latency and 40 % packet loss.
3. The work is **calibrated to Indian grid events** and shown on **a sourced digital twin of the RVCE campus**.

How it differs from Tata Power and AutoGrid:
- **Their focus:** demand response for peak reduction over minutes to hours, dispatched by the utility for energy and cost.
- **Rakshak's focus:** the first 2–10 seconds after a generator trip, sizing relief against the protection threshold.

They are different timescales, objectives and control problems.

## Headline numbers (`benchmarks/results/paper/summary.json`)

- **Customers interrupted per event:**
  - AUFLS only: 11.1, and it operates 0.56 AUFLS stages on average.
  - Adaptive AUFLS: 2.7, with the same 0.56 stages.
  - Fixed threshold rule: 12.4.
  - Local relays: 15.1.
  - **NP-MRD: 1.1.**
  - **Hybrid: 1.4.**
- **NP-MRD against AUFLS:** 10.0 fewer customers per event (95 % CI 8.8–11.1); 2.4 times fewer than adaptive AUFLS.
- **Command delay and loss (E2):**
  - central NP-MRD is safe up to 0.5 s delay at any loss rate;
  - at 2 s it lets one AUFLS stage operate and interrupts about 22 customers;
  - the hybrid operated no stage in any tested latency and loss combination.
- **IEEE 39-bus network (E6):** AUFLS acted in 12 of 18 loss events, NP-MRD and the hybrid in none.
- **Stronger governors (E8):** no AUFLS at any gain; a much stronger plant makes the controllers pause one or two homes more than needed.
- **Scale (E9):** 200,000 appliances in 0.30 s, exact minimum number of customers.

## Demo talk track (about 6 minutes)

1. **The twin (Story step 1).** Start in Photoreal. "This is RVCE from Google's aerial 3D capture. Every building's energy is calibrated to the NAAC figures. Click one." Open the Chemical Engineering block and read its sources. Switch to Model: "Our own model, used offline: OpenStreetMap names, floors and roads on satellite imagery."
2. **The event (step 2).** "A 5 % generation loss, the size of the Rajasthan 2023 and Khavda 2026 events. Watch the frequency in the top bar."
3. **AUFLS (step 3).** "At 49.4 Hz whole feeders open. Campus buildings turn red, whatever they were running."
4. **Threshold rule (step 4).** "Phase 2's rule stops AUFLS but pauses far more homes than needed, and overshoots."
5. **Rakshak (step 5).** The explainer opens. "Half a second after the trip it estimates the shortfall from the rate of fall, predicts the dip, and asks for the minimum relief. Here is the list it chose and why."
6. **Real networks (step 6).** Split screen. "With 1.5 s delay and 40 % of commands lost, central control is too late on the left. On the right, pre-armed appliances react locally within a fraction of a second."
7. **Evidence (step 7).** Then open Results and Methods if asked.

Keep **Explore** for questions: set "Command delay" to 2 s and compare policies live.

## Likely evaluator questions

- **"Is this real RVCE data?"**
  - Geometry and names are from OpenStreetMap, checked against the architects' key plan in the NAAC submission. Google's view is real photogrammetry.
  - Energy is a BEE benchmark calibrated to NAAC totals, not metered. Metered data would replace it directly (`data/rvce/overrides.json`).
- **"Why not just use AUFLS?"** AUFLS is the last line of defence. It cuts every customer on a feeder, including critical ones. Rakshak acts before it, with appliances people agreed to share.
- **"Did you invent formulas?"** No. Every model is a published one: the SFR model, swing equation, knapsack, SAIFI counting, the ETP model and SPS arming. The table above and `docs/methods.md` give each source.
- **"How do you know the predictor is right?"** It is calibrated on two Indian events with leave-one-out testing (error ≤ 0.007 Hz). The paper also reports sensitivity: with inertia underestimated by 30 %, AUFLS operated in 2 of 10 seeds.
- **"What happens if the network fails?"** That is experiment E2 and Story step 6: the hybrid's local trigger needs no message at event time.
- **"Isn't this what Tata Power does?"** See "How it differs from Tata Power and AutoGrid" above: different timescale, objective and control problem.
- **"What are the limits?"**
  - the main study is single-area; the network check (E6) is one standard test system, the IEEE 39-bus, without distribution feeders;
  - benchmark loads;
  - simulated households;
  - no field trial.

  The README lists these.

## Older documents

`architecture.md`, `model_evidence.md`, `verification_audit.md`, `presentation_guide.md`, `research_insights.md` and `feature_transfer.md` describe Phase 2 and are kept for history.
