// The rental's scorecard: each year's rent beside its costs (the cash bills stacked, depreciation hatched on top since
// no money left for it), what was taxed above the pair, and under them the depreciation taken so far, which a sale
// taxes back.
const RENT_PARTS = [
  ["interest", "Mortgage interest", "--h-federal"], ["propertyTax", "Property tax", "--h-fica"],
  ["insurance", "Insurance", "--h-standard"], ["repairs", "Repairs", "--h-interest"], ["depreciation", "Depreciation", "--h-depreciation"],
];

// the chart under a key of its colours
function makeRental(host, { big = false } = {}) {
  const box = h("div", { class: "ix-chartbox" });
  host.replaceChildren(h("div", { class: "ix-rkey" }, h("span", {}, h("i", { style: "--c: var(--h-rent)" }), "Rent"),
    RENT_PARTS.map(([, label, color]) => h("span", {}, h("i", { style: label === "Depreciation"
      ? `--c: repeating-linear-gradient(45deg, var(${color}) 0 3px, rgba(255,255,255,.7) 3px 5px)` : `--c: var(${color})` }), label))), box);
  return { destroy: mount(box, (b, w, hh) => drawRental(b, w, hh, { big })) };
}

function drawRental(box, W, H, { big = false } = {}) {
  const rows = ixRental(IX_DATA.rental), n = rows.length;
  const left = 46, right = 12, top = 26, stripH = Math.max(70, H * 0.27), gapMid = 34, bottom = 22;
  const mainH = H - top - stripH - gapMid - bottom;
  const max = Math.max(...rows.map(r => Math.max(r.rent, r.costs))) * 1.08;
  const slot = (W - left - right) / n, bw = Math.min(big ? 52 : 34, slot * 0.3);
  const y = v => top + mainH - (v / max) * mainH;
  const svg = s("svg", { class: "ix-svg ix-rental", width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Rent against costs for ${IX_DATA.rental.name}, ${rows[0].year} to ${rows.at(-1).year}` });
  const defs = s("defs", {}, s("pattern", { id: "ix-hatch", width: 6, height: 6, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" },
    s("rect", { width: 6, height: 6, style: "fill: var(--h-depreciation)" }), s("line", { x1: 0, y1: 0, x2: 0, y2: 6, class: "hatch" })));
  svg.append(defs);
  for (const v of [0, 10000, 20000, 30000]) if (v < max) {
    svg.append(s("line", { class: "gridl", x1: left, x2: W - right, y1: y(v), y2: y(v) }),
      s("text", { class: "axis", x: left - 6, y: y(v) + 4, "text-anchor": "end" }, usdK(v)));
  }
  const tipFor = (el, title, ...lines) => {
    el.addEventListener("pointermove", e => showTip(e, title, ...lines));
    el.addEventListener("pointerleave", hideTip);
  };
  rows.forEach((r, i) => {
    const cx = left + slot * i + slot / 2, xr = cx - bw - 3, xc = cx + 3;
    const g = s("g", { class: "rgroup", style: `--i: ${i}` });
    const rent = s("rect", { class: "rent", x: xr, y: y(r.rent), width: bw, height: y(0) - y(r.rent), rx: 5 });
    tipFor(rent, `${r.year} rent`, h("span", { class: "big" }, usd(r.rent)), r.year === 2022 ? "Rented from July: half a year" : "Twelve months");
    g.append(rent, s("rect", { class: "shine", x: xr + 2, y: y(r.rent) + 1, width: bw - 4, height: 10, rx: 4 }));
    let base = 0;
    for (const [key, label, color] of RENT_PARTS) {
      const v = r[key], seg = s("rect", { class: "cost", x: xc, y: y(base + v), width: bw, height: Math.max(0, y(base) - y(base + v)),
        style: key === "depreciation" ? "fill: url(#ix-hatch)" : `fill: var(${color})` });
      tipFor(seg, `${r.year} ${label.toLowerCase()}`, h("span", { class: "big" }, usd(v)),
        key === "depreciation" ? "A deduction with no money spent: the building's wear" : `${pct(v / r.costs)} of the year's costs`);
      g.append(seg);
      base += v;
    }
    const taxed = s("text", { class: "net " + (r.taxed >= 0 ? "pos" : "neg"), x: cx, y: Math.min(y(r.rent), y(r.costs)) - 8, "text-anchor": "middle" },
      `${r.taxed >= 0 ? "+" : ""}${usdK(r.taxed)} taxed`);
    tipFor(taxed, `${r.year}: what was taxed`, h("span", { class: "big" }, usd(r.taxed)),
      `Cash kept: ${usd(r.kept)} (rent less the bills)`, "Depreciation is why less was taxed than was kept");
    g.append(taxed, s("text", { class: "axis yr", x: cx, y: top + mainH + 16, "text-anchor": "middle" }, String(r.year)));
    svg.append(g);
  });
  // the strip: depreciation taken so far, climbing
  const sy0 = H - bottom, sy1 = H - bottom - stripH + 18, amax = rows.at(-1).accumulated * 1.1;
  const sx = i => left + slot * i + slot / 2, sy = v => sy0 - (v / amax) * (sy0 - sy1);
  const pts = rows.map((r, i) => [sx(i), sy(r.accumulated)]);
  svg.append(s("text", { class: "ptitle", x: left, y: sy1 - 8 }, "Depreciation taken so far"),
    s("path", { class: "acc-area", d: `M${pts[0][0]},${sy0} ` + pts.map(p => `L${p[0]},${p[1]}`).join(" ") + ` L${pts.at(-1)[0]},${sy0} Z` }),
    s("path", { class: "acc-line", d: "M" + pts.map(p => p.join(",")).join(" L") }));
  rows.forEach((r, i) => {
    const dot = s("circle", { class: "acc-dot", cx: pts[i][0], cy: pts[i][1], r: big ? 5 : 4 });
    tipFor(dot, `Depreciation through ${r.year}`, h("span", { class: "big" }, usd(r.accumulated)),
      "Taxed back, up to 25%, when the duplex is sold");
    svg.append(dot, s("text", { class: "acc-val", x: pts[i][0], y: pts[i][1] - 9, "text-anchor": "middle" }, usdK(r.accumulated)));
  });
  box.replaceChildren(svg);
}
