// The bracket staircase: each step a bracket, as wide as its dollars and as tall as its rate. The taxable income
// fills it from the left; the line across shows the overall rate, and the hatched stretch is the room left before
// the next rate (what a Roth conversion or a bonus could use at the same rate).
function drawBrackets(box, W, H, { big = false } = {}) {
  const f = ixYear(IX_DATA), bands = f.bands, shownTo = Math.max(f.taxable * 1.5, 240000);
  const left = 40, right = 16, top = 40, bottom = 34;
  const maxRate = 0.26, x = v => left + (Math.min(v, shownTo) / shownTo) * (W - left - right), y = r => top + (1 - r / maxRate) * (H - top - bottom);
  const svg = s("svg", { class: "ix-svg ix-ladder", width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Taxable income of ${usd(f.taxable)} reaches the ${pct(f.topRate)} bracket; ${usd(f.room)} of room before ${pct(f.nextRate)}` });
  svg.append(s("defs", {}, s("pattern", { id: "ix-room", width: 7, height: 7, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" },
    s("line", { x1: 0, y1: 0, x2: 0, y2: 7, class: "roomline" }))));
  for (const r of [0.1, 0.2]) svg.append(s("line", { class: "gridl", x1: left, x2: W - right, y1: y(r), y2: y(r) }),
    s("text", { class: "axis", x: left - 6, y: y(r) + 4, "text-anchor": "end" }, pct(r)));
  bands.filter(b => b.from < shownTo).forEach((b, i) => {
    const x0 = x(b.from), x1 = x(Math.min(b.to, shownTo)), xf = x(b.from + b.filled), yTop = y(b.rate);
    const g = s("g", { class: "step", style: `--i: ${i}; --c: var(--k-${i})` });
    g.append(s("rect", { class: "empty", x: x0, y: yTop, width: Math.max(0, x1 - x0 - 2), height: y(0) - yTop, rx: 5 }));
    if (b.filled) g.append(s("rect", { class: "fill", x: x0, y: yTop, width: Math.max(0, xf - x0 - (b.filled < b.to - b.from ? 0 : 2)), height: y(0) - yTop, rx: 5 }),
      s("rect", { class: "shine", x: x0 + 2, y: yTop + 1, width: Math.max(0, xf - x0 - 6), height: Math.min(12, (y(0) - yTop) * 0.3), rx: 4 }));
    // the rate over its step; over the filled part of the step the income stops in, clear of the marker
    const partly = b.filled > 0 && b.filled < b.to - b.from, rx = partly ? (x0 + xf) / 2 : (x0 + x1) / 2;
    if (x1 - x0 > 40) g.append(s("text", { class: "rate", x: rx, y: yTop - 8, "text-anchor": "middle" }, pct(b.rate)));
    g.addEventListener("pointermove", e => showTip(e, `The ${pct(b.rate)} bracket`,
      h("span", { class: "big" }, b.filled ? `${usd(b.tax)} tax` : "not reached"),
      `${usd(b.from)} to ${b.to === Infinity ? "and up" : usd(b.to)}`, b.filled ? `${usd(b.filled)} of the income falls here` : "None of the income reaches it"));
    g.addEventListener("pointerleave", hideTip);
    svg.append(g);
  });
  // the room left before the next rate
  if (f.room) {
    const rx0 = x(f.taxable), rx1 = x(f.taxable + f.room), ry = y(f.topRate);
    const room = s("g", { class: "room" }, s("rect", { x: rx0, y: ry, width: Math.max(0, rx1 - rx0 - 2), height: y(0) - ry, rx: 4, style: "fill: url(#ix-room)" }),
      s("text", { class: "roomlbl", x: (rx0 + rx1) / 2, y: ry + (y(0) - ry) / 2 - (big ? 4 : 0), "text-anchor": "middle" }, `${usdK(f.room)} of room`),
      s("text", { class: "roomlbl sub", x: (rx0 + rx1) / 2, y: ry + (y(0) - ry) / 2 + 14, "text-anchor": "middle" }, `still at ${pct(f.topRate)}`));
    room.addEventListener("pointermove", e => showTip(e, `Room left at ${pct(f.topRate)}`, h("span", { class: "big" }, usd(f.room)),
      `Income up to this much more is still taxed at ${pct(f.topRate)}, not ${pct(f.nextRate)}`, "A Roth conversion that fits here costs 22¢ a dollar"));
    room.addEventListener("pointerleave", hideTip);
    svg.append(room);
  }
  // the marker at the taxable income, and the overall rate across
  const mx = x(f.taxable), eff = f.onIncome / f.taxable;
  svg.append(s("line", { class: "marker", x1: mx, x2: mx, y1: top - 26, y2: y(0) }),
    s("text", { class: "mlabel", x: mx, y: top - 30 + 12, "text-anchor": mx > W * 0.7 ? "end" : "middle", dx: mx > W * 0.7 ? -6 : 0 },
      `Taxable income ${usd(f.taxable)}`),
    s("line", { class: "eff", x1: left, x2: mx, y1: y(eff), y2: y(eff) }),
    s("text", { class: "efflbl", x: left + 8, y: y(eff) - 6 }, `Overall ${pct(eff, 1)} of taxable income`),
    s("line", { class: "zero", x1: left, x2: W - right, y1: y(0), y2: y(0) }));
  for (let v = 0; v <= shownTo; v += 50000)
    svg.append(s("text", { class: "axis", x: x(v), y: y(0) + 16, "text-anchor": "middle" }, usdK(v)));
  box.replaceChildren(svg);
}
