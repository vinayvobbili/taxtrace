// -- Insights: the money's story in pictures, from what taxtrace already saved (/api/insights works every figure out;
// the amounts show on this page only, never in the chat or to a model). Four tiles for the year shown, then a card per
// chart with its one line of "what this tells you"; a card opens large in the reading window, the chart beside how to
// read it and where this year's numbers came from, and the arrows step between charts. The years strip says which years
// are here and why any is missing; a chart with nothing to draw says why, in plain words.
let ixData = null, ixShown = null, ixCards = [], ixModal = null;
const ixYearNow = () => ixData?.years.find(y => y.year === ixShown) || null;
const EXPAND = '<svg class="ico" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/></svg>';

function raceTells(race) {  // the series that grew the most, first year to last
  if (race.missing || race.years.length < 2) return race.missing ? "No year has a whole return yet." : "One year so far: the race starts with a second.";
  const [a, b] = [0, race.years.length - 1];
  const best = race.series.filter(s => s.key !== "wages" && s.values[a] != null && s.values[b] != null)
    .sort((p, q) => (q.values[b] - q.values[a]) - (p.values[b] - p.values[a]))[0];
  return best ? `**${best.label}** grew the most besides wages: ${ixK(best.values[a])} in ${race.years[a]} to **${ixK(best.values[b])}** in ${race.years[b]}.`
    : `${race.years.length} years, ${race.years[a]} to ${race.years[b]}: press play to watch them.`;
}
function rentalTells(r) {
  if (r.missing) return "No rental on any return read so far.";
  const won = r.rows.filter(x => x.kept > 0).length, last = r.rows.at(-1);
  return `Rent beat the cash bills in **${won} of ${r.rows.length}** years; depreciation kept **${ixK(last.depreciation)}** untaxed in ${last.year}, and **${usd(last.accumulated)}** of it is taxed back on a sale.`;
}
function movesTells(p) {
  if (p.missing) return "No moves worked out yet.";
  const [top, ...rest] = p.moves, others = rest.reduce((s, m) => s + m.saving, 0);
  return `**${top.name}** saves about **${usd(top.saving)}**` + (rest.length ? (top.saving > others ? `, more than the other ${rest.length} together.` : `, of ${usd(top.saving + others)} in all.`) : ".");
}
const IX_CHARTS = [
  { id: "sankey", ico: "🌊", hue: "linear-gradient(135deg, #14b8a6, #6366f1)", title: "Where each dollar went", span: "full", height: 360, year: true,
    tells: (d, y) => y.sankey.missing ? `Not drawn for ${y.year}.` : `Of **${usd(y.sankey.total)}** that came in during ${y.year}, **${ixPct(y.sankey.take_home / y.sankey.total)} was take-home**; the taxes counted took ${ixPct(y.sankey.taxes / y.sankey.total)}.`,
    make: (host, d, y, big) => makeSankey(host, y, { big }),
    how: ["Each band is as wide as its dollars: follow one from the left to where it ended.",
      "The middle column is what was kept from tax (savings, bills, deductions) and what was taxed.",
      "Depreciation and the standard deduction cost nothing: their dollars flow on to take-home.",
      "A label with * is worked out from other lines; hover it for how."] },
  { id: "race", ico: "🏁", hue: "linear-gradient(135deg, #22c55e, #0ea5e9)", title: "The race, year by year", span: "wide", height: 380,
    tells: d => raceTells(d.race), make: (host, d, y, big) => makeRace(host, d.race, { big }),
    how: ["Green and blue bars came in; purple and pink ones were kept from tax.", "Press play, or drag the years; the flag calls out each pass.",
      "Only years with a whole return race. A dash means not known that year, never zero.", "The Wages switch brings wages in or leaves them out."] },
  { id: "waterfall", ico: "💧", hue: "linear-gradient(135deg, #0ea5e9, #6366f1)", title: "Refund or owed", span: "", height: 420, year: true,
    tells: (d, y) => { const f = y.waterfall; if (f.missing) return `Not drawn for ${y.year}.`;
      const ended = f.end >= 0 ? `Paid in **${usd(f.end)} more** than the year's tax: a refund.` : `Paid in **${usd(-f.end)} less** than the year's tax: still to pay.`;
      return ended + (f.estimated ? ` Without the estimated payments: **${f.end_without_estimates >= 0 ? usd(f.end_without_estimates) + " back" : usd(-f.end_without_estimates) + " due"}**.` : ""); },
    make: (host, d, y, big) => makeWaterfall(host, y, { big }),
    how: ["Left: everything that came in, down to the income the brackets apply to (line 15).",
      "Right: the tax, the credits, then what was paid in. Below the line is a refund; above it, a bill.",
      "With estimated payments, the switch shows the year without them."] },
  { id: "brackets", ico: "🪜", hue: "linear-gradient(135deg, #6366f1, #a855f7)", title: "How far up the brackets", span: "", height: 300, year: true,
    tells: (d, y) => { const s = y.brackets; if (s.missing) return `Not drawn for ${y.year}.`;
      return `The last dollar is taxed at **${ixPct(s.top_rate)}**, but overall it's **${ixPct(s.overall, 1)}**` + (s.room ? `; **${usd(s.room)} more** still fits at ${ixPct(s.top_rate)}.` : "."); },
    make: (host, d, y, big) => makeSteps(host, y, { big }),
    how: ["Each step is a bracket: as wide as its dollars, as tall as its rate.", "The income fills the steps from the left; only the last slice pays the top rate.",
      "The hatched stretch is the room before the next rate: where a Roth conversion or a bonus is still taxed at the same rate.",
      "The brackets are the IRS's published ones for the year (2021 to 2026)."] },
  { id: "rental", ico: "🏠", hue: "linear-gradient(135deg, #10b981, #84cc16)", title: "The rental's scorecard", span: "", height: 320,
    tells: d => rentalTells(d.rental), make: (host, d, y, big) => makeRental(host, d.rental, { big }),
    how: ["Each year: the rent on the left, the costs stacked on the right, depreciation hatched since no money left for it.",
      "Above each pair: what was taxed. Below: the depreciation taken so far, climbing.", "A sale taxes that depreciation back at up to 25%.",
      "A year marked * is still being built (projected)."] },
  { id: "moves", ico: "💡", hue: "linear-gradient(135deg, #f59e0b, #ec4899)", title: "Moves before the year ends", span: "", height: 300,
    tells: d => movesTells(d.moves), make: (host, d, y, big) => makeMoves(host, d.moves, { big }),
    how: ["Each bubble's area is the tax it saves, as `taxtrace moves` worked it out.",
      "Click a bubble to tick it off here; the total on the table drops. Nothing is saved: it's a what-if.", "Hover for what to do and by when."] },
];

// a one-year chart with no whole year to draw says so; the others draw what they have
const IX_NO_YEAR = "No year has a whole return yet: line 11, 15 or 24 is still missing (the years strip says which).";
const ixTellsOf = (c, y) => c.year && !y ? "Not drawn yet." : c.tells(ixData, y);
function ixMakeOf(c, host, y, big) {
  if (c.year && !y) { host.replaceChildren(ixMissing(IX_NO_YEAR)); return {}; }
  return c.make(host, ixData, y, big);
}

// where the year's numbers came from, and what's worked out or missing: the reading window's side
function ixSources(c, y) {
  const out = [];
  if (c.id === "race" || c.id === "rental") out.push("Each filed return as `taxtrace prior` read it (Form 1040, Schedule E, the depreciation schedule); the year being prepared from its builds.");
  else if (c.id === "moves") out.push("The moves `taxtrace moves` saved, as the Overview lists them.");
  else if (y) {
    out.push(y.kind === "filed" ? `The filed ${y.year} return: ${y.from.return}` : `${y.year}'s builds (\`taxtrace agi\`, \`taxtrace tax\`)${y.projected ? ", projected" : ""}`);
    if (y.from.payroll) out.push(`401(k), HSA, Social Security and Medicare: ${y.from.payroll}`);
    if (y.from.state) out.push(`State tax: ${y.from.state}`);
    for (const [k, how] of Object.entries(y.derived)) out.push(`Worked out, ${k.replace(/_/g, " ")}: ${how}`);
    for (const m of y.missing) out.push(`Missing: ${m}`);
  }
  return out;
}

function ixTiles(y) {
  if (!y) return [];
  const t = y.tiles, tile = (cls, ico, num, lbl, small) => h("div", { class: `stat ${cls}` }, h("div", { class: "num" }, num, small ? h("small", {}, small) : null),
    h("div", { class: "lbl" }, si(ico), lbl));
  return [t.take_home != null ? tile("t-left", "🏡", usd(t.take_home), "Take-home after the taxes counted", ixPct(t.take_home / t.gross)) : null,
    t.taxes != null ? tile("t-pace", "🧾", usd(t.taxes), t.taxes_counted.join(", "), ixPct(t.taxes / t.gross, 1)) : null,
    t.kept != null ? tile("t-budget", "🛡️", usd(t.kept), "Never taxed: savings, rental bills, deductions") : null,
    t.balance != null ? tile(t.balance >= 0 ? "t-over" : "t-owe", t.balance >= 0 ? "💸" : "📮", (t.balance >= 0 ? "+" : "−") + usd(Math.abs(t.balance)),
      t.balance >= 0 ? "Refund" : "Still to pay") : null].filter(Boolean);
}

function ixCard(c, i) {
  const y = ixYearNow();
  const body = h("div", { class: "ix-body", style: `height: ${c.height}px` });
  const open = html("button", { class: "ix-open", type: "button", "aria-label": `Open ${c.title} large`, title: "Open large" }, EXPAND);
  const card = h("article", { class: `card ix-card ${c.span}`, style: `--gg: ${c.hue}; --i: ${i}`, "data-id": c.id },
    h("div", { class: "ix-head" }, h("span", { class: "ix-ico" }, c.ico), h("h3", {}, c.title),
      c.year && y ? h("span", { class: "ix-yr" }, String(y.year) + (y.projected ? " · projected" : "")) : null, open),
    html("p", { class: "ix-tells" }, inline(ixTellsOf(c, y))), body);
  open.addEventListener("click", e => { e.stopPropagation(); ixOpen(i); });
  card.addEventListener("click", e => { if (!e.target.closest("button, input, [role=button], a")) ixOpen(i); });
  requestAnimationFrame(() => { c.live = ixMakeOf(c, body, y, false); card.classList.add("in"); });
  return card;
}

function ixOpen(i) {
  const dlg = openReader(IX_CHARTS, i, c => {
    ixModal?.destroy?.(); ixHide();
    const y = ixYearNow(), host = h("div", { class: "ix-mchart", style: `--gg: ${c.hue}` });
    ixModal = ixMakeOf(c, host, y, true);
    return { title: h("span", { class: "ix-rtitle" }, h("span", { class: "ix-ico", style: `--gg: ${c.hue}` }, c.ico), c.title), cls: "ix-reader",
      tags: c.year && y ? [h("span", { class: "tag sec" }, String(y.year) + (y.projected ? " · projected" : ""))] : [],
      main: [host],
      side: [h("h4", {}, "What this tells you"), html("p", { class: "ix-bigtells", style: `--gg: ${c.hue}` }, inline(ixTellsOf(c, y))),
        h("h4", {}, "How to read it"), h("ul", { class: "rd-list" }, c.how.map(x => html("li", {}, inline(x)))),
        ...(ixModal?.passes ? [h("h4", {}, "Every pass"), ixModal.passes] : []), ...(ixModal?.list ? [h("h4", {}, "The moves"), ixModal.list] : []),
        h("h4", {}, "Where the numbers came from"), h("ul", { class: "rd-list ix-real" }, ixSources(c, y).map(x => html("li", {}, inline(x))))] };
  }, { what: "chart" });
  dlg.addEventListener("close", () => { ixModal?.destroy?.(); ixModal = null; ixHide(); });
}

function ixYears(d) {  // the strip of years: each one's state, a click shows the year (or says why it's missing)
  const ico = { filed: "✅", projected: "🔮", built: "🧮", partial: "⚠️", none: "▫️" };
  return d.coverage.map(c => {
    const whole = d.years.some(y => y.year === c.year);
    return h("button", { class: `ix-chip s-${c.status}` + (c.year === ixShown ? " on" : ""), type: "button", "aria-pressed": String(c.year === ixShown),
      title: c.words + (c.file ? ` (${c.file})` : ""), onclick: () => whole ? ixShow(c.year) : ixWhy(d, c.year) }, h("span", {}, ico[c.status]), String(c.year));
  });
}
function ixWhy(d, year) {  // the years and what each has, in the reading window
  const at = d.coverage.findIndex(c => c.year === year);
  openReader(d.coverage, Math.max(0, at), c => ({ title: `${c.year}`, cls: "ix-reader-years",
    tags: [h("span", { class: "tag sec" }, { filed: "Filed return", projected: "Built, projected", built: "Built", partial: "Not complete", none: "Nothing yet" }[c.status])],
    main: [html("p", { class: "rd-lead" }, inline(c.words)), c.file ? h("p", { class: "how" }, c.file) : null],
    side: [tuck(c.status === "none" || c.status === "partial" ? "clipboard" : "chart", 92)] }), { what: "year" });
}

function ixShow(year) {
  ixShown = year;
  $("insights-year").value = String(year);
  $("insights-strip").replaceChildren(...ixYears(ixData));
  $("insights-tiles").replaceChildren(...ixTiles(ixYearNow()));
  const balance = ixYearNow()?.tiles?.balance;  // Tuck reacts to the year's refund or bill
  if (balance != null) tuckReact(balance >= 0 ? "refund" : "owe", $("insights-tiles"));
  for (const c of IX_CHARTS) c.live?.destroy?.();
  $("insights-cards").replaceChildren(...IX_CHARTS.map(ixCard));
}

function ixRender(d) {
  ixData = d;
  const empty = !d.years.length && d.rental.missing && d.moves.missing;
  $("insights-bar").hidden = empty;
  if (empty) {
    $("insights-tiles").replaceChildren();
    $("insights-cards").replaceChildren(tuckEmpty("chart", "Nothing to chart yet",
      "I draw your money's story once I've read a return. Bring the filed ones in and I'll chart every year!",
      "Import your filed returns on the Import screen, then run ", h("code", {}, "taxtrace prior"), ". This year joins once ",
      h("code", {}, "taxtrace agi"), " and ", h("code", {}, "taxtrace tax"), " have built it.", h("br"),
      h("a", { class: "btn go", href: "#import", style: "display:inline-block;margin-top:10px" }, "Import documents")));
    return;
  }
  const keep = d.years.some(y => y.year === ixShown) ? ixShown : d.shown;
  $("insights-year").replaceChildren(...d.years.map(y => h("option", { value: y.year }, `${y.year}${y.projected ? " (projected)" : y.kind === "filed" ? " (filed)" : ""}`)));
  $("insights-year").disabled = !d.years.length;
  ixShow(keep);
}

async function loadInsights() {
  const done = waiting($("insights-cards"), "insights", "Drawing your money's story", { skel: () => skelCards(6) });
  if (!$("insights-tiles").childElementCount) $("insights-tiles").replaceChildren(...skelCards(4, "stat"));
  if (!ixData) $("insights-bar").hidden = true;  // no years to pick until the first answer
  try {
    const d = await api("/api/insights");
    done();
    ixRender(d);
  } catch (e) {
    done();
    $("insights-tiles").replaceChildren();
    $("insights-cards").replaceChildren(oops(`Couldn't load the charts: ${e.message}`));
  }
}
$("insights-year").addEventListener("change", e => ixShow(Number(e.target.value)));
