# Abstract {.unnumbered}

Rakshak is a software project that protects neighbourhoods from power cuts caused by sudden drops in grid frequency. When a large power station trips, the frequency of the Indian grid falls below 50 Hz within seconds. If it reaches 49.4 Hz, automatic under-frequency load shedding (AUFLS) relays in the substations switch off whole distribution feeders, and every home, shop, clinic and water pump on those feeders loses supply together. This happened in May 2023, when about 7.1 GW was lost in Rajasthan, and again in May 2026, when 9.0 GW was lost near Khavda in Gujarat.

Rakshak takes a gentler route. Instead of switching off a feeder, it pauses a small number of flexible appliances (air conditioners, water heaters and electric-vehicle chargers) in homes that have agreed to take part, for a few minutes, and only as many as the event needs. It does this in two ways. The predictive controller measures how fast frequency is falling, predicts how low it will go, works out the least relief that keeps it above 49.4 Hz, and takes that relief from as few households as possible. The pre-armed mode prepares the appliances in advance, so that each one can switch itself off within a quarter of a second even when commands over the network are slow or lost.

We built a simulator of the Indian grid tuned to the two real events, a 500-building test neighbourhood, and a browser-based 3D digital twin of the RVCE campus with all 67 buildings and their equipment. In \RunsMain{} simulated events, Rakshak's predictive controller interrupted \CustNpmrd{} customers per event on average, against \CustAufls{} for AUFLS alone and \CustHeur{} for a simple frequency-threshold rule, and no feeder was switched off in any of its runs. On a standard 39-bus grid model with detailed generators, and under the slow network delays measured on a real air-conditioner testbed, the pre-armed mode kept feeders on where central commands alone could not. The project supports SDG 11 by keeping essential city services running through grid disturbances.

**Keywords:** load shedding, demand response, smart grid, digital twin, air conditioners, SDG 11.

# 1. Introduction

## 1.1 About the project

Rakshak (Sanskrit for "protector") is our Experiential Learning project for SDG 11, Sustainable Cities and Communities. It is an open-source simulator, a pair of control methods and a 3D digital twin of the RVCE campus, all built around one question: when the grid suddenly runs short of power, can we keep the lights on in a neighbourhood by pausing a few air conditioners for a few minutes, instead of cutting the whole area off?

The project has four parts:

1. A **grid simulator** that shows how the frequency of the Indian grid moves after a power station trips, tuned to two real events and protected by the same relay settings that India uses today.
2. A **test neighbourhood** of 500 buildings (homes, apartment blocks, clinics, a vaccine cold store and a water pumping station), each with its own appliances.
3. **Rakshak's two control methods**: a predictive controller that decides how much to pause and whom to ask, and a pre-armed mode that keeps working when the communication network is slow.
4. A **digital twin of the RVCE campus** in the browser, where every building changes colour during an event and every decision can be opened to see why it was made.

[[fig:concept]] shows the idea in one picture: the same event on our campus, first with today's protection and then with Rakshak.

![FIG:concept| The RVCE campus twin during the same 5 % loss of generation, seen from above. Left: with today's AUFLS, the campus feeder is switched off and every building (red) runs only its essential circuits on UPS and generators. Right: with Rakshak the feeder stays on; amber buildings have paused some air conditioners or water heaters, green buildings are supplied normally, and the Medical Centre is never touched. Imagery: Google, Cesium ion.](img/concept.jpg){width=6.9in}

## 1.2 How the grid keeps to 50 Hz

Electricity has to be produced at the same moment it is used. Every large generator in India spins in step at 50 turns a second, and this speed is the grid frequency. When generation and demand are equal, frequency stays at 50 Hz. When a power station suddenly trips, demand is larger than generation, the machines slow down a little, and frequency falls.

How far it falls depends on three things. The first is **inertia**: the heavy spinning machines resist the change, like a flywheel. Solar and wind plants connect through electronic inverters and add almost none, so as India adds renewable energy, frequency falls faster after a trip [@milano2018]. The second is **governor response**: power stations sense the fall and raise their output, but this takes several seconds. The third is how much power was lost. Frequency drops, reaches its lowest point within a few seconds, and then slowly recovers [@kundur1994].

## 1.3 What AUFLS is, and why it is a blunt tool

If frequency falls too far, generators can be damaged and trip on their own protection, and a small problem turns into a blackout. To stop this, every Indian region uses **automatic under-frequency load shedding (AUFLS)**. Relays in the substations watch frequency, and when it reaches a set value they switch off pre-assigned distribution feeders. There are four stages, set at 49.4, 49.2, 49.0 and 48.8 Hz since 2018 [@npc2018], and each one switches off a fixed share of demand: 5, 6, 7 and 7 % [@nerpc2026].

A feeder is a whole street or colony. When its relay opens, everybody on it loses supply at once: the house with three air conditioners running, the family with one fan, the small clinic and the water pump. The amount of load actually removed is also a matter of chance, because it depends on how loaded those feeders happen to be. After the Khavda event, according to a published summary [@khavda2026] of the enquiry committee's report [@wrpc2026], stage 1 in the Western Region removed about 1,476 MW against a planned 3,640 MW. And because each stage removes a large block, it often removes more than the event needed, so frequency overshoots above 50 Hz afterwards.

This is no longer rare. On 15 May 2023 about 7,120 MW of renewable generation tripped in Rajasthan and frequency fell to about 49.4 Hz [@gridindia_frc; @nerpc2023]. On 13 May 2026 a disturbance near Khavda took out 8,963 MW and frequency fell from 49.95 to 49.39 Hz [@khavda2026; @wrpc2026]. Both times, stage 1 operated. In Great Britain, a similar event on 9 August 2019 disconnected about 1.1 million customers [@eso2019].

## 1.4 What Rakshak does instead

Indian cities are adding air conditioners quickly; the India Cooling Action Plan expects cooling demand to grow about eight-fold between 2017-18 and 2037-38 [@icap2019]. An air conditioner or a water heater stores coolness or heat, so it can be switched off for three or four minutes without the room or the water changing much [@callaway2009; @lu2012]. In field trials in the United States, owners largely did not notice when their water heaters and dryers responded to grid frequency [@pnnl2014].

Rakshak uses this. During a frequency dip it pauses a few of these appliances, only in homes that have agreed, and only as many as the event needs. Medical equipment, vaccine refrigerators and lights are never touched. If enough appliances pause in the first seconds, frequency never reaches 49.4 Hz, the relays never act, and every feeder stays on. AUFLS is kept exactly as it is, as a safety net underneath.

The difficulty is in two questions. **How much should be paused?** Too little and the relays act anyway; too much and frequency shoots above 50 Hz and many more homes are disturbed than necessary. **Will the command arrive in time?** A command sent over the internet or through smart meters can take seconds to arrive, or never arrive, and by then the dip is over. Rakshak's predictive controller answers the first question, and its pre-armed mode answers the second.

## 1.5 Why this matters for cities

Sustainable Development Goal 11 asks for cities and human settlements that are inclusive, safe, resilient and sustainable [@un2015]. A feeder trip is a shock at the scale of a neighbourhood, and the clinic or pumping station on that feeder is a basic service. Keeping feeders on during grid disturbances, while asking only a few consenting homes for a few minutes of patience, is how this project serves SDG 11.

# 2. Problem Definition

## 2.1 Problem Statement

When a power station trips and grid frequency starts to fall, decide within a second or two which consenting appliances to pause, so that frequency stays above the first AUFLS setting of 49.4 Hz and no feeder is switched off. Among all the ways of doing this, choose the one that disturbs the fewest households, defers the least energy and keeps rooms closest to comfortable. The decision has to be made from frequency readings alone, with a model of the grid that will never match the real one exactly, and it has to keep working when commands over the network are delayed or lost.

## 2.2 Background Information

**AUFLS settings in India.** [[tab:aufls]] lists the four stages. Feeders that supply hospitals and essential services are usually kept out of the scheme, so in our test neighbourhood the clinics, the vaccine cold store and the water pumping station are on feeders that are never shed.

: TAB:aufls| AUFLS stages in the Indian grid [@npc2018; @nerpc2026]

| Stage | Frequency setting (Hz) | Load switched off (% of demand) | What happens |
|:---:|:---:|:---:|:---|
| 1 | 49.4 | 5 | First block of feeders switched off |
| 2 | 49.2 | 6 | Second block switched off |
| 3 | 49.0 | 7 | Third block switched off |
| 4 | 48.8 | 7 | Fourth block switched off |

**The normal band.** The Indian Electricity Grid Code asks for frequency to stay between 49.90 and 50.05 Hz in normal operation [@iegc]. After a trip, reserves bring frequency back into this band over a few minutes, and switched-off feeders are reconnected by operators in steps.

**The two Indian events.** [[tab:events]] gives the two events we used to tune our grid model. Both were large losses of renewable generation in the daytime, both reached the first stage, and both were reported in enough detail to compare with a simulation.

: TAB:events| Indian grid events used to tune the model

| Event | Generation lost (MW) | Frequency before (Hz) | Lowest frequency (Hz) | Stage 1 operated | Source |
|:---|:---:|:---:|:---:|:---:|:---|
| Rajasthan, 15 May 2023 | 7,120 | 49.98 | 49.40 | Yes | [@gridindia_frc; @nerpc2023] |
| Khavda, 13 May 2026 | 8,963 | 49.95 | 49.39 | Yes | [@khavda2026] |

**Flexible appliances.** Air conditioners and water heaters store energy as coolness in a room or heat in a tank, so their use can be shifted by a few minutes without a visible effect [@callaway2009; @mathieu2013]. An electric-vehicle charger can be paused and resumed later, as long as the car is charged by the time it is needed [@xu2016]. One detail matters a lot: an air conditioner that has been switched off cannot restart for about three minutes, because its compressor has to wait for the pressures inside to settle, and when it does restart it draws a short surge of power [@oyefeso2024].

## 2.3 Literature Review

**Smarter load shedding.** Several studies try to make load shedding remove the right amount instead of a fixed block. Terzija estimated the size of a disturbance from how steeply frequency first falls and shed load to match [@terzija2006]. Rudež and Mihalič also used the slope of frequency to decide how much to shed [@rudez2011]. Elzawawy et al. sized the shedding in advance with a genetic algorithm and corrected it during the event with a neural network [@elzawawy2019]. Elsaadany et al. optimised the relay settings with a simplified network model and tested them on a 1,648-bus system [@elsaadany2025]. Xu et al. designed load shedding for small islanded grids [@xu2023]. All of these still switch off whole feeders. None of them looks inside the feeder at individual appliances.

**Appliances that help the grid.** Short et al. showed that refrigerators whose thermostats react to frequency could help hold the grid steady [@short2007]. Molina-García et al. gave each appliance its own random switch-off setting, so that many appliances together behave smoothly [@molina2011]. Zhao et al. proved that control by loads can be stable and efficient [@zhao2014]. Wang et al. combined smart appliances with conventional load shedding [@wang2016]. Panagi et al. bought fast frequency response from fleets of electric vehicles and heat pumps [@panagi2026]. Other work studies how large groups of air conditioners and heaters behave when switched together [@ihara1981; @callaway2009; @mathieu2013; @zhang2013; @hao2015], and how to switch them back on without causing a second dip [@sinitsyn2013; @almassalkhi2017].

**Communication.** Samarakoon et al. found that delays in smart-meter communication make it unlikely that centrally commanded home appliances can help in the first seconds [@samarakoon2012]. The US field trials avoided this by letting each appliance measure frequency itself [@pnnl2014].

**A real air-conditioner testbed.** Oyefeso et al. built a hardware-in-the-loop testbed, in which 20 real window air conditioners in small model houses and 523 simulated ones are controlled together [@oyefeso2024]. Their main finding was that communication delay and lost messages affected control more than anything else they varied, and they named delay-aware control as future work. Section 2.4 lists what we took from this paper.

[[tab:litreview]] summarises the works reviewed and what each leaves open for our problem.

: TAB:litreview| Summary of the literature review

| Ref. | What it switches off | How it decides how much | Tested on | What is missing for us |
|:---|:---|:---|:---|:---|
| [@terzija2006] | Feeders | Size of disturbance from first slope | Simulation | Still cuts whole feeders |
| [@rudez2011] | Feeders | Slope of frequency | Simulation | Still cuts whole feeders |
| [@elzawawy2019] | Feeders | Genetic algorithm and neural network | Simulation | Still cuts whole feeders |
| [@elsaadany2025] | Relay settings | Optimised settings | 1,648-bus system | Settings, not appliances |
| [@short2007; @molina2011] | Appliances | Fixed local settings | Simulation | No sizing; can take too much |
| [@wang2016] | Appliances with load shedding | Combined scheme | Simulation | Does not minimise homes disturbed |
| [@panagi2026] | EVs, heat pumps | Buying reserve in advance | Simulation | Purchase, not real-time choice |
| [@samarakoon2012] | Home appliances | Central commands | Simulation | Shows the delay problem |
| [@oyefeso2024] | Air conditioners | Following a signal over minutes | Real testbed, 20 + 523 units | Not for sudden trips |

## 2.4 What we took from the air-conditioner testbed paper

We have followed the work of Oyefeso et al. [@oyefeso2024] since the start of this project, and four parts of Rakshak come from it:

1. **A small real fleet extended by a large simulated one.** Our campus twin follows the same plan: the buildings are simulated today, and real smart plugs can be added later (Chapter 11).
2. **Air-conditioner details that matter in seconds.** The three-minute restart wait and the start-up surge are part of our appliance model.
3. **Room temperature model.** We use the same simple thermal model to keep track of comfort.
4. **Their slowest network.** Commands arriving about 18 s late, give or take 3 s, with 5 to 10 % of messages lost. We replay it in Test 7 (Section 7.4). Their finding that the network matters most is the reason we built the pre-armed mode.

## 2.5 The gap our project fills

We found no earlier method that does all three of these things: (i) works out, during the event, the *least* amount of appliance load to pause so that frequency stays above 49.4 Hz, using a model that includes the real limits of power-station governors; (ii) takes that load from the fewest households; and (iii) prepares it in advance so that it does not depend on the network. We also found no test of such a method against real Indian events and against a grid model different from the one the controller uses. Using appliances to reduce load shedding is not new in itself [@wang2016; @pnnl2014], and we do not claim it.

# 3. Objectives

## 3.1 Primary Objectives

1. To build a simulator of Indian grid frequency with the Indian AUFLS settings, and tune it to the Rajasthan (2023) and Khavda (2026) events.
2. To design Rakshak's predictive controller, which works out the least appliance relief that keeps frequency above 49.4 Hz and takes it from the fewest households.
3. To design a pre-armed mode that keeps working when commands are delayed or lost.
4. To compare both with AUFLS alone, a simple threshold rule and self-tripping appliances over many simulated events.

## 3.2 Secondary Objectives

1. To test the controllers on a standard 39-bus grid model with detailed generators, which behaves differently from the controller's own model.
2. To test them under the network delays measured on a real air-conditioner testbed.
3. To build a 3D digital twin of the RVCE campus with documented equipment, checked against the campus electricity bill, that shows every decision and its reason.
4. To write the work up as a research paper and release the code, data and results as open source.

# 4. Methodology

## 4.1 Approach

The work followed five stages, shown in [[fig:workflow]]. We first collected the facts: the Indian relay settings, the two events, the RVCE campus data and earlier research. We then built the models, tuned them, and designed the controllers. The controllers were tested in seven experiments at three levels of realism, and the results, together with the campus twin, became a paper, this report and an open-source release. What we learned from the tests went back into the design. In particular, the test on the 39-bus grid showed that central control alone was not reliable, and that is why the pre-armed mode became a main part of the project.

![FIG:workflow| Workflow of the project. Blue outlines mark the predictive controller and the orange outline the pre-armed mode.](img/workflow.png){width=6.9in}

## 4.2 How the parts fit together

[[fig:arch]] shows how Rakshak sits around the power system. The upper lane works before any event: every 60 s, the pre-armed mode asks "if we lost 1 % of our generation, which appliances would we need? If we lost 2 %?" and so on up to 30 %, and sends each chosen appliance its switch-off setting. The lower lane works during an event: the predictive controller reads frequency 20 times a second, estimates the shortfall, predicts the coming dip, finds the least relief and chooses the appliances, and sends pause and restore commands through a network that may be slow or lose messages. The AUFLS relays stay underneath as the safety net.

![FIG:arch| How Rakshak works. The predictive controller (blue) decides every 0.5 s during an event; the pre-armed mode (orange) prepares appliances in advance so that they switch off on their own within a fraction of a second. AUFLS stays in place as the safety net.](img/arch.png){width=6.9in}

## 4.3 Steps followed

1. Collected the Indian AUFLS settings from National Power Committee and regional committee minutes, and the details of the Rajasthan and Khavda events from Grid-India and the published enquiry reports.
2. Built the grid frequency model, with the limits of real governors, the four AUFLS stages, the recovery after a trip and the reconnection of feeders, and checked it against the textbook formula.
3. Tuned the model's governor strength to the two events, checking each fit on the event it had not seen.
4. Built the 500-building test neighbourhood and the appliance models (restart wait, start-up surge, room and tank temperature).
5. Built the predictive controller and the pre-armed mode, and kept our first-phase threshold rule and a self-tripping scheme as baselines.
6. Ran 2,556 simulated events on the test neighbourhood (Tests 1 to 5 and 8), \NetAllRuns{} runs on the 39-bus grid in the ANDES simulator (Test 6), 140 runs with the testbed's slow network (Test 7) and a timing test with up to \ScalMaxN{} appliances (Test 9).
7. Built the RVCE campus twin: building outlines, equipment lists from the NAAC report and datasheets, a check against the April 2024 electricity bill, and a browser front end.
8. Wrote automated tests and checking scripts, then produced every figure and number in the paper and in this report directly from the result files.
