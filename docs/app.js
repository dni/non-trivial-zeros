"use strict";

const SERIES = ["var(--series-1)", "var(--series-2)", "var(--series-3)", "var(--series-4)", "var(--series-5)"];
const SVGNS = "http://www.w3.org/2000/svg";
const tooltip = document.getElementById("tooltip");

const el = (tag, attrs = {}, parent) => {
  const e = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (parent) parent.appendChild(e);
  return e;
};

function niceTicks(lo, hi, count = 5) {
  const span = hi - lo || 1;
  const step0 = span / count;
  const mag = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => span / s <= count) || 10 * mag;
  const ticks = [];
  for (let t = Math.ceil(lo / step) * step; t <= hi + step * 1e-9; t += step) ticks.push(+t.toFixed(10));
  return ticks;
}

function extent(vals, pad = 0) {
  let lo = Math.min(...vals), hi = Math.max(...vals);
  const p = (hi - lo || 1) * pad;
  return [lo - p, hi + p];
}

/* Line / dot chart with crosshair tooltip, legend and a table view. */
function chart(host, opts) {
  const { series, x, y } = opts;
  const all = series.flatMap((s) => s.points);
  if (!all.length) { host.innerHTML = '<div class="empty">No data yet: run the experiment and build_site.py.</div>'; return; }
  const xd = x.domain || extent(all.map((p) => p[0]));
  const yd = y.domain || extent(all.map((p) => p[1]), 0.06);
  const xt = niceTicks(...xd, 6), yt = niceTicks(...yd, 5);
  const ydom = [Math.min(yd[0], yt[0]), Math.max(yd[1], yt[yt.length - 1])];

  host.innerHTML = "";
  if (series.length > 1) {
    const lg = document.createElement("div");
    lg.className = "legend";
    series.forEach((s, i) => {
      const sp = document.createElement("span");
      sp.style.setProperty("--c", s.color || SERIES[i]);
      sp.textContent = s.name;
      lg.appendChild(sp);
    });
    host.appendChild(lg);
  }

  const draw = () => {
    host.querySelector("svg")?.remove();
    const W = Math.max(280, host.clientWidth), H = opts.height || Math.round(Math.min(340, Math.max(220, W * 0.45)));
    const m = { l: 52, r: opts.right || 14, t: 10, b: 42 };
    const sx = (v) => m.l + ((v - xd[0]) / (xd[1] - xd[0])) * (W - m.l - m.r);
    const sy = (v) => H - m.b - ((v - ydom[0]) / (ydom[1] - ydom[0])) * (H - m.t - m.b);
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": opts.label || "" });
    host.insertBefore(svg, host.querySelector("details"));

    const ax = el("g", { class: "axis" }, svg);
    yt.forEach((t) => {
      el("line", { class: "gridline", x1: m.l, x2: W - m.r, y1: sy(t), y2: sy(t) }, ax);
      el("text", { x: m.l - 8, y: sy(t) + 4, "text-anchor": "end" }, ax).textContent = (y.tick || String)(t);
    });
    xt.filter((t) => t >= xd[0] && t <= xd[1]).forEach((t) => {
      el("text", { x: sx(t), y: H - m.b + 16, "text-anchor": "middle" }, ax).textContent = (x.tick || String)(t);
    });
    el("line", { class: "baseline", x1: m.l, x2: W - m.r, y1: H - m.b, y2: H - m.b }, ax);
    el("text", { class: "axis-title", x: m.l + (W - m.l - m.r) / 2, y: H - 6, "text-anchor": "middle" }, ax).textContent = x.label;
    el("text", { class: "axis-title", transform: `translate(13 ${m.t + (H - m.t - m.b) / 2}) rotate(-90)`, "text-anchor": "middle" }, ax).textContent = y.label;
    if (opts.vline != null) el("line", { class: "vline", x1: sx(opts.vline), x2: sx(opts.vline), y1: m.t, y2: H - m.b }, svg);

    series.forEach((s, i) => {
      const c = s.color || SERIES[i];
      if (s.line !== false) {
        let d = "";
        s.points.forEach((p, j) => {
          const X = sx(p[0]), Y = sy(p[1]);
          if (j === 0) d += `M${X},${Y}`;
          else d += s.step ? `H${X}V${Y}` : `L${X},${Y}`;
        });
        el("path", { d, fill: "none", stroke: c, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }, svg);
      }
      if (s.dots) s.points.forEach((p) => el("circle", { cx: sx(p[0]), cy: sy(p[1]), r: s.r || 3, fill: s.hollow?.(p) ? "var(--surface-1)" : c, stroke: s.hollow?.(p) ? c : "var(--surface-1)", "stroke-width": s.hollow?.(p) ? 2 : 1 }, svg));
      if (s.endLabel) { const p = s.points[s.points.length - 1]; el("text", { class: "endlbl", x: sx(p[0]) + 6, y: sy(p[1]) + 4 }, svg).textContent = s.endLabel; }
    });

    // hover layer
    const hover = el("g", { visibility: "hidden" }, svg);
    const cross = el("line", { class: "cross", y1: m.t, y2: H - m.b }, hover);
    const marks = series.map((s, i) => el("circle", { r: 5, fill: s.color || SERIES[i], stroke: "var(--surface-1)", "stroke-width": 2 }, hover));
    const hit = el("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: "transparent" }, svg);
    const move = (ev) => {
      const r = svg.getBoundingClientRect();
      const px = ((ev.clientX - r.left) / r.width) * W;
      let best = null;
      series.forEach((s) => s.points.forEach((p) => {
        const dx = Math.abs(sx(p[0]) - px);
        if (!best || dx < best.dx) best = { dx, xv: p[0] };
      }));
      if (!best) return;
      const rows = [];
      series.forEach((s, i) => {
        const p = s.points.find((q) => q[0] === best.xv);
        marks[i].setAttribute("visibility", p ? "visible" : "hidden");
        if (p) { marks[i].setAttribute("cx", sx(p[0])); marks[i].setAttribute("cy", sy(p[1])); rows.push({ s, p, c: s.color || SERIES[i] }); }
      });
      cross.setAttribute("x1", sx(best.xv)); cross.setAttribute("x2", sx(best.xv));
      hover.setAttribute("visibility", "visible");
      tooltip.innerHTML = `<div class="k">${x.label}: ${(x.fmt || String)(best.xv)}</div>` +
        rows.map(({ s, p, c }) => `<div><i style="background:${c}"></i>${series.length > 1 ? s.name + ": " : ""}${(y.fmt || String)(p[1], p)}</div>`).join("");
      tooltip.hidden = false;
      const tw = tooltip.offsetWidth;
      tooltip.style.left = Math.min(ev.clientX + 14, window.innerWidth - tw - 8) + "px";
      tooltip.style.top = ev.clientY + 14 + "px";
    };
    hit.addEventListener("pointermove", move);
    hit.addEventListener("pointerleave", () => { hover.setAttribute("visibility", "hidden"); tooltip.hidden = true; });
  };

  // table view
  const det = document.createElement("details");
  const xs = [...new Set(all.map((p) => p[0]))].sort((a, b) => a - b);
  det.innerHTML = `<summary>Table view</summary><table><thead><tr><th>${x.label}</th>${series.map((s) => `<th>${s.name}</th>`).join("")}</tr></thead><tbody>${
    xs.map((xv) => `<tr><td>${(x.fmt || String)(xv)}</td>${series.map((s) => { const p = s.points.find((q) => q[0] === xv); return `<td>${p ? (y.fmt || String)(p[1], p) : ""}</td>`; }).join("")}</tr>`).join("")
  }</tbody></table>`;
  host.appendChild(det);

  draw();
  let w = host.clientWidth;
  new ResizeObserver(() => { if (host.clientWidth !== w) { w = host.clientWidth; draw(); } }).observe(host);
}

const digitsOf = (diff, cap) => {
  const d = Number(diff);
  return d === 0 ? cap : Math.max(0, Math.min(cap, -Math.log10(d)));
};
const fmt = (v, k = 3) => (Math.abs(v) >= 1e4 || (Math.abs(v) < 1e-3 && v !== 0) ? v.toExponential(2) : (+v.toFixed(k)).toString());
const leadingGood = (zeros, tol) => { const i = zeros.findIndex((z) => Number(z.diff) > tol); return i < 0 ? zeros.length : i; };

function tiles(weil) {
  const host = document.getElementById("tiles");
  const r = weil.find((w) => w.x === 13) || weil[0];
  if (!r) { host.innerHTML = '<div class="empty">No results yet.</div>'; return; }
  const items = [
    [r.prime_powers.length, `prime powers in (all k ≤ ${r.x}: ${r.prime_powers.join(", ")})`],
    [leadingGood(r.zeros, 1e-6), "consecutive zeros out, each within 10⁻⁶"],
    [Math.floor(digitsOf(r.zeros[0].diff, r.reference_dps)) + (Number(r.zeros[0].diff) === 0 ? "+" : ""), "correct digits of γ₁ = 14.1347…"],
    [`${2 * r.N + 1}²`, "matrix size; no zeta zeros used as input"],
  ];
  host.innerHTML = items.map(([n, l]) => `<div class="tile"><div class="num">${n}</div><div class="lbl">${l}</div></div>`).join("");
}

function zerosTable(weil) {
  const picker = document.getElementById("cutoff-picker");
  const table = document.getElementById("zeros-table");
  const render = (r) => {
    picker.querySelectorAll("button").forEach((b) => b.setAttribute("aria-checked", String(+b.dataset.x === r.x)));
    document.getElementById("primes-used").textContent = r.prime_powers.join(", ");
    const rows = r.zeros.filter((z) => Number(z.diff) < 1);
    table.innerHTML = `<thead><tr><th>n</th><th>from primes ≤ ${r.x} only (λ² = ${r.x})</th><th>|error|</th></tr></thead><tbody>${rows.map((z) => {
      let k = 0;
      while (k < z.approx.length && z.approx[k] === z.exact[k]) k++;
      return `<tr><td class="n">${z.n}</td><td><mark>${z.approx.slice(0, k)}</mark><span class="miss">${z.approx.slice(k, k + 12)}</span></td><td class="d">${Number(z.diff) === 0 ? "< 1e-" + r.reference_dps : Number(z.diff).toExponential(1)}</td></tr>`;
    }).join("")}</tbody>`;
  };
  picker.innerHTML = weil.map((r) => `<button role="radio" data-x="${r.x}">λ² = ${r.x}</button>`).join("");
  picker.addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) render(weil.find((r) => r.x === +b.dataset.x)); });
  if (weil.length) render(weil.find((w) => w.x === 13) || weil[0]);
}

function potential(p) {
  if (!p) { chart(document.getElementById("chart-potential"), { series: [] }); chart(document.getElementById("chart-heldout"), { series: [] }); return; }
  chart(document.getElementById("chart-potential"), {
    label: "Potential V(x): smooth and fitted",
    series: [
      { name: "smooth (from zero counting)", points: p.x.map((xv, i) => [xv, p.v_smooth[i]]) },
      { name: `fitted to ${p.n_fit} zeros`, points: p.x.map((xv, i) => [xv, p.v_fit[i]]) },
    ],
    x: { label: "x", fmt: (v) => v.toFixed(2) }, y: { label: "V(x)", fmt: (v) => v.toFixed(1) },
  });
  const n = p.err_fit.map((_, i) => i + 1);
  chart(document.getElementById("chart-heldout"), {
    label: "Errors of fitted operator vs counting formula",
    series: [
      { name: "counting formula N(T)", line: false, dots: true, r: 2.5, points: n.map((k) => [k, p.err_counting[k - 1]]) },
      { name: "fitted operator", line: false, dots: true, r: 2.5, points: n.map((k) => [k, p.err_fit[k - 1]]) },
    ],
    vline: p.n_fit + 0.5,
    x: { label: "zero index n" }, y: { label: "error / mean gap", fmt: (v) => v.toFixed(3) },
  });
  const r = p.rms_heldout;
  document.getElementById("potential-verdict").innerHTML =
    `<strong>Verdict:</strong> on the held-out zeros the fitted operator is off by ${r.fitted_operator.toFixed(2)} mean gaps (rms), ` +
    `<em>worse</em> than the plain counting formula (${r.counting.toFixed(2)}). An operator with the right eigenvalues always exists; ` +
    `fitting one just memorises them. The hard part is an operator defined without knowing the zeros.`;
}

function digits(weil) {
  if (!weil.length) { chart(document.getElementById("chart-digits"), { series: [] }); return; }
  document.getElementById("digits-sub").textContent =
    `Matrix size ${2 * weil[0].N + 1}, ${weil[0].dps}-digit arithmetic. λ² = 13 and 14 use the same primes; the longer interval [1/λ, λ] alone adds ~5 digits. Capped at ${weil[0].reference_dps} digits (reference precision).`;
  chart(document.getElementById("chart-digits"), {
    label: "Correct digits per zero for each prime cutoff",
    series: weil.map((r) => ({
      name: `λ² = ${r.x} (${r.prime_powers.length} prime powers)`,
      dots: true, r: 2.5,
      points: r.zeros.filter((z) => Number(z.diff) < 1).map((z) => [z.n, digitsOf(z.diff, r.reference_dps), z]),
    })),
    x: { label: "zero index n" },
    y: { label: "correct digits", fmt: (v, p) => `${v.toFixed(1)} digits (|err| ${Number(p[2].diff).toExponential(1)})` },
  });
}

function validation(v) {
  const host = document.getElementById("chart-validation");
  if (!v) { chart(host, { series: [] }); return; }
  const pts = v.rows.map((r) => [1 / r.T, r.offset * 1e3, r]);
  const xmax = Math.max(...pts.map((p) => p[0]));
  chart(host, {
    label: "Prime side minus zero side against inverse zero cutoff",
    series: [
      { name: "mean entry difference", line: false, dots: true, r: 4, points: pts },
      { name: `fit ${v.c.toFixed(3)}/T + c₀`, points: [[0, v.offset_at_infinity * 1e3], [xmax, (v.c * xmax + v.offset_at_infinity) * 1e3]] },
    ],
    x: { label: "1 / T  (T = height of the last zero used)", domain: [0, xmax * 1.05], fmt: (v) => `1/T = ${v.toFixed(5)}`, tick: (t) => t.toFixed(3) },
    y: { label: "difference × 10⁻³", domain: [0, Math.max(...pts.map((p) => p[1])) * 1.1], fmt: (y, p) => p[2] ? `${(y / 1e3).toExponential(2)} using ${p[2].n_zeros} zeros (spread ${p[2].spread.toExponential(1)})` : `${(y / 1e3).toExponential(2)}` },
  });
  document.getElementById("validation-verdict").innerHTML =
    `Entries are up to ${v.max_entry.toFixed(2)} in size. With finitely many zeros the two sides differ by a constant that shrinks like 1/T, and that constant is the same for every entry to within ${Math.max(...v.rows.map((r) => r.spread)).toExponential(0)}. ` +
    `Extrapolated to T → ∞ the difference is ${v.offset_at_infinity.toExponential(1)}: the prime-side matrix and the zeros agree.`;
}

function sweep(rows, scaled, ns) {
  const ids = ["chart-nseries", "chart-mu", "chart-gap"];
  if (!rows.length || !ns.length) { ids.forEach((id) => chart(document.getElementById(id), { series: [] })); return; }
  const pow = (v) => `μ₁ = 10^${v.toFixed(2)}`;
  chart(document.getElementById("chart-nseries"), {
    label: "log10 of the smallest eigenvalue against truncation N, one line per prime cutoff",
    right: 56,
    series: ns.map((s) => ({ name: `λ² = ${s.x}`, endLabel: `λ² = ${s.x}`, dots: true, r: 3, points: s.points })),
    x: { label: "truncation N  (matrix size 2N+1)" }, y: { label: "log₁₀ μ₁", fmt: pow },
  });
  const conv = ns.map((s) => [s.x, s.last, s]);
  // least-squares line through the levelled-off values: log10 mu = a + b x
  const fitPts = conv.filter((p) => p[2].converged);
  let fit = null;
  if (fitPts.length >= 3) {
    const n = fitPts.length, mx = fitPts.reduce((t, p) => t + p[0], 0) / n, my = fitPts.reduce((t, p) => t + p[1], 0) / n;
    const b = fitPts.reduce((t, p) => t + (p[0] - mx) * (p[1] - my), 0) / fitPts.reduce((t, p) => t + (p[0] - mx) ** 2, 0);
    fit = { a: my - b * mx, b, resid: Math.max(...fitPts.map((p) => Math.abs(p[1] - (my - b * mx) - b * p[0]))) };
  }
  const xs = conv.map((p) => p[0]);
  chart(document.getElementById("chart-mu"), {
    label: "log10 of the smallest eigenvalue against prime cutoff, at fixed, growing and converged truncation",
    series: [
      { name: `fixed N = ${rows[0].N}`, dots: true, r: 2, points: rows.map((r) => [r.x, Math.log10(r.mu1)]) },
      { name: "N = 16 ln x", dots: true, r: 2, points: scaled.map((r) => [r.x, Math.log10(r.mu1), r]) },
      { name: "N → ∞ (hollow: still falling, upper bound)", line: false, dots: true, r: 5, hollow: (p) => !p[2].converged, points: conv },
      ...(fit ? [{ name: `fit ${fit.a.toFixed(1)} − ${(-fit.b).toFixed(2)} λ²`, points: [Math.min(...xs), Math.max(...xs)].map((v) => [v, fit.a + fit.b * v]) }] : []),
    ],
    x: { label: "prime cutoff x = λ²", fmt: (v) => v.toFixed(1) },
    y: { label: "log₁₀ μ₁", fmt: (v, p) => pow(v) + (p[2]?.points ? ` at N = ${p[2].points[p[2].points.length - 1][0]}${p[2].converged ? "" : ", still falling"}` : p[2]?.N ? ` at N = ${p[2].N}` : "") },
  });
  chart(document.getElementById("chart-gap"), {
    label: "log10 ratio of second to first eigenvalue",
    series: [{ name: "log₁₀(μ₂/μ₁)", dots: true, r: 2.5, points: scaled.map((r) => [r.x, Math.log10(r.mu2 / r.mu1), r]) }],
    x: { label: "prime cutoff x = λ²", fmt: (v) => v.toFixed(0) }, y: { label: "log₁₀(μ₂/μ₁)", fmt: (v, p) => `μ₂/μ₁ = 10^${v.toFixed(2)} (N = ${p[2].N})` },
  });
  const done = ns.filter((s) => s.converged), open = ns.filter((s) => !s.converged);
  const minGap = Math.min(...scaled.filter((r) => r.x >= 2.5).map((r) => Math.log10(r.mu2 / r.mu1)));
  const asym = Math.max(...ns.map((s) => s.max_asym1), ...scaled.map((r) => r.asym1));
  const lastN = (s) => s.points[s.points.length - 1][0];
  document.getElementById("sweep-verdict").innerHTML =
    `<strong>What the numbers show.</strong> ` +
    `(1) Truncation matters more than anything else: at fixed λ, μ₁ keeps falling as N grows until it levels off, and the N it needs grows quickly with λ. ` +
    (done.length ? `Levelled off: ${done.map((s) => `λ² = ${s.x} at 10<sup>${s.last.toFixed(1)}</sup>`).join(", ")}. ` : "") +
    (open.length ? `Still falling at the largest N computed: ${open.map((s) => `λ² = ${s.x} (below 10<sup>${s.last.toFixed(0)}</sup> at N = ${lastN(s)})`).join(", ")}. ` : "") +
    `Both sweeps therefore overstate μ<sub>λ</sub> badly at large λ, and a decay law fitted to them describes the truncation, not λ. ` +
    `(2) The converged values fall steeply, consistent with μ<sub>λ</sub> → 0, the condition that implies RH (Cor. 3.8). ` +
    (fit ? `They lie on a straight line in λ²: log₁₀ μ<sub>λ</sub> ≈ ${fit.a.toFixed(1)} − ${(-fit.b).toFixed(2)} λ², i.e. μ<sub>λ</sub> ≈ e<sup>−${(-fit.b * Math.LN10).toFixed(1)} λ²</sup>, within ${fit.resid.toFixed(2)} decades at all ${fitPts.length} levelled-off points. ` +
      `That is an empirical rate from ${fitPts.length} points, not a proof that μ<sub>λ</sub> → 0, and the plateaus still creep down slowly with N. ` : "") +
    `(3) The bottom eigenvalue is simple wherever it was checked (μ₂ ≥ 10<sup>${minGap.toFixed(1)}</sup> μ₁ for x ≥ 2.5, N = 16 ln x) and its eigenvector is even to ${asym.toExponential(0)}: the paper's unproved step 1, holding numerically. ` +
    `A level crossing seen at fixed N = ${rows[0].N} near x ≈ 28 disappears once N grows with λ.`;
}

/* Critical strip (top) and Hardy Z(t) (bottom), sharing the t axis. */
function criticalLine(crit, weil) {
  const host = document.getElementById("chart-critical");
  const run = weil.find((w) => w.x === 14) || weil[weil.length - 1];
  if (!crit || !run) { host.innerHTML = '<div class="empty">No data yet.</div>'; return; }
  const tmax = crit.t[crit.t.length - 1];
  const bins = [[30, "var(--acc-3)", "≥ 30 digits"], [10, "var(--acc-2)", "10–30 digits"], [0, "var(--acc-1)", "< 10 digits"]];
  const rec = run.zeros.filter((z) => Number(z.diff) < 0.5 && Number(z.approx) <= tmax).map((z) => {
    const d = digitsOf(z.diff, run.reference_dps);
    return { n: z.n, t: Number(z.approx), d, diff: Number(z.diff), approx: z.approx, c: bins.find((b) => d >= b[0])[1] };
  });
  document.getElementById("critical-legend").innerHTML =
    `<span class="tick" style="--c:var(--text-muted)">true zero</span>` +
    bins.map(([, c, l]) => `<span class="ring" style="--c:${c}">recovered, ${l}</span>`).join("");

  const draw = () => {
    host.innerHTML = "";
    const W = Math.max(300, host.clientWidth);
    const m = { l: 52, r: 14, t: 8, b: 40 }, hS = 70, gap = 18, hZ = Math.round(Math.min(240, Math.max(150, W * 0.28)));
    const H = m.t + hS + gap + hZ + m.b;
    const sx = (t) => m.l + (t / tmax) * (W - m.l - m.r);
    const zAbs = Math.max(...crit.z.map(Math.abs));
    const zTop = m.t + hS + gap;
    const sz = (v) => zTop + hZ / 2 - (v / zAbs) * (hZ / 2 - 4);
    const sre = (re) => m.t + hS - re * hS;  // Re(s) in [0, 1] mapped onto the strip panel
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Zeta zeros on the critical line and Hardy Z function" });
    host.appendChild(svg);
    const ax = el("g", { class: "axis" }, svg);

    // strip panel
    el("rect", { class: "strip", x: m.l, y: sre(1), width: W - m.l - m.r, height: hS }, svg);
    el("line", { class: "crit", x1: m.l, x2: W - m.r, y1: sre(0.5), y2: sre(0.5) }, svg);
    [[0, "0"], [0.5, "½"], [1, "1"]].forEach(([v, l]) => (el("text", { x: m.l - 8, y: sre(v) + 4, "text-anchor": "end" }, ax).textContent = l));
    el("text", { class: "axis-title", transform: `translate(13 ${m.t + hS / 2}) rotate(-90)`, "text-anchor": "middle" }, ax).textContent = "Re(s)";

    // Z(t) panel
    niceTicks(-zAbs, zAbs, 4).forEach((v) => {
      el("line", { class: "gridline", x1: m.l, x2: W - m.r, y1: sz(v), y2: sz(v) }, ax);
      el("text", { x: m.l - 8, y: sz(v) + 4, "text-anchor": "end" }, ax).textContent = v;
    });
    el("line", { class: "baseline", x1: m.l, x2: W - m.r, y1: sz(0), y2: sz(0) }, ax);
    el("text", { class: "axis-title", transform: `translate(13 ${zTop + hZ / 2}) rotate(-90)`, "text-anchor": "middle" }, ax).textContent = "Z(t)";
    let d = "";
    crit.t.forEach((t, i) => (d += `${i ? "L" : "M"}${sx(t).toFixed(1)},${sz(crit.z[i]).toFixed(1)}`));
    el("path", { d, fill: "none", stroke: "var(--series-1)", "stroke-width": 1.5, "stroke-linejoin": "round" }, svg);

    // true zeros: ticks through both panels; recovered zeros: rings on the line and on the axis
    crit.zeros.forEach((g) => {
      el("line", { class: "zline", x1: sx(g), x2: sx(g), y1: sre(0.5) - 9, y2: sre(0.5) + 9 }, svg);
      el("line", { class: "zline", x1: sx(g), x2: sx(g), y1: sz(0) - 5, y2: sz(0) + 5 }, svg);
    });
    rec.forEach((r) => [sre(0.5), sz(0)].forEach((cy) =>
      el("circle", { cx: sx(r.t), cy, r: 4.5, fill: "none", stroke: r.c, "stroke-width": 2 }, svg)));

    niceTicks(0, tmax, 7).forEach((t) => (el("text", { x: sx(t), y: H - m.b + 16, "text-anchor": "middle" }, ax).textContent = t));
    el("text", { class: "axis-title", x: m.l + (W - m.l - m.r) / 2, y: H - 6, "text-anchor": "middle" }, ax).textContent = "t = Im(s)";

    // hover: nearest true zero
    const hover = el("line", { class: "cross", y1: m.t, y2: H - m.b, visibility: "hidden" }, svg);
    const hit = el("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: "transparent" }, svg);
    hit.addEventListener("pointermove", (ev) => {
      const b = svg.getBoundingClientRect();
      const t = (((ev.clientX - b.left) / b.width) * W - m.l) / (W - m.l - m.r) * tmax;
      let k = 0;
      crit.zeros.forEach((g, i) => { if (Math.abs(g - t) < Math.abs(crit.zeros[k] - t)) k = i; });
      const g = crit.zeros[k], r = rec.find((q) => q.n === k + 1);
      hover.setAttribute("x1", sx(g)); hover.setAttribute("x2", sx(g)); hover.setAttribute("visibility", "visible");
      tooltip.innerHTML = `<div class="k">zero #${k + 1}: s = ½ + ${g.toFixed(6)}i</div>` +
        (r ? `<div><i style="background:${r.c}"></i>recovered ${r.approx.slice(0, 18)}…</div><div class="k">${r.d.toFixed(1)} correct digits (|err| ${r.diff.toExponential(1)})</div>`
           : `<div class="k">not recovered at this λ, N</div>`);
      tooltip.hidden = false;
      tooltip.style.left = Math.min(ev.clientX + 14, window.innerWidth - tooltip.offsetWidth - 8) + "px";
      tooltip.style.top = ev.clientY + 14 + "px";
    });
    hit.addEventListener("pointerleave", () => { hover.setAttribute("visibility", "hidden"); tooltip.hidden = true; });

    const det = document.createElement("details");
    det.innerHTML = `<summary>Table view</summary><table><thead><tr><th>n</th><th>true γₙ</th><th>recovered</th><th>correct digits</th></tr></thead><tbody>${
      crit.zeros.map((g, i) => { const r = rec.find((q) => q.n === i + 1); return `<tr><td>${i + 1}</td><td>${g.toFixed(6)}</td><td>${r ? r.approx.slice(0, 14) : "–"}</td><td>${r ? r.d.toFixed(1) : "–"}</td></tr>`; }).join("")
    }</tbody></table>`;
    host.appendChild(det);
  };
  draw();
  let w = host.clientWidth;
  new ResizeObserver(() => { if (host.clientWidth !== w) { w = host.clientWidth; draw(); } }).observe(host);
}

fetch("data.json").then((r) => r.json()).then((data) => {
  document.getElementById("generated").textContent = data.generated;
  tiles(data.weil);
  potential(data.potential);
  criticalLine(data.critical, data.weil);
  digits(data.weil);
  zerosTable(data.weil);
  validation(data.validation);
  sweep(data.sweep, data.sweep_scaled || [], data.n_series || []);
}).catch((e) => {
  document.querySelector(".lede").insertAdjacentHTML("afterend", `<p class="note">Could not load data.json (${e.message}).</p>`);
});
