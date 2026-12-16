# 5. Project Execution

This chapter describes each part of Rakshak in the order in which we built it. File names are given in brackets so that each part can be found in the project repository.

## 5.1 The grid frequency model

To predict how frequency will move, Rakshak needs a model of the grid. We used the standard system frequency response model of Anderson and Mirheydar [@anderson1990], which treats the whole grid as one large spinning machine (`grid_engine.py`). In words, the model says that frequency falls at a rate set by the power shortfall divided by the inertia, and that power stations push back through their governors after a short delay.

We added the details that a grid operator actually sees. Governors ignore very small changes (a dead band of 30 mHz). They can only add as much power as they hold in reserve. Steam turbines respond in two parts, a quick part and a slower part that takes several seconds. The four AUFLS stages switch off load when frequency reaches their settings, after a relay delay of 100 ms. After the trip, the lost power is slowly replaced, and switched-off feeders are reconnected by the operator in small steps once frequency is back above 49.90 Hz [@iegc]. The model is solved in steps of 50 ms, and an automated test checks it against the textbook formula.

## 5.2 Tuning the model to the Indian events

Our first version of the model used textbook values for the governors. When we replayed the Rajasthan and Khavda events with it, frequency stopped falling near 49.7 to 49.8 Hz. In reality it fell to 49.4 Hz in both events. The textbook model was too optimistic by \CalDefaultErrMin{} to \CalDefaultErrMax{} Hz.

So we tuned one number, the strength of the governor response in the first seconds (`calibration.py`). The reports give the power lost, the frequency before the event and the lowest frequency, but not the size of the grid at that moment or its inertia, so we tried two values of each and repeated the tuning for every combination. Each time, we tuned on one event and checked the result on the other. The model then predicted the lowest frequency of the event it had not seen to within \CalTestErrMax{} Hz ([[fig:calibration]]).

![FIG:calibration| Replay of the two Indian events (200 GW grid, inertia 4 s, AUFLS active). With the textbook governor response, frequency stops near 49.7 to 49.8 Hz; the model tuned to the events reproduces the reported lowest frequency, where stage 1 operated.](img/calibration.png){width=5.6in}

The tuned strength is \CalibratedGain{}, against the textbook 0.95. In plain words, much less governor help arrives in the first seconds than the textbooks assume. This changed our design: a controller built on textbook values would ask for too little relief. Because AUFLS stopped both events, the true value could be even lower; we test the textbook value separately in Test 5.

## 5.3 The test neighbourhood, its appliances and consent

The test neighbourhood has 500 buildings (`fleet_simulator.py`): 466 houses, 25 apartment blocks, 6 clinics, a shop, a vaccine cold store and a water pumping station. Their feeders are grouped into the four AUFLS stages, and the clinics, the cold store and the pumping station are on feeders that are never shed. Which homes own which appliances is drawn at random from a seed number, and every control method is tested on exactly the same homes for each seed, so the comparison is fair. [[tab:ownership]] lists the ownership assumptions and [[tab:appliances]] the appliance details. These shares describe a well-off city neighbourhood, not India as a whole. A 2024 survey of 4,321 households by the Bureau of Energy Efficiency and CLASP found air conditioners in 53 % of upper-class homes, but in 17 % of city homes and 13 % of all homes, and water heaters in 7 % of city homes [@clasp2026]. When only a quarter of homes take part, the air conditioners that can be paused (in 14 % of homes) are close to the city average. The share of EV chargers and the longest pause for each appliance are our own assumptions about what owners would agree to.

: TAB:ownership| Ownership and use of flexible appliances in the test neighbourhood

| Appliance | Homes that own one | Owners using it at the time | Can be paused |
|:---|:---:|:---:|:---|
| Room air conditioner | 55 % | 65 % | Yes, with consent |
| Storage water heater | 50 % | 22 % | Yes, with consent |
| Electric-vehicle charger | 8 % | 35 % | Yes, charging resumes later |
| Oxygen concentrator, ventilator, monitor | Clinics and some homes | Always | Never |
| Vaccine refrigerator, lighting | All relevant buildings | Always | Never |

: TAB:appliances| Flexible appliances and their limits

| Appliance | Rating (W) | Restart wait (s) | Longest pause (s) | Start-up surge |
|:---|:---:|:---:|:---:|:---|
| Room air conditioner | 2000 | 180 | 240 | 1.5 × rating, dying away in 0.15 s |
| Storage water heater | 2000 | none | 300 | none |
| EV charger | 3300 | none | 600 | none |

Only appliances in buildings whose owners have signed up and agreed can be paused. With these numbers, the running flexible load is \FlexShareQuarter{}, \FlexShareHalf{} and \FlexShareFull{} % of the neighbourhood's demand when 25, 50 and 100 % of buildings take part. The last case is a deliberate stress test, not a forecast. Room and tank temperatures follow the simple thermal models of Mathieu et al. [@mathieu2013] (`thermal.py`), and comfort is measured as how many degree-minutes a room or tank spends outside its comfort range.

## 5.4 Rakshak's predictive controller

The predictive controller (`policies/np_mrd.py`) runs every half second during an event. It has four steps.

**Step 1: estimate the shortfall.** From how fast frequency is falling and from the grid's inertia, the controller works backwards to estimate how many megawatts are missing [@terzija2006]. It reads frequency 20 times a second, a rate that the IEEE standard for grid measurement units allows [@c37118], and averages over the last second. An event is detected when frequency falls 20 mHz below its earlier value or starts falling faster than 0.05 Hz per second. Relief that has already been ordered is remembered until the one-second average has fully caught up with it, so the controller never asks for the same relief twice. (Our first version forgot it as soon as it was delivered, which made it ask twice; Section 7.5 shows what that did.)

**Step 2: predict the dip and find the least relief.** The controller runs its grid model 20 seconds into the future for different amounts of relief, and finds the smallest amount that keeps the predicted frequency at or above 49.45 Hz. That target is the stage 1 setting of 49.4 Hz plus a safety margin of 0.05 Hz. [[fig:predict]] shows why the smallest amount matters: with no relief the relays act; with the minimum, frequency settles just above the target; with twice the minimum, frequency stays well clear but twice as many appliances are paused.

![FIG:predict| Predicted frequency after a 5 % loss (inertia 3 s), with no relief, with the least relief that keeps frequency at 49.45 Hz, and with twice that amount, all starting 0.5 s after the event.](img/predict.png){width=4.8in}

**Step 3: choose the appliances, fewest homes first.** The controller then decides which appliances to pause. It solves a small optimisation problem with the open-source HiGHS solver [@huangfu2018]. The first goal is to disturb as few households as possible. Among the choices that do that, it prefers the one that defers the least energy, and then the one that keeps rooms most comfortable, using the idea of a priority list from Lu [@lu2012]. A home that is already paused costs nothing extra, so the controller prefers to take more from a home it has already asked. Counting households in this way matches the reliability index SAIFI, which utilities use to report how many customers they interrupt [@ieee1366].

**Step 4: give power back.** As soon as the prediction shows that frequency will stay safely above the target, including the surge when air conditioners restart, appliances are switched back on, the ones whose rooms are least comfortable first.

[[fig:explainer]] shows how these steps appear in the twin. In the decision shown, frequency was 49.808 Hz and falling at 0.366 Hz per second. The controller estimated that 81 kW was missing (5.14 % of demand). Without action it predicted that frequency would fall to 49.064 Hz, deep enough for two AUFLS stages. With 33.8 kW of relief it predicted 49.452 Hz, just above the target. It found those 33.8 kW in 16 appliances of a single customer, the RVCE campus, out of 322 eligible appliances in 207 consenting homes. One customer was touched instead of a whole feeder.

![FIG:explainer| The decision panel of the twin for one decision, 5.5 s into the event: measured frequency, estimated shortfall, predicted frequency with and without relief, the relief chosen and the appliances paused.](img/explainer.jpg){width=2.2in}

## 5.5 Rakshak's pre-armed mode

The predictive controller cannot act faster than its half-second cycle plus the time a command takes to reach the appliance. Power-system protection has solved this problem before with special protection schemes, which work out their actions in advance and let them be triggered on the spot [@anderson1996]. The pre-armed mode (`policies/hybrid.py`) does the same with appliances. A useful picture is a fire sprinkler: it is set in advance and opens by itself when it feels the heat, without waiting for a call from the fire station.

**A what-if list.** Before any event, and again every 60 s, the pre-armed mode asks the same question for losses of 1 % of demand, 2 %, and so on up to 30 %: how much relief would this loss need, and which appliances should provide it? Each step adds a few more appliances on top of the ones already chosen. Each appliance is given a trip setting: switch off if frequency falls faster than a certain rate. Bigger losses make frequency fall faster, so they trip more steps of the list. [[fig:ladder]] shows the list for an inertia of 3 s. With the tuned model, no relief is needed below a \LadderFirstLevel{} % loss, and above \LadderMaxFeasible{} % no relief starting 0.25 s after the event can hold 49.45 Hz, so those steps simply arm everything that is left.

![FIG:ladder| The what-if list for an inertia of 3 s. (a) Relief armed for each size of loss; each step adds to the one before. (b) The trip setting given to each step. Shaded: losses that no relief starting after 0.25 s can contain.](img/ladder.png){width=6.5in}

**Tripping on the spot.** The arming messages are re-sent every second, so a lost message is replaced a second later. Each appliance measures frequency itself, works out how fast it is falling over 0.2 s, and switches off if the fall is steep enough. No command has to arrive. The predictive controller then carries on as usual: it adds relief if more is needed and gives back what turns out not to be needed.

**Not fooled by other disturbances.** A short circuit on a line also makes frequency swing for a moment, and so does a noisy measurement. To avoid switching off appliances for those, each appliance checks three more things before it trips, as RoCoF relays do: its own frequency must be at or below 49.95 Hz, the steep fall must be seen on two readings in a row, and it must not have seen frequency above 50.05 Hz or, where it measures voltage, a voltage below 0.8 of normal in the last 5 s. Those last two are the signs of a short circuit and its clearing. Because these checks delay the trip a little, the what-if list is worked out for that delay.

## 5.6 What we compared against

Besides Rakshak's two methods, we tested four baselines:

- **AUFLS only**: today's practice.
- **Adaptive AUFLS** (`policies/adaptive_ufls.py`): the same relays, but when an event starts, the size of the loss is estimated from how fast frequency falls in the first 0.3 s, and each of the four stages is set to shed a quarter of it [@terzija2006]. This is the best-known improvement to AUFLS, and it still switches off whole feeders.
- **Simple threshold rule**: our own controller from the first phase of this EL project (`policies/heuristic.py`), kept unchanged. It starts pausing appliances when frequency reaches 49.6 Hz, or when it falls faster than 0.5 Hz per second, and pauses more the further frequency falls.
- **Self-tripping appliances (edge relays)** (`policies/edge.py`): every appliance switches itself off at its own random setting between 49.45 and 49.80 Hz, the classic decentralised idea [@molina2011; @short2007].

All the appliance methods keep ordinary AUFLS underneath as the safety net.

## 5.7 The communication network

Commands from the central controller pass through a simulated network (`policies/comms.py`) that can delay them and lose some of them. The network gives no confirmation that a command arrived, so while the controller is still waiting for a pause to show in its measurements, it sends the same pause again every half second. An appliance that is already paused ignores the repeat, so repeating is harmless. Each appliance measures frequency with a small error of up to ±15 mHz, as a real device would.

Each pause command carries the time it was sent, and an appliance ignores any pause command more than 5 s old. We added this rule after a mistake. In an early test with delays of 13 to 23 s, the late commands arrived in bursts after the dip was over and paused many appliances that were no longer needed. A command worked out from old readings is worse than no command at all. A late command to switch an appliance back on is just as risky: if it arrives while frequency is still recovering, the returning load can cause a second dip. So a restore command more than 5 s old is obeyed only if the appliance itself measures at least 49.90 Hz; otherwise it waits. Arming messages never expire. For Test 7 we used the slow network of the air-conditioner testbed [@oyefeso2024]: delays between about 12.8 and 23.2 s, with 5 to 10 % of messages lost.

## 5.8 Testing on a standard grid model

In Tests 1 to 5, the simulated grid and the controller's prediction use the same kind of model, and every building sees the same frequency. That makes life easy for the controller. To be fair, Test 6 (`benchmarks/network_validation.py`) uses the IEEE 39-bus New England test system [@athay1979] in ANDES, an open-source power-system simulator [@cui2021]. It has ten detailed generators with their own governors and voltage controls, and every load point has its own frequency and its own AUFLS relays. The central controller reads frequency at the ten power stations through grid measurement units and combines them, weighted by each machine's inertia; the appliances use the frequency at their own load point. The controller's model was tuned on other disturbance locations than the one being tested, so it never saw the answer in advance. Besides the 18 losses, Test 6 also applies disturbances that are not losses (a short circuit, a line trip, a short load spike and measurement noise) to check that nothing trips by mistake, and follows the grid for 90 s after the loss, with the power stations' automatic control and feeders switched back on in small steps, to check that recovery is safe. For comparison we also worked out an ideal benchmark: the least relief, applied evenly 0.25 s after the event, that just avoids AUFLS. No real controller can do better than this.

## 5.9 The digital twin of the RVCE campus

The simulator drives a 3D digital twin of the RVCE campus in Bengaluru, which opens in any browser. We built it in four layers.

**Buildings.** Outlines, names and floor counts of the 67 campus buildings come from OpenStreetMap, checked against the architects' key plan in the NAAC report, with Microsoft's machine-detected outlines where OpenStreetMap has none (`tools/build_campus.py`). The twin can show this drawn model or Google's photorealistic 3D view of the campus, streamed through Cesium ion. [[fig:campus]] shows the photorealistic view.

![FIG:campus| Opening scene of the twin: the RVCE campus in Google's photorealistic 3D view, with the guided story on the left and the campus power summary at the top. Imagery: Google, Cesium ion.](img/campus.jpg){width=6.0in}

**Equipment in every building.** Each building has an equipment list built from published figures. The NAAC Self Study Report of 2024 gives the counts: 122 classrooms with 95 smart boards and 27 projectors, 155 laboratories including 73 computer laboratories with 2,499 desktops, a data centre with 11 servers and one high-performance server, 140 Wi-Fi access points, 9 lifts and 1,280 hostel rooms. Lighting is sized from the recommended light levels. Every power rating comes from a manufacturer datasheet, a Government of India programme specification such as EESL's UJALA LED tube light, or a utility reference value (`data/rvce/equipment.json`). [[tab:campusdata]] lists the main sources.

: TAB:campusdata| Data sources of the RVCE campus twin

| Item | Value used | Source |
|:---|:---|:---|
| Campus buildings | 67 (56 named) | OpenStreetMap; architects' key plan (NAAC) |
| Built-up area | 67,721 m² on 16.85 acres | NAAC Self Study Report, 2024 |
| Teaching and lab spaces | 122 classrooms, 155 labs, 2,499 desktops | NAAC Self Study Report, 2024 |
| Hostels | 1,185 boys' rooms, 95 girls' rooms on campus | NAAC report; RVCE website |
| Supply | One BESCOM HT consumer (HT2C), 740 kVA contract demand | BESCOM bill, April 2024 |
| Rooftop solar | 500 kW on eight buildings | BESCOM rooftop solar commissioning report |
| Backup | Two generators totalling 980 kVA, with UPS | NAAC Self Study Report, 2024 |
| Monthly consumption | 311,250 kWh (April 2024) | BESCOM bill and maintenance office note |

**Checked against the electricity bill.** One usage factor, 0.23, makes the twin's average demand match the campus bill for April 2024: 432 kW (311,250 kWh over 720 hours, after adding the 51,680 kWh of rooftop solar used on campus and removing 3,230 kWh of sub-metered tenants). The connected load of the campus buildings comes to about 1,830 kW, of which about 92 kW is essential.

**Essential circuits and the feeder.** Teaching displays, servers, network equipment, lifts, water pumps, exit signs, CCTV, research freezers and the health centre are on the circuit backed by UPS and the 980 kVA of generators. The campus takes supply at 11 kV as a single consumer, so it is one feeder in AUFLS stage 1 and counts as one customer. Replaying the Rajasthan and Khavda events with the campus included reproduces the recorded lowest frequencies within 0.003 Hz. [[fig:card]] shows what the twin keeps for one building.

![FIG:card| Building card of the Civil Engineering department during an event: present and normal demand, installed and essential load, floors and rooms from the NAAC report, why it was or was not paused, and its equipment list with sources.](img/card.jpg){width=2.0in}

**Views.** The twin has five views. *Story* walks through an event in seven scenes: the campus, the trip, today's AUFLS, a simple threshold rule, Rakshak, delayed commands, and results over hundreds of events. *Compare* plays two methods side by side on the same event. *Explore* lets the user set the power lost, the grid inertia, the governor response, the share of homes taking part, the network delay and the share of lost messages, and run a new event. *Results* shows the experiment graphs, and *Methods* the sources and assumptions. Each building is coloured by its state: green when supplied, amber when some appliances are paused, red when its feeder is cut, with violet windows for essential circuits on UPS or generators, and grey for buildings outside RVCE.

## 5.10 Software

[[fig:software]] shows how the code is organised. The simulator and the controllers are written in Python with NumPy and SciPy. A FastAPI server provides the replays, the campus buildings and their equipment, the experiment results and the 3D map tiles (the server keeps the map access key private), and a live data stream for the twin. Every replay can be scrubbed back and forth, and each one carries a record of every decision, which is what the decision panel shows. The front end is plain JavaScript with three.js for the 3D scene.

![FIG:software| Software structure of Rakshak. The blue and orange boxes are the controllers developed in this project. The test scripts write result files that feed both the Results view of the twin and the graphs in the paper and this report.](img/software.png){width=6.9in}

Four scripts produce all the results: `paper_experiments.py` runs Tests 1 to 5 and 8, `network_validation.py` runs Test 6 in ANDES, `hil_channel.py` runs Test 7 and `scalability.py` runs Test 9. Each writes its results to files, and `paper/figures.py` turns those files into every graph and every number in the paper and in this report, so no number is typed in by hand.

# 6. Tools and Techniques Used

## 6.1 Hardware Requirements

Rakshak is a software project. All experiments ran on ordinary computers, and no special hardware was needed. [[tab:hardware]] lists what we used and what a field trial would add.

: TAB:hardware| Hardware requirements

| Sl. No. | Component | Specification | Purpose |
|:-----:|:----------------|:-----------------|:----------------|
| 1 | Development computer | 4-core x86-64 CPU, 8 GB RAM or more | Development and simulation |
| 2 | Simulation server | 4 cores, parallel workers | 2,556 test runs, \NetAllRuns{} ANDES runs |
| 3 | Browser device | Any laptop with WebGL 2 | Running the digital twin |
| 4 | Network | Internet connection | Photorealistic 3D view (optional) |
| 5 | Frequency-sensing smart plug (future) | Wi-Fi or Zigbee, measures frequency | Field trial of the pre-armed mode |
| 6 | ESP32 board (optional) | Serial link to the server | Live data demo |

Only row 5 is new hardware. Such plugs would measure frequency themselves, so the pre-armed mode could be tried on real appliances.

## 6.2 Software Requirements

All the software in [[tab:software]] is free or open source, so anyone can run the experiments again.

: TAB:software| Software requirements

| Sl. No. | Software | Version | Purpose |
|:-----:|:-----------------|:-------------|:--------------------|
| 1 | Python | 3.11 or later | Simulator and controllers |
| 2 | NumPy, SciPy | 2.x, 1.11 or later | Calculations and the HiGHS optimisation solver |
| 3 | FastAPI, Uvicorn | 0.110 or later | Web server and live data |
| 4 | ANDES | 2.0.0 | 39-bus grid simulation (Test 6) |
| 5 | Matplotlib | 3.8 or later | Graphs |
| 6 | three.js, 3D Tiles renderer | r160, open source | 3D campus scene |
| 7 | Cesium ion, Google Map Tiles | Free tier | Photorealistic 3D view of RVCE |
| 8 | Playwright with Chromium | Bundled | Browser tests and screenshots |
| 9 | pytest | 9.x | Automated tests |
| 10 | LaTeX (IEEEtran) | TeX Live | Research paper |
| 11 | Git and GitHub | – | Version control and release |

## 6.3 Techniques

1. **Grid modelling.** A simplified model of grid frequency, with the limits of real governors, solved step by step.
2. **Tuning with a fair check.** The model was tuned on one real event and checked on the other.
3. **Look-ahead control.** Running the model 20 seconds ahead to find the least relief.
4. **Optimisation.** Choosing appliances so that the fewest homes are touched, solved with HiGHS.
5. **Protection-scheme design.** Actions worked out in advance and triggered locally.
6. **Fair statistical comparison.** Every method tested on the same homes, with 95 % confidence intervals and a signed-rank test.
7. **Detailed grid simulation.** The IEEE 39-bus system in ANDES, including short circuits, line trips and recovery.
8. **Digital-twin building.** Open map data, documented equipment lists, a check against the bill and a 3D web front end.
9. **Explainable decisions.** A record of every pause, shown in the twin.
10. **Reproducible results.** Every graph and number produced from result files by script.
