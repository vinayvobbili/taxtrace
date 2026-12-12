// Where each dollar went: a Sankey in four columns (what came in, the total, what was kept from tax or spent, where it
// ended). Every band's width is its dollars; hovering a band or a box says how much and what share of the total.
const SANKEY_NOTES = {
  depreciation: "Not money spent: the building's wear, deducted each year, so this much rent was never taxed.",
  standard: "The first slice of income the IRS never taxes, for a married couple filing together.",
  pretax: "Saved before tax: in the 401(k) and the HSA, it isn't income this year.",
  rentCash: "Mortgage interest, property tax, insurance and repairs on the duplex.",
  taxable: "What's left for the brackets after every deduction.",
  takeHome: "What the household keeps after every tax, before its own spending.",
  fica: "Social Security (up to the year's wage base) and Medicare, on the wages.",
};

function drawSankey(box, width, height, { first = false } = {}) {
  const { nodes, links, total } = ixSankey(IX_DATA);
  const W = Math.max(width, 720), H = Math.max(height, 300);
  const padL = 156, padR = 196, padT = 8, padB = 8, nodeW = 14, gap = H < 380 ? 9 : 14;
  const k = (H - padT - padB - 5 * gap) / total;
  const colX = c => padL + c * (W - padL - padR - nodeW) / 3;
  const byId = Object.fromEntries(nodes.map(n => [n.id, n]));
  // stack each column; the last one starts level with the first box in column 2 that passes money on
  const place = (col, y0) => {
    let y = y0;
    for (const n of nodes.filter(n => n.col === col)) { n.x = colX(col); n.y = y; n.h = Math.max(2, n.value * k); y += n.h + gap; }
  };
  place(2, padT);
  place(1, padT + 2 * gap);
  place(0, padT + gap);
  place(3, byId.depreciation.y);
  // each band leaves its source and enters its target in the order of the other end's height, so none cross needlessly
  for (const n of nodes) { n.out = n.y; n.in = n.y; }
  const sorted = [...links].sort((a, b) => byId[a.target].y - byId[b.target].y || byId[a.source].y - byId[b.source].y);
  for (const l of sorted) { l.w = l.value * k; l.y0 = byId[l.source].out + l.w / 2; byId[l.source].out += l.w; }
  for (const l of [...links].sort((a, b) => byId[a.source].y - byId[b.source].y)) {
    l.y1 = byId[l.target].in + l.w / 2; byId[l.target].in += l.w;
  }
  // each column's labels: beside their boxes, nudged apart where small boxes sit close (two lines need 30px)
  for (let col = 0; col < 4; col++) {
    const list = nodes.filter(n => n.col === col).sort((a, b) => a.y - b.y), gapY = 30, lo = padT + 10, hi = H - padB - 16;
    list.forEach((n, i) => { n.ly = Math.max(n.y + n.h / 2, i ? list[i - 1].ly + gapY : lo); });
    for (let i = list.length - 1; i >= 0; i--) list[i].ly = Math.min(list[i].ly, i < list.length - 1 ? list[i + 1].ly - gapY : hi);
  }
  const share = v => pct(v / total, v / total < 0.1 ? 1 : 0);
  const svg = s("svg", { class: "ix-svg ix-sankey" + (first && !calm() ? " grow" : ""), width: W, height: H, viewBox: `0 0 ${W} ${H}`,
    role: "img", "aria-label": `Where ${usd(total)} went: ${nodes.filter(n => n.col === 3 || n.end).map(n => `${n.label} ${usd(n.value)}`).join(", ")}` });
  const defs = s("defs");
  const bands = s("g", { class: "ix-links" }), boxes = s("g"), labels = s("g", { class: "ix-labels" });
  links.forEach((l, i) => {
    const a = byId[l.source], b = byId[l.target], x0 = a.x + nodeW, x1 = b.x, xm = (x0 + x1) / 2;
    const id = `sk-g-${i}`;
    defs.append(s("linearGradient", { id, gradientUnits: "userSpaceOnUse", x1: x0, x2: x1, y1: 0, y2: 0 },
      s("stop", { offset: "0", style: `stop-color: var(--h-${a.hue})` }), s("stop", { offset: "1", style: `stop-color: var(--h-${b.hue})` })));
    const path = s("path", { class: "lnk", d: `M${x0},${l.y0} C${xm},${l.y0} ${xm},${l.y1} ${x1},${l.y1}`, pathLength: 1,
      style: `stroke: url(#${id}); stroke-width: ${Math.max(1.5, l.w)}px; --d: ${a.col * 220}ms`, "data-s": l.source, "data-t": l.target });
    path.addEventListener("pointermove", e => {
      focus(svg, p => p === path);
      showTip(e, `${a.label} → ${b.label}`, h("span", { class: "big" }, usd(l.value)), `${share(l.value)} of everything that came in`);
    });
    path.addEventListener("pointerleave", () => { focus(svg, null); hideTip(); });
    bands.append(path);
  });
  for (const n of nodes) {
    const rect = s("rect", { class: "node", x: n.x, y: n.y, width: nodeW, height: n.h, rx: 4, style: `fill: var(--h-${n.hue})`,
      tabindex: 0, "aria-label": `${n.label}: ${usd(n.value)}, ${share(n.value)}` });
    const say = e => {
      focus(svg, p => p.dataset.s === n.id || p.dataset.t === n.id);
      showTip(e, n.label, h("span", { class: "big" }, usd(n.value)), `${share(n.value)} of everything that came in`,
        SANKEY_NOTES[n.id] ? h("span", { class: "note" }, SANKEY_NOTES[n.id]) : null);
    };
    rect.addEventListener("pointermove", say);
    rect.addEventListener("focus", () => { const r = rect.getBoundingClientRect(); say({ clientX: r.right, clientY: r.top }); });
    for (const ev of ["pointerleave", "blur"]) rect.addEventListener(ev, () => { focus(svg, null); hideTip(); });
    boxes.append(rect);
    const left = n.col === 0, tx = left ? n.x - 8 : n.x + nodeW + 8, ty = n.ly;
    labels.append(s("text", { x: tx, y: ty - 2, "text-anchor": left ? "end" : "start", class: "lbl" }, n.label),
      s("text", { x: tx, y: ty + 13, "text-anchor": left ? "end" : "start", class: "amt" },
        usd(n.value), s("tspan", { class: "share" }, ` · ${share(n.value)}`)));
  }
  svg.append(defs, bands, boxes, labels);
  box.replaceChildren(svg);
}

// light the bands `keep` picks and dim the rest; null lights them all again
function focus(svg, keep) {
  svg.classList.toggle("focus", !!keep);
  for (const p of svg.querySelectorAll(".lnk")) p.classList.toggle("on", !!keep && keep(p));
}
