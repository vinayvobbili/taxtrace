// -- Insights: the year's tax-saving moves (as `taxtrace moves` ranked them) as bubbles, each one's area its dollars
// saved, packed from the biggest out. A move already done starts ticked. Clicking a bubble ticks it off on this page only
// (a what-if: nothing is saved), and the total still on the table drops.
const MOVE_HUES = ["pretax", "interest", "rentCash", "state", "fica", "standard", "rent", "federal"];
const ixTicked = new Map();  // move key -> ticked here; the card and the large view stay in step
const ixMoveViews = new Set();

// -- the packing (pure: tested on its own)
// circles packed along a spiral, the largest in the middle, the spiral as flat as the box is wide; then centred in it
function packCircles(radii, W, H, pad = 6) {
  const placed = [], flat = Math.min(1, H / W);
  for (const r of radii) {
    let at = null;
    for (let th = 0; !at && th < 400; th += 0.07) {
      const rho = placed.length ? 4 * th : 0, x = rho * Math.cos(th), yy = rho * Math.sin(th) * flat;
      if (placed.every(p => Math.hypot(p.x - x, p.y - yy) >= p.r + r + pad)) at = { x, y: yy, r };
    }
    placed.push(at || { x: 0, y: 0, r });
  }
  const minX = Math.min(...placed.map(p => p.x - p.r)), maxX = Math.max(...placed.map(p => p.x + p.r));
  const minY = Math.min(...placed.map(p => p.y - p.r)), maxY = Math.max(...placed.map(p => p.y + p.r));
  const fit = Math.min(1, (W - 8) / (maxX - minX), (H - 8) / (maxY - minY));
  return placed.map(p => ({ x: W / 2 + (p.x - (minX + maxX) / 2) * fit, y: H / 2 + (p.y - (minY + maxY) / 2) * fit, r: p.r * fit }));
}
// -- end of the packing

function makeMoves(host, plan, { big = false } = {}) {
  if (plan.missing) { host.replaceChildren(ixMissing(plan.missing)); return {}; }
  const done = m => ixTicked.has(m.key) ? ixTicked.get(m.key) : m.done;
  const total = h("div", { class: "ix-movetotal" }), box = h("div", { class: "ix-chartbox ix-movebox" });
  const list = big ? h("ol", { class: "ix-movelist" }) : null;
  const key = h("div", { class: "ix-rkey ix-movekey" });  // the names of the bubbles too small to hold one
  host.replaceChildren(total, box, key);
  const hue = m => MOVE_HUES[plan.moves.indexOf(m) % MOVE_HUES.length];

  function draw(el, W, H) {
    const moves = plan.moves, maxSave = Math.max(1, moves[0].saving), rMax = Math.min(W, H) * (big ? 0.24 : 0.27);
    const spots = packCircles(moves.map(m => Math.max(rMax * 0.36, rMax * Math.sqrt(Math.max(m.saving, 1) / maxSave))), W, H);
    const svg = sv("svg", { class: "ix-svg ix-moves", width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img",
      "aria-label": `${plan.year}'s tax-saving moves, sized by the dollars each saves` });
    moves.forEach((m, i) => {
      const { x, y, r } = spots[i], ticked = done(m);
      const g = sv("g", { class: "bub" + (ticked ? " done" : ""), style: `--c: var(--h-${hue(m)}); --i: ${i}`, tabindex: 0, role: "button",
        "aria-pressed": String(ticked), "aria-label": `${m.name}: saves about ${usd(m.saving)}, by ${shortDay(m.by)}. Press to tick it ${ticked ? "back on" : "off"} here.` });
      const inner = sv("g", { class: "float", style: `transform-origin: ${x}px ${y}px` });
      inner.append(sv("circle", { class: "fill", cx: x, cy: y, r }), sv("ellipse", { class: "shine", cx: x, cy: y - r * 0.48, rx: r * 0.62, ry: r * 0.3 }),
        sv("text", { class: "save", x, y: y + (r > 44 ? -2 : 5), "text-anchor": "middle", style: `font-size: ${Math.max(12, Math.min(30, r * 0.36))}px` },
          ticked ? "✓ " + ixK(m.saving) : ixK(m.saving)));
      if (r > 44) {  // the name under the dollars, in up to three lines as wide as the bubble is there
        const lines = ixWrap(m.name, Math.max(8, Math.floor(r / 3.9))).slice(0, 3), small = lines.length > 2;
        lines.forEach((line, j) => inner.append(sv("text", { class: "mname", x, y: y + 16 + j * (small ? 12 : 13), "text-anchor": "middle",
          style: small ? "font-size: 10.5px" : "" }, line)));
      }
      g.append(inner);
      const toggle = e => { e.stopPropagation(); ixTicked.set(m.key, !ticked); ixHide(); for (const v of ixMoveViews) v.again(); };
      g.addEventListener("click", toggle);
      g.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(e); } });
      ixHover(g, m.name, ixBig(`saves about ${usd(m.saving)}`), m.action, `${usd(m.amount)} at ${ixPct(m.rate)} · by ${shortDay(m.by)}`,
        ixNote(ticked ? "Click to put it back (this page only)" : "Click to tick it off (this page only)"));
      svg.append(g);
    });
    el.replaceChildren(svg);
    key.replaceChildren(...moves.filter((m, i) => spots[i].r <= 44).map(m => h("span", { class: done(m) ? "done" : "" },
      h("i", { style: `--c: var(--h-${hue(m)})` }), `${ixK(m.saving)} ${m.name}`)));
    const left = moves.filter(m => !done(m)), sum = left.reduce((a, m) => a + m.saving, 0);
    const days = plan.days_left;
    total.replaceChildren(h("span", { class: "n" }, usd(sum)),
      h("span", {}, left.length ? `still on the table, ${left.length} move${left.length === 1 ? "" : "s"}`
        + (days != null && days >= 0 ? ` · ${days} day${days === 1 ? "" : "s"} to the first deadline` : "") : "All ticked off. Nice work!"),
      ...(left.length ? [] : [tuck("cheer", 40)]));
    if (list) list.replaceChildren(...moves.map(m => h("li", { class: done(m) ? "done" : "" },
      h("b", {}, `${usd(m.saving)} · ${m.name}`), h("span", {}, `${m.action}. ${usd(m.amount)} at ${ixPct(m.rate)}, by ${shortDay(m.by)}.`))));
  }
  const unmount = ixMount(box, draw);
  const self = { list, again: () => box.clientWidth && draw(box, box.clientWidth, box.clientHeight), destroy: () => { unmount(); ixMoveViews.delete(self); } };
  ixMoveViews.add(self);
  return self;
}
