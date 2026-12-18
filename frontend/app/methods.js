// Methods page: what is new, the frequency rules, every model and data source, and the main assumptions.
export function renderMethods(root) {
  root.innerHTML = `<div class="wrap prose">
  <h1>Methods</h1>
  <p class="lede">A simulation-based digital twin of the RVCE campus and the grid area around it. The physics, the
  controllers and the campus loads run in the same Python engine used for the published experiments.</p>

  <h2>What is new in this work</h2>
  <ol>
    <li><strong>Minimum relief from a predicted dip.</strong> Every half second the controller estimates the power shortfall,
    predicts frequency for the next 20 s, and asks for the smallest appliance relief that keeps frequency above the first
    AUFLS stage.</li>
    <li><strong>Customer-first choice of appliances.</strong> It picks who supplies that relief: fewest customers first,
    then least deferred energy, then least discomfort.</li>
    <li><strong>Pre-armed, locally triggered relief.</strong> Before any event, each appliance is told how fast a fall it
    should react to. It then switches off on its own measurement, so a slow or lossy network does not delay the first
    response.</li>
  </ol>

  <h2>Frequency thresholds used</h2>
  <table class="thr"><thead><tr><th>Frequency</th><th>Meaning in the model</th><th>Source</th></tr></thead><tbody>
    <tr><td>49.90–50.05 Hz</td><td>Normal operating band; restoration only starts once frequency is back above 49.90 Hz</td><td>CERC Indian Electricity Grid Code</td></tr>
    <tr><td>49.60 Hz</td><td>The fixed threshold rule starts switching appliances off</td><td>Project baseline</td></tr>
    <tr><td>49.45 Hz</td><td>Rakshak's target: 0.05 Hz above the first AUFLS stage</td><td>Safety margin of this project</td></tr>
    <tr><td>49.4 / 49.2 / 49.0 / 48.8 Hz</td><td>AUFLS stages 1–4 open whole feeders (5 / 6 / 7 / 7 % of load)</td><td>SRPC AUFLS task force, 2024</td></tr>
    <tr><td>47.5 Hz</td><td>Lowest frequency generators must ride through; below it they disconnect and the grid blacks out</td><td>CEA Technical Standards for Connectivity to the Grid</td></tr>
  </tbody></table>
  <p>With <em>no protection</em>, nothing is switched off, so every building stays supplied even while frequency is below
  49.4 Hz. Only if frequency reaches 47.5 Hz do generators disconnect and every building loses power (try a 15 % loss in Explore).</p>

  <h2>After the event</h2>
  <ul>
    <li>Reserves arrive from 60 s and bring frequency back to 50 Hz.</li>
    <li>Feeders opened by AUFLS are switched back on by the operator in small steps, once frequency has stayed at or above 49.90 Hz for 10 s.</li>
    <li>Rakshak switches paused appliances back on only while frequency is in the normal band, a few at a time, so their restart does not cause a new dip.</li>
  </ul>

  <h2>Models and sources</h2>
  <ul>
    <li>Grid frequency: reheat System Frequency Response model, P. M. Anderson and M. Mirheydar, IEEE TPWRS 5(3), 1990.</li>
    <li>Shortfall estimate: swing equation (Kundur, <em>Power System Stability and Control</em>, 1994).</li>
    <li>AUFLS settings: 49.4 / 49.2 / 49.0 / 48.8 Hz with 5 / 6 / 7 / 7 % relief, SRPC task force, 27 March 2024.</li>
    <li>Appliance selection: covering knapsack solved with HiGHS; customers counted as in SAIFI, IEEE Std 1366-2022.</li>
    <li>Pre-arming: special protection schemes (Anderson and LeReverend, IEEE TPWRS 1996).</li>
    <li>Local relays baseline: Molina-García, Bouffard, Kirschen, IEEE TPWRS 2011.</li>
    <li>Room and water temperature: first-order thermal model, Mathieu, Koch, Callaway, IEEE TPWRS 2013.</li>
  </ul>

  <h2>RVCE campus data</h2>
  <ul>
    <li>Electricity use: RVCE's April 2024 BESCOM bill (NAAC Criterion 7.1.2, File 2): 262,800 kWh imported, minus 3,230 kWh
    for sub-metered tenants, plus 51,680 kWh of rooftop solar used on campus, gives 311,250 kWh, a 432 kW average.
    Contract demand 740 kVA; maximum demand 566 kVA.</li>
    <li>Equipment: RVCE's documented counts (NAAC Self Study Report 2024: 122 classrooms, 95 smart boards, 27 projectors,
    155 labs, 2,499 desktops, 140 Wi-Fi points, 9 lifts, 1,280 hostel rooms), with ratings from EESL programmes, maker
    datasheets and utility values. Each building card lists its equipment and sources.</li>
    <li>Rooftop solar: 500 kW on eight buildings (BESCOM solar commissioning report).</li>
    <li>Backup: the 980 kVA generators and UPS (Self Study Report) carry the essential circuits and the Medical Centre,
    which is never cut.</li>
    <li>Buildings and roads: OpenStreetMap contributors (ODbL) and Microsoft Building Footprints (ODbL), checked against
    the campus key plan in RVCE's NAAC submission.</li>
    <li>3D views: Google Photorealistic 3D Tiles through Cesium ion; Esri World Imagery for the model view's ground.</li>
  </ul>

  <h2>Main assumptions</h2>
  <ul>
    <li>The 500 neighbourhood homes are simulated: appliance ratings are published values, while ownership and use are set as a high-AC stress case.</li>
    <li>Campus equipment counts with no public figure (fans, ACs, geysers) are estimated and marked "declared" in the building cards.</li>
    <li>Building demand uses the April 2024 average.</li>
    <li>RVCE's 11 kV supply is placed on the first AUFLS stage (an option in Explore).</li>
    <li>All results come from simulation; there has been no field trial.</li>
  </ul>
  <p><a href="evidence.html">Evidence register: sources for every rating and rule</a></p>
  </div>`;
}
