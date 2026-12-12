// The race: what came in and what was kept from tax, year by year, each a bar that grows and overtakes the others.
// Play, pause, or drag the years; the values glide between years and the bars swap places smoothly. Each pass is
// called out ("Rent passed the 401(k)"), and at the finish Tuck names the biggest climber.
const RACE_MS_PER_YEAR = 1700;

function makeRace(host, { big = false } = {}) {
  const years = IX_DATA.years, last = years.length - 1;
  let t = calm() ? last : 0, playing = false, raf = 0, prev = 0, wages = false, seen = false, xMax = 0;
  let bars = {}, chart = null, geo = null;

  const playBtn = h("button", { class: "btn ix-play", type: "button", "aria-label": "Play" });
  const scrub = h("input", { type: "range", min: 0, max: 1000, value: 0, class: "ix-scrub", "aria-label": "Year" });
  const ticks = h("div", { class: "ix-ticks" }, years.map((y, i) => h("button", { type: "button", onclick: () => { pause(); set(i); } }, String(y))));
  const wagesBtn = h("button", { class: "switch ix-wages", type: "button", role: "switch", "aria-checked": "false",
    title: "Wages are far bigger than the rest, so they're left out unless you want them" }, h("span", { class: "knob" }), "Wages");
  const ticker = h("div", { class: "ix-ticker", "aria-live": "polite" });
  const finish = h("div", { class: "ix-finish", hidden: true });
  const box = h("div", { class: "ix-chartbox ix-racebox" });
  const passes = big ? h("ol", { class: "ix-passes" }) : null;
  const legend = h("span", { class: "ix-legend" }, h("span", {}, h("i", { class: "inc" }), "Came in"), h("span", {}, h("i", { class: "ded" }), "Kept from tax"));
  host.replaceChildren(h("div", { class: "ix-race-ctl" }, playBtn, h("div", { class: "ix-scrubwrap" }, scrub, ticks), wagesBtn),
    box, h("div", { class: "ix-race-foot" }, ticker, finish, legend));

  const series = () => IX_DATA.race.filter(r => wages || r.key !== "wages");
  const smooth = x => x * x * (3 - 2 * x);
  const valueAt = (r, at) => {
    const i = Math.min(Math.floor(at), last - 1), f = smooth(Math.min(1, at - i));
    return r.values[i] + (r.values[i + 1] - r.values[i]) * f;
  };

  function draw(el, width, height) {
    const list = series(), W = width, H = height, top = 6, bottom = 26, left = 8, right = 74;
    const rowH = (H - top - bottom) / list.length, barH = Math.max(10, rowH * 0.72);
    geo = { W, H, top, bottom, left, right, rowH, barH };
    const svg = s("svg", { class: "ix-svg ix-race", width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img",
      "aria-label": "Income and deductions by year, 2021 to 2026, as racing bars" });
    const grid = s("g", { class: "gridlines" });
    const yearText = s("text", { class: "ix-bigyear", x: W - right + 60, y: H - bottom - 8, "text-anchor": "end" });
    svg.append(grid, yearText);
    bars = {};
    for (const r of list) {
      const g = s("g", { class: `rbar ${r.kind}`, style: `--c: var(--r-${r.key})` });
      const rect = s("rect", { class: "fill", x: left, y: 0, height: barH, rx: Math.min(8, barH / 2.5) });
      const shine = s("rect", { class: "shine", x: left, y: 1, height: barH * 0.42, rx: Math.min(7, barH / 3) });
      const name = s("text", { class: "name", y: barH / 2 + 4.5 }, r.label);
      const val = s("text", { class: "val", y: barH / 2 + 4.5 });
      g.append(rect, shine, name, val);
      g.addEventListener("pointermove", e => showTip(e, r.label, h("span", { class: "big" }, usd(valueAt(r, t))),
        `${r.kind === "income" ? "Came in" : "Kept from tax"} in ${years[Math.round(t)]}`));
      g.addEventListener("pointerleave", hideTip);
      svg.append(g);
      bars[r.key] = { g, rect, shine, name, val, r };
    }
    chart = { svg, grid, yearText };
    el.replaceChildren(svg);
    xMax = 0;
    render(true);
  }

  function render(jump = false) {
    if (!chart) return;
    const list = series(), { W, top, left, right, rowH, barH } = geo;
    const vals = list.map(r => [r, valueAt(r, t)]).sort((a, b) => b[1] - a[1]);
    const want = vals[0][1] * 1.08;
    xMax = jump || !xMax ? want : xMax + (want - xMax) * 0.18;  // the axis follows the leader, without a jolt
    const x = v => (v / xMax) * (W - left - right);
    vals.forEach(([r, v], rank) => {
      const b = bars[r.key], w = Math.max(0, x(v));
      b.g.style.transform = `translateY(${top + rank * rowH + (rowH - barH) / 2}px)`;
      if (jump) b.g.classList.add("now"); else b.g.classList.remove("now");
      b.rect.setAttribute("width", w);
      b.shine.setAttribute("width", Math.max(0, w - 4));
      b.val.setAttribute("x", left + w + 7);
      b.val.textContent = v < 1 ? "—" : usdK(v);
      const inside = w > b.name.getComputedTextLength() + 20;
      b.name.setAttribute("x", inside ? left + 10 : left + w + 58);
      b.name.classList.toggle("out", !inside);
    });
    // gridlines at round amounts
    const step = [1000, 2000, 5000, 10000, 20000, 25000, 50000].find(st => xMax / st <= 5) || 50000;
    chart.grid.replaceChildren(...Array.from({ length: Math.floor(xMax / step) + 1 }, (_, i) => {
      const gx = left + x(i * step);
      return s("g", {}, s("line", { x1: gx, x2: gx, y1: top, y2: geo.H - geo.bottom + 4 }),
        s("text", { x: gx, y: geo.H - 6, "text-anchor": "middle" }, usdK(i * step)));
    }));
    const yi = Math.round(t);
    chart.yearText.textContent = years[yi];
    scrub.value = String(Math.round((t / last) * 1000));
    for (const [i, b] of [...ticks.children].entries()) b.classList.toggle("on", i === yi);
    const events = ixOvertakes(list, years), reached = events.filter(ev => ev.year <= years[yi]);  // as the big year says
    const latest = reached.at(-1);
    ticker.replaceChildren(...(latest ? [h("span", { class: "flag" }, "🏁"), h("b", {}, String(latest.year)),
      h("span", {}, ` ${latest.label} passed ${latest.passed.join(" and ")}`)] : [h("span", { class: "muted" }, "Press play to watch the years race")]));
    if (passes) passes.replaceChildren(...events.map(ev => h("li", { class: ev.year <= years[yi] ? "on" : "" },
      h("b", {}, String(ev.year)), ` ${ev.label} passed ${ev.passed.join(" and ")}`)));
    finish.hidden = t < last;
    if (t >= last && !finish.childElementCount) cheer();
    if (t < last) finish.replaceChildren();
  }

  function cheer() {  // the biggest climber, first year to last
    const list = series(), rank = i => [...list].sort((a, b) => b.values[i] - a.values[i]).map(r => r.key);
    const first = rank(0), end = rank(last);
    const best = list.map(r => [r, first.indexOf(r.key) - end.indexOf(r.key)]).sort((a, b) => b[1] - a[1])[0];
    finish.replaceChildren(tuck("cheer", 46), h("span", {}, h("b", {}, best[0].label),
      ` climbed ${best[1]} places, from #${first.indexOf(best[0].key) + 1} to #${end.indexOf(best[0].key) + 1}!`));
  }

  function frame(now) {
    if (!playing) return;
    t = Math.min(last, t + (now - prev) / RACE_MS_PER_YEAR);
    prev = now;
    render();
    if (t >= last) { pause(); return; }
    raf = requestAnimationFrame(frame);
  }
  function play() {
    if (t >= last) t = 0;
    playing = true; prev = performance.now();
    setPlayIcon();
    raf = requestAnimationFrame(frame);
  }
  function pause() { playing = false; cancelAnimationFrame(raf); setPlayIcon(); }
  function set(i) { t = Math.max(0, Math.min(last, i)); render(); }
  function setPlayIcon() {
    playBtn.innerHTML = playing
      ? '<svg class="ico" width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="4" width="4" height="16" rx="1.5"/><rect x="14" y="4" width="4" height="16" rx="1.5"/></svg>Pause'
      : '<svg class="ico" width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M7 4.5v15a1 1 0 0 0 1.5.86l12-7.5a1 1 0 0 0 0-1.72l-12-7.5A1 1 0 0 0 7 4.5z"/></svg>'
        + (t >= last ? "Replay" : "Play");
    playBtn.setAttribute("aria-label", playing ? "Pause" : "Play");
  }

  playBtn.addEventListener("click", e => { e.stopPropagation(); playing ? pause() : play(); });
  scrub.addEventListener("input", () => { pause(); t = Number(scrub.value) / 1000 * last; render(); setPlayIcon(); });
  wagesBtn.addEventListener("click", e => {
    e.stopPropagation();
    wages = !wages; wagesBtn.setAttribute("aria-checked", String(wages));
    finish.replaceChildren();
    const el = box; el.replaceChildren(); draw(el, el.clientWidth, el.clientHeight);
  });
  for (const el of [scrub, ticks]) el.addEventListener("click", e => e.stopPropagation());
  setPlayIcon();
  const unmount = mount(box, draw);
  // start on its own the first time it scrolls into view (or at once, in the large view)
  const io = new IntersectionObserver(([entry]) => {
    if (entry.isIntersecting && !seen) { seen = true; if (!calm()) play(); }
  }, { threshold: 0.5 });
  io.observe(host);
  return { passes, destroy: () => { pause(); io.disconnect(); unmount(); } };
}
