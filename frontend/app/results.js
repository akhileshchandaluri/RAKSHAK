import { barChart, lineChart } from "./svgcharts.js";

const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
export const POLICY = { ufls: "AUFLS only", adaptive_ufls: "Adaptive AUFLS", rakshak: "Threshold rule", edge: "Local relays", np_mrd: "Rakshak predictive", hybrid: "Rakshak hybrid" };

export function policyColors() {
  return { ufls: css("--faint"), adaptive_ufls: "#9b86b8", rakshak: "#c9a26b", edge: css("--protected"), np_mrd: css("--accent"), hybrid: css("--ok") };
}

export function overall(summary) {
  const out = {};
  for (const p of Object.keys(POLICY)) {
    const rows = summary.E1_means.filter((r) => r.policy === p);
    const mean = (m) => rows.reduce((s, r) => s + r[m], 0) / Math.max(rows.length, 1);
    out[p] = { customers: mean("customers_interrupted"), stages: mean("ufls_stages_tripped"),
               ens: mean("critical_energy_not_served_wh"), deferred: mean("total_unserved_wh") / 1000, nadir: mean("nadir") };
  }
  return out;
}

/** The standard 39-bus grid: how often each method let AUFLS operate, and the lowest frequency. */
function networkTable(net) {
  if (!net || !net.aufls) return "";
  const rows = [["aufls", "AUFLS only"], ["adaptive_ufls", "Adaptive AUFLS"], ["np_mrd_trajectory", "Rakshak predictive"], ["hybrid_trajectory", "Rakshak hybrid"]];
  const body = rows.filter(([k]) => net[k]).map(([k, label]) => { const g = net[k];
    return `<tr><td>${label}</td><td>${g.runs_with_aufls} of ${g.runs}</td><td>${g.min_bus_nadir.toFixed(2)}</td></tr>`; }).join("");
  return `<div class="box wide"><h2>Standard IEEE 39-bus grid</h2><div class="sub">A textbook 39-bus transmission grid with ten generators (simulated in ANDES), ${net.aufls.runs} generator losses per method</div>
    <div style="overflow-x:auto"><table class="data"><thead><tr><th>Method</th><th>Losses where AUFLS operated</th><th>Lowest frequency at any bus (Hz)</th></tr></thead><tbody>${body}</tbody></table></div>
    <p class="muted">After each event, reserves and staged reclosing brought every feeder and appliance back without a second AUFLS trip.</p></div>`;
}

/** One row per method: the averages the paper reports. */
function summaryTable(o) {
  const rakshak = new Set(["np_mrd", "hybrid"]);
  const body = Object.keys(POLICY).map((k) => `<tr${rakshak.has(k) ? ' class="hl"' : ""}><td>${POLICY[k]}</td><td>${o[k].customers.toFixed(1)}</td>
    <td>${o[k].stages.toFixed(2)}</td><td>${o[k].ens.toFixed(2)}</td></tr>`).join("");
  return `<div class="box wide"><h2>Average per event</h2><div class="sub">Every method on the same events: inertia H 2–5 s, 2–5 % of supply lost, 25–100 % of homes taking part</div>
    <div style="overflow-x:auto"><table class="data"><thead><tr><th>Method</th><th>Customers affected</th><th>AUFLS stages</th><th>Critical energy lost (Wh)</th></tr></thead><tbody>${body}</tbody></table></div>
    <p class="muted">A customer is one electricity connection. It counts as affected if its supply was cut or even one of its appliances was paused.</p></div>`;
}

export function renderResults(host, summary, network) {
  if (!summary) { host.innerHTML = `<div class="wrap"><h1>Results</h1><p class="lede">Experiment results are not available yet. Run <code>python -B benchmarks/paper_experiments.py</code>.</p></div>`; return; }
  const o = overall(summary);
  const colors = policyColors();
  const keys = Object.keys(POLICY).map((k) => ({ key: k, label: POLICY[k], color: colors[k] }));
  const runs = summary.E1_means.reduce((s, r) => s + r.n, 0);
  const grid = network?.np_mrd_trajectory && network?.aufls;
  host.innerHTML = `<div class="wrap">
    <h1>Results</h1>
    <p class="lede">${runs.toLocaleString()} simulations of 270 s each in a 500-home area: every method on the same generator
      trips, over grid inertia, event size and the share of homes taking part. The numbers are averages per event.</p>
    <div class="headline">
      <div class="box"><div class="v">${o.np_mrd.customers.toFixed(1)}</div><div class="k">customers affected per event with Rakshak, vs ${o.ufls.customers.toFixed(1)} with AUFLS alone</div></div>
      <div class="box"><div class="v">${o.np_mrd.stages.toFixed(2)}</div><div class="k">AUFLS stages per event with Rakshak, vs ${o.ufls.stages.toFixed(2)}</div></div>
      <div class="box"><div class="v">${o.np_mrd.ens.toFixed(1)} Wh</div><div class="k">critical energy lost with Rakshak, vs ${o.ufls.ens.toFixed(2)} Wh</div></div>
      <div class="box"><div class="v">${grid ? `${network.np_mrd_trajectory.runs_with_aufls} of ${network.np_mrd_trajectory.runs}` : "—"}</div><div class="k">generator losses on the IEEE 39-bus grid where AUFLS operated with Rakshak${grid ? `, vs ${network.aufls.runs_with_aufls} of ${network.aufls.runs}` : ""}</div></div>
    </div>
    <div class="grid2">
      ${summaryTable(o)}
      <div class="box wide"><h2>Customers affected per event</h2><div class="sub">All homes taking part; inertia H and event size on the axis</div><div class="chart" id="r-cust"></div></div>
      <div class="box wide"><h2>Slow and lossy networks</h2><div class="sub">AUFLS stages per event against command delay, with 40 % of commands lost</div><div class="chart" id="r-comm"></div></div>
      ${networkTable(network)}
    </div>
  </div>`;
  const rows = summary.E1_means.filter((r) => r.enrollment === 1);
  const cases = [...new Set(rows.map((r) => `${r.H}|${r.loss}`))].sort((a, b) => b.split("|")[0] - a.split("|")[0] || a.split("|")[1] - b.split("|")[1]);
  barChart(host.querySelector("#r-cust"), { keys, yLabel: "customers",
    groups: cases.map((c) => { const [H, loss] = c.split("|"); return { label: `H ${H} s\n${(loss * 100).toFixed(1)} %`, short: `H${H}\n${(loss * 100).toFixed(1)}%`,
      values: Object.fromEntries(rows.filter((r) => `${r.H}|${r.loss}` === c).map((r) => [r.policy, r.customers_interrupted])) }; }) });
  const e2 = summary.E2_means.filter((r) => r.comm_loss === Math.max(...summary.E2_means.map((x) => x.comm_loss)));
  lineChart(host.querySelector("#r-comm"), { xLabel: "delay (s)", yLabel: "stages", height: 220,
    series: ["np_mrd", "hybrid"].map((p) => ({ label: POLICY[p], color: colors[p],
      points: e2.filter((r) => r.policy === p).map((r) => [r.comm_latency_s, r.ufls_stages_tripped]).sort((a, b) => a[0] - b[0]) })) });
}
