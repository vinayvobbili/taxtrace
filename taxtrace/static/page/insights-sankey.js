// -- Insights: where each dollar went, a Sankey in four columns (what came in, the total, what was kept from tax or spent,
// where it ended). Every band's width is its dollars, and each box passes on exactly what it takes in (worked out on the
// server). Hovering a band or a box says how much and what share; a box's note says what it is and, if derived, how.
function drawSankey(box, width, height, sk, { first = false } = {}) {
  const nodes = sk.nodes.map(n => ({ ...n })), links = sk.links.map(l => ({ ...l })), total = sk.total;
  const W = Math.max(width, 720), H = Math.max(height, 300);
  const padL = 160, padR = 200, padT = 8, padB = 8, nodeW = 14, gap = H < 380 ? 9 : 14;
  // the column order: in the middle, what ended there first, then what flows on; at the end, take-home first
  const col = c => nodes.filter(n => n.col === c);
  const order = c => c === 2 ? [...col(2).filter(n => n.end), ...col(2).filter(n => !n.end)]
    : c === 3 ? [...col(3).filter(n => n.id === "takeHome"), ...col(3).filter(n => n.id !== "takeHome")] : col(c);
  const ends = col(2).filter(n => n.end).length;
  const gaps = Math.max(col(0).length - 1, col(2).length - 1, ends + col(3).length - 1, 1);
  const k = (H - padT - padB - gaps * gap) / total;
  const colX = c => padL + c * (W - padL - padR - nodeW) / 3;
  const byId = Object.fromEntries(nodes.map(n => [n.id, n]));
  const place = (c, y0) => { let y = y0; for (const n of order(c)) { n.x = colX(c); n.y = y; n.h = Math.max(2, n.value * k); y += n.h + gap; } };
  place(2, padT);
  place(1, padT + Math.min(2 * gap, (H - padT - padB - total * k) / 2));
  place(0, padT + gap);
  const firstOn = order(2).find(n => !n.end);
  place(3, firstOn ? firstOn.y : padT);
  // each band leaves its source and enters its target in the order of the other end's height, so none cross needlessly
  for (const n of nodes) { n.out = n.y; n.in = n.y; }
  for (const l of [...links].sort((a, b) => byId[a.target].y - byId[b.target].y || byId[a.source].y - byId[b.source].y)) {
    l.w = l.value * k; l.y0 = byId[l.source].out + l.w / 2; byId[l.source].out += l.w;
  }
  for (const l of [...links].sort((a, b) => byId[a.source].y - byId[b.source].y)) { l.y1 = byId[l.target].in + l.w / 2; byId[l.target].in += l.w; }
  // each column's labels: beside their boxes, nudged apart where small boxes sit close (two lines need 34px)
  for (let c = 0; c < 4; c++) {
    const list = order(c), gapY = 34, lo = padT + 10, hi = H - padB - 16;
    list.forEach((n, i) => { n.ly = Math.max(n.y + n.h / 2, i ? list[i - 1].ly + gapY : lo); });
    for (let i = list.length - 1; i >= 0; i--) list[i].ly = Math.min(list[i].ly, i < list.length - 1 ? list[i + 1].ly - gapY : hi);
  }
  const share = v => ixPct(v / total, v / total < 0.1 ? 1 : 0);
  const svg = sv("svg", { class: "ix-svg ix-sankey" + (first && !ixCalm() ? " grow" : ""), width: W, height: H, viewBox: `0 0 ${W} ${H}`,
    role: "img", "aria-label": `Where ${usd(total)} went: ${nodes.filter(n => n.end).map(n => `${n.label} ${usd(n.value)}`).join(", ")}` });
  const defs = sv("defs"), bands = sv("g", { class: "ix-links" }), boxes = sv("g"), labels = sv("g", { class: "ix-labels" });
  const light = keep => {  // light the bands `keep` picks and dim the rest; null lights them all again
    svg.classList.toggle("focus", !!keep);
    for (const p of svg.querySelectorAll(".lnk")) p.classList.toggle("on", !!keep && keep(p));
  };
  links.forEach((l, i) => {
    const a = byId[l.source], b = byId[l.target], x0 = a.x + nodeW, x1 = b.x, xm = (x0 + x1) / 2, id = `sk-g-${i}`;
    defs.append(sv("linearGradient", { id, gradientUnits: "userSpaceOnUse", x1: x0, x2: x1, y1: 0, y2: 0 },
      sv("stop", { offset: "0", style: `stop-color: var(--h-${a.hue})` }), sv("stop", { offset: "1", style: `stop-color: var(--h-${b.hue})` })));
    const path = sv("path", { class: "lnk", d: `M${x0},${l.y0} C${xm},${l.y0} ${xm},${l.y1} ${x1},${l.y1}`, pathLength: 1,
      style: `stroke: url(#${id}); stroke-width: ${Math.max(1.5, l.w)}px; --d: ${a.col * 220}ms`, "data-s": l.source, "data-t": l.target });
    path.addEventListener("pointermove", e => {
      light(p => p === path);
      ixTip(e, `${a.label} → ${b.label}`, ixBig(usd(l.value)), `${share(l.value)} of everything that came in`);
    });
    path.addEventListener("pointerleave", () => { light(null); ixHide(); });
    bands.append(path);
  });
  for (const n of nodes) {
    const rect = sv("rect", { class: "node", x: n.x, y: n.y, width: nodeW, height: n.h, rx: 4, style: `fill: var(--h-${n.hue})`,
      tabindex: 0, "aria-label": `${n.label}: ${usd(n.value)}, ${share(n.value)}` });
    const say = e => {
      light(p => p.dataset.s === n.id || p.dataset.t === n.id);
      ixTip(e, n.label, ixBig(usd(n.value)), `${share(n.value)} of everything that came in`, ixNote(n.note),
        n.derived ? ixNote(`Worked out: ${n.derived}`) : null);
    };
    rect.addEventListener("pointermove", say);
    rect.addEventListener("focus", () => { const r = rect.getBoundingClientRect(); say({ clientX: r.right, clientY: r.top }); });
    for (const ev of ["pointerleave", "blur"]) rect.addEventListener(ev, () => { light(null); ixHide(); });
    boxes.append(rect);
    const left = n.col === 0, tx = left ? n.x - 8 : n.x + nodeW + 8;
    labels.append(sv("text", { x: tx, y: n.ly - 2, "text-anchor": left ? "end" : "start", class: "lbl" }, n.label + (n.derived ? " *" : "")),
      sv("text", { x: tx, y: n.ly + 13, "text-anchor": left ? "end" : "start", class: "amt" },
        usd(n.value), sv("tspan", { class: "share" }, ` · ${share(n.value)}`)));
  }
  svg.append(defs, bands, boxes, labels);
  box.replaceChildren(svg);
}
function makeSankey(host, year) {
  const sk = year.sankey;
  if (sk.missing) { host.replaceChildren(ixMissing(sk.missing)); return {}; }
  const box = h("div", { class: "ix-chartbox" });
  host.replaceChildren(box, ...sk.notes.length ? [h("p", { class: "ix-foot" }, "Not in it: ", sk.notes.join("; "))] : []);
  let first = true;
  return { destroy: ixMount(box, (b, w, hh) => { drawSankey(b, w, hh, sk, { first }); first = false; }) };
}
