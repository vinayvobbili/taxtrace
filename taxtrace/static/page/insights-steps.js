// -- Insights: the bracket staircase. Each step is a bracket of the year (the IRS's published figures, kept in
// taxtrace/brackets.py), as wide as its dollars and as tall as its rate. The taxable income fills it from the left; the
// line across is the overall rate (line 16 over line 15), and the hatched stretch is the room left before the next rate.
function drawSteps(box, W, H, st, { big = false } = {}) {
  const bands = st.bands.map(b => ({ ...b, to: b.to ?? Infinity }));
  const top = bands.find(b => b.rate === st.top_rate);
  const shownTo = Math.max(st.taxable * 1.35, Number.isFinite(top.to) ? top.to * 1.1 : st.taxable * 1.35, 40000);
  const left = 40, right = 16, padTop = 40, bottom = 34;
  const maxRate = Math.min(0.4, Math.max(...bands.filter(b => b.from < shownTo).map(b => b.rate)) + 0.04);
  const x = v => left + (Math.min(v, shownTo) / shownTo) * (W - left - right), y = r => padTop + (1 - r / maxRate) * (H - padTop - bottom);
  const svg = sv("svg", { class: "ix-svg ix-ladder", width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Taxable income of ${usd(st.taxable)} reaches the ${ixPct(st.top_rate)} bracket` + (st.room ? `; ${usd(st.room)} of room before ${ixPct(st.next_rate)}` : "") });
  svg.append(sv("defs", {}, sv("pattern", { id: "ix-room", width: 7, height: 7, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" },
    sv("line", { x1: 0, y1: 0, x2: 0, y2: 7, class: "roomline" }))));
  for (const r of [0.1, 0.2, 0.3].filter(r => r < maxRate)) svg.append(sv("line", { class: "gridl", x1: left, x2: W - right, y1: y(r), y2: y(r) }),
    sv("text", { class: "axis", x: left - 6, y: y(r) + 4, "text-anchor": "end" }, ixPct(r)));
  bands.filter(b => b.from < shownTo).forEach((b, i) => {
    const x0 = x(b.from), x1 = x(Math.min(b.to, shownTo)), xf = x(b.from + b.filled), yTop = y(b.rate);
    const g = sv("g", { class: "step", style: `--i: ${i}; --c: var(--k-${i})` });
    g.append(sv("rect", { class: "empty", x: x0, y: yTop, width: Math.max(0, x1 - x0 - 2), height: y(0) - yTop, rx: 5 }));
    if (b.filled) g.append(sv("rect", { class: "fill", x: x0, y: yTop, width: Math.max(0, xf - x0 - (b.filled < b.to - b.from ? 0 : 2)), height: y(0) - yTop, rx: 5 }),
      sv("rect", { class: "shine", x: x0 + 2, y: yTop + 1, width: Math.max(0, xf - x0 - 6), height: Math.min(12, (y(0) - yTop) * 0.3), rx: 4 }));
    const partly = b.filled > 0 && b.filled < b.to - b.from, rx = partly ? (x0 + xf) / 2 : (x0 + x1) / 2;
    if (x1 - x0 > 40) g.append(sv("text", { class: "rate", x: rx, y: yTop - 8, "text-anchor": "middle" }, ixPct(b.rate)));
    ixHover(g, `The ${ixPct(b.rate)} bracket`, ixBig(b.filled ? `${usd(b.tax)} tax` : "not reached"),
      `${usd(b.from)} to ${Number.isFinite(b.to) ? usd(b.to) : "and up"}`, b.filled ? `${usd(b.filled)} of the income falls here` : "None of the income reaches it");
    svg.append(g);
  });
  if (st.room) {  // the room left before the next rate
    const rx0 = x(st.taxable), rx1 = x(st.taxable + st.room), ry = y(st.top_rate);
    const room = sv("g", { class: "room" }, sv("rect", { x: rx0, y: ry, width: Math.max(0, rx1 - rx0 - 2), height: y(0) - ry, rx: 4, style: "fill: url(#ix-room)" }),
      rx1 - rx0 > 70 ? [sv("text", { class: "roomlbl", x: (rx0 + rx1) / 2, y: ry + (y(0) - ry) / 2 - (big ? 4 : 0), "text-anchor": "middle" }, `${ixK(st.room)} of room`),
        sv("text", { class: "roomlbl sub", x: (rx0 + rx1) / 2, y: ry + (y(0) - ry) / 2 + 14, "text-anchor": "middle" }, `still at ${ixPct(st.top_rate)}`)] : null);
    ixHover(room, `Room left at ${ixPct(st.top_rate)}`, ixBig(usd(st.room)),
      `Income up to this much more is still taxed at ${ixPct(st.top_rate)}, not ${ixPct(st.next_rate)}`,
      ixNote(`A Roth conversion or a bonus that fits here costs ${Math.round(st.top_rate * 100)}¢ a dollar in federal tax`));
    svg.append(room);
  }
  const mx = x(st.taxable), eff = st.overall;  // the marker at the taxable income, and the overall rate across
  svg.append(sv("line", { class: "marker", x1: mx, x2: mx, y1: padTop - 26, y2: y(0) }),
    sv("text", { class: "mlabel", x: mx, y: padTop - 18, "text-anchor": mx > W * 0.7 ? "end" : "middle", dx: mx > W * 0.7 ? -6 : 0 }, `Taxable income ${usd(st.taxable)}`),
    sv("line", { class: "eff", x1: left, x2: mx, y1: y(eff), y2: y(eff) }),
    sv("text", { class: "efflbl", x: left + 8, y: y(eff) - 6 }, `Overall ${ixPct(eff, 1)} of taxable income`),
    sv("line", { class: "zero", x1: left, x2: W - right, y1: y(0), y2: y(0) }));
  const step = ixStep(shownTo, 5);
  for (let v = 0; v <= shownTo; v += step) svg.append(sv("text", { class: "axis", x: x(v), y: y(0) + 16, "text-anchor": "middle" }, ixK(v)));
  box.replaceChildren(svg);
}
function makeSteps(host, year, { big = false } = {}) {
  const st = year.brackets;
  if (st.missing) { host.replaceChildren(ixMissing(st.missing)); return {}; }
  const box = h("div", { class: "ix-chartbox" });
  const said = [`${year.year}'s brackets for ${st.filing === "joint" ? "a joint return" : "a single filer"}`
    + (st.filing_from && st.filing_from !== "confirmed" ? ` (from ${st.filing_from})` : "")];
  if (st.preferred) said.push("line 16 is less than the steps add up to: qualified dividends and long-term gains are taxed at 0%, 15% or 20%");
  host.replaceChildren(box, h("p", { class: "ix-foot" }, said.join("; ")));
  return { destroy: ixMount(box, (b, w, hh) => drawSteps(b, w, hh, st, { big })) };
}
