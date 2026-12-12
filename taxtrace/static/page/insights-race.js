// -- Insights: the race. What came in and what was kept from tax, year by year, each a bar that grows and overtakes the
// others. Play, pause or drag the years; the values glide between years and the bars swap places smoothly. Each pass is
// called out ("Rent passed the 401(k)"), and at the finish Tuck names the biggest climber. A year a figure isn't known for
// (its W-2s weren't read) shows the bar empty with a dash, never a made-up zero.
const RACE_MS_PER_YEAR = 1700;
// -- the passes (pure: tested on their own)
// "Rent passed the 401(k)": each pass between one year and the next into the top `top` places; unknown values don't race
function ixOvertakes(series, years, top = 5) {
  const val = (s, i) => s.values[i] ?? -1;
  const rank = i => [...series].sort((a, b) => val(b, i) - val(a, i)).map(s => s.key);
  const out = [];
  for (let i = 1; i < years.length; i++) {
    const before = rank(i - 1), after = rank(i);
    for (const s of series) {
      if (s.values[i] == null || s.values[i - 1] == null || !(s.values[i] > 0)) continue;
      const passed = series.filter(o => o !== s && o.values[i] != null && o.values[i - 1] != null
        && before.indexOf(s.key) > before.indexOf(o.key) && after.indexOf(s.key) < after.indexOf(o.key) && after.indexOf(s.key) < top);
      if (passed.length) out.push({ year: years[i], key: s.key, label: s.label, passed: passed.map(o => o.label) });
    }
  }
  return out;
}
// -- end of the passes

function makeRace(host, race, { big = false } = {}) {
  if (race.missing) { host.replaceChildren(ixMissing(race.missing)); return {}; }
  const years = race.years, last = years.length - 1;
  let t = ixCalm() || !last ? last : 0, playing = false, raf = 0, prev = 0, seen = false, xMax = 0;
  const hasWages = race.series.some(r => r.key === "wages");
  const biggest = Math.max(...race.series.filter(r => r.key !== "wages").flatMap(r => r.values.map(v => v || 0)));
  // wages start hidden when they dwarf the rest (more than three times the next bar), so the others can be seen
  let wages = !hasWages || Math.max(...race.series.find(r => r.key === "wages")?.values.map(v => v || 0) || [0]) < biggest * 3;
  let bars = {}, chart = null, geo = null;
  const playBtn = h("button", { class: "btn ix-play", type: "button", "aria-label": "Play" });
  const scrub = h("input", { type: "range", min: 0, max: 1000, value: 0, class: "ix-scrub", "aria-label": "Year" });
  const ticks = h("div", { class: "ix-ticks" }, years.map((y, i) => h("button", { type: "button", onclick: () => { pause(); set(i); } }, String(y))));
  const wagesBtn = hasWages ? h("button", { class: "switch ix-wages", type: "button", role: "switch", "aria-checked": String(wages),
    title: "Wages can be far bigger than the rest, so they can be left out" }, h("span", { class: "knob" }), "Wages") : null;
  const ticker = h("div", { class: "ix-ticker", "aria-live": "polite" }), finish = h("div", { class: "ix-finish", hidden: true });
  const box = h("div", { class: "ix-chartbox ix-racebox" });
  const passes = big ? h("ol", { class: "ix-passes" }) : null;
  const legend = h("span", { class: "ix-legend" }, h("span", {}, h("i", { class: "inc" }), "Came in"), h("span", {}, h("i", { class: "ded" }), "Kept from tax"));
  host.replaceChildren(h("div", { class: "ix-race-ctl" }, last ? playBtn : null, last ? h("div", { class: "ix-scrubwrap" }, scrub, ticks) : null, wagesBtn),
    box, h("div", { class: "ix-race-foot" }, ticker, finish, legend),
    ...race.notes.length ? [h("p", { class: "ix-foot" }, "Not every year: ", race.notes.join("; "))] : []);

  const series = () => race.series.filter(r => wages || r.key !== "wages");
  const smooth = x => x * x * (3 - 2 * x);
  const valueAt = (r, at) => {
    if (!last) return r.values[0] || 0;
    const i = Math.min(Math.floor(at), last - 1), f = smooth(Math.min(1, at - i)), a = r.values[i] || 0, b = r.values[i + 1] || 0;
    return a + (b - a) * f;
  };
  const known = r => r.values[Math.round(t)] != null;

  function draw(el, W, H) {
    const list = series(), top = 6, bottom = 26, left = 8, right = 74;
    const rowH = (H - top - bottom) / list.length, barH = Math.max(10, Math.min(34, rowH * 0.72));
    geo = { W, H, top, bottom, left, right, rowH, barH };
    const svg = sv("svg", { class: "ix-svg ix-race", width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img",
      "aria-label": `Income and what was kept from tax by year, ${years[0]} to ${years[last]}, as racing bars` });
    const grid = sv("g", { class: "gridlines" }), yearText = sv("text", { class: "ix-bigyear", x: W - right + 60, y: H - bottom - 8, "text-anchor": "end" });
    svg.append(grid, yearText);
    bars = {};
    for (const r of list) {
      const g = sv("g", { class: `rbar ${r.kind}`, style: `--c: var(--r-${r.key})` });
      const rect = sv("rect", { class: "fill", x: left, y: 0, height: barH, rx: Math.min(8, barH / 2.5) });
      const shine = sv("rect", { class: "shine", x: left, y: 1, height: barH * 0.42, rx: Math.min(7, barH / 3) });
      const name = sv("text", { class: "name", y: barH / 2 + 4.5 }, r.label), val = sv("text", { class: "val", y: barH / 2 + 4.5 });
      g.append(rect, shine, name, val);
      ixHover(g, r.label, () => [ixBig(known(r) ? usd(valueAt(r, t)) : "not known"),
        known(r) ? `${r.kind === "income" ? "Came in" : "Kept from tax"} in ${years[Math.round(t)]}` : `Nothing read for ${years[Math.round(t)]}`]);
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
    const want = Math.max(1, vals[0][1]) * 1.08;
    xMax = jump || !xMax ? want : xMax + (want - xMax) * 0.18;  // the axis follows the leader, without a jolt
    const x = v => (v / xMax) * (W - left - right);
    vals.forEach(([r, v], rank) => {
      const b = bars[r.key], w = Math.max(0, x(v));
      b.g.style.transform = `translateY(${top + rank * rowH + (rowH - barH) / 2}px)`;
      b.g.classList.toggle("now", jump);
      b.g.classList.toggle("unk", !known(r));
      b.rect.setAttribute("width", w);
      b.shine.setAttribute("width", Math.max(0, w - 4));
      b.val.setAttribute("x", left + w + 7);
      b.val.textContent = !known(r) || v < 1 ? "—" : ixK(v);
      const inside = w > b.name.getComputedTextLength() + 20;
      b.name.setAttribute("x", inside ? left + 10 : left + w + 58);
      b.name.classList.toggle("out", !inside);
    });
    const step = ixStep(xMax);
    chart.grid.replaceChildren(...Array.from({ length: Math.floor(xMax / step) + 1 }, (_, i) => {
      const gx = left + x(i * step);
      return sv("g", {}, sv("line", { x1: gx, x2: gx, y1: top, y2: geo.H - geo.bottom + 4 }), sv("text", { x: gx, y: geo.H - 6, "text-anchor": "middle" }, ixK(i * step)));
    }));
    const yi = Math.round(t);
    chart.yearText.textContent = years[yi];
    scrub.value = String(last ? Math.round((t / last) * 1000) : 1000);
    for (const [i, b] of [...ticks.children].entries()) b.classList.toggle("on", i === yi);
    const events = ixOvertakes(list, years), reached = events.filter(ev => ev.year <= years[yi]), latest = reached.at(-1);
    ticker.replaceChildren(...(latest ? [h("span", { class: "flag" }, "🏁"), h("b", {}, String(latest.year)),
      h("span", {}, ` ${latest.label} passed ${latest.passed.join(" and ")}`)] : [h("span", { class: "muted" }, last ? "Press play to watch the years race" : "One year so far")]));
    if (passes) passes.replaceChildren(...(events.length ? events.map(ev => h("li", { class: ev.year <= years[yi] ? "on" : "" },
      h("b", {}, String(ev.year)), ` ${ev.label} passed ${ev.passed.join(" and ")}`)) : [h("li", {}, "No passes in these years.")]));
    finish.hidden = t < last || !last;
    if (t >= last && last && !finish.childElementCount) cheer();
    if (t < last) finish.replaceChildren();
  }

  function cheer() {  // the biggest climber, first year to last
    const list = series(), rank = i => [...list].sort((a, b) => (b.values[i] ?? -1) - (a.values[i] ?? -1)).map(r => r.key);
    const first = rank(0), end = rank(last);
    const best = list.filter(r => r.values[0] != null && r.values[last] != null)
      .map(r => [r, first.indexOf(r.key) - end.indexOf(r.key)]).sort((a, b) => b[1] - a[1])[0];
    if (!best || best[1] <= 0) return;
    finish.replaceChildren(tuck("cheer", 46), h("span", {}, h("b", {}, best[0].label),
      ` climbed ${best[1]} place${best[1] > 1 ? "s" : ""}, from #${first.indexOf(best[0].key) + 1} to #${end.indexOf(best[0].key) + 1}!`));
  }
  function frame(now) {
    if (!playing) return;
    t = Math.min(last, t + (now - prev) / RACE_MS_PER_YEAR);
    prev = now;
    render();
    if (t >= last) { pause(); return; }
    raf = requestAnimationFrame(frame);
  }
  function play() { if (t >= last) t = 0; playing = true; prev = performance.now(); setPlayIcon(); raf = requestAnimationFrame(frame); }
  function pause() { playing = false; cancelAnimationFrame(raf); setPlayIcon(); }
  function set(i) { t = Math.max(0, Math.min(last, i)); render(); setPlayIcon(); }
  function setPlayIcon() {
    playBtn.innerHTML = playing
      ? '<svg class="ico" width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="4" width="4" height="16" rx="1.5"/><rect x="14" y="4" width="4" height="16" rx="1.5"/></svg>Pause'
      : '<svg class="ico" width="16" height="16" viewBox="0 0 24 24" fill="currentColor"><path d="M7 4.5v15a1 1 0 0 0 1.5.86l12-7.5a1 1 0 0 0 0-1.72l-12-7.5A1 1 0 0 0 7 4.5z"/></svg>'
        + (t >= last ? "Replay" : "Play");
    playBtn.setAttribute("aria-label", playing ? "Pause" : "Play");
  }
  playBtn.addEventListener("click", e => { e.stopPropagation(); playing ? pause() : play(); });
  scrub.addEventListener("input", () => { pause(); t = Number(scrub.value) / 1000 * last; render(); setPlayIcon(); });
  wagesBtn?.addEventListener("click", e => {
    e.stopPropagation();
    wages = !wages; wagesBtn.setAttribute("aria-checked", String(wages));
    finish.replaceChildren();
    box.replaceChildren(); draw(box, box.clientWidth, box.clientHeight);
  });
  for (const el of [scrub, ticks]) el.addEventListener("click", e => e.stopPropagation());
  setPlayIcon();
  const unmount = ixMount(box, draw);
  // it starts on its own the first time it scrolls into view (or at once, in the large view)
  const io = new IntersectionObserver(([entry]) => { if (entry.isIntersecting && !seen) { seen = true; if (!ixCalm() && last) play(); } }, { threshold: 0.5 });
  io.observe(host);
  return { passes, destroy: () => { pause(); io.disconnect(); unmount(); } };
}
