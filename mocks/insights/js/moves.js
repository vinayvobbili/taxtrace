// The year's tax-saving moves as bubbles, each one's area its dollars saved, packed from the biggest out. Click a
// bubble to mark the move done: it ticks, steps back, and the total still on the table drops.
const MOVE_HUES = { k401: "pretax", harvest: "interest", repair: "rentCash", charity: "state", proptax: "fica" };
const movesDone = new Set();

// circles packed along a spiral, the largest in the middle; then centred in the box (pure: no drawing)
function packCircles(radii, W, H, pad = 6) {
  const placed = [];
  for (const r of radii) {
    let at = null;
    for (let th = 0; !at && th < 400; th += 0.07) {
      const rho = placed.length ? 4 * th : 0, x = rho * Math.cos(th), yy = rho * Math.sin(th) * (H / W + 0.35);
      if (placed.every(p => Math.hypot(p.x - x, p.y - yy) >= p.r + r + pad)) at = { x, y: yy, r };
    }
    placed.push(at || { x: 0, y: 0, r });
  }
  const minX = Math.min(...placed.map(p => p.x - p.r)), maxX = Math.max(...placed.map(p => p.x + p.r));
  const minY = Math.min(...placed.map(p => p.y - p.r)), maxY = Math.max(...placed.map(p => p.y + p.r));
  const fit = Math.min(1, (W - 8) / (maxX - minX), (H - 8) / (maxY - minY));
  return placed.map(p => ({ x: W / 2 + (p.x - (minX + maxX) / 2) * fit, y: H / 2 + (p.y - (minY + maxY) / 2) * fit, r: p.r * fit }));
}

function makeMoves(host, { big = false } = {}) {
  const total = h("div", { class: "ix-movetotal" });
  const box = h("div", { class: "ix-chartbox ix-movebox" });
  const list = big ? h("ol", { class: "ix-movelist" }) : null;
  const key = h("div", { class: "ix-rkey ix-movekey" });  // the names of the bubbles too small to hold one
  host.replaceChildren(total, box, key);
  let redraw = () => {};

  function draw(el, W, H) {
    const moves = ixMoves(IX_DATA), maxSave = moves[0].saving;
    const rMax = Math.min(W, H) * (big ? 0.24 : 0.27);
    const radii = moves.map(m => Math.max(rMax * 0.36, rMax * Math.sqrt(m.saving / maxSave)));
    const spots = packCircles(radii, W, H);
    const svg = s("svg", { class: "ix-svg ix-moves", width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img",
      "aria-label": "The year's tax-saving moves, sized by the dollars each saves" });
    moves.forEach((m, i) => {
      const { x, y, r } = spots[i], done = movesDone.has(m.key);
      const g = s("g", { class: "bub" + (done ? " done" : ""), style: `--c: var(--h-${MOVE_HUES[m.key]}); --i: ${i}`, tabindex: 0, role: "button",
        "aria-pressed": String(done), "aria-label": `${m.name}: saves about ${usd(m.saving)}, by ${m.by}. Press to mark it ${done ? "not done" : "done"}.` });
      const inner = s("g", { class: "float", style: `transform-origin: ${x}px ${y}px` });
      inner.append(s("circle", { class: "fill", cx: x, cy: y, r }),
        s("ellipse", { class: "shine", cx: x, cy: y - r * 0.48, rx: r * 0.62, ry: r * 0.3 }),
        s("text", { class: "save", x, y: y + (r > 44 ? -2 : 5), "text-anchor": "middle", style: `font-size: ${Math.max(12, Math.min(30, r * 0.36))}px` },
          done ? "✓ " + usdK(m.saving) : usdK(m.saving)));
      if (r > 44) wrapWords(m.name, Math.max(10, Math.floor(r / 4.6))).slice(0, 2).forEach((line, j) =>
        inner.append(s("text", { class: "mname", x, y: y + 16 + j * 13, "text-anchor": "middle" }, line)));
      g.append(inner);
      const toggle = e => { e.stopPropagation(); done ? movesDone.delete(m.key) : movesDone.add(m.key); hideTip(); redraw(); };
      g.addEventListener("click", toggle);
      g.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(e); } });
      g.addEventListener("pointermove", e => showTip(e, m.name, h("span", { class: "big" }, `saves about ${usd(m.saving)}`), m.action,
        `${usd(m.amount)} at ${pct(m.rate)} · by ${m.by}`, h("span", { class: "note" }, done ? "Click to mark it not done" : "Click to mark it done")));
      g.addEventListener("pointerleave", hideTip);
      svg.append(g);
    });
    el.replaceChildren(svg);
    key.replaceChildren(...moves.filter((m, i) => spots[i].r <= 44).map(m => h("span", { class: movesDone.has(m.key) ? "done" : "" },
      h("i", { style: `--c: var(--h-${MOVE_HUES[m.key]})` }), `${usdK(m.saving)} ${m.name}`)));
    const left = moves.filter(m => !movesDone.has(m.key)), sum = left.reduce((a, m) => a + m.saving, 0);
    total.replaceChildren(h("span", { class: "n" }, usd(sum)),
      h("span", {}, left.length ? `still on the table, ${left.length} move${left.length === 1 ? "" : "s"} · 20 days to Dec 31` : "All done. Nice work!"),
      ...(left.length ? [] : [tuck("cheer", 40)]));
    if (list) list.replaceChildren(...moves.map(m => h("li", { class: movesDone.has(m.key) ? "done" : "" },
      h("b", {}, `${usd(m.saving)} · ${m.name}`), h("span", {}, `${m.action}. ${usd(m.amount)} at ${pct(m.rate)}, by ${m.by}.`))));
  }
  const unmount = mount(box, draw);
  redraw = () => { for (const inst of movesViews) inst.again(); };
  const self = { list, again: () => draw(box, box.clientWidth, box.clientHeight), destroy: () => { unmount(); movesViews.delete(self); } };
  movesViews.add(self);
  return self;
}
const movesViews = new Set();  // the card and the large view stay in step when a move is ticked
