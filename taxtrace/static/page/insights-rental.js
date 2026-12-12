// -- Insights: the rentals' scorecard. Each year's rent beside its costs (the cash bills stacked, depreciation hatched on
// top since no money left for it), what was taxed above the pair, and under them the depreciation taken so far, which a
// sale taxes back. A year still being built is drawn dashed and called projected.
const RENT_PARTS = [
  ["interest", "Mortgage interest", "--h-federal"], ["taxes", "Property tax", "--h-fica"], ["insurance", "Insurance", "--h-standard"],
  ["repairs", "Repairs", "--h-interest"], ["other", "Other", "--h-gross"], ["depreciation", "Depreciation", "--h-depreciation"],
];

function makeRental(host, rental, { big = false } = {}) {
  if (rental.missing) { host.replaceChildren(ixMissing(rental.missing)); return {}; }
  const box = h("div", { class: "ix-chartbox" });
  const used = RENT_PARTS.filter(([key]) => rental.rows.some(r => r[key]));
  host.replaceChildren(h("div", { class: "ix-rkey" }, h("span", {}, h("i", { style: "--c: var(--h-rent)" }), "Rent"),
    used.map(([, label, color]) => h("span", {}, h("i", { style: label === "Depreciation"
      ? `--c: repeating-linear-gradient(45deg, var(${color}) 0 3px, rgba(255,255,255,.7) 3px 5px)` : `--c: var(${color})` }), label))),
  box, ...rental.notes.length ? [html("p", { class: "ix-foot" }, inline(rental.notes.join("; ")))] : []);
  return { destroy: ixMount(box, (b, w, hh) => drawRental(b, w, hh, rental, used, { big })) };
}

function drawRental(box, W, H, rental, parts, { big = false } = {}) {
  const rows = rental.rows, n = rows.length;
  const left = 48, right = 12, top = 26, stripH = Math.max(70, H * 0.27), gapMid = 34, bottom = 22;
  const mainH = H - top - stripH - gapMid - bottom;
  const max = Math.max(...rows.map(r => Math.max(r.rent, r.costs))) * 1.12 || 1;
  const slot = (W - left - right) / n, bw = Math.min(big ? 52 : 34, slot * 0.3);
  const y = v => top + mainH - (v / max) * mainH;
  const svg = sv("svg", { class: "ix-svg ix-rental", width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Rent against costs, ${rows[0].year} to ${rows.at(-1).year}` });
  svg.append(sv("defs", {}, sv("pattern", { id: "ix-hatch", width: 6, height: 6, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" },
    sv("rect", { width: 6, height: 6, style: "fill: var(--h-depreciation)" }), sv("line", { x1: 0, y1: 0, x2: 0, y2: 6, class: "hatch" }))));
  const grid = ixStep(max, 4);
  for (let v = 0; v < max; v += grid) svg.append(sv("line", { class: "gridl", x1: left, x2: W - right, y1: y(v), y2: y(v) }),
    sv("text", { class: "axis", x: left - 6, y: y(v) + 4, "text-anchor": "end" }, ixK(v)));
  rows.forEach((r, i) => {
    const cx = left + slot * i + slot / 2, xr = cx - bw - 3, xc = cx + 3;
    const g = sv("g", { class: "rgroup" + (r.projected ? " proj" : ""), style: `--i: ${i}` });
    const rent = sv("rect", { class: "rent", x: xr, y: y(r.rent), width: bw, height: y(0) - y(r.rent), rx: 5 });
    ixHover(rent, `${r.year} rent`, ixBig(usd(r.rent)), r.properties.join(", "), r.projected ? ixNote("Projected: the year's Schedule E build") : null);
    g.append(rent, sv("rect", { class: "shine", x: xr + 2, y: y(r.rent) + 1, width: bw - 4, height: 10, rx: 4 }));
    let base = 0;
    for (const [key, label, color] of parts) {
      const v = r[key];
      if (!v) continue;
      const seg = sv("rect", { class: "cost", x: xc, y: y(base + v), width: bw, height: Math.max(0, y(base) - y(base + v)),
        style: key === "depreciation" ? "fill: url(#ix-hatch)" : `fill: var(${color})` });
      ixHover(seg, `${r.year} ${label.toLowerCase()}`, ixBig(usd(v)),
        key === "depreciation" ? "A deduction with no money spent: the building's wear" : `${ixPct(v / r.costs)} of the year's costs`);
      g.append(seg);
      base += v;
    }
    const taxed = sv("text", { class: "net " + (r.taxed >= 0 ? "pos" : "neg"), x: cx, y: Math.min(y(r.rent), y(r.costs)) - 8, "text-anchor": "middle" },
      `${r.taxed >= 0 ? "+" : ""}${ixK(r.taxed)} taxed`);
    ixHover(taxed, `${r.year}: what was taxed`, ixBig(usd(r.taxed)), `Cash kept: ${usd(r.kept)} (rent less the bills)`,
      r.depreciation ? "Depreciation is why less was taxed than was kept" : "");
    g.append(taxed, sv("text", { class: "axis yr", x: cx, y: top + mainH + 16, "text-anchor": "middle" }, String(r.year) + (r.projected ? "*" : "")));
    svg.append(g);
  });
  // the strip: depreciation taken so far, climbing
  const sy0 = H - bottom, sy1 = H - bottom - stripH + 18, amax = Math.max(1, rows.at(-1).accumulated) * 1.1;
  const sx = i => left + slot * i + slot / 2, sy = v => sy0 - (v / amax) * (sy0 - sy1);
  const pts = rows.map((r, i) => [sx(i), sy(r.accumulated)]);
  svg.append(sv("text", { class: "ptitle", x: left, y: sy1 - 8 }, "Depreciation taken so far"),
    sv("path", { class: "acc-area", d: `M${pts[0][0]},${sy0} ` + pts.map(p => `L${p[0]},${p[1]}`).join(" ") + ` L${pts.at(-1)[0]},${sy0} Z` }),
    sv("path", { class: "acc-line", d: "M" + pts.map(p => p.join(",")).join(" L") }));
  rows.forEach((r, i) => {
    const dot = sv("circle", { class: "acc-dot", cx: pts[i][0], cy: pts[i][1], r: big ? 5 : 4 });
    ixHover(dot, `Depreciation through ${r.year}`, ixBig(usd(r.accumulated)), "Taxed back, up to 25%, when the property is sold",
      r.accumulated_derived ? ixNote("Added up from the years shown: no depreciation schedule read for this year") : null);
    svg.append(dot, sv("text", { class: "acc-val", x: pts[i][0], y: pts[i][1] - 9, "text-anchor": "middle" }, ixK(r.accumulated)));
  });
  box.replaceChildren(svg);
}
