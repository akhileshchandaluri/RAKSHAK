# Rakshak: Presentation Script

**Project:** Rakshak, pausing appliances instead of feeders
**Team:** Naga Venkata Akhilesh Chandaluri (1RV24CI073), P Sai Lekhya (1RV24CS181), Naga Sathya Kalisetty (1RV24CS117), Ananya K R (1RV24CD007)
**Mentor:** Prof. Gowtham Prasad M E, Department of Civil Engineering, RVCE
**Programme:** Experiential Learning, V semester, 2026-27, SDG 11 (Sustainable Cities and Communities)

---

## How to use this script

- Plain paragraphs are **what you say**. Speak them in your own words once you know them; do not read them out.
- Lines starting with **SHOW:** tell you what to put on screen.
- Lines starting with **TIP:** are notes for you, not for the audience.
- Every number in this script comes from the experiment result files (`paper/results.tex`). If someone asks where a number comes from, the answer is "the experiment scripts in the repository generate it".

**Timing**

| Part | Topic | Full talk (20 min) | Short talk (10 min) |
|---|---|---|---|
| A | Basics: grid frequency and load shedding | 4 min | 2 min |
| B | The idea and the two hard questions | 1.5 min | 1 min |
| C | How Rakshak works | 5 min | 2.5 min |
| D | Live demo on the RVCE campus twin | 4 min | 2 min |
| E | Results | 4 min | 2 min |
| F to J | Novelty, limits, SDG 11, outcomes, future | 1.5 min | 0.5 min |

For the short talk, skip A5, C6, C7, D3, E3 and E5.

**Before you start (checklist)**

1. Start the app: `python run_sim.py`, then open http://127.0.0.1:8000.
2. If you want the photorealistic campus, set `RAKSHAK_CESIUM_TOKEN` and `RAKSHAK_ARCGIS_KEY` on the server before starting. Without them the twin falls back to the drawn model, which is fine.
3. Keep these open in tabs: the twin (Story view), `paper/conference.pdf` (figures), the A2 poster PDF.
4. If the internet or the app fails, use the screenshots in `docs/screenshots/` (`twin-1` to `twin-5`) and the paper figures. Never apologise for long; switch and continue.

---

## Opening (30 seconds)

On 13 May 2026, a disturbance near Khavda in Gujarat took 8,963 megawatts of generation off the Indian grid in seconds. Grid frequency fell from 49.95 to 49.39 hertz, and the first stage of automatic load shedding operated, disconnecting whole distribution feeders. Every customer on those feeders lost power, whatever they were using.

Our project, Rakshak, asks a simple question: could we have paused a few thousand air conditioners and water heaters for a few minutes instead, and kept every feeder on?

**TIP:** Pause after the question. It is the whole project in one line.

---

## Part A. The basics

### A1. What grid frequency means (1 min)

**SHOW:** a frequency trace, such as Fig. 2 of the conference paper (`paper/figures/trajectories.pdf`).

Every generator on the Indian grid spins in step at 50 rotations per second. That is the 50 hertz you see on a meter. Think of the whole grid as one huge spinning wheel. Generators push it; electricity demand brakes it. When the push equals the brake, the wheel turns at exactly 50 hertz.

If a large power station suddenly trips, the push drops but the brake does not. The wheel starts to slow down, and frequency falls.

### A2. What happens in the first seconds (1 min)

Three things decide how far frequency falls.

1. **Inertia.** A heavy wheel slows down slowly. The spinning mass of the large generators gives the grid this inertia. We write it as H, in seconds. Solar panels and wind farms connected through inverters add almost none, so as India adds renewables, the wheel gets lighter and falls faster.
2. **Rate of change of frequency, RoCoF.** This is how steeply frequency is falling, in hertz per second. It is the first thing you can measure after a trip.
3. **Governor response.** Power stations sense the drop and open their throttles. This takes several seconds and is limited by the reserve they hold.

So frequency falls, reaches a lowest point, and then recovers. That lowest point is called the **nadir**. Our whole project is about the nadir.

### A3. What AUFLS is (1 min)

If the nadir is too low, generators can be damaged and the grid can collapse. To prevent that, India uses **automatic under-frequency load shedding, AUFLS**. Relays in substations watch frequency. When it touches a set level, they disconnect pre-assigned feeders:

| Stage | Frequency | Load disconnected |
|---|---|---|
| 1 | 49.4 Hz | 5 % of demand |
| 2 | 49.2 Hz | 6 % |
| 3 | 49.0 Hz | 7 % |
| 4 | 48.8 Hz | 7 % |

These settings were raised by 0.2 Hz by the National Power Committee in 2018, and the percentages are the 2026-27 relief quantum.

### A4. Why AUFLS is a blunt tool (45 s)

A feeder is a whole neighbourhood. When it opens, everybody on it loses supply: the house with the air conditioner, and also the small clinic or the water pump, unless that feeder happens to be on the exempt list.

It is also imprecise. After the Khavda event, the enquiry found that stage 1 in the Western Region shed about 1,476 MW, against a planned 3,640 MW, because the relief you get depends on how loaded those feeders happen to be at that moment. And when it does shed, it often sheds far more than the event needed, which pushes frequency above 50 Hz afterwards.

### A5. Why this matters now (30 s)

This is not a rare event any more. On 15 May 2023, about 7,120 MW of renewable generation tripped in Rajasthan, and frequency reached about 49.4 Hz. Khavda in 2026 did the same. In both events stage 1 operated. In Great Britain in August 2019, demand disconnection cut supply to about 1.1 million customers. As inertia falls, these stages will be reached more often.

---

## Part B. The idea

### B1. Pause appliances, not feeders (45 s)

Indian cities are adding air conditioners very fast. The India Cooling Action Plan expects cooling demand to grow about eight-fold between 2017-18 and 2037-38. An air conditioner or a water heater stores heat or cold. If you switch it off for three or four minutes, the room barely changes. Field trials in the United States found that owners largely did not notice when their water heaters and dryers responded to frequency.

So instead of disconnecting a whole feeder, Rakshak pauses a few flexible appliances, only in homes that have agreed to take part, and only for a few minutes. Medical equipment, vaccine refrigerators and lighting are never touched.

### B2. The two hard questions (45 s)

The idea is not new by itself, and we say so. What makes it hard are two questions.

1. **How much?** Pause too little and the relays trip anyway. Pause too much and frequency shoots above 50 Hz, and you have disturbed many more homes than needed.
2. **How fast?** Commands sent through the internet or smart meters can arrive late or get lost. A 2024 hardware-in-the-loop testbed by Oyefeso and colleagues, with 20 real air conditioners and 523 simulated ones, found that command delay and packet loss affected control more than anything else.

Rakshak answers both.

---

## Part C. How Rakshak works

**SHOW:** the controller diagram, Fig. 1 of the conference paper (also in the report and on the poster).

### C1. The big picture (30 s)

There are two controllers. The blue one, **NP-MRD**, works during the event, from the centre. The orange one, the **hybrid**, prepares before the event and lets each appliance act on its own. Underneath both, AUFLS stays exactly as it is today, as a backstop. If our layer fails, the grid is no worse off than now.

### C2. A model of the grid, calibrated to India (1 min)

To predict the nadir we need a model. We use the standard system frequency response model of Anderson and Mirheydar from 1990. In words, its main equation says:

> 2H x (how fast frequency changes) = (power the generators add) - (power that was lost) - (a small damping term)

We added the details an operator actually sees: a dead band where governors ignore changes smaller than 30 mHz, and limits on how much reserve they can add.

Then we checked it against reality. With textbook governor settings, the model said frequency should have stopped near 49.7 to 49.8 Hz in the Rajasthan and Khavda events. In reality it fell to 49.4. The textbook model was wrong by 0.32 to 0.43 Hz.

So we calibrated the governor strength, which we call K_m. We fitted it on one event and tested it on the other, and the reverse, for different assumptions about system size and inertia. The calibrated model predicts the held-out event's nadir within 0.007 Hz. The calibrated gain is 0.15, against the textbook 0.95. In plain words: much less governor help arrives in the first seconds than the textbooks assume. This is a finding in its own right.

### C3. NP-MRD in four steps (2 min)

NP-MRD stands for **nadir-predictive minimum-relief dispatch**. Every half second it does four things.

1. **Estimate the shortfall.** From the measured frequency and how fast it is falling, it uses the same equation backwards to estimate how many megawatts are missing.
2. **Predict and find the minimum.** It runs the model forward 20 seconds for different amounts of relief, and finds the **smallest** relief that keeps the predicted nadir at or above 49.45 Hz. That is 49.4 Hz plus a safety margin of 0.05 Hz.
3. **Choose the appliances, customers first.** It picks which appliances to pause. The rule is: disturb as few households as possible. If a home is already paused, taking one more appliance from it costs nothing extra.
4. **Restore.** As soon as the prediction shows frequency will stay safely above the target, appliances come back, the most uncomfortable rooms first.

**SHOW:** the decision panel in the twin (click a marker on the timeline), or `docs/screenshots/twin-3-rakshak-explainer.png`.

Here is one real decision from the twin. Frequency was 49.808 Hz and falling at 0.366 Hz per second. NP-MRD estimated 81 kW was missing, 5.14 % of demand. Without action, it predicted a nadir of 49.064 Hz, which would have tripped two AUFLS stages. With 33.8 kW of relief, it predicted 49.452 Hz, just above the target. It found those 33.8 kW in 16 appliances, all belonging to one customer, the RVCE campus, out of 322 eligible appliances in 207 consenting homes. So one customer was touched, instead of a whole feeder.

### C4. Why a "covering knapsack" (30 s)

Choosing the appliances is a small optimisation problem called a covering knapsack. It is a packing puzzle in reverse: we must cover at least the required kilowatts, while touching as few households as possible. Ties are broken first by how much energy we defer, then by comfort. We solve it with HiGHS, an open-source solver. Counting customers this way matches SAIFI, the index utilities use to report how many customers they interrupt.

### C5. The hybrid: arm in advance, trip locally (1 min)

NP-MRD has a weakness. It can only act after its next half-second cycle **plus** the time a command takes to travel. If commands take seconds, the nadir has already passed.

The hybrid fixes this the way power-system protection does it. Think of fire sprinklers: you do not phone the fire station and wait; each sprinkler is set in advance and opens on its own when it feels the heat.

Every 60 seconds, before anything has happened, the hybrid asks: "If we lost 1 % of generation, which appliances would we need? If 2 %? ... up to 30 %?" This gives a ladder. Each rung adds a few more appliances, and each appliance gets a trigger: "trip if frequency falls faster than this many hertz per second." Bigger events fall faster, so they trip more rungs. When a real event happens, each appliance measures frequency itself and trips within a fraction of a second. No command has to arrive.

### C6. The communication channel and the 5-second rules (30 s)

In the simulation, every central command goes through a channel with delay and packet loss. Each command carries the time it was sent. An appliance ignores any pause command older than 5 seconds, and it obeys a restore command older than 5 seconds only if its own frequency reading is back at 49.90 Hz or above.

We added both rules after honest mistakes. When we first tested delays of 13 to 23 seconds, late pause commands arrived after the dip was over and paused appliances that were no longer needed. Late restore commands were just as bad: they arrived while frequency was still recovering, and the returning load caused a second dip. A command computed from old frequency is worse than no command. Arming messages never expire.

**Not fooled by faults.** The hybrid's appliances also check, as RoCoF relays do, that their own frequency is at or below 49.95 Hz, that the steep fall is seen on two readings in a row, and that they have not seen frequency above 50.05 Hz or a voltage dip in the last 5 seconds. Those are the fingerprints of a short circuit, not a lost generator.

### C7. What we compared against (30 s)

Every method keeps AUFLS underneath. We compared five policies:

1. **AUFLS only**, which is today's practice.
2. **Threshold heuristic.** This was our own first-phase controller: start pausing appliances at 49.6 Hz and size the relief from the frequency error.
3. **Edge relays.** Every appliance trips at its own random setting between 49.45 and 49.80 Hz, the classic decentralised idea.
4. **NP-MRD.**
5. **The hybrid.**

---

## Part D. The live demo on the RVCE campus twin

**TIP:** Practise this at least twice. Keep each step short. The colour key is the one thing the audience must learn: green is supplied, amber means appliances are paused by Rakshak, red means the grid supply is cut, and violet windows show essential circuits running on UPS or generator.

### D1. What the twin is (45 s)

**SHOW:** the twin opening scene (Story view, scene 1).

This is a digital twin of our own campus. All 67 RVCE buildings are here, with outlines from OpenStreetMap checked against the architects' key plan. Each building has an equipment list built from the college's NAAC report: 122 classrooms, 95 smart boards, 155 laboratories including 73 computer labs with 2,499 desktops, a data centre, 140 Wi-Fi access points, 9 lifts and 1,280 hostel rooms. Every power rating comes from a datasheet or a government specification.

We then checked the whole campus against the electricity bill. With one usage factor, 0.23, the model matches the April 2024 bill: 432 kW of average demand. Replaying the Rajasthan and Khavda events with the campus included reproduces the recorded nadirs within 3 mHz.

### D2. Demo steps (3 min)

Go through the **Story** view; it has seven scenes.

1. **The campus.** "This is RVCE on a normal afternoon. Everything is green."
2. **The trip.** "A large generator trips somewhere in India. Watch the frequency chart start to fall."
3. **Today's AUFLS.** "Frequency touches 49.4 Hz. Stage 1 opens our feeder. The whole campus goes red. Only the essential circuits, such as servers, lifts and the health centre, keep running from UPS and generators."
4. **A simple threshold rule.** "Our first-phase fix: start pausing at 49.6 Hz. It saves the feeder, but notice how many buildings turn amber. It takes far more than needed."
5. **Rakshak.** "Now NP-MRD. The feeder stays closed. Only a few buildings turn amber, and frequency settles just above the line." Click a decision marker to open the explainer and read out the numbers from C3.
6. **Delayed commands.** "Here the screen is split. On the left, central NP-MRD with slow communication; on the right, the pre-armed hybrid. The hybrid acts on its own, before any command could arrive."
7. **Results.** "And this is not one lucky run. These are the averages over 1,620 simulations."

Then, if time allows:

- **Compare view:** pick AUFLS only against NP-MRD on the same event and show the two frequency curves.
- **Building card:** click a building, for example the Civil Engineering department, and show its present and normal demand, its essential load, its equipment list with sources, and the reason it was or was not paused.
- **Explore view:** set the command delay to 2 s and run central NP-MRD, then the hybrid. The difference is visible on the chart.

### D3. If something goes wrong

Use `docs/screenshots/twin-1-twin-photoreal.png` (campus), `twin-2-aufls-photoreal.png` (AUFLS cuts the campus), `twin-3-rakshak-explainer.png` (decision explainer), `twin-4-comms-split.png` (delayed commands), and Fig. 5 of the conference paper (side-by-side campus).

---

## Part E. Results

**TIP:** Say each result as one sentence first, then show the figure. Always say the honest parts too; examiners trust a team that reports its failures.

### E0. How we tested (30 s)

We built a 500-building neighbourhood: 466 houses, 25 apartment blocks, six clinics, a shop, a vaccine cold store and a water pumping station. We ran 1,620 simulations in the main experiment, six methods each, varying inertia (H = 5, 3, 2 s), the size of the loss (2, 3.5 and 5 %), how many homes take part (25, 50, 100 %), and 10 random seeds. The runs are **paired**: a seed fixes which homes own and use which appliances, so every policy faces exactly the same homes. That makes the comparison fair.

In total there are nine experiments, E1 to E9, plus the calibration.

### E1. The main result (1 min)

**SHOW:** Table II and Fig. 2 of the conference paper.

| Policy | Customers interrupted per event | AUFLS stages | Lowest frequency |
|---|---|---|---|
| AUFLS only | 11.1 | 0.56 | 49.475 Hz |
| Adaptive AUFLS | 2.7 | 0.56 | 49.453 Hz |
| Threshold heuristic | 12.4 | 0 | 49.603 Hz |
| Edge relays | 15.1 | 0 | 49.753 Hz |
| **NP-MRD** | **1.1** | **0** | 49.548 Hz |
| Hybrid | 1.4 | 0 | 49.552 Hz |

NP-MRD interrupted 9.7 times fewer customers than AUFLS alone, 2.4 times fewer than adaptive AUFLS and 10.9 times fewer than the threshold heuristic. Adaptive AUFLS sizes its steps from the first rate of fall, so it cuts fewer homes, but it still operated in the same 150 runs and still opens whole feeders. AUFLS operated in 150 of 270 runs when it was alone, and in none of the 270 NP-MRD runs or the 270 hybrid runs. On paired seeds, the reduction against AUFLS is 10.0 customers per event, with a 95 % confidence interval of 8.8 to 11.1, and a Wilcoxon test gives p = 4.1 x 10^-28.

Point at the frequency plot: AUFLS removes a full 5 % block for a smaller loss, so frequency overshoots above 50 Hz. The heuristic starts too early and also takes too much. NP-MRD and the hybrid take just enough and hold frequency just above the line.

**Key message:** the heuristic and the edge relays also avoid AUFLS, but only by pausing appliances in many more homes. **Predicting the nadir is what lets you stop at the minimum.**

### E2. Command delay and packet loss (45 s)

**SHOW:** Fig. 3 of the conference paper.

We delayed central commands from 0 to 2 s and dropped up to 40 % of them. The loss happens at 40 s, after the hybrid's arming messages have arrived. Central NP-MRD re-sends pause commands until their effect should show, so up to 0.5 s delay AUFLS never operated, at any loss rate. At 1 s it operated in a few runs once commands were also lost (up to 0.4 stages on average). At 2 s its relief always arrived too late: one AUFLS stage every run and about 22 customers interrupted. The hybrid did not care: AUFLS never operated under it in any combination, it interrupted at most 2.5 customers, and the lowest frequency was 49.486 Hz.

If asked: in our first run the loss came at 5 s, before arming had finished, and in 3 of 150 hybrid runs at 2 s delay frequency dipped 2 to 4 mHz below 49.4 Hz. We report that in the paper.

### E3 to E5. Margin, wrong inertia, textbook governor (30 s)

- **Safety margin (E3):** with no margin, the nadir landed at 49.455 Hz, too close to the relay. A 0.3 Hz margin is safer but costs more customers (3.4 instead of 2.0).
- **Wrong inertia estimate (E4):** an estimate up to 30 % too high did no harm. One 30 % too low let AUFLS operate in 2 of 10 seeds. So a real deployment needs a decent inertia estimate.
- **Textbook governor and big losses of 10 and 18 % (E5):** both controllers still avoided AUFLS with several times fewer customers than the heuristic. At 18 % they deferred more energy, because the optimiser prefers a few large appliances such as EV chargers. That is a trade-off a utility could choose differently.

### E8. Stronger governors (30 s)

**SHOW:** Fig. "gain sweep" of the long paper (or Test 8 in the report).

Our calibration only tells us the governors are **at most** this strong. So we kept the controller's model at 0.15 and made the simulated grid's governors stronger, up to the textbook 0.95, for 5 % and 10 % losses (396 runs). Neither Rakshak controller let AUFLS operate at any strength. A stronger grid only makes Rakshak a bit cautious: at 5 % loss with strong governors, AUFLS alone would not have operated, yet Rakshak still paused appliances in one or two homes. Telling the model the true strength cut that from 3.5 to 2.1 customers on average. At 10 % loss, AUFLS alone interrupted 20 to 52 customers, Rakshak 4.7 to 7.8.

### E9. Does it scale? (20 s)

We timed the optimiser on fleets of 1,000 to 200,000 appliances on one processor core. Up to 2,000 appliances the exact solver takes under half a second. At 10,000 it runs out of time and returns a poor answer (989 customers when 557 are enough), so for big fleets we sort homes by how much flexible load they have. That still gives the exact fewest homes: 200,000 appliances took 0.3 s and chose 11,007 homes, the true minimum. Picking the biggest appliances first would need about 80 % more homes.

### E6. A real network: the IEEE 39-bus system (1.5 min)

**SHOW:** the 39-bus table of the conference paper (or the Results page of the twin).

Up to here, the controller and the simulated grid used the same simple model, and everyone saw the same frequency. That is too kind. So we tested on the IEEE 39-bus system in ANDES, an open-source power-system simulator, with ten detailed machines, governors, exciters and stabilisers. Every bus has its own frequency and its own relays. The controller's model was fitted on **other** disturbance locations than the one tested.

- AUFLS alone operated in 12 of 18 events. Adaptive AUFLS operated in the same 12, shed about a third as much, but let one bus fall to 49.19 Hz, and it still cuts whole feeders.
- **Both Rakshak controllers avoided AUFLS in all 36 of their runs** (two ways of fitting the predictor) and never went above 50.05 Hz. NP-MRD used about 1.4 times the relief of a perfect "oracle"; the hybrid about 1.7 times, and its first appliances tripped 0.21 s after the event on average.
- **Our first version of NP-MRD failed this test**, and we kept it in the table: AUFLS in 2 events, above 50.05 Hz in 6, 3.7 times the oracle's relief. We found three causes: it counted relief twice (it forgot relief once delivered, but its one-second average had not yet seen it), it asked for everything when the target was out of reach, and it read the average load-bus frequency, which lagged the true system frequency by about 50 mHz. Fixing the first two was not enough; reading frequency at the generator buses, as phasor measurement units do, fixed the rest.

**Faults and noise.** We also hit the grid with short circuits, line trips, a 0.3 s load spike and 10 mHz measurement noise. AUFLS, adaptive AUFLS and NP-MRD never acted. Without its checks, the hybrid tripped on every short circuit, up to 7 % of load, and frequency then shot to 51.1 Hz. With the checks, nothing tripped except under the load spike, a real but brief shortfall, at most 0.4 % of load.

**Recovery.** We also ran 90 s with the power stations' automatic control and staged reclosing in 1 % steps. AUFLS never re-tripped in 24 runs, and frequency stayed above 49.73 Hz.

**TIP:** Say clearly: "We report how our first version failed and what fixed it." Examiners like this.

### E7. Delays measured on a real testbed (45 s)

We replayed the two communication conditions of the Oyefeso testbed. The "extreme" one has delays around 18 s with 5 to 10 % packet loss.

- Every central command arrived 13 to 23 s late and expired, so central NP-MRD became the same as AUFLS alone: stage 1 operated in all 10 runs.
- The hybrid, armed beforehand, avoided AUFLS in **every** run at both loss sizes, with 1 customer interrupted on average at 3.5 % and 2 at 5 %.
- Our first version failed in 5 of 10 runs at 5 %. The cause was the same double counting: the central loop sent restore commands during the event, and on this channel they arrived about 18 s later, just as frequency was recovering, causing a second dip. With correct counting those restores are no longer sent, and the restore rule of C6 would hold back any that were.

---

## Part F. What is new (novelty)

**TIP:** This is the slide examiners care most about. Be precise and do not overclaim.

**What is new in Rakshak:**

1. **Minimum relief from a predicted nadir.** Rakshak computes online the **least** appliance relief that keeps a predicted nadir above the first AUFLS stage, using a model that includes the governor dead band and reserve limits. Earlier appliance schemes use fixed thresholds or track a balancing signal; they do not size relief to the event.
2. **Customers first.** The relief is assigned with a covering knapsack that minimises the number of customers interrupted (the SAIFI view), then deferred energy, then comfort, while respecting compressor lockout and consent.
3. **Pre-armed nested ladder.** We took the idea of special protection schemes (decide in advance, trigger locally) and applied it to household appliances. Each rung is computed from the calibrated model, and each appliance gets a model-derived RoCoF trigger. This makes the scheme work under command delays that defeat central control.
4. **Calibration to Indian events.** Using the Rajasthan 2023 and Khavda 2026 events, we showed that textbook governor parameters overstate the response actually available in the first seconds (0.95 against about 0.15).
5. **Three-level evaluation, including failures.** Paired simulations against ordinary and adaptive AUFLS across governor strengths, a full-dynamics 39-bus network with a held-out predictor, faults and recovery, and delays measured on a physical testbed. We report how our first central controller failed, and what fixed it.
6. **An explainable campus twin.** Every pause is recorded with its reason and shown on a twin of our own campus, built from documented inventories and checked against the electricity bill.

**What is not new (say this if asked; it shows you know the field):**

- Frequency-responsive appliances (Short et al. 2007, Molina-Garcia et al. 2011).
- The system frequency response model (Anderson and Mirheydar 1990).
- Estimating the disturbance from the swing equation for adaptive load shedding (Terzija 2006).
- Coordinating appliances with UFLS in general (Wang et al. 2016).

Our contribution is the **combination**: sizing to the minimum from a limiter-aware prediction, assigning it customer-first, and pre-arming it against delay, tested against real Indian events and a network the controller did not know.

---

## Part G. Limitations (say them before you are asked)

- Everything is simulation. No real appliance was switched in a field trial.
- The neighbourhood study treats the area as a single point of the grid; the 39-bus study has no distribution feeders.
- The calibration uses two events, both stopped by AUFLS, so the governor gain is bounded rather than exactly identified.
- On the network, central NP-MRD needs frequency measured at generator buses; with load-bus averages it reacted late.
- The hybrid's fault checks make it trip a little later and take more relief, and a short load spike can still trip a few appliances.
- The ownership shares (55 % of homes with AC) describe a well-off city area; nationally, 17 % of city homes have an AC (BEE and CLASP survey, 2026).
- Appliance behaviour, consent and comfort are modelled. The campus inventory is partly estimated, and the usage factor is fitted to one month of billing.

---

## Part H. Why this is SDG 11

SDG 11 asks for cities whose basic services keep working through shocks. A feeder trip is exactly such a shock, at the scale of a neighbourhood, and the clinic or the water pump on that feeder is a basic service. Rakshak keeps the feeder on by asking a few consenting homes for a few minutes of patience. On our campus, the health centre is never paused or cut. And because every decision is shown with its reason, people can check what the system did, which builds trust.

---

## Part I. What we produced

1. **A research paper** in IEEE journal format (13 pages, 8 tables, 13 figures, 49 references), and a **6-page conference version** of the same work.
2. **This EL report** (44 pages) on the RVCE template.
3. **An A2 poster.**
4. **Open-source software:** the simulator, all controllers, the experiment scripts that generate every number and figure, and the campus digital twin. It has 50 automated tests, a per-building audit of every scenario, and validation against the bill and the two Indian events.

---

## Part J. Future work

1. Refresh the hybrid's arming more often, or arm a few extra appliances to allow for thermostat cycling.
2. Repair central NP-MRD on networks: use measurements from several buses, or wait for a better estimate before acting.
3. A small physical fleet of smart plugs and air conditioners linked to the twin, in the style of the Oyefeso testbed.
4. Distribution feeders inside the network model.
5. Discussions with BESCOM and the RVCE maintenance office about a pilot on campus.

---

## Closing (20 seconds)

Today, when the grid is short of power for a few seconds, we switch off entire neighbourhoods. Rakshak shows that, in simulation, a few minutes' pause from a few consenting appliances can do the same job, interrupting about a tenth as many customers, and that arming those appliances in advance keeps working even when communication does not. Thank you. We are happy to take questions.

---

## Appendix 1. Questions you may be asked

**Q1. Is this tested on real hardware?**
No. Everything is simulation. We used real Indian event data for calibration, a standard network model with full machine dynamics, and the communication delays measured on someone else's physical testbed. A field trial is our next step, and we say so in the paper.

**Q2. Why not just use edge relays? They are simple and need no communication.**
They do avoid AUFLS, but each appliance trips at a random setting regardless of the event size, so they pause far more appliances than needed: 15.1 customers per event on average, against 1.1 for NP-MRD. They cannot know how much relief the event actually needs.

**Q3. Why 49.45 Hz as the target?**
Stage 1 is at 49.4 Hz. We add a 0.05 Hz margin for measurement error and model error. E3 shows the trade-off: no margin puts the nadir at 49.455 Hz, uncomfortably close; a larger margin costs more customers.

**Q4. Why minimise customers and not energy?**
Because an interruption is what a household experiences, and utilities are judged by SAIFI, which counts customers. The cost is that we sometimes defer more energy, as E5 at 18 % shows. A utility could swap the order; the method supports it.

**Q5. Why is your calibrated governor gain (0.15) so much lower than the textbook (0.95)?**
The textbook value assumes every unit gives its full droop response immediately. In practice, many units are at limits, have dead bands, or do not respond fully in the first seconds. Both Indian events fell to 49.4 Hz, which the textbook model cannot reproduce. Our value is an upper bound, because AUFLS stopped both events; the true response could be even weaker.

**Q6. What happens if the appliance layer fails or is hacked?**
AUFLS stays in place underneath, so protection is no worse than today. We have not studied cyber security; authenticated arming messages would be needed in a real deployment.

**Q7. How does an appliance measure frequency?**
A smart plug or an inverter air conditioner can measure grid frequency from the voltage waveform. We model a local error of up to 15 mHz and compute RoCoF over a 0.2 s window.

**Q8. What if the armed appliances are not running when the event happens?**
The plan is refreshed every 60 s, so between refreshes some armed air conditioners may have cycled off. The ladder has spare rungs above the needed one, so a few missing units are covered, and on a normal channel the central loop adds relief within a second. In the slow-channel test the hybrid still avoided AUFLS in every run. For larger losses, refreshing more often or over-arming slightly would help.

**Q9. Why did your first NP-MRD fail on the 39-bus system, and how did you fix it?**
Three reasons. It forgot relief as soon as it was delivered, although its one-second average had not yet seen the effect, so it asked again (double counting). When the target was out of reach it asked for everything. And the average load-bus frequency lagged the system frequency by about 50 mHz, so its first decision saw almost no shortfall. We now count relief until the average has absorbed it, ask for the least relief that reaches the best achievable minimum, and read frequency at the generator buses. With these fixes it avoided AUFLS in all 18 events with no over-frequency.

**Q10. Why the IEEE 39-bus system and not the Indian grid?**
A detailed dynamic model of the Indian grid is not public. The 39-bus system is the standard benchmark with full machine dynamics, and ANDES is open source, so anyone can reproduce our results.

**Q11. What is the oracle?**
For each event it finds, by bisection, the least uniform relief applied 0.25 s after the event that just avoids AUFLS. It knows the future, so it is a lower bound that no real controller can beat. NP-MRD used about 1.4 times that amount and the hybrid about 1.7 times.

**Q12. How is this different from Oyefeso et al.?**
They built a physical testbed where air conditioners follow a balancing signal over minutes, using PI, Markov and packetised controllers. We work on the seconds after a contingency. We took from them the air-conditioner lockout and start-up surge, the idea of a small physical fleet extended by a virtual one, and their measured communication delays. We credit them in the paper and the report.

**Q13. Are your results statistically significant?**
Yes, within the model. The comparisons are paired on seed. Against AUFLS, the 95 % interval for the change is -11.1 to -8.8 customers per event, and the Wilcoxon p-value is 4.1 x 10^-28. These intervals describe variation in the model, not real-world uncertainty.

**Q14. What about privacy and consent?**
Only homes that opt in are eligible. Medical devices, vaccine fridges and lighting are excluded. Each appliance class has a maximum pause: 4 minutes for air conditioners, 5 for water heaters, 10 for EV chargers. The twin shows every pause and its reason.

**Q15. How long does the optimisation take?**
We measured it (E9). On one processor core, choosing appliances takes 0.11 s for 1,000 appliances and 0.30 s for 200,000, and still finds the exact fewest customers. Above 2,000 appliances we sort homes by flexible power instead of running the exact solver, which ran out of time at 10,000. Planning the pre-armed ladder takes at most 4.4 s and runs between events.

**Q16. Does pausing many air conditioners cause a problem when they all come back?**
Yes, if done carelessly. Rakshak restores in order of comfort urgency, and only while the predicted dip, including the restart surge, stays safely above the target. Air conditioners also have a 3-minute restart lockout, which we model.

**Q17. Could this replace AUFLS?**
No, and we do not propose that. AUFLS is the last line of defence. Rakshak is a layer in front of it that, in most events, means AUFLS never needs to act.

**Q18. Why does the hybrid need the central controller at all?**
The central loop refines the relief during the event and decides when to restore. The pre-armed trips handle the first seconds; NP-MRD handles the rest.

**Q19. How did you validate the campus model?**
The equipment inventory comes from the NAAC report and datasheets. One usage factor (0.23) matches the April 2024 bill (432 kW average). Replaying the two Indian events with the campus reproduces the recorded nadirs within 3 mHz. A per-building audit checks every building in every frame of every scenario.

**Q20. What did you learn that surprised you?**
Two things: how much weaker the real governor response is than the textbook value, and how a small bookkeeping error (counting relief twice) and a lagging frequency reading made a reasonable central controller misbehave on a real network. Both pushed us toward the pre-armed design and toward testing every claim on a model the controller does not know.

**Q21. What are the 5-second rules?**
A pause command older than 5 s is ignored by the appliance, because it was computed from frequency that is no longer current. A restore command older than 5 s is obeyed only once the appliance itself measures 49.90 Hz or more. Without these rules, very late pauses arrived after the dip had passed and very late restores could cause a second dip.

**Q22. Is the paper published?**
Not yet. It is prepared in IEEE format, in a journal version and a 6-page conference version. Suitable venues include IEEE Access or IEEE Transactions on Smart Grid for the full version, and NPSC or ISGT Asia for the conference version.

---

## Appendix 2. Numbers cheat sheet

| Item | Value |
|---|---|
| AUFLS stages (India) | 49.4 / 49.2 / 49.0 / 48.8 Hz, shedding 5 / 6 / 7 / 7 % of demand |
| Rajasthan event, 15 May 2023 | 7,120 MW lost, 49.98 to 49.40 Hz |
| Khavda event, 13 May 2026 | 8,963 MW lost, 49.95 to 49.39 Hz; stage 1 shed 1,476 MW against 3,640 MW planned (Western Region), per a summary of the WRPC enquiry report |
| Great Britain, 9 Aug 2019 | about 1.1 million customers disconnected |
| Governor gain | textbook 0.95 (error 0.32 to 0.43 Hz); calibrated 0.15 (held-out error at most 0.007 Hz) |
| Target nadir | 49.45 Hz (49.4 + 0.05 margin) |
| NP-MRD cycle | every 0.5 s, 20-second prediction horizon |
| Hybrid | plan every 60 s, 30 rungs of 1 % each, RoCoF over 0.2 s; trips only at f at or below 49.95 Hz, on 2 readings in a row, not within 5 s of f above 50.05 Hz or V below 0.8 pu |
| Command rules | pause older than 5 s ignored; restore older than 5 s waits for 49.90 Hz |
| Study area | 500 buildings: 466 houses, 25 apartment blocks, 6 clinics, 1 shop, cold store, water pumping station |
| Flexible share of demand | 15 / 31 / 62 % at 25 / 50 / 100 % enrollment |
| Main experiment (E1) | 1,620 paired runs, 6 methods, 27 cases, 10 seeds |
| Customers interrupted (E1) | AUFLS 11.1, adaptive AUFLS 2.7, heuristic 12.4, edge 15.1, NP-MRD 1.1, hybrid 1.4 |
| AUFLS operated (E1) | 150 of 270 runs alone (also 150 with adaptive AUFLS); 0 of 270 with NP-MRD; 0 of 270 with the hybrid |
| Ratios | 9.7x fewer than AUFLS, 2.4x fewer than adaptive AUFLS, 10.9x fewer than heuristic |
| Statistics | paired change -10.0 (95 % CI -11.1 to -8.8), Wilcoxon p = 4.1 x 10^-28 |
| E2 | central safe up to 0.5 s; fails at 2 s (1 stage, about 22 customers); hybrid never lets AUFLS operate (at most 2.5 customers) |
| E6 (39-bus) | AUFLS alone 12/18 events (adaptive AUFLS also 12/18, lowest bus 49.19 Hz); NP-MRD 0/36 AUFLS, 1.4x oracle; hybrid 0/36, 1.7x oracle, first trip 0.21 s; none above 50.05 Hz. First NP-MRD design: 2/18 AUFLS, 3.7x oracle, 6 above 50.05 Hz |
| E6 faults and noise | unsupervised hybrid tripped in every fault run (up to 7.2 % of load, then 51.14 Hz); supervised: no trips on faults, line trips or noise; spike up to 0.4 % |
| E6 recovery | 0 AUFLS re-trips in 24 reclosing runs; frequency above 49.73 Hz |
| E8 (governor strength) | plant gain 0.15 to 0.95, 396 runs: no AUFLS under NP-MRD or the hybrid at any gain; told the true gain, NP-MRD 2.1 instead of 3.5 customers |
| E9 (scaling) | 200,000 appliances: 0.30 s, 11,007 customers = exact minimum; MILP at 10,000 stopped at 989 vs 557; arming plan at most 4.4 s |
| E7 (extreme channel) | delay 12.8 + up to 10.4 s; central = AUFLS (10/10); hybrid 0/10 AUFLS at both 3.5 % and 5 % (first design: 5/10 at 5 %) |
| Campus twin | 67 buildings; usage factor 0.23; 432 kW average (April 2024); replay within 3 mHz |
| Tests | 50 automated tests, per-building audit, bill and event validation |

---

## Appendix 3. Glossary

- **AUFLS / UFLS:** (automatic) under-frequency load shedding; relays that disconnect feeders when frequency falls to set levels.
- **Feeder:** a distribution line from a substation that supplies a whole street or neighbourhood.
- **Inertia (H):** stored rotating energy of generators, in seconds; more inertia means frequency falls more slowly.
- **RoCoF:** rate of change of frequency, in Hz/s.
- **Nadir:** the lowest frequency reached after a disturbance.
- **Governor:** the control on a power station that raises output when frequency falls.
- **Droop (R):** how strongly a governor responds; 5 % droop means full output change for a 5 % frequency change.
- **Dead band:** a small range (here 30 mHz) in which governors do not respond.
- **SFR model:** system frequency response model; a simple model of how grid frequency moves after a power imbalance.
- **Swing equation:** the basic law linking inertia, power imbalance and the rate of change of frequency.
- **Covering knapsack:** an optimisation that picks items to cover at least a required total at the least cost.
- **Lexicographic objective:** optimise the first goal fully, then use the second only to break ties, and so on.
- **SAIFI:** System Average Interruption Frequency Index; counts how many customers are interrupted.
- **Special protection scheme:** protection that decides its actions in advance and triggers them on local signals.
- **HIL:** hardware-in-the-loop; real devices connected to a simulation.
- **ANDES:** an open-source Python power-system simulator.
- **COI frequency:** centre-of-inertia frequency, the inertia-weighted average frequency of the machines.
- **Oracle:** an ideal controller that knows the event in advance; used as a lower bound.
- **ETP model:** equivalent thermal parameter model of how room temperature changes.
- **IEGC:** Indian Electricity Grid Code; its normal frequency band is 49.90 to 50.05 Hz.
- **Digital twin:** a live simulated copy of a real place or system.

---

## Appendix 4. Suggested split for a four-person presentation

| Speaker | Parts | Time |
|---|---|---|
| Speaker 1 | Opening, Part A (basics), Part B (idea) | 5 min |
| Speaker 2 | Part C (how Rakshak works) | 5 min |
| Speaker 3 | Part D (live demo) | 4 min |
| Speaker 4 | Part E (results), Parts F to J, closing | 6 min |

Everyone should be ready to answer questions on any part. Read Appendix 1 together at least once before the presentation.
