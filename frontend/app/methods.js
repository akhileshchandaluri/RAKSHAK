// Methods page: what is new, every model and its source, and the assumptions.
export function renderMethods(root) {
  root.innerHTML = `<div class="wrap prose">
  <h1>Methods</h1>
  <p class="lede">A simulation-based digital twin of the RVCE campus and the grid area around it. The physics, the
  controllers and the campus loads run in the same Python engine used for the published experiments.</p>

  <h2>What is new in this work</h2>
  <ol>
    <li><strong>Minimum relief from a predicted dip.</strong> Every half second the controller estimates the power shortfall,
    predicts frequency for the next 20 s with a governor-limited frequency model, and asks for the smallest appliance
    relief that keeps frequency above the first AUFLS stage.</li>
    <li><strong>Customer-first choice of appliances.</strong> A covering knapsack picks who supplies that relief: fewest
    newly affected customers, then least guaranteed deferred energy (power × minimum off time), then most comfort slack.</li>
    <li><strong>Pre-armed, locally triggered relief.</strong> Before any event, nested appliance sets are computed for a
    ladder of contingency sizes; each appliance trips on its own rate-of-fall measurement, so slow or lossy networks
    do not delay the first response.</li>
    <li><strong>Calibrated to Indian events.</strong> The governor response is fitted to the Rajasthan (2023) and Khavda
    (2026) events and tested on the event it was not fitted to.</li>
  </ol>
  <p>Using appliances to avoid load shedding has been proposed before (e.g. Wang et al., <em>Energies</em> 2016); the
  contribution is the combination above. See <code>docs/literature_review.md</code>.</p>

  <h2>Models and sources</h2>
  <ul>
    <li>Grid frequency: reheat System Frequency Response model, P. M. Anderson and M. Mirheydar, IEEE TPWRS 5(3), 1990, with governor dead band and reserve limits; RK4 at 50 ms.</li>
    <li>Shortfall estimate: swing equation solved for imbalance (Kundur 1994; Terzija, IEEE TPWRS 2006).</li>
    <li>AUFLS reference: 49.4 / 49.2 / 49.0 / 48.8 Hz with 5 / 6 / 7 / 7 % relief, SRPC task force, 27 March 2024.</li>
    <li>Appliance selection: covering 0/1 knapsack (HiGHS); customers counted as in SAIFI, IEEE Std 1366-2022; comfort ordering by priority stack (N. Lu, IEEE TSG 2012) and EV laxity (Xu, Pan, Tong, IEEE TAC 2016).</li>
    <li>Pre-arming: structure of special protection schemes (Anderson and LeReverend, IEEE TPWRS 1996).</li>
    <li>Local relays baseline: Molina-García, Bouffard, Kirschen, IEEE TPWRS 2011.</li>
    <li>Room temperature: first-order thermal model with parameters of Mathieu, Koch, Callaway, IEEE TPWRS 2013.</li>
    <li>Campus outline, building names, floor counts, roads, metro line and river: OpenStreetMap contributors (ODbL). Checked against the ACE Group Architects campus key plan in RVCE's NAAC submission (Criterion 4.1.1), registered to satellite imagery.</li>
    <li>Buildings OpenStreetMap does not map: Microsoft Global ML Building Footprints (ODbL).</li>
    <li>Building equipment: RVCE's documented counts (NAAC SSR 2024: 122 classrooms, 95 smart boards, 27 projectors, 155 labs incl. 73 computer labs, 2,499 desktops, data centre, 140 Wi-Fi points, 9 lifts, 1,280 hostel rooms), shared by floor area; lighting by the lumen method; declared densities where no count is published. Ratings: EESL UJALA and fan programmes, manufacturer datasheets (Dahua, Epson, HPE Aruba), MePDCL utility values.</li>
    <li>Calibration: one usage factor (0.233) reproduces RVCE's April 2024 BESCOM bill: 262,800 kWh import, minus 3,230 kWh sub-metered tenants, plus 51,680 kWh rooftop solar = 432 kW average (contract demand 740 kVA, maximum demand 566 kVA).</li>
    <li>Essential supply: smart boards, projectors, servers, network, lifts, water pumps, exit signs (ENERGY STAR, 5 W), CCTV (Hikvision datasheet, 6.5 W), research freezers (Thermo Scientific, 390 W) and the whole Medical Centre run from the UPS and 980 kVA generators (SSR); the Medical Centre is never in an AUFLS block.</li>
    <li>Names: 52 buildings from OpenStreetMap; post office and bank, a stationery shop, a library and a canopy from OpenStreetMap points and tags; 11 have no public name and are labelled by location.</li>
    <li>Validation: replaying Rajasthan 2023 and Khavda 2026 with the campus included reproduces the recorded nadirs within 0.003 Hz and AUFLS stage 1 operating.</li>
    <li>Rooftop solar: 500 kW on the eight buildings named in RVCE's BESCOM SRTPV commissioning report, shared by roof area.</li>
    <li>Photoreal view: Google Photorealistic 3D Tiles through Cesium ion. Model view ground: Esri World Imagery (Maxar, Earthstar Geographics).</li>
    <li>Sun position: NOAA Global Monitoring Laboratory equations; streetlights switch at civil twilight.</li>
  </ul>

  <h2>Assumptions</h2>
  <ul>
    <li>Floor counts not tagged in OpenStreetMap use a default per building type; floors are 3.5 m. Building use is read from the name.</li>
    <li>The OpenStreetMap outline covers the whole RV educational campus (about 49 acres); RVCE's own documents give 16.85 acres. Each building records its institution.</li>
    <li>Equipment counts without a public figure (fans per 10 m², ACs, geysers, pumps, server ratings) are declared and marked "declared" in each building card. Demand uses the April 2024 average; time of day changes lighting only.</li>
    <li>RVCE has one 11 kV connection, modelled as one feeder on AUFLS stage 1 (assumption); a stage-1 trip disconnects the whole campus except the protected Medical Centre. For frequency, the stage still delivers the scheme&rsquo;s 5 % share (nationally spread over many feeders). RVCE counts as one customer and enrols its ACs and geysers; essential equipment is never a candidate.</li>
    <li>The 500 households are simulated and placed on the nearest real footprints.</li>
    <li>The option "campus on the AUFLS stage-1 feeder" is an assumption for the demonstration.</li>
    <li>In the model view, trees are placed where the satellite image is green; streetlights are drawn every 25 m along campus roads (spacing illustrative).</li>
    <li>Single-area frequency; no voltage or power-flow constraints. No field trial.</li>
  </ul>
  <p><a href="evidence.html">Evidence register</a> · <a href="appliances.html">Appliance requests</a> · <a href="reviewer.html">Reviewer</a> · <a href="street.html">Original street view</a></p>
  </div>`;
}
