# Abstract {.unnumbered}

When a large power station trips, grid frequency falls, and if it falls to 49.4 Hz the under-frequency relays in every Indian region open whole distribution feeders. Everyone on those feeders loses supply at once, clinics and water pumps included. This happened after the loss of about 7.1 GW in Rajasthan in May 2023 and 9.0 GW near Khavda in May 2026. Air conditioners, water heaters and electric-vehicle chargers pausing for a few minutes could provide the same relief, but only if it is sized correctly (too little and the relays operate anyway, too much and more homes are disturbed than necessary) and arrives within a second or two, which central commands often cannot do.

This report describes Rakshak, the simulator, controllers and campus digital twin we built to study the problem. The main controller, nadir-predictive minimum-relief dispatch (NP-MRD), estimates the shortfall from how fast frequency is falling, predicts the lowest frequency of the next twenty seconds with a governor model calibrated to the two Indian events, finds the smallest appliance relief that keeps it above the first relay setting, and pauses appliances so that as few customers as possible are affected. A second controller, the pre-armed hybrid, arms nested sets of appliances in advance and lets each one trip on its own measurement, so that relief does not wait for the network.

Over \RunsMain{} paired simulations of a 500-building area, NP-MRD interrupted \CustNpmrd{} customers per event on average, against \CustAufls{} for today's relays alone and \CustHeur{} for a simple frequency-threshold rule, and no relay stage operated in any NP-MRD run. On the IEEE 39-bus test system with full generator dynamics, the central controller turned out to act late and take too much relief at low inertia, while the hybrid kept every one of the \NetHyTrajRuns{} test events above 49.4 Hz without over-frequency. Under the command delays measured on a published air-conditioner hardware-in-the-loop testbed, every central command arrived too late to help, while the hybrid's local trips still kept the feeder closed in all events at a 3.5 % loss and in all but \HilHybridExtremeLFiveAuflsRuns{} of \HilHybridExtremeLFiveRuns{} at 5 %. A browser-based 3D digital twin of the RVCE campus, with 67 buildings and documented equipment inventories, shows every pause and its reason. The work addresses SDG 11 by keeping essential city services supplied through grid disturbances, and has been written up as a research paper.

**Keywords:** under-frequency load shedding, demand response, frequency nadir, digital twin, SDG 11, smart grid, Indian power system.

# 1. Introduction

## 1.1 Background

Electricity has to be produced at the same moment it is used. The frequency of the grid, 50 Hz in India, is the signal that shows whether this balance holds. When a generator suddenly disconnects, the remaining machines slow down slightly as they give up some of the kinetic energy stored in their rotating masses, and the frequency drops. Over the next few seconds the turbine governors open their valves and the fall is arrested. The lowest point of this dip is called the frequency nadir. If the dip is deep, automatic under-frequency load shedding (AUFLS) relays disconnect blocks of load to restore the balance before generators trip on their own protection and the event turns into a blackout [@kundur1994; @anderson1990].

India uses four AUFLS stages, set at 49.4, 49.2, 49.0 and 48.8 Hz since the National Power Committee raised them by 0.2 Hz in 2018 [@npc2018]. Each stage opens a planned share of demand: 5, 6, 7 and 7 % in the current quantum [@nerpc2026]. The relays act on distribution feeders, so everyone connected to an opened feeder loses supply, whatever they were using at that moment.

The first stage is no longer a remote possibility. On 15 May 2023 about 7,120 MW of renewable generation tripped in Rajasthan and frequency fell to about 49.4 Hz [@gridindia_frc; @nerpc2023]. On 13 May 2026 a disturbance near Khavda in Gujarat took out 8,963 MW and frequency fell from 49.95 to 49.39 Hz [@khavda2026]. Both times the first AUFLS stage operated. As more of India's generation comes from solar and wind plants connected through inverters, the grid has less rotating inertia, frequency falls faster after a loss, and the relay settings are reached more easily [@milano2018; @ulbig2014; @teng2016].

## 1.2 Why this matters for cities

Feeder shedding is a blunt instrument. A feeder may supply a residential colony, a small clinic, a water pumping station and a cold store for vaccines. When the relay opens, all of them go dark together. The relief actually delivered also depends on how the feeders happen to be loaded at that moment: after the Khavda event, the enquiry reported that stage 1 in the Western Region delivered about 1,476 MW against a target of 3,640 MW [@khavda2026]. In Great Britain, the low-frequency demand disconnection of 9 August 2019 interrupted about 1.1 million customers [@eso2019].

Meanwhile Indian cities are installing air conditioners at a fast pace. The India Cooling Action Plan expects cooling demand to grow about eight-fold between 2017-18 and 2037-38, and room air conditioners already account for the largest share of space-cooling energy [@icap2019]. An air conditioner or a storage water heater can be switched off for a few minutes without a noticeable change in room or water temperature [@callaway2009; @lu2012]. Field trials in the United States found that frequency-responsive water heaters and clothes dryers went largely unnoticed by their owners [@pnnl2014]. If enough of these appliances could pause within the first seconds of a large loss, the feeders, and the essential services on them, would not need to be opened at all.

Sustainable Development Goal 11 asks for cities and human settlements that are inclusive, safe, resilient and sustainable [@un2015]. An opened feeder is a shock at the scale of a neighbourhood, and a clinic or a pumping station on that feeder is a basic service. This is the link between our work and SDG 11, which is the theme of this Experiential Learning project.

## 1.3 What we built

Rakshak (Sanskrit for "protector") is an open-source simulator and digital twin for this problem. It has four parts:

1. A **frequency model** of the Indian grid whose governor response is calibrated to the Rajasthan and Khavda events, with the Indian relay settings as protection.
2. A **500-building study area** with homes, apartments, clinics, a vaccine cold-chain store and a water pumping station, each with its own air conditioners, water heaters and electric-vehicle chargers.
3. Two new **controllers**: NP-MRD, which predicts the nadir and dispatches the minimum relief customer by customer, and a pre-armed hybrid, which keeps working when commands are delayed or lost. Three baselines are kept for comparison.
4. A **3D digital twin of the RVCE campus** in the browser, in which every building is coloured by its supply state during an event and every pause can be opened to see why it was chosen.

[[fig:concept]] shows the difference the controller makes on the RVCE campus during the same event: under today's relays the whole campus loses grid supply, whereas under Rakshak a few buildings pause some air conditioners and the rest stay supplied.

![FIG:concept| The RVCE campus twin during the same 5 % generation loss, seen from above. Left: under AUFLS alone, stage 1 opens the campus feeder and every building (red) runs only its essential circuits from UPS and generators. Right: under NP-MRD the feeder stays closed; buildings in amber have paused air conditioners or water heaters, the rest (green) are supplied normally, and the Medical Centre is protected. Imagery: Google, Cesium ion.](img/concept.jpg){width=6.9in}

# 2. Problem Definition

## 2.1 Problem Statement

After a sudden loss of generation, choose which consenting household and commercial appliances to pause, and when, so that grid frequency stays above the first AUFLS setting of 49.4 Hz and no feeder is opened, while interrupting the fewest customers, deferring the least energy and causing the least thermal discomfort. The choice has to be made within a second or two, from frequency measurements alone, with a model of the grid that will never match the real system exactly, and it has to keep working when commands sent over a communication network arrive late or are lost.

## 2.2 Background Information

**Frequency dynamics.** For a grid treated as one equivalent machine, the per-unit frequency deviation $\Delta\omega$ obeys the swing equation

$$2H\,\frac{d\Delta\omega}{dt} = \Delta P_m - \Delta P_L - D\,\Delta\omega \qquad (1)$$

where $H$ is the inertia constant in seconds (stored kinetic energy divided by the rating), $\Delta P_m$ the change in mechanical power from the governors, $\Delta P_L$ the step change in load or lost generation, and $D$ the load-damping constant [@kundur1994]. Immediately after a loss, before the governors respond, the rate of change of frequency (RoCoF) is $-\Delta P_L f_0/(2H)$, so a smaller $H$ means a steeper fall. The governors then raise mechanical power with a droop $R$ (5 % in India) and a lag set by the turbine; for reheat steam units the lag is dominated by the reheater time constant $T_R$ of several seconds. Anderson and Mirheydar reduced this to the system frequency response (SFR) model that we use, which gives the nadir in closed form when no limiter is active [@anderson1990].

**Under-frequency load shedding.** UFLS relays measure local frequency and open pre-assigned feeders when it falls below a setting for longer than a short time delay [@c37117; @kundur1994]. [[tab:aufls]] lists the Indian settings. Feeders that supply hospitals and essential services are normally exempted from the scheme, which is why the clinics, the cold store and the pumping station in our study area sit on exempt feeders.

: TAB:aufls| AUFLS stages in the Indian grid [@npc2018; @nerpc2026]

| Stage | Frequency setting (Hz) | Load relief (% of demand) | What happens |
|:---:|:---:|:---:|:---|
| 1 | 49.4 | 5 | First block of feeders opened |
| 2 | 49.2 | 6 | Second block opened |
| 3 | 49.0 | 7 | Third block opened |
| 4 | 48.8 | 7 | Fourth block opened |

**The normal band and recovery.** The Indian Electricity Grid Code asks for frequency to be kept between 49.90 and 50.05 Hz in normal operation [@iegc]. After a loss, secondary control and dispatch of reserves bring frequency back into this band over minutes, and opened feeders are reclosed by operators in steps.

**Recent Indian events.** [[tab:events]] summarises the two events used in this project. Both were large renewable losses during the day, both reached the first stage, and both were reported in enough detail (loss, pre-event frequency, nadir) to calibrate a model.

: TAB:events| Indian grid events used for calibration

| Event | Generation lost (MW) | Frequency before (Hz) | Nadir (Hz) | Stage 1 operated | Source |
|:---|:---:|:---:|:---:|:---:|:---|
| Rajasthan, 15 May 2023 | 7,120 | 49.98 | 49.40 | Yes | [@gridindia_frc; @nerpc2023] |
| Khavda, 13 May 2026 | 8,963 | 49.95 | 49.39 | Yes | [@khavda2026] |

**Flexible appliances.** Thermostatically controlled loads such as air conditioners and water heaters store energy as heat in a room or a tank, so their consumption can be shifted by minutes without a visible effect [@callaway2009; @mathieu2013]. Electric-vehicle chargers can be paused and resumed later as long as the car is full by the time it is needed [@xu2016]. An air conditioner that has been switched off, however, may not restart for about three minutes because its compressor needs the refrigerant pressures to equalise, and when it restarts it draws a surge of current [@oyefeso2024].

## 2.3 Literature Review

**Adaptive under-frequency load shedding.** Several works try to make UFLS shed the right amount instead of a fixed block. Terzija estimated the size of the disturbance from the initial RoCoF through the swing equation and sized the shedding to match [@terzija2006]. Rudež and Mihalič used the frequency gradient to choose how much to shed [@rudez2011]. Elzawawy et al. sized the shedding offline with a genetic algorithm and corrected it online with a neural network [@elzawawy2019]. Elsaadany et al. optimised the relay settings themselves with a reduced-order model that includes AC network effects and tested them on a 1,648-bus system, finding them better than static and SFR-based settings [@elsaadany2025]. Xu et al. designed UFLS for power-reserve management in islanded microgrids [@xu2023]. All of these decide how much *feeder* load to remove. None of them reaches inside the feeder to individual appliances.

**Demand-side frequency response.** Short et al. showed that refrigerators with frequency-dependent thermostats could help primary frequency control [@short2007]. Molina-García et al. gave each appliance its own random trip threshold so that a population of appliances behaves like a governor droop [@molina2011]. Zhao et al. proved that load-side primary control can be designed to be stable and optimal [@zhao2014]. Wang et al. coordinated intelligent appliances with conventional UFLS in a cyber-physical scheme [@wang2016]. Panagi et al. procured fast frequency response from fleets of electric vehicles and heat pumps with a dynamic, risk-aware method [@panagi2026]. A long line of work models how a population of thermostatic loads behaves when it is switched together [@ihara1981; @callaway2009; @mathieu2013; @zhang2013; @hao2015], and how to reconnect it without a second disturbance [@sinitsyn2013; @almassalkhi2017].

**Communication.** Samarakoon et al. found that delays in smart-meter communication make centrally commanded domestic load unlikely to provide primary response [@samarakoon2012]. The Pacific Northwest National Laboratory trials avoided the problem by letting each appliance measure frequency itself [@pnnl2014].

**Hardware-in-the-loop testbeds.** Oyefeso et al. built a testbed in which 20 window air conditioners in foam model houses and 523 virtual units simulated in GridLAB-D [@chassin2014] follow a balancing signal under three kinds of controller [@oyefeso2024]. Their most important finding for us was that communication delay and packet loss affected control performance more than anything else they varied, and they named delay-aware control as future work. Section 2.4 lists what we took from this paper.

[[tab:litreview]] summarises the reviewed works and the gap each leaves.

: TAB:litreview| Summary of the literature review

| Ref. | Acts on | How relief is sized | Evaluation | Gap for our problem |
|:---|:---|:---|:---|:---|
| [@terzija2006] | Feeders | Disturbance from swing equation | Simulation | Removes whole feeders |
| [@rudez2011] | Feeders | Frequency gradient | Simulation | Removes whole feeders |
| [@elzawawy2019] | Feeders | Offline GA, online neural network | Simulation | Removes whole feeders |
| [@elsaadany2025] | Relay settings | Periodic optimisation, AC-aware model | 1,648-bus, PSS/E | Settings, not appliances |
| [@short2007; @molina2011] | Appliances | Local frequency thresholds | Simulation | No sizing; can over-relieve |
| [@wang2016] | Appliances and UFLS | Coordinated scheme | Simulation | No customer-level objective |
| [@panagi2026] | EVs, heat pumps | Dynamic, risk-aware procurement | Simulation | Procurement, not dispatch |
| [@samarakoon2012] | Domestic load | Central commands | Simulation | Shows delay problem |
| [@oyefeso2024] | Air conditioners | Tracking a balancing signal | HIL, 20 + 523 units | Not for contingencies |

## 2.4 What we took from the HIL testbed paper

We have followed the work of Oyefeso et al. [@oyefeso2024] since the beginning of this project, and four parts of Rakshak come from it:

1. **Architecture.** A small physical fleet extended by a large virtual fleet. Our campus twin mirrors this: the 500 buildings and the RVCE buildings are simulated agents, and a physical extension is the next step (Chapter 11).
2. **Air-conditioner details that matter in seconds.** The three-minute compressor restart lockout and the start-up surge are part of our appliance model.
3. **Thermal model.** The equivalent-thermal-parameter (ETP) description of room temperature, which we use to account for comfort.
4. **Communication conditions.** Their "extreme" channel, with delays drawn from a normal distribution of mean 18 s and standard deviation 3 s and 5 to 10 % packet loss. We replay it in Experiment E7 (Section 7.4), and their finding that communication dominates motivated our pre-armed hybrid.

## 2.5 Research gap

We found no prior method that (i) computes online, at appliance level, the *minimum* relief that keeps a predicted nadir above the first stage, with the governor dead band and reserve limits included in the prediction; (ii) assigns that relief customer-first, so that the count of affected households is what is minimised; and (iii) arms it in advance so that it does not depend on the communication network. We also found no evaluation of such a method against real Indian events and against a network model whose dynamics differ from the controller's own model. Using appliances to reduce UFLS is not itself new [@wang2016; @pnnl2014], and we do not claim it.

# 3. Objectives

## 3.1 Primary Objectives

1. To build a frequency model of the Indian grid with the Indian AUFLS settings, and calibrate its governor response to the Rajasthan (2023) and Khavda (2026) events.
2. To design NP-MRD, a controller that predicts the frequency nadir after a loss and dispatches the minimum appliance relief that keeps it above 49.4 Hz, choosing appliances so that the fewest customers are interrupted.
3. To design a pre-armed hybrid controller that keeps working when commands are delayed or lost.
4. To compare both with AUFLS alone, a threshold heuristic and decentralised edge relays over many paired simulations.

## 3.2 Secondary Objectives

1. To test the controllers on the IEEE 39-bus system with full generator dynamics, where the plant differs from the controller's model.
2. To test them under the communication conditions measured on a physical air-conditioner testbed.
3. To build a browser-based 3D digital twin of the RVCE campus with documented equipment inventories, calibrated to the campus electricity bill, that shows every decision and its reason.
4. To write the work up as a research paper and release the code, data and results as open source.

# 4. Methodology

## 4.1 Approach

The work followed five stages, shown in [[fig:workflow]]. We first gathered the facts: the Indian relay settings, the two events, the RVCE campus data and the literature. We then built the models, calibrated them, and designed the controllers. The controllers were evaluated in seven experiments at three levels of realism, and the results, together with the campus twin, were turned into a paper, this report and an open-source release. Findings from the evaluation were fed back into the design: in particular, the network experiment showed that central dispatch alone was not reliable, which is why the pre-armed hybrid became a main contribution.

![FIG:workflow| Workflow of the project. Boxes with a blue outline are the NP-MRD contributions and the orange box is the pre-armed hybrid.](img/workflow.png){width=6.9in}

## 4.2 System architecture

[[fig:arch]] shows how the controllers fit around the power system. The upper lane runs before any event: every 60 s the hybrid's planner computes how much relief each contingency size would need, chooses nested sets of appliances for each, and broadcasts arming messages. The lower lane runs during an event: NP-MRD reads the frequency stream 20 times per second, estimates the deficit, predicts the nadir, finds the minimum relief and chooses appliances, and sends pause and restore commands through a channel with delay and loss. The AUFLS relays stay in place underneath as the backstop.

![FIG:arch| Structure of the proposed controllers. NP-MRD (blue outline) predicts the nadir and dispatches the minimum relief every 0.5 s; the hybrid (orange outline) arms nested appliance sets in advance so that relief starts within the local detection delay. AUFLS remains in place as the backstop.](img/arch.png){width=6.9in}

## 4.3 Procedures

1. Collected the Indian AUFLS stage settings and relief quantum from National Power Committee and regional committee minutes, and the details of the Rajasthan and Khavda events from Grid-India and published enquiry reports.
2. Implemented the SFR model with governor dead band, reserve limits, AUFLS stages, secondary control and operator reclosing, and checked it against the closed-form nadir.
3. Calibrated the effective governor gain to the two events, leaving one event out each time.
4. Built the 500-building study area and the appliance models (lockout, start surge, room and tank temperature).
5. Implemented NP-MRD and the hybrid, and kept the project's original heuristic and an edge-relay scheme as baselines.
6. Ran 1,870 paired simulations on the study area (E1 to E5), 108 runs on the IEEE 39-bus system in ANDES (E6) and 140 runs with the measured HIL channel (E7).
7. Built the RVCE campus twin: building outlines, equipment inventories from the NAAC report and datasheets, calibration to the April 2024 electricity bill, and a browser front end with story, compare, explore and results views.
8. Wrote unit tests, browser tests and validation scripts, then produced the figures and numbers of the paper and this report directly from the result files.
