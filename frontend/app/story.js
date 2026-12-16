// Guided demonstration. Each scene names the replay(s) it plays, the time window, the
// camera, and the caption. Numbers in captions are read from the replays at run time.

// Oblique, low views so heights read as 3D (a near-vertical view looks like a flat photo).
const CAMPUS_VIEW = { target: [60, -40], distance: 600, polar: 1.12, azimuth: -0.72 };
const CLOSE_VIEW = { target: [40, -10], distance: 400, polar: 1.12, azimuth: -0.5 };

export const SCENES = [
  {
    id: "campus", step: "The twin",
    title: "RV College of Engineering, as a living model",
    replay: "aufls", from: 0, to: 0,
    camera: CAMPUS_VIEW,
    body: () => `
      <p>Every one of the 67 campus buildings is wired into the simulation. Outlines, names, floors, roads, the metro and
      the river come from OpenStreetMap, checked against the architects' key plan.</p>
      <p>Each building holds its own equipment: RVCE's 122 classrooms with 95 smart boards and 27 projectors, 73 computer labs
      with 2,499 desktops, the data centre, 140 Wi-Fi points and 9 lifts (NAAC report), plus lights, fans, ACs and geysers.
      Every rating has a source. One usage factor reproduces RVCE's April 2024 electricity bill (432 kW average).</p>
      <p><strong>Green</strong> means a building is supplied, <strong>amber</strong> that some of its appliances are paused,
      <strong>red</strong> that its grid supply is cut. Only RVCE's buildings are coloured; grey buildings are outside the campus (the neighbourhood's homes are simulated and counted, but not coloured). Every building has essential equipment that must always run (exit signs,
      CCTV, smart boards, servers, lifts, pumps, research freezers) and the <strong>Medical Centre</strong> (red cross) is
      fully protected. Open <strong>Buildings</strong> to inspect any of them.</p>`,
  },
  {
    id: "trip", step: "The event",
    title: "A large power plant trips",
    replay: "aufls", from: 4, to: 6.6,
    camera: CAMPUS_VIEW,
    kpis: (c) => [["Frequency now", `${c.f.toFixed(3)} Hz`, c.f < 49.6 ? "warn" : ""], ["Falling at", `${Math.abs(c.r).toFixed(2)} Hz/s`, "warn"]],
    body: () => `
      <p>At 5 s, <strong>5 % of the region's generation is lost</strong>, about the size of the Rajasthan (2023) and
      Khavda (2026) events. Supply is suddenly short of demand, so grid frequency starts falling from 50 Hz.</p>
      <p>The grid's emergency brake is <strong>AUFLS</strong>: relays that cut whole feeders when frequency reaches
      49.4 Hz, then 49.2, 49.0 and 48.8 Hz.</p>`,
  },
  {
    id: "aufls", step: "Today",
    title: "Under-frequency load shedding cuts whole feeders",
    replay: "aufls", from: 6.6, to: 130,
    camera: CLOSE_VIEW,
    kpis: (c) => [["Lowest frequency", `${c.fmin.toFixed(3)} Hz`, c.fmin <= 49.4 ? "bad" : ""],
      ["AUFLS stages", c.stages, c.stages ? "bad" : ""], ["Campus buildings off grid (peak)", c.campusCutPeak, c.campusCutPeak ? "bad" : ""],
      ["Customers interrupted", c.affected, c.affected ? "bad" : ""]],
    body: () => `
      <p>Frequency touches 49.4 Hz and the stage-1 relays open. RVCE takes its supply from one 11 kV feeder, so
      <strong>the whole campus loses the grid at once</strong>, whatever it was running: lecture halls, labs, hostels.
      Only essential circuits (smart boards, servers, network, lifts, water pumps) carry on from the UPS and the 980 kVA
      generators: the buildings turn <strong>red</strong> with violet windows. The Medical Centre is on a protected supply and stays green.</p>
      <p>The relays only see frequency. They cannot tell a geyser from a server room. The campus stays off grid until
      reserves arrive (60 s) and the operator has restored the region's shed load in small steps; RVCE's feeder is
      reclosed last, about two minutes after the trip, and its buildings turn green again. Air conditioners then restart over 3–5 minutes.</p>`,
  },
  {
    id: "threshold", step: "A simple fix",
    title: "A fixed threshold rule overreacts",
    replay: "threshold", from: 4, to: 40,
    camera: CAMPUS_VIEW,
    kpis: (c) => [["Customers paused", c.affected, c.affected > 5 ? "warn" : ""], ["AUFLS stages", c.stages, c.stages ? "bad" : "good"],
      ["Lowest frequency", `${c.fmin.toFixed(3)} Hz`, ""]],
    body: () => `
      <p>The obvious alternative is to switch off flexible appliances (air conditioners, geysers, EV chargers) as soon as
      frequency drops below 49.6 Hz, in proportion to how far it has fallen.</p>
      <p>It does stop AUFLS, but it <strong>pauses far more homes than needed</strong>, because it never asks how much
      relief protection actually requires. Frequency even overshoots above 50 Hz.</p>`,
  },
  {
    id: "npmrd", step: "Rakshak",
    title: "Predict the dip, then act with the minimum",
    replay: "npmrd", from: 4, to: 7, openFirstDecision: true,
    camera: CLOSE_VIEW,
    kpis: (c) => [["Customers paused", c.affected, c.affected <= 2 ? "good" : "warn"], ["AUFLS stages", c.stages, c.stages ? "bad" : "good"],
      ["Lowest frequency", `${c.fmin.toFixed(3)} Hz`, ""]],
    body: () => `
      <p>Within half a second Rakshak <strong>estimates the shortfall</strong> from how fast frequency is falling,
      <strong>predicts</strong> the next 20 seconds with a frequency model calibrated to Indian events, and asks for the
      <strong>smallest relief</strong> that keeps frequency above the AUFLS line.</p>
      <p>It then picks who supplies it: fewest customers first (RVCE is one customer, one meter), then appliances that
      defer the least energy, then those with the most comfort slack. Here it <strong>pauses a few ACs and geysers in
      RVCE buildings</strong> (amber) while every building stays on the grid. Essential equipment (Medical Centre, smart boards,
      servers, lifts, pumps, exit signs, CCTV, research freezers) is never touched. The panel on the right shows its reasoning.</p>`,
  },
  {
    id: "comms", step: "Real networks",
    title: "When commands arrive late, pre-arming keeps it working",
    compare: ["npmrd_comms", "hybrid_comms"], from: 4, to: 30,
    camera: CAMPUS_VIEW,
    body: () => `
      <p>Real smart-home links are slow and lossy. Here every command takes about 1.5 s to arrive and <strong>40 % are lost</strong>.</p>
      <p><strong>Left:</strong> central control alone reacts too late: frequency reaches 49.4 Hz, AUFLS trips and the whole RVCE feeder loses the grid.
      <strong>Right:</strong> Rakshak's hybrid sends each appliance, in advance, the rate of fall it should react to.
      They switch off locally within a fraction of a second, with no message needed, and the central predictor refines afterwards.</p>`,
  },
  {
    id: "results", step: "Evidence",
    title: "Across hundreds of simulated events",
    results: true,
    camera: CAMPUS_VIEW,
    body: (r) => r ? `
      <p>Paired simulations over inertia, event size, participation and random seeds, with the governor response
      calibrated to the Rajasthan and Khavda events.</p>` : `<p>Run the experiments to show results here.</p>`,
  },
];
