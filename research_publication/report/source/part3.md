# 7. Results and Discussion

## 7.1 How we tested

[[tab:experiments]] lists the seven tests. Tests 1 to 5 use the 500-building neighbourhood of Section 5.3. Each run simulates 270 s, with the power station tripping at 5 s (at 40 s in Test 7). Every method is run on the same homes for each seed, so differences come from the method and not from luck. The confidence intervals below describe variation within the simulation, not uncertainty about a real grid.

: TAB:experiments| Tests carried out

| No. | Question | What was varied | Runs |
|:---:|:-----------|:-------------------------|:----:|
| 1 | Main comparison | 5 methods × inertia 5, 3, 2 s × loss 2, 3.5, 5 % × 25, 50, 100 % of homes taking part × 10 seeds | 1,350 |
| 2 | Slow and lossy network | Predictive and pre-armed × delay 0 to 2 s × 0, 20, 40 % of messages lost | 300 |
| 3 | Safety margin | Predictive controller with margins from 0 to 0.30 Hz | 70 |
| 4 | Wrong inertia estimate | Predictive controller with inertia estimate 30 % too low to 30 % too high | 50 |
| 5 | Textbook governors | 4 methods with the textbook governor response, losses of 10 % and 18 % | 100 |
| 6 | Standard grid model | IEEE 39-bus in ANDES: 3 locations × 3 sizes × inertia 5, 3 s; 6 controller versions | \NetRuns{} |
| 7 | Testbed's slow network | Normal and very slow network, 5 methods, 2 sizes, 10 seeds | 140 |

We measured: **customers interrupted**, counting a customer once if any appliance was paused or its feeder was switched off; **AUFLS stages** that operated; **households disconnected** by AUFLS; **essential energy not served** to medical and essential loads; the **lowest frequency** reached; **deferred energy**; and **discomfort** in degree-minutes.

## 7.2 Main comparison (Test 1)

[[tab:main]] gives the averages over all \CasesMain{} cases of Test 1 (\RunsMain{} runs). Rakshak's predictive controller interrupted \RatioAuflsNp{} times fewer customers than AUFLS alone and \RatioHeurNp{} times fewer than the simple threshold rule. Comparing the same homes run by run, it reduced the customers interrupted by \CustNpVsAufls{} per event compared with AUFLS (95 % confidence interval \CustNpVsAuflsLo{} to \CustNpVsAuflsHi{}; Wilcoxon signed-rank test, p = \CustNpVsAuflsP{}). AUFLS operated in \StageCasesNpmrd{} of the \CasesMainRuns{} predictive-controller runs and in \StageCasesHybrid{} of the pre-armed runs, against \StageCasesAufls{} runs when AUFLS worked alone.

: TAB:main| Averages over all Test 1 runs. Customers: customers interrupted; Stages: AUFLS stages operated; Households: households disconnected by AUFLS; Essential: essential energy not served

| Method | Customers | Stages | Households | Essential (Wh) | Lowest frequency (Hz) |
|:---|:---:|:---:|:---:|:---:|:---:|
| AUFLS only | \CustAufls | \StagesAufls | \DiscAufls | \EnsAufls | \NadirAufls |
| Simple threshold rule | \CustHeur | \StagesHeur | \DiscHeur | \EnsHeur | \NadirHeur |
| Edge relays | \CustEdge | \StagesEdge | \DiscEdge | \EnsEdge | \NadirEdge |
| **Rakshak predictive** | **\CustNpmrd** | **\StagesNpmrd** | **\DiscNpmrd** | **\EnsNpmrd** | **\NadirNpmrd** |
| Rakshak pre-armed | \CustHybrid | \StagesHybrid | \DiscHybrid | \EnsHybrid | \NadirHybrid |

[[fig:traj]] shows why. For a 5 % loss with an inertia of 3 s, AUFLS removes a whole stage of feeders at 49.4 Hz, far more than the event needs, and frequency shoots above the normal band. The threshold rule starts earlier, at 49.6 Hz, and also takes more than needed, so it pauses appliances in many homes. Self-tripping appliances switch off whenever frequency passes their setting, so the number of homes involved depends on how far frequency falls, not on how much relief is needed. Rakshak's two methods take only what the prediction asks for and hold frequency just above the target until the power stations catch up.

![FIG:traj| Frequency after a 5 % loss with an inertia of 3 s (seed 0). The grey band is the normal band of the Grid Code, 49.90 to 50.05 Hz.](img/trajectories.png){width=5.0in}

[[fig:customers]] breaks the result down by inertia and size of loss when every home takes part. Under AUFLS, the number of customers interrupted is fixed by the size of the stage 1 block, whatever the event. Under Rakshak it grows with the size of the event but stays small, because the controller concentrates the relief in a few customers with a lot of flexible load, such as apartment blocks.

![FIG:customers| Customers interrupted per event when every home takes part (average of 10 seeds). H is the grid inertia. AUFLS interruptions are whole feeder blocks.](img/customers.png){width=6.9in}

## 7.3 Slow and lossy network (Test 2)

[[fig:comm]] delays central commands by 0 to 2 s and loses up to 40 % of them (inertia 3 s, 5 % loss). The predictive controller keeps its advantage while the delay is short compared with the few seconds frequency takes to reach its lowest point. Up to \NpBelowMaxLatency{} s of delay it kept frequency above 49.4 Hz in every run, except with \NpBelowLatency{} s delay and \NpBelowLoss{} % of messages lost, where lost commands let AUFLS operate (\NpBelowStages{} stages on average). At \WorstLatency{} s its relief always arrived too late; with \WorstLoss{} % loss it caused \WorstStagesNp{} AUFLS stage and interrupted \WorstCustNp{} customers on average. The pre-armed mode trips locally, whatever the network does. AUFLS never operated under it in any combination, and it interrupted at most \HyMaxCustComm{} customers on average.

![FIG:comm| Effect of command delay and lost messages on (a) customers interrupted and (b) AUFLS stages operated (inertia 3 s, 5 % loss, 10 seeds).](img/communication.png){width=6.9in}

## 7.4 The air-conditioner testbed's slow network (Test 7)

Test 7 replays the two networks reported by Oyefeso et al. [@oyefeso2024]. The trip happens at 40 s, so that arming messages have arrived as they would in normal operation. [[fig:hil]] shows the outcome. With the normal network, both Rakshak methods behave as in Test 1.

With the very slow network, every central command arrives 13 to 23 s after it was sent, so all of them expire and the predictive controller can do nothing: stage 1 operated in all \HilNPMRDExtremeLFiveRuns{} runs at each loss size, and \HilNPMRDExtremeLFiveDisc{} households lost supply, the same as with AUFLS alone.

The pre-armed mode had received its arming before the event, and its trips are local. At a 3.5 % loss it kept frequency above 49.4 Hz in every run and interrupted \HilHybridExtremeLThreeCust{} customer on average, as on the normal network. At 5 %, AUFLS operated in \HilHybridExtremeLFiveAuflsRuns{} of \HilHybridExtremeLFiveRuns{} runs, with lowest frequencies of \HilHybridExtremeLFiveTripNadirMin{} to \HilHybridExtremeLFiveTripNadirMax{} Hz, just below the relay setting. The reason is the age of the arming plan: it was made 40 s before the event from the appliances running then, and some air conditioners had since switched off on their thermostats. On the normal network the central controller fills that gap within a second; on the very slow network it cannot. Refreshing the plan more often is our clearest next step. The simple threshold rule, which also acts locally, avoided AUFLS in every run, but at \HilHeuristicLocalLFiveCust{} customers per event at a 5 % loss, against \HilHybridNominalLFiveCust{} for the pre-armed mode on a working network.

![FIG:hil| Results with the normal and very slow networks of the air-conditioner testbed (inertia 3 s, all homes taking part, 10 seeds). Light bars: 3.5 % loss; dark bars: 5 % loss; striped: very slow network.](img/hil_channel.png){width=6.9in}

## 7.5 The standard 39-bus grid (Test 6)

[[tab:network]] and [[fig:network]] give the results on the 39-bus grid. AUFLS alone operated in \NetAuflsAufls{} of the 18 events, at almost every load point. The pre-armed mode avoided AUFLS in all 36 of its runs (two ways of tuning its model), never pushed frequency above 50.05 Hz, and used about \NetHyTrajOracle{} times the relief of the ideal benchmark. Its first appliances tripped \NetFirstTripMean{} s after the event on average, and never later than \NetFirstTripMax{} s.

: TAB:network| Test 6 on the IEEE 39-bus grid, 18 events per method (3 locations, 3 sizes, 2 inertias)

| Method (how its model was tuned) | Runs with AUFLS | Lowest frequency (Hz) | Highest frequency (Hz) | Runs above 50.05 Hz | Relief vs ideal |
|:---|:---:|:---:|:---:|:---:|:---:|
| No action, no relays | – | \NetNoneMinNadir | – | – | – |
| AUFLS only | \NetAuflsAufls | \NetAuflsMinNadir | \NetAuflsPeak | \NetAuflsOver | – |
| Predictive (to lowest point) | \NetNpNadirAufls | \NetNpNadirMinNadir | \NetNpNadirPeak | \NetNpNadirOver | \NetNpNadirOracle |
| Predictive (to whole curve) | \NetNpTrajAufls | \NetNpTrajMinNadir | \NetNpTrajPeak | \NetNpTrajOver | \NetNpTrajOracle |
| Pre-armed (to lowest point) | \NetHyNadirAufls | \NetHyNadirMinNadir | \NetHyNadirPeak | \NetHyNadirOver | \NetHyNadirOracle |
| Pre-armed (to whole curve) | \NetHyTrajAufls | \NetHyTrajMinNadir | \NetHyTrajPeak | \NetHyTrajOver | \NetHyTrajOracle |

The central predictive controller did not do well here. It avoided AUFLS in 16 of 18 events, but at an inertia of 3 s it took far too much: on average \NetNpTrajOracle{} times the ideal relief, with frequency above 50.05 Hz in \NetNpTrajOver{} of 18 events. We traced the cause. At its first decision, half a second after the event, the average frequency at the load points was lagging the true system frequency by about 50 mHz, so the controller saw almost no shortfall and did nothing. By the time it acted, a second later, frequency was close to the target and still falling, and it asked for everything it had. In the same event, the rate of fall measured in the first 0.2 s differed by up to \NetRocofRatioMax{} times from one load point to another. One central estimate cannot cope with that. The pre-armed mode does not need one: its appliances trip wherever frequency falls steeply enough, and enough of them do.

![FIG:network| Test 6 on the IEEE 39-bus grid. (a) System frequency for a 5 % loss at bus 16 with an inertia of 3 s: the predictive controller acts late and takes too much; the pre-armed mode holds frequency near 49.5 Hz with no feeder switched off. (b) Predicted against simulated lowest frequency at locations the model was not tuned on.](img/network.png){width=6.9in}

The prediction itself was accurate: at locations it had not been tuned on, the predicted lowest frequency was within \NetCalErrNadirMax{} Hz of the simulated one. The problem is the reading at the moment of the event, not the model. This negative result is the main reason the pre-armed mode became a core part of Rakshak. (Our version of the predictive controller for ANDES does not give power back, so the long over-frequency after the peak in [[fig:network]]a is larger than the full controller would allow; the late action and the first overshoot are not affected.)

## 7.6 Safety margin, wrong inertia and textbook governors (Tests 3 to 5)

[[fig:margin]] shows what the safety margin costs. With no margin, the lowest frequency was \MarginZeroNadir{} Hz, uncomfortably close to the relay setting. Raising the margin to \MarginMax{} Hz increased the customers interrupted from \MarginCustLo{} to \MarginCustHi{}. We use 0.05 Hz.

![FIG:margin| Effect of the safety margin on the predictive controller (inertia 3 s, 5 % loss, 10 seeds): (a) customers interrupted, (b) lowest frequency; the dashed line is AUFLS stage 1.](img/margin.png){width=5.6in}

When the controller thought the grid had 15 to 30 % more inertia than it really had, it still avoided AUFLS. When it thought the grid had 30 % less, it misjudged how fast frequency would fall, and AUFLS operated in \InertiaMinusThirtySeedsAufls{} of 10 seeds. A good estimate of grid inertia [@inoue1997] is therefore needed before Rakshak can be used for real. With the textbook governor response and larger losses of 10 and 18 % (Test 5), both Rakshak methods again avoided AUFLS with several times fewer customers than the threshold rule. At 18 %, however, the predictive controller deferred more energy than the threshold rule, because it prefers a few large appliances such as EV chargers, which stay paused until generation recovers. Fewer homes and less deferred energy pull in opposite directions; putting homes first is a choice that a utility could reverse.

## 7.7 Discussion

Three findings stand out. First, **how much to pause matters as much as how fast**. The threshold rule and the self-tripping appliances also avoided AUFLS in most cases, but only by pausing appliances in many more homes than the event needed. Predicting the coming dip is what lets Rakshak stop at the minimum.

Second, **the textbook governor model is too optimistic for India**. Both recent events fell to the first stage, which a full textbook response would have prevented. A controller built on textbook values would have asked for too little. Tuning to real events, even only two, changed the design.

Third, **central control alone is fragile**. On a grid model that behaved differently from its own, the predictive controller acted late and took too much, and with the testbed's slow network its commands could not act at all. Arming appliances in advance and letting each one trip on its own reading solved the first problem in every test and the second in most; where it fell short, the arming plan was 40 s old. Special protection schemes learned this lesson decades ago [@anderson1996]; Rakshak applies it to household appliances.

The work has clear limits. The neighbourhood study treats the area as a single point of the grid, and the 39-bus study has no distribution feeders. The tuning rests on two events, both stopped by AUFLS, so the governor strength is an upper limit rather than an exact value. How appliances respond, who consents and how comfort changes are all modelled. The campus equipment list is partly estimated, and its usage factor is fitted to one month of billing. No field trial has been done yet.

# 8. Prototype (Software)

## 8.1 Prototype Description

The prototype is the Rakshak digital twin, a web application served by the Python backend and opened in any modern browser. [[fig:concept]] showed the moment AUFLS cuts the campus feeder: in that replay the whole campus lost grid supply (62 buildings at the peak, with essential circuits running on UPS and generators). [[fig:threshold]] shows the same event under the simple threshold rule, which kept the feeder on but paused appliances of 31 customers. Rakshak's predictive controller kept it on while pausing appliances of a single customer, the campus itself, and frequency did not go below 49.609 Hz.

![FIG:threshold| Story scene 4, the simple threshold rule: appliances are switched off as soon as frequency falls below 49.6 Hz. AUFLS is avoided, but far more homes are paused than needed. Imagery: Google, Cesium ion.](img/story_threshold.jpg){width=5.0in}

[[fig:comparesplit]] shows the story scene with delayed commands: the screen is split between the central predictive controller and the pre-armed mode on the same event. A building directory lists all 67 campus buildings with their present state and demand, can be searched by name, and opens the building card of [[fig:card]].

![FIG:comparesplit| Story scene 6, delayed commands: the predictive controller and the pre-armed mode side by side on the same event. Imagery: Google, Cesium ion.](img/story_comms.jpg){width=5.0in}

## 8.2 Development Process

We built the project in phases, each kept in version control:

1. **Phase 1 (first EL review).** A 500-building simulator with the threshold rule, a 3D view of a generic neighbourhood and an appliance catalogue. The threshold rule is still in the code as a baseline.
2. **Common structure for controllers.** All controllers were moved behind one interface, and we checked that the Phase 1 results were reproduced exactly.
3. **Prediction and the predictive controller.** The grid model, the shortfall estimate, the search for the least relief and the appliance choice.
4. **Tuning.** Collecting the Indian event data and tuning the governor strength, which changed the design (Section 5.2).
5. **Network and the pre-armed mode.** The network model, the self-tripping baseline and the pre-armed mode.
6. **Campus twin.** Building outlines, equipment lists with sources, the check against the bill, essential circuits on the generators, and the new front end.
7. **Checking.** The 39-bus study, the testbed network, browser tests and a check of every building in every scenario.

We had to solve several problems along the way:

- **A model that was too optimistic.** With textbook governor values, replaying the two Indian events gave lowest frequencies near 49.7 to 49.8 Hz, while the real events reached 49.4 Hz. Tuning to the events fixed this, and the finding is now part of our results.
- **Central control that failed on the 39-bus grid.** Rather than adjust the controller until it passed, we reported the result and designed the pre-armed mode.
- **Late commands that did harm.** Very late commands paused appliances after the dip was over, which led to the 5 s expiry rule.
- **Colours that did not match the simulation.** A check found buildings whose colour did not match their simulated state, and a flicker in the 3D view. Both were fixed, the AUFLS recovery and blackout scenarios were corrected, and every building was then checked in every scenario.
- **Keeping the map key private.** Google's 3D view needs an access key that must not be visible in the browser, so the server fetches the map tiles itself, and the drawn model is kept for offline use.

## 8.3 Testing and Validation

We tested at five levels:

1. **Automated tests** (pytest, 47 test functions in five files) check the grid model against the textbook formula, the search for the least relief, the appliance choice against trying every combination on small cases, the replay records and the scenario physics.
2. **Browser tests** (Playwright) open every view of the twin, play the story until the decision panel opens, and fail on any page error or on sideways scrolling at phone width.
3. **Building-by-building check** (`building_audit.py`) replays an event under six methods and five sizes of loss from 2 to 20 % and checks every RVCE building in every frame: amber only while at least one of its appliances is paused, a cut building drawing only its essential circuits, the Medical Centre never paused or cut, and the campus feeder switched off only after frequency reaches 49.4 Hz. All 30 runs passed.
4. **Checking scripts** replay the Rajasthan and Khavda events with the campus included (recorded lowest frequencies reproduced within 0.003 Hz, with stage 1 operating) and compare the campus model with the April 2024 bill and the generator rating.
5. **Tests 1 to 7** (Chapter 7), on the same homes for every method and with the model tuned on one event and checked on the other.

: TAB:validation| Checks and their outcomes

| Check | What was compared | Outcome |
|:---|:---|:---|
| Grid model vs textbook formula | Lowest frequency, without limits | Within 0.001 Hz |
| Tuning to Indian events | Event not used for tuning | Within \CalTestErrMax{} Hz |
| Event replay with the campus | Recorded lowest frequency and stage 1 | Within 0.003 Hz; stage 1 operated |
| Campus demand vs bill | April 2024 average, 432 kW | Matched with one usage factor (0.23) |
| Appliance choice | Same answer as trying every combination | Passed on small cases |
| 39-bus grid prediction | Locations not used for tuning | Within \NetCalErrNadirMax{} Hz |
| Twin colours vs simulation | 67 buildings, 30 method and loss combinations | No issue found |

# 9. Relevance to SDG 11: Sustainable Cities and Communities

SDG 11 asks for cities and human settlements that are inclusive, safe, resilient and sustainable [@un2015]. [[tab:sdg]] shows how the project connects to the relevant targets.

: TAB:sdg| How the project connects to SDG 11 and related goals

| Target | Text of the target (shortened) | How Rakshak contributes |
|:---|:---|:---|
| 11.1 | Access for all to adequate, safe and affordable housing and basic services | Clinics, cold stores and water pumps stay supplied, because feeders stay on |
| 11.5 | Reduce the number of people affected by disasters, protecting people in vulnerable situations | Customers interrupted per event fall from about \CustAufls{} to \CustNpmrd{} in the test neighbourhood |
| 11.b | Plans for resilience to disasters | A protection layer that utilities can plan, with AUFLS kept as the safety net |
| 7.1 | Affordable, reliable and modern energy for all | Fewer and shorter interruptions for households |
| 9.1 | Reliable and resilient infrastructure | Uses appliances already in homes; every decision can be inspected |

Two further points tie the work to the theme. First, the campus twin makes every decision visible to students, facility staff and the utility: each pause can be opened to see what the controller measured, what it predicted and why it chose that building. Resilience that people can see is easier to trust and to plan for. Second, the relief comes from air conditioners and water heaters that cities are installing anyway. Using them for a few minutes during an event needs no new power plants or lines, and the growth in cooling demand [@icap2019] makes this resource larger every year.

# 10. Conclusion

Rakshak set out to keep grid frequency above the first AUFLS setting by pausing household appliances instead of switching off whole feeders. Predicting the coming dip and asking only for the least relief that keeps frequency above 49.4 Hz avoided feeder cuts in our test neighbourhood while interrupting about \RatioAuflsNp{} times fewer customers than AUFLS and \RatioHeurNp{} times fewer than a simple threshold rule. Tuning the grid model to the Rajasthan and Khavda events showed that textbook governor values greatly overstate the help available in the first seconds. On a grid model that behaved differently from its own, central control alone acted late and took too much, and under the delays measured on a real air-conditioner testbed it could not act at all. Arming appliances in advance and letting each one trip on its own reading kept every 39-bus event above the first stage with no over-frequency, and every slow-network event at a 3.5 % loss; at 5 % it fell just short in \HilHybridExtremeLFiveAuflsRuns{} of \HilHybridExtremeLFiveRuns{} runs.

The RVCE campus twin turns these results into something people can see: the same event with the campus cut off, or with a few air conditioners paused and the Medical Centre supplied throughout. The objectives of Chapter 3 were met in simulation. A field trial with real appliances and utility event records is the next step.

# 11. Outcome of the Work

## 11.1 Publication

- **Research paper:** "Pausing Appliances Instead of Feeders", by Naga Venkata Akhilesh Chandaluri, P Sai Lekhya, Naga Sathya Kalisetty, Ananya K R and Gowtham Prasad M E, prepared in IEEE journal format (11 pages), with a 6-page conference version.
- **Possible venues:** IEEE Transactions on Smart Grid or IEEE Access for the full paper; the National Power Systems Conference (NPSC) or IEEE ISGT Asia for the conference version.
- **Main contributions:** the predictive controller, the pre-armed mode, the tuning to Indian events, the three levels of testing including a negative result for central control, and the open campus twin.

## 11.2 Product Development (Prototype)

- **Digital twin:** a 3D twin of the RVCE campus in the browser, with 67 buildings, documented equipment, a photorealistic view, a guided story, side-by-side comparison and an explanation of every decision.
- **Simulator and controllers:** an open-source Python package with the tuned grid model, the 500-building neighbourhood, five control methods and the network model.
- **Reproducible results:** scripts that rerun every test and redraw every graph and number from scratch.

## 11.3 Supporting Documents Provided

1. Research paper in IEEE format, full and conference versions (LaTeX source and PDF).
2. This report.
3. A2 poster for the EL exhibition.
4. Source code, data with sources, and result files in the project repository.

## 11.4 Future Work

1. A small real fleet of smart plugs and air conditioners connected to the twin, as in the testbed of Oyefeso et al. [@oyefeso2024], to measure how real appliances respond.
2. Distribution feeders inside the grid model, so that voltage and feeder loading are included.
3. A live estimate of grid inertia, which Test 4 showed is needed.
4. Arming plans refreshed more often, or with a few extra appliances to allow for thermostats switching off, so that the pre-armed mode holds at larger losses on very slow networks (Test 7).
5. Talks with BESCOM and the RVCE maintenance office about a pilot on the campus feeder.
