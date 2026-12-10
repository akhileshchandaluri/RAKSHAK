# 5. Project Execution

This chapter describes each part of Rakshak in the order in which it was built. The code is in the project repository; file names are given in brackets so that each section can be traced to its implementation.

## 5.1 Frequency model of the Indian grid

The grid is represented by the reheat SFR model of Anderson and Mirheydar [@anderson1990], extended with the limiters an operator would see (`grid_engine.py`). [[fig:sfr]] shows the block diagram. The swing equation (1) is driven by the lost generation, the governor response and, when a controller acts, the appliance relief. The governor sees the frequency deviation through a dead band and responds with gain $K_m/R$; the result is limited to the available reserve and passed through the reheat turbine lag:

$$u = \mathrm{sat}_{[-r^-,\,r^+]}\!\left(-\frac{K_m}{R}\,\delta_b(\Delta\omega)\right), \qquad T_R\,\frac{dy}{dt} = u - y, \qquad \Delta P_m = y + F_H\,(u - y) \qquad (2)$$

Here $\delta_b$ removes deviations within the 30 mHz dead band, *r*^+^ = 0.15 pu and *r*^−^ = 0.30 pu are the reserve limits, and $R = 0.05$, $D = 1$, $T_R = 8$ s and $F_H = 0.3$ follow [@anderson1990]. The gain $K_m$ is the fraction of the nominal governor response that is actually available; it is calibrated in Section 5.2. The model is integrated by the fourth-order Runge–Kutta method with a 50 ms step. When the limiters are inactive, the closed-form nadir of [@anderson1990] agrees with the integrated model to within 0.001 Hz, which a unit test checks.

![FIG:sfr| Block diagram of the frequency model. The governor path includes the 30 mHz dead band and the reserve limits; AUFLS relief and appliance relief both enter at the power balance.](img/sfr.png){width=5.2in}

**Protection and recovery.** AUFLS is modelled with the four Indian stages of [[tab:aufls]]. Each stage opens whole feeder blocks after a relay dwell of 100 ms. After an event, secondary control restores the lost generation: an integral controller on the frequency error with a bias of $D + K_m/R$ and a 20 s time constant, ramp-limited to the size of the loss per 30 s. Opened feeders are reclosed by the operator in steps of at most 1 % of load once frequency has stayed at or above 49.90 Hz, the lower edge of the normal band [@iegc].

## 5.2 Calibration to the Indian events

Public reports give the loss, the frequency before the event and the nadir, but not the system base at that moment or the inertia constant. We therefore treated the base (200 or 250 GW) and $H$ (4 or 5 s) as declared assumptions and swept them (`calibration.py`). For each combination, $K_m$ was fitted to one event by root-finding on the simulated nadir, with AUFLS active and the initial frequency as reported, and then tested on the other event. This is leave-one-event-out calibration: the number reported is always the error on an event the fit did not see.

Across the eight fits the error on the held-out event was at most \CalTestErrMax{} Hz, whereas the textbook gain $K_m = 0.95$ missed the nadirs by \CalDefaultErrMin{} to \CalDefaultErrMax{} Hz ([[fig:calibration]]). The fitted gains ranged from \CalGainMin{} to \CalGainMax{}, and the rest of the work uses $K_m$ = \CalibratedGain{}.

![FIG:calibration| Replay of the two Indian events with a 200 GW base and H = 4 s, AUFLS active. With the textbook governor gain the model arrests frequency near 49.7 to 49.8 Hz; the calibrated gain reproduces the reported nadirs, which stage 1 arrested.](img/calibration.png){width=5.6in}

The result surprised us at first. A full 5 % droop response from every generator would have kept both events well above the first stage, so the response that was actually available in the first seconds was a small fraction of the nominal one. This is consistent with Grid-India's practice of assessing the frequency response characteristic after each large event [@gridindia_frc]. Because both nadirs were arrested by AUFLS near 49.4 Hz, the data bound the gain from above rather than identify it exactly: a weaker governor would have produced the same nadir with more shedding. We report the textbook gain as a sensitivity case in Experiment E5.

## 5.3 Study area, appliances and consent

The study area has 500 buildings (`fleet_simulator.py`): 466 houses, 25 apartment blocks, 6 clinics, one shop, one vaccine cold-chain store and one water pumping station. Their feeders are grouped into the four AUFLS stage blocks, and the clinics, the cold store and the pumping station are on exempt feeders. The inventory of each building is drawn from a seed, so that every policy faces exactly the same homes in a paired comparison. [[tab:ownership]] lists the ownership and use assumptions for the flexible appliances and [[tab:appliances]] their physical parameters.

: TAB:ownership| Ownership and use of flexible appliances in the study area

| Appliance | Homes that own one | Owners using it at the event | Can be paused |
|:---|:---:|:---:|:---|
| Room air conditioner | 55 % | 65 % | Yes, with consent |
| Storage water heater | 50 % | 22 % | Yes, with consent |
| Electric-vehicle charger | 8 % | 35 % | Yes, shifted |
| Oxygen concentrator, ventilator, monitor | Clinics and some homes | Always | Never |
| Vaccine refrigerator, lighting | All relevant buildings | Always | Never |

: TAB:appliances| Flexible appliance classes and their parameters

| Class | Rating (W) | Restart lockout (s) | Maximum pause (s) | Start surge |
|:---|:---:|:---:|:---:|:---|
| Room air conditioner | 2000 | 180 | 240 | 1.5 × rating, time constant 0.15 s |
| Storage water heater | 2000 | none | 300 | none |
| EV charger (shiftable) | 3300 | none | 600 | none |

Only flexible appliances in buildings whose owners have enrolled and consented can be paused; medical equipment, vaccine refrigerators and lighting never are. With these assumptions the running flexible load is \FlexShareQuarter{}, \FlexShareHalf{} and \FlexShareFull{} % of the area's demand at 25, 50 and 100 % enrollment. The last value is a deliberate stress case and not a forecast.

Following the HIL testbed [@oyefeso2024], an air conditioner that has been switched off may not restart for 180 s, and its start is modelled as a decaying power surge of 1.5 times its rating. The current inrush measured on the testbed is five to six times rating, but it lasts only 5 to 10 cycles at low power factor, shorter than our 50 ms step, so the real-power surge we model is smaller. Room and tank temperatures follow first-order ETP models with the parameters of Mathieu et al. [@mathieu2013] (`thermal.py`), and comfort is reported as degree-minutes outside the comfort band.

## 5.4 NP-MRD: nadir-predictive minimum-relief dispatch

NP-MRD (`policies/np_mrd.py`, `nadir_predictor.py`) runs every 0.5 s during an event. It has four steps.

**Step 1: estimate the shortfall.** Rearranging the swing equation (1) gives the net power deficit from quantities the controller can measure or estimate:

$$\hat{P}(t) = \Delta\hat{P}_m(t) - D\,\Delta\omega(t) - \frac{2H}{f_0}\,\frac{df}{dt} \qquad (3)$$

This is the same idea used in adaptive UFLS [@kundur1994; @inoue1997; @terzija2006]. The governor output $\Delta\hat{P}_m$ cannot be measured, so an observer copy of the governor model is driven by the measured frequency stream at 20 samples per second, a reporting rate that IEEE C37.118.1 allows for 50 Hz systems [@c37118]. The estimate is averaged over the last second. An event is detected when frequency falls 20 mHz below its pre-event value or RoCoF falls below −0.05 Hz/s.

**Step 2: predict and find the minimum relief.** From the current state, the controller integrates the same model forward over a horizon of 20 s for a set of candidate reliefs $r$, each applied after the actuation delay, and returns the smallest one whose predicted minimum frequency stays at or above the target:

$$R^\ast = \min\left\{\, r \in [0, \bar r] \;:\; \min_{t \le \tau \le t+20\,\mathrm{s}} \hat f(\tau; r) \ \ge\ f_{\mathrm{tgt}} \right\}, \qquad f_{\mathrm{tgt}} = \min(49.4 + m,\ f(t) - 0.01) \qquad (4)$$

The margin $m$ is 0.05 Hz, so the target is 49.45 Hz. Because the predicted minimum rises monotonically with $r$, the search uses three passes of a 33-point grid and reaches a precision of 0.0002 pu. The upper bound $\overline{r}$ is the available flexible load or the estimated deficit plus 0.01 pu, whichever is smaller, because relief beyond the deficit cannot raise the nadir further and only creates a surplus. [[fig:predict]] shows the three cases the rule separates.

![FIG:predict| Predicted frequency after a 5 % loss (H = 3 s, calibrated gain) with no relief, with the minimum relief R* and with twice that amount, all applied after 0.5 s. R* places the predicted nadir on the 49.45 Hz target; more relief only raises frequency further and interrupts more customers.](img/predict.png){width=4.8in}

**Step 3: choose the appliances, customers first.** Given *R*^\*^, the controller chooses appliances by solving a small mixed-integer program, a covering knapsack. The binary variable $x_i$ selects appliance $i$ with running power $p_i$, and $z_b$ marks customer $b$ as newly interrupted:

$$\min_{x,z}\ \sum_b z_b + \epsilon_1 \sum_i \tilde e_i x_i + \epsilon_2 \sum_i \rho_i x_i \quad \text{s.t.} \quad \sum_i p_i x_i \ge R^\ast,\ \ x_i \le z_{b(i)},\ \ x_i, z_b \in \{0,1\} \qquad (5)$$

Here $\tilde e_i$ is the guaranteed deferred energy of the appliance (its power times its minimum off time, which for an air conditioner is the lockout), and $\rho_i$ is its position in its comfort band, the priority-stack idea of Lu [@lu2012], with least laxity first for EV chargers [@xu2016]. The small weights $\epsilon_1 = 1/(n+1)$ and $\epsilon_2 = \epsilon_1/(n+1)$ make the objective lexicographic: first the fewest customers, then the least deferred energy, then the most comfort slack. A customer who has already been curtailed carries no new cost, so the solver prefers to take more from a household it has already touched. The first term therefore counts customers in the same way as the reliability index SAIFI [@ieee1366]. The program is solved with HiGHS [@huangfu2018] through SciPy, and small instances are checked against exhaustive search in the test suite.

**Step 4: restore.** Paused appliances are restored in order of comfort urgency once the predicted minimum frequency, including the restart surge held at its peak, stays at least 0.05 Hz above the target. Once frequency is back in the normal band, restoration continues only while the predicted dip stays within 0.10 Hz of the lower edge of the band, so that returning load does not pull frequency back out while reserves are still ramping.

[[fig:explainer]] shows how these four steps appear to a user of the twin. For the decision shown, the controller measured 49.808 Hz falling at 0.366 Hz/s, estimated a net deficit of 81 kW (5.14 % of demand), predicted a minimum of 49.064 Hz without action and 49.452 Hz with the chosen relief, and asked for 33.8 kW. It found that relief in 16 appliances belonging to a single customer, the RVCE campus, out of 322 eligible appliances in 207 consenting homes.

![FIG:explainer| The decision panel of the twin for one NP-MRD decision, 5.5 s into the event: measured frequency, estimated shortfall, predicted trajectories with and without relief, the minimum relief and the appliances chosen.](img/explainer.jpg){width=2.2in}

## 5.5 The pre-armed hybrid

NP-MRD cannot act faster than its dispatch cycle plus the time a command takes to reach the appliance. Special protection schemes in power systems avoid this by computing their actions in advance and triggering them locally [@anderson1996]. The hybrid (`policies/hybrid.py`) does the same with appliances.

**Ladder of contingencies.** Before any event, and again every 60 s, the controller considers contingency sizes $P_k = 0.01k$ pu for $k = 1, \dots, 30$. For each it computes the minimum relief $R_k$ of equation (4), assuming that relief begins after a local detection delay of 0.25 s, and chooses the extra appliances $\Delta R_k = R_k - R_{k-1}$ from those not yet armed with the knapsack (5). The sets are therefore nested: the appliances added at rung $k$ are needed for every contingency larger than $P_{k-1}$. Each of them is armed with a trigger equal to the RoCoF that the model predicts over the first 0.2 s for contingency $P_{k-1}$:

$$\theta_k = \frac{\hat f(0.2\ \mathrm{s};\ P_{k-1}) - f_0}{0.2\ \mathrm{s}} \qquad (6)$$

[[fig:ladder]] shows the ladder for $H = 3$ s. With the calibrated gain no relief is needed below a \LadderFirstLevel{} % contingency, and above \LadderMaxFeasible{} % no relief that starts 0.25 s after the event can hold 49.45 Hz, so those rungs are armed with everything left.

![FIG:ladder| Pre-arming ladder for H = 3 s and the calibrated gain. (a) Armed relief grows in nested steps with contingency size. (b) Each step is armed with the RoCoF predicted for the previous rung, so it trips for every larger contingency. Shaded: contingencies that no relief applied after 0.25 s can contain.](img/ladder.png){width=6.5in}

**Local triggering and central refinement.** Arming messages are broadcast every second over the same impaired channel, so a lost message is repaired a second later. Each appliance controller measures RoCoF over a 0.2 s window and trips when it falls below its armed trigger, but only within 3 s of its own event detection, so that slow drifts in frequency do not trip it. NP-MRD then runs as before: it adds relief if its prediction shows a shortfall and restores appliances that turn out not to be needed.

## 5.6 Baseline policies

Three baselines were kept for comparison, all with AUFLS underneath as the backstop:

- **AUFLS only**, today's practice.
- **Threshold heuristic**, the project's original controller from the first phase of this EL project (`policies/heuristic.py`), kept unchanged. It starts curtailing enrolled appliances when frequency falls to 49.6 Hz, or when RoCoF falls below −0.5 Hz/s, and sizes the relief from the measured imbalance plus 0.08 pu per hertz below 49.9 Hz.
- **Edge relays** (`policies/edge.py`), in which every enrolled appliance trips at its own threshold drawn uniformly between 49.45 and 49.80 Hz and reconnects after a random hold of 5 to 40 s once frequency is back in band, following [@molina2011; @short2007; @sinitsyn2013].

## 5.7 Communication channel

Commands from a central controller pass through a channel model (`policies/comms.py`) with delay $\tau = L + U(0, J)$ for latency $L$ and jitter $J$, and each message is lost with probability $p$. Lost commands are not acknowledged; the controller simply re-plans on its next cycle. Each curtailment command carries the time it was sent, and an appliance ignores one that is more than 5 s old. A curtailment worked out from frequency measured that long ago would arrive after the nadir it was meant to stop, and by then the controller has already planned around it. Restore and arming messages do not expire. In E1 to E6 no delay exceeds 3 s, so the expiry only matters in E7. Appliance controllers measure frequency locally with a building-specific error of up to ±15 mHz. For Experiment E7, the extreme channel of the HIL testbed, a normal delay with mean 18 s and standard deviation 3 s, is represented by the uniform distribution with the same mean and standard deviation, $L = 18 - 3\sqrt{3} \approx 12.8$ s and $J = 6\sqrt{3} \approx 10.4$ s, with a loss rate drawn between 5 and 10 % for each seed.

## 5.8 Network model in ANDES

Experiments E1 to E5 use the same SFR structure for the plant and for the controller's predictor, and every customer sees one frequency. To remove both simplifications, Experiment E6 (`benchmarks/network_validation.py`) uses the IEEE 39-bus New England system [@athay1979] in ANDES 2.0, an open-source power-system simulator [@cui2021]. It has ten round-rotor generators (GENROU model) with TGOV1N governors, IEEEX1 exciters and IEEEST power-system stabilisers, and loads that are 40 % constant power, 30 % constant current and 30 % constant impedance. Machine inertia is scaled to $H = 5$ s or 3 s on the system load, and governor droops are set so that the steady-state primary response per megawatt of load matches the calibrated Indian model.

Every load bus has its own frequency measurement and its own four-stage AUFLS relays. Flexible load is 10 % of each bus's demand. The central channel has 0.5 s latency, and in the hybrid each appliance trips on the RoCoF of its own bus. The predictor is not given the plant: for each held-out disturbance location it is fitted to the uncontrolled responses at the other two locations, either on the nadir alone or on the whole trajectory. An oracle that applies uniform relief 0.25 s after the event finds, by bisection, the smallest amount that avoids AUFLS, which gives a lower bound on the relief any controller could use.

## 5.9 Digital twin of the RVCE campus

The simulator drives a browser-based 3D digital twin of the RVCE campus in Bengaluru. It was built in four layers.

**Geometry.** Outlines, names and floor counts of the 67 campus buildings come from OpenStreetMap, checked against the architects' key plan in the NAAC report, with Microsoft machine-detected footprints where OpenStreetMap has none (`tools/build_campus.py`). The twin can show either this drawn model or Google's photorealistic 3D tiles of the campus, streamed through Cesium ion and rendered with the open-source 3D Tiles renderer for three.js. [[fig:campus]] shows the photorealistic view.

![FIG:campus| Opening scene of the twin: the RVCE campus over Google photorealistic 3D tiles, with the guided story on the left and the campus power summary at the top. Imagery: Google, Cesium ion.](img/campus.jpg){width=6.0in}

**Equipment inventories.** Each building carries an equipment inventory built from published figures. The NAAC Self Study Report of 2024 gives the counts: 122 classrooms with 95 smart boards and 27 projectors, 155 laboratories including 73 computer laboratories with 2,499 desktops, a data centre with 11 servers and one HPC server, 140 Wi-Fi access points, 9 lifts and 1,280 hostel rooms. Lighting is sized by the lumen method for the recommended illuminance, and declared densities (for example, fans per square metre) are used only where no count is published and are flagged as such. Every rating cites a manufacturer datasheet, a Government of India programme specification such as EESL's UJALA LED tube light or the national efficient fan programme, or a utility reference value (`data/rvce/equipment.json`). [[tab:campusdata]] lists the main data sources.

: TAB:campusdata| Data sources of the RVCE campus twin

| Item | Value used | Source |
|:---|:---|:---|
| Campus buildings | 67 (56 named) | OpenStreetMap; architects' key plan (NAAC) |
| Documented built-up area | 67,721 m² on 16.85 acres | NAAC Self Study Report, 2024 |
| Teaching and lab spaces | 122 classrooms, 155 labs, 2,499 desktops | NAAC Self Study Report, 2024 |
| Hostels | 1,185 boys' rooms, 95 girls' rooms on campus | NAAC report; RVCE website |
| Supply | One BESCOM HT consumer (HT2C), 740 kVA contract demand | BESCOM bill, April 2024 |
| Rooftop solar | 500 kW on eight buildings | BESCOM SRTPV commissioning report |
| Backup | Two generators totalling 980 kVA, with UPS | NAAC Self Study Report, 2024 |
| Monthly consumption | 311,250 kWh (April 2024) | BESCOM bill and maintenance office note |

**Calibration to the electricity bill.** A single usage factor, fitted to the April 2024 bill, makes the model's average demand match the campus consumption of 432 kW (311,250 kWh in 720 hours, after adding the 51,680 kWh of rooftop solar used on campus and removing 3,230 kWh of sub-metered tenants). The fitted factor is 0.23. The connected load of the RVCE buildings comes to about 1,830 kW, of which about 92 kW is essential.

**Essential circuits and the feeder.** Teaching displays, servers, network equipment, lifts, water pumps, exit signs, CCTV, research freezers and the health centre are on the circuit backed by UPS and the 980 kVA of generators. The campus is a single 11 kV consumer, so it is modelled as one feeder in AUFLS stage 1, and the whole campus counts as one customer. Replaying the Rajasthan and Khavda events with the campus included reproduces the recorded nadirs within 0.003 Hz and the operation of stage 1. [[fig:card]] shows the information the twin keeps for one building.

![FIG:card| Building card of the Civil Engineering department during an NP-MRD event: present and normal demand, installed and essential load, floors and rooms from the NAAC report, the reason for its response in this run, and the itemised equipment with sources.](img/card.jpg){width=2.0in}

**Views.** The front end has five views. *Story* walks through the event in seven scenes (the campus, the trip, today's AUFLS, a simple threshold fix, Rakshak, delayed commands, and results over hundreds of events). *Compare* plays two policies side by side on the same event. *Explore* lets the user set the generation lost, the grid inertia, the governor response, the share of households participating, the command delay and the packet loss, and run a new event. *Results* shows the experiment figures and *Methods* the sources and assumptions. Every building is coloured by its state: green when supplied, amber when appliances are paused, red when its feeder is cut, with violet windows for essential circuits running on UPS or generators, and grey for buildings outside RVCE.

## 5.10 Software implementation

[[fig:software]] shows how the code is organised. The simulation core and the controllers are written in Python with NumPy and SciPy. A FastAPI server exposes REST endpoints for replays (`/api/replay`), the campus buildings and inventories (`/api/campus`), the calibration, the experiment results and the 3D tiles (`/api/tiles3d`, which keeps the Cesium token on the server), and a WebSocket stream (`/ws/telemetry`) for live frequency and fleet state. Replays are deterministic and scrubbable, and each one carries a decision record for every curtailment, which is what the decision panel in the twin displays. The front end is plain JavaScript modules with three.js for the 3D scene.

![FIG:software| Software architecture of Rakshak. Controllers in blue and orange are the contributions of this work. The benchmark scripts write result files that produce both the results view of the twin and the figures of the paper and this report.](img/software.png){width=6.9in}

The results that appear in this report are produced by three benchmark scripts. `paper_experiments.py` runs E1 to E5 in parallel worker processes, `network_validation.py` runs E6 in ANDES, and `hil_channel.py` runs E7. Each writes CSV and JSON files, and `paper/figures.py` turns those files into every figure and every number in the paper and in this report, so that no value is typed in by hand.

# 6. Tools and Techniques Used

## 6.1 Hardware Requirements

Rakshak is a software project. All experiments ran on ordinary computers, and no special hardware was needed. [[tab:hardware]] lists what was used and what a field trial would add.

: TAB:hardware| Hardware requirements

| Sl. No. | Component | Specification | Purpose |
|:-----:|:----------------|:-----------------|:----------------|
| 1 | Development computer | 4-core x86-64 CPU, 8 GB RAM or more | Development and simulation |
| 2 | Simulation server | 4 cores, run in parallel workers | 1,870 paired runs, ANDES runs |
| 3 | Browser device | Any laptop with WebGL 2 | Running the digital twin |
| 4 | Network | Internet connection | Photorealistic 3D tiles (optional) |
| 5 | Frequency-sensing smart plug (future) | Wi-Fi or Zigbee, local RoCoF | Field trial of the hybrid |
| 6 | ESP32 board (optional) | Serial link to the server | Telemetry demo |

Only row 5 is new hardware. The plugs would sense frequency themselves, so that the pre-armed hybrid can be tried on real appliances.

## 6.2 Software Requirements

All the software in [[tab:software]] is free or open source, so that anyone can rerun the experiments.

: TAB:software| Software requirements

| Sl. No. | Software | Version | Purpose |
|:-----:|:-----------------|:-------------|:--------------------|
| 1 | Python | 3.11 or later | Simulation core and controllers |
| 2 | NumPy, SciPy | 2.x, 1.11 or later | Numerical integration, HiGHS MILP solver |
| 3 | FastAPI, Uvicorn | 0.110 or later | REST and WebSocket server |
| 4 | ANDES | 2.0.0 | IEEE 39-bus dynamic simulation (E6) |
| 5 | Matplotlib | 3.8 or later | Figures |
| 6 | three.js, 3D Tiles renderer | r160, open source | 3D campus scene |
| 7 | Cesium ion, Google Map Tiles | Free tier | Photorealistic 3D tiles of RVCE |
| 8 | Playwright with Chromium | Bundled | Browser tests and screenshots |
| 9 | pytest | 9.x | Unit and scenario tests |
| 10 | LaTeX (IEEEtran) | TeX Live | Research paper |
| 11 | Git and GitHub | – | Version control and release |

## 6.3 Techniques

1. **Reduced-order power-system modelling.** The SFR model with dead band and reserve limiters, integrated by fourth-order Runge–Kutta.
2. **Model calibration with held-out validation.** Root-finding fits of the governor gain, tested leave-one-event-out.
3. **Model-predictive control.** Forward simulation over a 20 s horizon to find the minimum relief.
4. **Mixed-integer linear programming.** A lexicographic covering knapsack solved with HiGHS.
5. **Special-protection-scheme design.** Pre-computed, nested actions with local triggers.
6. **Paired statistical comparison.** Runs paired on seed, 95 % Student-t intervals and Wilcoxon signed-rank tests.
7. **Multi-machine dynamic simulation.** The IEEE 39-bus system in ANDES with held-out predictor fits.
8. **Digital-twin engineering.** Open geodata, documented inventories, billing calibration and a 3D web front end.
9. **Explainable decisions.** A decision record for every pause, shown in the twin.
10. **Reproducible research.** Every figure and number generated from result files by script.
