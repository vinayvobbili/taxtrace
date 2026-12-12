// The Insights screen: four tiles, then a card per chart, each with its one-line "what this tells you". A card opens
// large on click, in a dialog with the chart beside how to read it and where the real numbers would come from; the
// arrows step between charts. The other tabs are stand-ins: this mock is only the new screen.
function inline(text) {  // **bold** in a chart's line, after escaping
  return text.replace(/[&<>]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
}
function html(tag, attrs, markup) { const el = h(tag, attrs); el.innerHTML = markup; return el; }

const F = ixYear(IX_DATA), RENT = ixRental(IX_DATA.rental), MOVES = ixMoves(IX_DATA);
const taxes = F.federal + F.state + F.fica;
const EXPAND = '<svg class="ico" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/></svg>';

const CHARTS = [
  { id: "sankey", ico: "🌊", hue: "linear-gradient(135deg, #14b8a6, #6366f1)", title: "Where each dollar went", span: "full", height: 360,
    tells: `Of **${usd(F.gross)}** that came in, **${pct(F.takeHome / F.gross)} was take-home**; taxes of every kind took ${pct(taxes / F.gross)}.`,
    make: (host, big) => ({ destroy: mount(host, (b, w, hh) => drawSankey(b, w, hh, { first: !host.dataset.drawn && (host.dataset.drawn = "1") })) }),
    how: ["Each band is as wide as its dollars: follow one from the left to where it ended.",
      "The middle column is what was kept from tax (savings, bills, deductions) and what was taxed.",
      "Depreciation and the standard deduction cost nothing: their dollars flow on to take-home.",
      "Hover a band or a box for its amount and share."],
    real: ["Wages and the 401(k): the W-2s (boxes 1, 5 and 12 code D), or the latest pay stub projected.",
      "Rent, its bills and depreciation: the year's Schedule E build.",
      "Federal tax: the tax build (lines 16 to 24); state tax: the D-400 build; Social Security and Medicare: W-2 boxes 4 and 6."] },
  { id: "race", ico: "🏁", hue: "linear-gradient(135deg, #22c55e, #0ea5e9)", title: "The race, 2021 to 2026", span: "wide", height: 380,
    tells: "**Rent** came from nothing in 2021 to second place by 2023, behind only the standard deduction.",
    make: (host, big) => makeRace(host, { big }),
    how: ["Green and blue bars came in; purple and pink ones were kept from tax.",
      "Press play, or drag the years; the flag line calls out each pass.",
      "Wages are left out at first: they're seven times the next bar. The switch brings them in."],
    real: ["Every past year: the filed returns in prior-returns (Form 1040's income lines, Schedule E, the depreciation schedule).",
      "This year: what's been read so far, projected to December 31."] },
  { id: "waterfall", ico: "💧", hue: "linear-gradient(135deg, #0ea5e9, #6366f1)", title: "Refund or owed", span: "", height: 420,
    tells: `Paid in **${usd(F.refund)} more** than the year's tax, so it comes back as a refund. Skip the estimate and **${usd(IX_DATA.now.estimates - F.refund)} is due** instead.`,
    make: (host, big) => makeWaterfall(host, { big }),
    how: ["Left: everything that came in, down to the income the brackets apply to.",
      "Right: the tax on it, the credit, then what was paid in. Below the line is a refund; above it, a bill.",
      "The switch shows the year without the estimated payment."],
    real: ["The AGI and tax builds (Form 1040 lines 11 to 24), withholding from the W-2s or the pay stub, estimated payments from the estimates build."] },
  { id: "brackets", ico: "🪜", hue: "linear-gradient(135deg, #6366f1, #a855f7)", title: "How far up the brackets", span: "", height: 300,
    tells: `The last dollar is taxed at **${pct(F.topRate)}**, but overall it's **${pct(F.onIncome / F.taxable, 1)}**; **${usd(F.room)} more** still fits at ${pct(F.topRate)}.`,
    make: (host, big) => ({ destroy: mount(host, (b, w, hh) => drawBrackets(b, w, hh, { big })) }),
    how: ["Each step is a bracket: as wide as its dollars, as tall as its rate.",
      "The income fills the steps from the left; only the last slice pays the top rate.",
      "The hatched stretch is the room before the next rate: where a Roth conversion or a bonus is still taxed at 22%."],
    real: ["The taxable income from the tax build (line 15) and the year's brackets, which taxtrace already keeps for 2025 and 2026."] },
  { id: "rental", ico: "🏠", hue: "linear-gradient(135deg, #10b981, #84cc16)", title: "The duplex's scorecard", span: "", height: 320,
    tells: `Rent beats the bills every year, and depreciation keeps **${usdK(RENT.at(-1).depreciation)} a year** untaxed; **${usd(RENT.at(-1).accumulated)}** of it is taxed back on a sale.`,
    make: (host, big) => makeRental(host, { big }),
    how: ["Each year: the rent on the left, the costs stacked on the right, depreciation hatched since no money left for it.",
      "Above each pair: what was taxed. Below: the depreciation taken so far, climbing.",
      "A sale taxes that depreciation back at up to 25%."],
    real: ["Past years: each filed Schedule E (lines 3 to 20) and the depreciation schedule's prior and current columns.",
      "This year: the Schedule E build (answers, the 1098, the landlord policy, depreciation rolled forward)."] },
  { id: "moves", ico: "💡", hue: "linear-gradient(135deg, #f59e0b, #ec4899)", title: "Moves before Dec 31", span: "", height: 300,
    tells: `**${MOVES[0].name}** saves about **${usd(MOVES[0].saving)}**, more than the other four together.`,
    make: (host, big) => makeMoves(host, { big }),
    how: ["Each bubble's area is the tax it saves at the household's own rates (22% federal plus the state's 4%).",
      "Click a bubble to mark the move done; the total on the table drops.",
      "Hover for what to do and by when."],
    real: ["The moves build: its ranked moves, amounts, savings and deadlines, as the Overview's Moves list shows today."] },
];

// -- the tiles
function tiles() {
  const t = (cls, ico, num, lbl, small) => h("div", { class: `stat ${cls}` }, h("div", { class: "num" }, num, small ? h("small", {}, small) : null),
    h("div", { class: "lbl" }, h("span", { class: "si" }, ico), lbl));
  return [t("t-left", "🏡", usd(F.takeHome), "Take-home after every tax", pct(F.takeHome / F.gross)),
    t("t-pace", "🧾", usd(taxes), "Federal, state, Social Security and Medicare", pct(taxes / F.gross, 1)),
    t("t-budget", "🛡️", usd(F.pretax + F.rentCash + F.depreciation + F.standard), "Never taxed: savings, rental bills, deductions"),
    t("t-over", "💸", "+" + usd(F.refund), "Refund coming back")];
}

// -- the cards: a skeleton first, then each chart as its data "arrives"
function cards() {
  return CHARTS.map((c, i) => {
    const body = h("div", { class: "ix-body", style: `height: ${c.height}px` }, h("div", { class: "ix-skel" }));
    const open = html("button", { class: "ix-open", type: "button", "aria-label": `Open ${c.title} large`, title: "Open large" }, EXPAND);
    const card = h("article", { class: `card ix-card ${c.span}`, style: `--gg: ${c.hue}; --i: ${i}`, "data-id": c.id },
      h("div", { class: "ix-head" }, h("span", { class: "ix-ico" }, c.ico), h("h3", {}, c.title), open),
      html("p", { class: "ix-tells" }, inline(c.tells)), body);
    open.addEventListener("click", e => { e.stopPropagation(); openChart(i, open); });
    card.addEventListener("click", e => { if (!e.target.closest("button, input, [role=button], a")) openChart(i, open); });
    setTimeout(() => { c.live = c.make(body, false); card.classList.add("in"); }, calm() ? 0 : 200 + i * 160);
    return card;
  });
}

// -- the large view: one dialog, the chart beside its reading; arrows and the keys step between charts
let modalAt = 0, modalLive = null, modalFrom = null;
const modal = h("dialog", { class: "ix-modal", "aria-labelledby": "ix-m-title" });
document.body.append(modal);
function openChart(i, from) {
  modalFrom = from || modalFrom;
  modalAt = (i + CHARTS.length) % CHARTS.length;
  const c = CHARTS[modalAt];
  modalLive?.destroy?.();
  hideTip();
  const chartHost = h("div", { class: "ix-mchart" });
  const prev = html("button", { class: "ix-nav", type: "button", "aria-label": "Previous chart" }, "‹");
  const next = html("button", { class: "ix-nav", type: "button", "aria-label": "Next chart" }, "›");
  const close = h("button", { class: "ix-x", type: "button", "aria-label": "Close" }, "×");
  prev.onclick = () => openChart(modalAt - 1); next.onclick = () => openChart(modalAt + 1); close.onclick = () => modal.close();
  const side = h("aside", { class: "ix-side" },
    h("h4", {}, "What this tells you"), html("p", { class: "ix-bigtells" }, inline(c.tells)),
    h("h4", {}, "How to read it"), h("ul", {}, c.how.map(x => h("li", {}, x))));
  modal.style.setProperty("--gg", c.hue);
  modal.replaceChildren(h("div", { class: "ix-mhead" }, h("span", { class: "ix-ico" }, c.ico), h("h3", { id: "ix-m-title" }, c.title),
    h("span", { class: "ix-count" }, `${modalAt + 1} of ${CHARTS.length}`), prev, next, close),
  h("div", { class: "ix-mbody" }, chartHost, side));
  if (!modal.open) modal.showModal();
  modalLive = c.make(chartHost, true);
  if (modalLive?.passes) side.append(h("h4", {}, "Every pass"), modalLive.passes);
  if (modalLive?.list) side.append(h("h4", {}, "The moves"), modalLive.list);
  side.append(h("h4", {}, "In the real app, from"), h("ul", { class: "ix-real" }, c.real.map(x => h("li", {}, x))));
  close.focus();
}
modal.addEventListener("close", () => { modalLive?.destroy?.(); modalLive = null; hideTip(); modalFrom?.focus(); });
modal.addEventListener("click", e => { if (e.target === modal) modal.close(); });  // the backdrop
modal.addEventListener("keydown", e => {
  if (e.target.matches("input")) return;
  if (e.key === "ArrowRight") { e.preventDefault(); openChart(modalAt + 1); }
  if (e.key === "ArrowLeft") { e.preventDefault(); openChart(modalAt - 1); }
});

// -- the tabs: Insights is real here; the others say what they are
function route() {
  const view = (location.hash.slice(1) || "insights").replace(/[^a-z]/g, "");
  const known = ["home", "import", "entry", "budget", "insights"].includes(view) ? view : "insights";
  for (const v of document.querySelectorAll(".view")) v.hidden = v.id !== `view-${known}`;
  for (const a of document.querySelectorAll(".tabs a")) {
    if (a.dataset.view === known) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  }
}
addEventListener("hashchange", route);

$("insights-tiles").replaceChildren(...tiles());
$("insights-cards").replaceChildren(...cards());
$("view-insights").querySelector(".pagehead").append(tuck("hello", 84));
route();
