# 7. Results and Discussion

## 7.1 Experimental design

[[tab:experiments]] lists the seven experiments. E1 to E5 use the 500-building area of Section 5.3. Each run simulates 270 s with a step loss at 5 s (at 40 s in E7), and runs are paired on seed: a seed fixes enrollment, ownership and use, so every policy faces the same homes. The intervals reported below describe this modelled variation only, not uncertainty about a real grid.

: TAB:experiments| Experiments carried out

| No. | Question | Factors | Runs |
|:---:|:-----------|:-------------------------|:----:|
| E1 | Main comparison | 5 policies × H ∈ {5, 3, 2} s × loss ∈ {2, 3.5, 5} % × enrollment ∈ {25, 50, 100} % × 10 seeds | 1,350 |
| E2 | Command delay and loss | NP-MRD and hybrid × latency 0 to 2 s (jitter half the latency) × packet loss {0, 20, 40} % | 300 |
| E3 | Protection margin | NP-MRD with margin m from 0 to 0.30 Hz | 70 |
| E4 | Inertia error | NP-MRD with the inertia estimate off by −30 % to +30 % | 50 |
| E5 | Textbook governor | 4 policies, K~m~ = 0.95, losses of 10 % and 18 % | 100 |
| E6 | Network model | IEEE 39-bus in ANDES: 3 locations × 3 sizes × H ∈ {5, 3} s; 6 policy variants | \NetRuns{} |
| E7 | HIL testbed channel | Nominal and extreme channels, 5 policies, 2 sizes, 10 seeds | 140 |

The metrics are: **customers interrupted**, counting a customer once if any of its appliances was paused or its feeder opened; **AUFLS stages** operated; **households disconnected** by AUFLS; **critical energy not served** (energy that medical and essential loads did not receive); the frequency **nadir**; **deferred energy**; and **comfort violation** in degree-minutes.

## 7.2 Main comparison (E1)

[[tab:main]] gives the means over all \CasesMain{} cases of E1 (\RunsMain{} runs). NP-MRD interrupted \RatioAuflsNp{} times fewer customers than AUFLS alone and \RatioHeurNp{} times fewer than the threshold heuristic. Paired on seed over all cases, it changed the number of customers interrupted by \CustNpVsAufls{} relative to AUFLS (95 % interval \CustNpVsAuflsLo{} to \CustNpVsAuflsHi{}, Wilcoxon p = \CustNpVsAuflsP{}) and by \CustNpVsHeur{} relative to the heuristic (\CustNpVsHeurLo{} to \CustNpVsHeurHi{}, p = \CustNpVsHeurP{}). AUFLS operated in \StageCasesNpmrd{} of the \CasesMainRuns{} NP-MRD runs and in \StageCasesHybrid{} of the hybrid runs, against \StageCasesAufls{} runs for AUFLS only.

: TAB:main| Means over all E1 runs. Cust.: customers interrupted; Stages: AUFLS stages operated; Disc.: households disconnected by AUFLS; ENS: critical energy not served

| Policy | Cust. | Stages | Disc. | ENS (Wh) | Nadir (Hz) |
|:---|:---:|:---:|:---:|:---:|:---:|
| AUFLS only | \CustAufls | \StagesAufls | \DiscAufls | \EnsAufls | \NadirAufls |
| Threshold heuristic | \CustHeur | \StagesHeur | \DiscHeur | \EnsHeur | \NadirHeur |
| Edge relays | \CustEdge | \StagesEdge | \DiscEdge | \EnsEdge | \NadirEdge |
| **NP-MRD** | **\CustNpmrd** | **\StagesNpmrd** | **\DiscNpmrd** | **\EnsNpmrd** | **\NadirNpmrd** |
| Hybrid | \CustHybrid | \StagesHybrid | \DiscHybrid | \EnsHybrid | \NadirHybrid |

[[fig:traj]] shows why. For a 5 % loss at H = 3 s, AUFLS removes a whole stage of feeder load at 49.4 Hz, which is far more than the event needs and sends frequency well above the normal band. The threshold heuristic starts earlier, at 49.6 Hz, and sizes its relief from the frequency error, so it also takes more than needed and pauses appliances in many homes. Edge relays trip whichever appliances happen to have thresholds above the frequency reached, so the number of homes involved depends on how far frequency falls, not on how much relief is required. NP-MRD and the hybrid take only what the prediction requires and settle frequency just above the target until reserves arrive.

![FIG:traj| Frequency after a 5 % loss at H = 3 s with the calibrated gain (seed 0). The grey band is the normal band of the Grid Code, 49.90 to 50.05 Hz.](img/trajectories.png){width=5.0in}

[[fig:customers]] breaks the result down by inertia and loss size at full enrollment. The number of customers interrupted under AUFLS is fixed by the size of the stage-1 block, whatever the event. Under NP-MRD it grows with the size of the event, and stays small because the knapsack concentrates the relief in the fewest customers, preferring those with the most running flexible load, such as apartment blocks.

![FIG:customers| Customers interrupted per event at full enrollment (mean of 10 seeds). AUFLS interruptions are whole feeder blocks.](img/customers.png){width=6.9in}

## 7.3 Command delay and packet loss (E2)

[[fig:comm]] varies the one-way command latency and the packet loss at H = 3 s and a 5 % loss. Central NP-MRD keeps its advantage while the delay is short compared with the time it takes frequency to reach its nadir. Up to \NpBelowMaxLatency{} s of latency it kept frequency above 49.4 Hz in every run except those with \NpBelowLatency{} s latency and \NpBelowLoss{} % packet loss, where dropped commands let AUFLS operate (\NpBelowStages{} stages on average). At \WorstLatency{} s, the largest latency tested, its relief arrived after frequency had crossed 49.4 Hz in every seed; with \WorstLoss{} % loss it operated \WorstStagesNp{} AUFLS stages and interrupted \WorstCustNp{} customers on average. The hybrid's armed sets act within the local detection delay, whatever the channel does, so its central loop only refines. In no tested combination did AUFLS operate under the hybrid, and it interrupted at most \HyMaxCustComm{} customers on average.

![FIG:comm| Effect of one-way command latency (jitter equal to half the latency) and packet loss on (a) customers interrupted and (b) AUFLS stages operated (H = 3 s, 5 % loss, 10 seeds).](img/communication.png){width=6.9in}

## 7.4 The extreme channel of the HIL testbed (E7)

E7 replays the two channels reported by Oyefeso et al. [@oyefeso2024]. The contingency is placed at 40 s so that arming messages arrive as they would in normal operation. [[fig:hil]] shows the outcome. With the nominal channel, NP-MRD and the hybrid behave as in E1.

With the extreme channel, every central curtailment arrives 13 to 23 s after it was sent, so all of them expire and NP-MRD falls back to AUFLS alone: stage 1 operated in all \HilNPMRDExtremeLFiveRuns{} runs at each loss size, and \HilNPMRDExtremeLFiveDisc{} households lost supply. In a first run without the 5 s expiry, these late commands arrived in bursts after the nadir and paused far more appliances than the event needed; that is why curtailments now carry a time to live.

The hybrid's arming had been delivered before the event and its trips are local. At a 3.5 % loss it kept frequency above 49.4 Hz in every run and interrupted \HilHybridExtremeLThreeCust{} customer on average, the same as on the nominal channel. At 5 % AUFLS operated in \HilHybridExtremeLFiveAuflsRuns{} of \HilHybridExtremeLFiveRuns{} runs, with nadirs of \HilHybridExtremeLFiveTripNadirMin{} to \HilHybridExtremeLFiveTripNadirMax{} Hz, just below the relay setting. The shortfall comes from the age of the arming plan. It was made 40 s before the event from the appliances that were running then, and some had cycled off since. On the nominal channel the central loop makes up the difference within a second; on the extreme channel it cannot. Schemes that act only locally do not depend on the channel at all: the threshold heuristic avoided AUFLS in every run, at \HilHeuristicLocalLFiveCust{} customers per event at a 5 % loss, against \HilHybridNominalLFiveCust{} for the hybrid on a working channel.

![FIG:hil| Outcomes under the nominal and extreme channels of the HIL testbed (H = 3 s, full enrollment, 10 seeds). Light bars: 3.5 % loss; dark bars: 5 % loss; hatched: extreme channel.](img/hil_channel.png){width=6.9in}

## 7.5 Network validation on the IEEE 39-bus system (E6)

[[tab:network]] and [[fig:network]] give the results on the 39-bus system. AUFLS alone operated in \NetAuflsAufls{} of the 18 events, opening stage 1 at almost every load bus. The hybrid avoided AUFLS in all 36 of its runs (two predictor fits), never took frequency above 50.05 Hz, and used about \NetHyTrajOracle{} times the relief of the oracle. Its first local trips occurred \NetFirstTripMean{} s after the event on average and at most \NetFirstTripMax{} s.

: TAB:network| E6 results on the IEEE 39-bus system over 18 events per policy (3 locations, 3 sizes, 2 inertias)

| Policy (predictor fit) | AUFLS runs | Lowest bus nadir (Hz) | Peak (Hz) | Runs above 50.05 Hz | Relief ÷ oracle |
|:---|:---:|:---:|:---:|:---:|:---:|
| No action, no relays | – | \NetNoneMinNadir | – | – | – |
| AUFLS only | \NetAuflsAufls | \NetAuflsMinNadir | \NetAuflsPeak | \NetAuflsOver | – |
| NP-MRD (nadir fit) | \NetNpNadirAufls | \NetNpNadirMinNadir | \NetNpNadirPeak | \NetNpNadirOver | \NetNpNadirOracle |
| NP-MRD (trajectory fit) | \NetNpTrajAufls | \NetNpTrajMinNadir | \NetNpTrajPeak | \NetNpTrajOver | \NetNpTrajOracle |
| Hybrid (nadir fit) | \NetHyNadirAufls | \NetHyNadirMinNadir | \NetHyNadirPeak | \NetHyNadirOver | \NetHyNadirOracle |
| Hybrid (trajectory fit) | \NetHyTrajAufls | \NetHyTrajMinNadir | \NetHyTrajPeak | \NetHyTrajOver | \NetHyTrajOracle |

Central NP-MRD avoided AUFLS in 16 of 18 events, but it over-relieved badly at H = 3 s: its relief averaged \NetNpTrajOracle{} times the oracle's, frequency exceeded 50.05 Hz in \NetNpTrajOver{} of 18 events, and at a 6.5 % loss stage 1 still operated in two events. Fitting the predictor to the whole trajectory instead of the nadir did not change this, so the cause is not the parameter fit. We traced it in the focus case (bus 16, 5 %, H = 3 s). The first dispatch, 0.5 s after the event, found no shortfall: at that moment the average frequency at the load buses lagged the centre-of-inertia frequency by about 50 mHz, so the swing-equation estimate (3) was low. Relief started only 1.5 s after the event, when frequency was already near the target and falling, and the correction then asked for the full flexible capacity. RoCoF in the first 0.2 s differed by a factor of up to \NetRocofRatioMax{} between buses in the same event, which is exactly the measurement problem a single central estimate runs into. The hybrid needs no estimate at the moment of the event: its triggers fire at whichever buses see a steep enough RoCoF, and enough of them do.

![FIG:network| E6 on the IEEE 39-bus system. (a) Centre-of-inertia frequency for a 5 % loss at bus 16 with H = 3 s. NP-MRD with either predictor fit acts late and over-relieves; the hybrid holds frequency near 49.5 Hz with no feeder opened. (b) Predicted against simulated nadirs at the held-out locations.](img/network.png){width=6.9in}

The predictor itself was reasonably accurate. The nadir fits gave $K_m$ from \NetGainMin{} to \NetGainMax{}, and the trajectory fits gave $K_m$ = \NetTrajGainMin{} with $T_R$ = \NetTrajTrMin{} s, much faster than the 8 s reheat constant because the TGOV1N governors respond within about two seconds. Held-out nadir errors were at most \NetCalErrNadirMax{} Hz and \NetCalErrTrajMax{} Hz. The problem is therefore not the prediction but the measurement at the moment of the event. We report this as a negative result for central dispatch: it is the main reason the pre-armed hybrid became a contribution of this work. Our port of NP-MRD to ANDES omits restoration, so the sustained over-frequency after the peak in [[fig:network]]a overstates what the full controller would allow; the over-relief and the first overshoot are not affected.

## 7.6 Margin, inertia error and textbook governor (E3 to E5)

[[fig:margin]] shows what the protection margin costs. Without a margin NP-MRD put the nadir at \MarginZeroNadir{} Hz, uncomfortably close to the relay setting. Raising the margin to \MarginMax{} Hz raised the customers interrupted from \MarginCustLo{} to \MarginCustHi{}. We use 0.05 Hz.

![FIG:margin| Effect of the protection margin m on NP-MRD (H = 3 s, 5 % loss, 10 seeds): (a) customers interrupted, (b) frequency nadir; the dashed line is AUFLS stage 1.](img/margin.png){width=5.6in}

When the controller's inertia estimate was 15 to 30 % too high, NP-MRD still avoided AUFLS. When it was 30 % too low, the controller under-predicted how fast frequency would fall and AUFLS operated in \InertiaMinusThirtySeedsAufls{} of 10 seeds. A good inertia estimate [@inoue1997] is therefore a prerequisite for deployment. With the textbook governor gain and larger losses (E5), NP-MRD and the hybrid again avoided AUFLS with several times fewer customers than the heuristic. At an 18 % loss, however, NP-MRD deferred more total energy than the heuristic, because the knapsack prefers a few large appliances such as EV chargers, which stay paused until generation recovers. Customer count and deferred energy compete with each other; putting customers first is a design choice that a utility could reverse.

## 7.7 Discussion

Three findings stand out. First, sizing matters as much as speed. Every policy that pauses appliances avoided AUFLS in most E1 cases, but the threshold heuristic and the edge relays did it by pausing appliances in far more homes than the event needed. A prediction of the nadir is what lets a controller stop at the minimum.

Second, the textbook governor model is optimistic for India. Both recent events fell to the first stage, which a full droop response would have prevented. A controller sized with textbook parameters would have under-estimated the relief needed. Calibrating to real events, even only two of them, changed the design.

Third, central dispatch alone is fragile. On a network model whose dynamics it did not share, NP-MRD was late and over-relieved, and under the delays of a physical testbed its commands could not act at all. Arming appliances in advance, and letting each one trip on its own measurement, solved the network problem in every tested event and the channel problem in most of them; where it fell short, the arming plan was 40 s old. Refreshing the arming more often is the obvious next step. This is the same lesson that special protection schemes learned decades ago [@anderson1996], applied to household appliances.

The work has clear limits. The area study is a single node, the network study has no distribution feeders, and its appliance relief is a fraction of each bus's load. The Indian calibration rests on two events, both arrested by AUFLS, so the gain is bounded rather than identified. Appliance response, consent and comfort are models; the campus inventory is partly declared, and its usage factor is fitted to one month of billing. Secondary control and reclosing are compressed into minutes, which affects the recovery phase but not the first-minute response on which the comparisons rest. No field trial was carried out.

# 8. Prototype (Software)

## 8.1 Prototype Description

The prototype is the Rakshak digital twin: a web application served by the Python backend and opened in any modern browser. [[fig:concept]] showed the moment AUFLS opens the campus feeder; in that story replay, AUFLS took the whole campus off the grid (62 buildings at the peak, essential circuits running on UPS and generators). [[fig:threshold]] shows the same event under the simple threshold rule, which kept the feeder closed but paused appliances of 31 customers. NP-MRD kept it closed while pausing appliances of a single customer, the campus itself, with a lowest frequency of 49.609 Hz.

![FIG:threshold| Story scene 4, a simple threshold rule: appliances are switched off as soon as frequency falls below 49.6 Hz, in proportion to the drop. AUFLS is avoided but far more homes are paused than needed. Imagery: Google, Cesium ion.](img/story_threshold.jpg){width=5.0in}

[[fig:comparesplit]] shows the story scene in which commands are delayed: the screen is split between central NP-MRD and the pre-armed hybrid on the same event. A building directory lists all 67 campus buildings with their present state and demand, can be searched by name, and opens the building card of [[fig:card]].

![FIG:comparesplit| Story scene 6, delayed commands: central NP-MRD and the pre-armed hybrid side by side on the same event. Imagery: Google, Cesium ion.](img/story_comms.jpg){width=5.0in}

## 8.2 Development Process

The project was developed in phases, each kept in version control:

1. **Phase 1 (first EL review).** A 500-building simulator with the threshold heuristic, a 3D view of a generic neighbourhood and an appliance catalogue. The heuristic is still in the code as a baseline.
2. **Policy refactor.** All controllers were moved behind a common interface, and the refactor was checked to reproduce the Phase 1 results exactly.
3. **Prediction and NP-MRD.** The SFR model, the closed-form nadir, the observer, the minimum-relief search and the MILP knapsack.
4. **Calibration.** Collecting the Indian event data and fitting the gain, which changed the design (Section 5.2).
5. **Communication and the hybrid.** The channel model, the edge relays and the pre-armed hybrid.
6. **Campus twin.** Building outlines, inventories with sources, calibration to the bill, essential circuits on the generators, and the new front end with story, compare, explore and results.
7. **Validation.** The ANDES network study, the HIL channel, the browser tests and an audit of every building in every scenario.

Several problems had to be solved along the way:

- **A model that was too optimistic.** With textbook governor parameters, replaying the two Indian events gave nadirs near 49.7 to 49.8 Hz, while the real events reached 49.4 Hz. Calibrating the gain to the events fixed this and is now a contribution in its own right.
- **Central dispatch that failed on the network model.** Rather than tune the predictor to pass, we reported the result and designed the hybrid.
- **Visual correctness of the twin.** An audit found buildings whose colours did not match their simulated state and a flicker in the 3D view. Both were fixed, the AUFLS recovery and blackout scenarios were corrected, and every building was then checked in every scenario.
- **Photorealistic tiles.** Google's 3D tiles need an access token that must not be exposed in the browser, so the server fetches the tile endpoint through Cesium ion and the drawn model is kept as an offline fallback.

## 8.3 Testing and Validation

Testing was done at five levels:

1. **Unit tests** (pytest, 47 test functions in five files) check the closed-form nadir against the integrated model, the minimum-relief search, the knapsack against exhaustive search on small cases, the replay records and the scenario physics.
2. **Browser tests** (Playwright) load every view of the twin, play the story until the decision panel opens, and fail on any page error or on horizontal overflow at phone width.
3. **Per-building audit** (`building_audit.py`) replays the event under six policies and five loss sizes from 2 to 20 % and checks every RVCE building in every frame: amber only while at least one of its units is paused, a cut building drawing only its essential circuits, the Medical Centre never paused or cut, and the campus feeder opening only after frequency reaches 49.4 Hz. All 30 runs passed with no issue.
4. **Validation scripts** replay the Rajasthan and Khavda events with the campus included (recorded nadirs reproduced within 0.003 Hz, stage 1 operating) and check the campus model against the April 2024 bill and the generator rating.
5. **Experiments** E1 to E7 (Chapter 7), with paired seeds and held-out calibration.

: TAB:validation| Validation checks and outcomes

| Check | Criterion | Outcome |
|:---|:---|:---|
| Closed-form vs integrated nadir | Within 0.001 Hz without limiters | Passed |
| Held-out event nadir (calibration) | Error on event not used in fit | At most \CalTestErrMax{} Hz |
| Event replay with campus | Recorded nadirs and stage 1 | Within 0.003 Hz; stage 1 operated |
| Campus demand vs bill | April 2024 average 432 kW | Matched by one usage factor (0.23) |
| Knapsack optimality | Same result as exhaustive search | Passed on small instances |
| Network model, held-out predictor | Nadir error | At most \NetCalErrNadirMax{} Hz |
| Twin display vs simulation | 67 buildings, 30 policy and loss combinations | No issue found |

# 9. Relevance to SDG 11: Sustainable Cities and Communities

SDG 11 asks for cities and human settlements that are inclusive, safe, resilient and sustainable [@un2015]. [[tab:sdg]] maps the outcomes of this project to the relevant targets.

: TAB:sdg| How the project addresses SDG 11 and related goals

| Target | Text of the target (abridged) | How Rakshak contributes |
|:---|:---|:---|
| 11.1 | Access for all to adequate, safe and affordable housing and basic services | Clinics, cold stores and water pumps stay supplied, because feeders are not opened |
| 11.5 | Reduce the number of people affected by disasters, protecting people in vulnerable situations | Customers interrupted per event fall from about \CustAufls{} to \CustNpmrd{} in the study area |
| 11.b | Integrated policies and plans for resilience to disasters | A protection layer that utilities can plan, with AUFLS kept as the backstop |
| 7.1 | Universal access to affordable, reliable and modern energy | Fewer and shorter interruptions for households |
| 9.1 | Quality, reliable, sustainable and resilient infrastructure | Uses appliances already in homes; inspectable decisions |

Two further points connect the work to the theme. First, the campus twin makes the controller's decisions visible to students, facility staff and the utility: every pause can be opened to see what the controller measured, what it predicted and why it chose that building. Resilience that people can inspect is easier to trust and to plan for. Second, the relief comes from air conditioners and water heaters that cities are installing anyway; using them during the few minutes of an event asks nothing new of the grid's infrastructure, and the growth in cooling demand [@icap2019] makes the resource larger every year.

# 10. Conclusion

Rakshak set out to keep frequency above the first under-frequency relay setting by pausing household appliances instead of opening whole feeders. Predicting the frequency nadir and asking for the minimum relief that keeps it above 49.4 Hz avoided feeder shedding in the reported area cases while interrupting about \RatioAuflsNp{} times fewer customers than AUFLS and \RatioHeurNp{} times fewer than a threshold heuristic. Calibrating the governor gain to the Rajasthan and Khavda events showed that textbook parameters badly overstate the primary response available in India, by \CalDefaultErrMin{} to \CalDefaultErrMax{} Hz in the nadir. On a network model whose dynamics the predictor did not share, central dispatch alone acted late and over-relieved, and under the delays measured on a physical air-conditioner testbed it could not act at all. Arming nested appliance sets in advance and letting each appliance trip on its own RoCoF kept every network event above the first stage with no over-frequency, and every testbed-delay event at a 3.5 % loss; at 5 % it fell just short in \HilHybridExtremeLFiveAuflsRuns{} of \HilHybridExtremeLFiveRuns{} runs.

The RVCE campus twin turns these results into something people can see: the same event with the campus cut off, or with a few air conditioners paused and the Medical Centre supplied throughout. The objectives of Chapter 3 were met in simulation. Field validation, with measured appliance response and utility event records, is the next step.

# 11. Outcome of the Work

## 11.1 Publication

- **Research paper:** "Pausing Appliances Instead of Feeders: Nadir-Predictive Minimum Relief with Pre-Armed Local Triggers for the Indian Grid", by Naga Venkata Akhilesh Chandaluri, P Sai Lekhya, Naga Sathya Kalisetty, Ananya K R and Gowtham Prasad M E, prepared in IEEE journal format (11 pages, 6 tables, 11 figures, 47 references).
- **Target venues:** IEEE Transactions on Smart Grid or IEEE Access for the full paper; a shortened version suits the National Power Systems Conference (NPSC) or IEEE ISGT Asia.
- **Main contributions for publication:** the NP-MRD controller, the pre-armed hybrid, the leave-one-event-out calibration to Indian events, the three-level evaluation including a negative result for central dispatch, and the open campus twin.

## 11.2 Product Development (Prototype)

- **Digital twin:** a browser-based 3D twin of the RVCE campus with 67 buildings, documented inventories, photorealistic tiles, a guided story, side-by-side comparison and an explanation of every decision.
- **Simulator and controllers:** an open-source Python package with the calibrated frequency model, the 500-building area, five policies and the communication channel.
- **Reproducible results:** scripts that regenerate every experiment, figure and number from scratch.

## 11.3 Supporting Documents Provided

1. Draft research paper in IEEE format (LaTeX source and PDF).
2. This report.
3. A2 poster for the EL exhibition.
4. Source code, data with sources, and result files in the project repository.

## 11.4 Future Work

1. A small physical fleet of smart plugs and air conditioners connected to the twin, in the manner of the HIL testbed [@oyefeso2024], to measure real appliance response.
2. Distribution feeders in the network model, so that voltage and feeder loading are represented.
3. An online inertia estimate, which E4 showed to be a prerequisite.
4. Arming plans that are refreshed more often, or that over-arm in proportion to how many appliances are expected to cycle off, so that the hybrid holds at larger losses on very slow channels (E7).
5. Discussion with BESCOM and the RVCE maintenance office about a pilot on the campus feeder.
