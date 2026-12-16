// -- the Charts layout: a wide bar chart of budget against spent per line, the colour key, then a pie per line (a group's
// sub-lines under its name, the properties' lines too) and one of spending by group. Inline SVG, drawn from the same data.
let budgetLayout = "cards";
try { budgetLayout = localStorage.getItem("taxtrace-budget-layout") === "charts" ? "charts" : "cards"; } catch { /* fine */ }
// -- chart maths (pure: tested on their own)
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const niceMax = v => { v = finite(v) ? Math.max(Number(v), 1) : 1; const p = 10 ** Math.floor(Math.log10(v)), f = v / p; return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * p; };
const shorten = (s, n = 16) => s.length > n ? s.slice(0, n - 1) + "…" : s;
const tipOf = (x, verb = "spent") => `${x.name}: budget ${money(x.budget)}, ${verb} ${money(x.spent)}` +
  (finite(x.pct) ? ` (${pctText(x.pct)} ${verb === "received" ? "received" : "used"})` : "") + (finite(x.remaining) && verb !== "received" ? `, ${x.remaining < 0 ? "over by" : "left"} ${money(Math.abs(x.remaining))}` : "");
function barChart(lines) {  // budget (blue) and spent (amber, red when over) side by side per line
  const items = lines.filter(x => finite(x.budget) || finite(x.spent)), n = items.length;
  const W = Math.max(760, n * 74), H = 330, L = 56, R = 12, T = 14, B = 92, plot = H - T - B;
  const top = niceMax(Math.max(1, ...items.flatMap(x => [Number(x.budget) || 0, Number(x.spent) || 0])));
  const yOf = v => T + plot * (1 - Math.min(Math.max(Number(v) || 0, 0), top) / top), slot = (W - L - R) / Math.max(n, 1), bw = Math.min(slot * .34, 30);
  let svg = `<defs><linearGradient id="gBud" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#6366f1"/><stop offset="1" stop-color="#3b82f6"/></linearGradient>` +
    `<linearGradient id="gSpent" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f59e0b"/><stop offset="1" stop-color="#f97316"/></linearGradient>` +
    `<linearGradient id="gOver" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ef4444"/><stop offset="1" stop-color="#f97316"/></linearGradient></defs>`;
  for (let k = 0; k <= 4; k++) {
    const v = top * k / 4, y = yOf(v).toFixed(1);
    svg += `<line class="grid" x1="${L}" x2="${W - R}" y1="${y}" y2="${y}"/><text class="ax" x="${L - 8}" y="${(+y + 4).toFixed(1)}" text-anchor="end">${esc(money(v))}</text>`;
  }
  items.forEach((x, i) => {
    const x0 = L + slot * i + (slot - 2 * bw - 3) / 2, delay = Math.min(i * 40, 480), pay = `data-pay="${esc(x.name)}" data-group="${esc(x.group)}" tabindex="0" role="button"`;
    const tip = `data-tip="${esc(tipOf(x))}"`, hB = Math.max(0, yOf(0) - yOf(x.budget)), hS = Math.max(0, yOf(0) - yOf(x.spent));
    svg += `<rect class="bar" ${pay} ${tip} fill="url(#gBud)" x="${x0.toFixed(1)}" y="${yOf(x.budget).toFixed(1)}" width="${bw.toFixed(1)}" height="${hB.toFixed(1)}" rx="4" style="animation-delay:${delay}ms"/>` +
      `<rect class="bar" ${pay} ${tip} fill="url(${x.over ? "#gOver" : "#gSpent"})" x="${(x0 + bw + 3).toFixed(1)}" y="${yOf(x.spent).toFixed(1)}" width="${bw.toFixed(1)}" height="${hS.toFixed(1)}" rx="4" style="animation-delay:${delay + 60}ms"/>`;
    const cx = x0 + bw + 1.5, ly = H - B + 16;
    svg += `<text class="lab" transform="rotate(-38 ${cx.toFixed(1)} ${ly})" x="${cx.toFixed(1)}" y="${ly}" text-anchor="end">${esc(`${x.icon || ""} ${shorten(x.name)}`.trim())}</text>`;
  });
  return h("div", { class: "cbar-scroll" }, Object.assign(h("div", { class: "cbar-inner", style: `min-width:${W}px` }), {
    innerHTML: `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Budget against spent for each line">${svg}</svg>` }));
}
function pieSvg(slices, label) {  // a ring of slices: [{ value, color }]
  const total = slices.reduce((s, x) => s + (finite(x.value) && x.value > 0 ? Number(x.value) : 0), 0);
  let off = 0, rings = "";
  for (const s of slices) {
    if (!(finite(s.value) && s.value > 0) || !total) continue;
    const len = Number(s.value) / total * 100;
    rings += `<circle cx="21" cy="21" r="15.915" fill="none" stroke="${s.color}" stroke-width="6.2" stroke-dasharray="${len.toFixed(2)} ${(100 - len).toFixed(2)}" stroke-dashoffset="${(-off).toFixed(2)}"/>`;
    off += len;
  }
  return `<svg class="pie" viewBox="0 0 42 42" role="img" aria-label="${esc(label)}"><circle cx="21" cy="21" r="15.915" fill="none" stroke="var(--b-track)" stroke-width="6.2"/>${rings}</svg>`;
}
// a line's ring: spent amber over remaining green (an unspent line is a calm green ring), one red ring when over; rent fills green
function lineSlices(x, kind = "") {
  const income = kind === "income", over = !income && !!x.over, known = finite(x.budget) && Number(x.budget) > 0;
  const spent = finite(x.spent) ? Math.max(Number(x.spent), 0) : 0, left = known ? Math.max(Number(x.budget) - spent, 0) : 0;
  return over ? [{ value: 1, color: "var(--b-over)" }]
    : income ? [{ value: spent, color: "var(--b-ok)" }, { value: left, color: "var(--chip)" }]
      : known ? [{ value: spent, color: "var(--b-spent)" }, { value: left, color: "var(--b-ok)" }] : [{ value: spent, color: "var(--b-spent)" }];
}
// -- end of the chart maths
function pieCard(x, i, kind, onclick) {
  const income = kind === "income", over = !income && !!x.over, known = finite(x.budget) && Number(x.budget) > 0;
  const slices = lineSlices(x, kind), tip = tipOf(x, income ? "received" : "spent");
  const card = h("button", { class: `card cpie grp-${x.group}${income ? " income" : ""}${over ? " over" : ""}`, type: "button", "data-tip": tip, "aria-label": tip,
    style: `animation-delay:${Math.min(i * 35, 420)}ms`, onclick },
    h("div", { class: "cpie-t" }, h("span", { class: "cico", "aria-hidden": "true" }, x.icon || "•"), h("b", {}, x.name)),
    Object.assign(h("div", { class: "cpie-d" }), { innerHTML: pieSvg(slices, tip) }),
    h("div", { class: "cpie-n" }, "budget ", h("b", {}, money(x.budget)), income ? ", received " : ", spent ", h("b", { class: over ? "neg" : "" }, money(x.spent))));
  card.querySelector(".cpie-d").append(h("span", { class: over ? "neg" : "" }, known ? pctText(Number(x.spent) / Number(x.budget) * 100) : "—"));
  return card;
}
function chartsView(d, ytd) {
  const t = d.totals, lines = [...d.lines].sort((a, b) => (urgency(a) * 10 + GROUP_ORDER.indexOf(a.group)) - (urgency(b) * 10 + GROUP_ORDER.indexOf(b.group)));
  const anything = d.lines.some(x => (Number(x.budget) || 0) > 0 || (Number(x.spent) || 0) > 0);
  if (!anything) return h("div", { class: "card cempty" }, h("h3", {}, "Nothing to chart yet"),
    h("p", {}, "No lines have a budget or any spending in this period. Pick another month, or import a month's transactions."));
  const groupSlices = GROUP_ORDER.map(g => ({ value: Math.max(Number((d.groups[g] || {}).spent) || 0, 0), color: `var(--b-${g})` }));
  const groupTip = GROUP_ORDER.map(g => `${d.groups[g].label} ${money(d.groups[g].spent)}`).join(", ");
  const groupPie = h("div", { class: "card cpie static" }, h("div", { class: "cpie-t" }, h("span", { class: "cico", "aria-hidden": "true" }, "🥧"), h("b", {}, "Spending by group type")),
    Object.assign(h("div", { class: "cpie-d", "data-tip": groupTip }), { innerHTML: pieSvg(groupSlices, `Spending by group type: ${groupTip}`) }),
    h("div", { class: "cpie-n" }, "budget ", h("b", {}, money(t.budget)), ", spent ", h("b", {}, money(t.spent))));
  groupPie.querySelector(".cpie-d").append(h("span", {}, money(t.spent)));
  let n = 0;
  const pies = [groupPie];
  for (const x of lines) {
    if (!x.subs) { pies.push(pieCard(x, n++, "", () => paymentsModal(x.name, x.name, false, `grp-${x.group}`))); continue; }
    pies.push(h("div", { class: "cgroup", style: "grid-column: 1 / -1" }, h("span", { class: "cico", "aria-hidden": "true" }, x.icon || "•"), h("b", {}, x.name),
      h("span", { class: "badge" }, (d.groups[x.group] || { label: x.group }).label), h("span", { class: "cg-n" }, `budget ${money(x.budget)}, spent ${money(x.spent)}`)));
    for (const s of [...x.subs].sort((a, b) => urgency(a) - urgency(b))) {
      if (s.unsplit) continue;
      pies.push(pieCard(s, n++, "", () => paymentsModal(s.name, s.name, false, `grp-${s.group}`)));
    }
  }
  const props = (d.properties || []).map(p => {
    const pt = p.totals, cards = [...p.income, ...p.costs].map((x, i) => pieCard(x, i, x.kind, () => paymentsModal(x.name, x.name, false,
      `grp-${x.group}${x.kind === "income" ? " income" : ""}`, x.kind === "income" ? "received" : "spent")));
    const netPie = h("div", { class: "card cpie static grp-property income" }, h("div", { class: "cpie-t" }, h("span", { class: "cico", "aria-hidden": "true" }, p.icon || "🏘️"), h("b", {}, `${p.name}: net`)),
      Object.assign(h("div", { class: "cpie-d", "data-tip": `${p.name}: rent ${money(pt.income_received)}, costs ${money(pt.cost_spent)}, net ${money(pt.net)}` }),
        { innerHTML: pieSvg([{ value: Math.max(Number(pt.cost_spent) || 0, 0), color: "var(--b-spent)" }, { value: Math.max(Number(pt.net) || 0, 0), color: "var(--b-ok)" }], `${p.name}: net ${money(pt.net)}`) }),
      h("div", { class: "cpie-n" }, "rent ", h("b", {}, money(pt.income_received)), ", costs ", h("b", {}, money(pt.cost_spent)), ", net ", h("b", { class: Number(pt.net) < 0 ? "neg" : "" }, money(pt.net))));
    netPie.querySelector(".cpie-d").append(h("span", {}, money(pt.net)));
    return h("section", { class: "bsec" }, h("h2", { "data-ico": "🏘️" }, `${p.name} · rental`), h("div", { class: "cpies" }, netPie, ...cards));
  });
  return h("div", { class: "charts" },
    h("div", { class: "card cbar" }, h("div", { class: "mix-top" }, h("b", {}, "Budget against spent, per line"),
      h("span", {}, `${d.label}`)), barChart(lines),
      h("div", { class: "key ckey" }, h("span", {}, h("i", { class: "k-bud" }), ytd ? "Budget so far" : "Budget"), h("span", {}, h("i", { class: "k-spent" }), "Spent"),
        h("span", {}, h("i", { class: "k-over" }), "Over the budget"), h("span", {}, h("i", { class: "k-ok" }), "Remaining"),
        GROUP_ORDER.map(g => h("span", { class: `grp-${g}` }, h("i"), d.groups[g].label)))),
    h("section", { class: "bsec" }, h("h2", { "data-ico": "🧾" }, `Spending lines${t.over ? ` · ${t.over} over` : ""}`), h("div", { class: "cpies" }, pies)),
    props);
}
const btip = Object.assign(document.createElement("div"), { className: "btip", hidden: true });  // the charts' hover tooltip
document.body.append(btip);
$("budget-body").addEventListener("mouseover", e => { const el = e.target.closest("[data-tip]"); if (el) { btip.textContent = el.dataset.tip; btip.hidden = false; } });
$("budget-body").addEventListener("mousemove", e => { if (!btip.hidden) { btip.style.left = `${Math.max(8, Math.min(e.clientX + 14, innerWidth - btip.offsetWidth - 8))}px`; btip.style.top = `${e.clientY + 16}px`; } });
$("budget-body").addEventListener("mouseout", e => { if (e.target.closest("[data-tip]")) btip.hidden = true; });
$("budget-body").addEventListener("click", e => {
  const bar = e.target.closest("[data-pay]");
  if (bar) paymentsModal(bar.dataset.pay, bar.dataset.pay, false, `grp-${bar.dataset.group}`);
});
$("budget-body").addEventListener("keydown", e => {
  const bar = e.target.closest("[data-pay]");
  if (bar && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); paymentsModal(bar.dataset.pay, bar.dataset.pay, false, `grp-${bar.dataset.group}`); }
});
function setLayout(l) {
  budgetLayout = l;
  try { localStorage.setItem("taxtrace-budget-layout", l); } catch { /* fine */ }
  for (const b of $("budget-layout").children) { b.classList.toggle("on", b.dataset.l === l); b.setAttribute("aria-pressed", String(b.dataset.l === l)); }
  if (budgetData) renderBudget(budgetData);
}
$("budget-layout").addEventListener("click", e => { const b = e.target.closest("button"); if (b) setLayout(b.dataset.l); });
function renderBudget(d) {
  budgetData = d;
  for (const b of $("budget-layout").children) { b.classList.toggle("on", b.dataset.l === budgetLayout); b.setAttribute("aria-pressed", String(b.dataset.l === budgetLayout)); }
  $("budget-demo").setAttribute("aria-checked", String(budgetDemo));
  $("budget-demo-note").hidden = !budgetDemo;
  if (d.source === "none") { budgetEmpty(d); return; }
  const ytd = d.view === "ytd", t = d.totals;
  for (const b of $("budget-span").children) b.classList.toggle("on", (b.dataset.v === "ytd") === ytd);
  const months = d.available.length ? d.available : d.months.map(m => ({ month: m, label: m, trial: false }));
  $("budget-month").replaceChildren(...months.map(m => h("option", { value: m.month, selected: !ytd && m.month === d.view }, m.label)));
  $("budget-month").disabled = ytd;
  $("budget-where").textContent = `${d.label}${budgetDemo ? " · a made-up household" : d.folder ? ` · from ${d.folder}` : ""}`
    + (ytd ? "" : d.trial ? ". A trial month: never counted in the year." : "")
    + (d.rows ? "" : ". No actuals imported for this period yet: the budget is shown, nothing spent.")
    + (!ytd && budgetView !== d.view && !budgetView ? ` Nothing from ${d.year} is imported yet, so this is the latest month.` : "");
  $("budget-stats").replaceChildren(
    h("div", { class: "stat t-budget" }, h("div", { class: "num" }, money(t.budget)), h("div", { class: "lbl" }, si("📊"),
      ytd ? `budget so far · ${money(t.monthly)}/month · ${money(t.yearly)} a year` : `budget for the month · ${money(t.yearly)} a year`)),
    h("div", { class: "stat t-spent" }, h("div", { class: "num" }, money(t.spent)), h("div", { class: "lbl" }, si("💸"),
      ytd ? `spent · avg ${money(t.avg)} a month` : `spent · ${pctText(t.pct)} of the budget`)),
    h("div", { class: "stat t-left" + (t.remaining < 0 ? " neg" : "") }, h("div", { class: "num" }, money(Math.abs(t.remaining))),
      h("div", { class: "lbl" }, si("👛"), t.remaining < 0 ? "over the budget" : "left to spend")),
    h("div", { class: "stat t-pace" }, h("div", { class: "num" }, pctText(t.pace)), h("div", { class: "lbl" }, si("⏱️"),
      t.pace == null ? "pace vs plan" : t.pace > 100 ? "pace vs plan: ahead of it" : "pace vs plan: within it")),
    h("div", { class: "stat t-over" + (t.over ? " bad" : "") }, h("div", { class: "num" }, t.over, h("small", {}, `/ ${d.lines.length}`)),
      h("div", { class: "lbl" }, si("🚩"), `lines over budget${t.near ? ` · ${t.near} near` : ""}`)));
  if (budgetLayout === "charts") { $("budget-body").replaceChildren(chartsView(d, ytd)); return; }
  const spentIn = g => Math.max(Number((d.groups[g] || {}).spent) || 0, 0);
  const total = GROUP_ORDER.reduce((s, g) => s + spentIn(g), 0);
  const mix = h("div", { class: "mixbar", role: "img", "aria-label": "Spending by group" }, GROUP_ORDER.filter(g => spentIn(g) > 0).map(g => {
    const seg = h("i", { class: `grp-${g}`, style: "width:0", title: `${d.groups[g].label}: ${money(d.groups[g].spent)}` });
    requestAnimationFrame(() => requestAnimationFrame(() => { seg.style.width = `${(spentIn(g) / total * 100).toFixed(2)}%`; }));
    return seg;
  }));
  const order = x => urgency(x) * 10 + GROUP_ORDER.indexOf(x.group);
  const lines = [...d.lines].sort((a, b) => order(a) - order(b));
  $("budget-body").replaceChildren(
    h("div", { class: "card mix" }, h("div", { class: "mix-top" }, h("b", {}, "Where our money goes"),
      h("span", {}, `${money(t.spent)} on the lines${t.funds_spent ? `, ${money(t.funds_spent)} from the funds` : ""}`)),
      mix, h("div", { class: "key" }, GROUP_ORDER.map(g => h("span", { class: `grp-${g}` }, h("i"), d.groups[g].label,
        h("em", {}, `${money(d.groups[g].spent)} of ${money(d.groups[g].budget)}`))))),
    h("section", { class: "bsec" }, h("h2", { "data-ico": "🧾" }, `Spending lines${t.over ? ` · ${t.over} over` : ""}`),
      h("div", { class: "blist", id: "budget-lines" }, budgetLines(lines, ytd))),
    d.funds.length ? h("section", { class: "bsec" }, h("h2", { "data-ico": "🏦" }, "Sinking funds"),
      h("div", { class: "blines", id: "budget-funds" }, d.funds.map(fundCard))) : [],
    (d.properties || []).length ? h("section", { class: "bsec", id: "budget-properties" }, h("h2", { "data-ico": "🏘️" }, "Properties"),
      h("div", { class: "blist" }, d.properties.map((p, i) => propertyBlock(p, i, ytd)))) : [],
    h("section", { class: "bsec" }, h("h2", { "data-ico": "📎" }, "Not in the lines"), otherCards(d.other)));
}
// -- the Sheet badge: does the spreadsheet's copy of the budget (CSV exports, mapped in sheet-map.toml) still match the
// budget file? Asked apart from the page, never waited for; any trouble reads as "Sheet check unavailable".
let sheetDemoDiffers = false, sheetData = null;
const sheetDay = iso => { const [y, m, d] = String(iso || "").split("-").map(Number); const t = new Date(y, m - 1, d);
  return Number.isNaN(t.getTime()) ? "" : t.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }); };
function sheetLines(d) {  // how many lines the differences touch
  return new Set([...(d.diffs || []).map(x => x.line), ...(d.only_sheet || []), ...(d.only_taxtrace || [])]).size;
}
function renderSheetBadge(d) {
  sheetData = d && typeof d === "object" ? d : { state: "unavailable", reason: "no answer" };
  const el = $("budget-sheet"), when = sheetDay(sheetData.exported);
  const state = sheetData.state === "in_sync" || sheetData.state === "differs" ? sheetData.state : "unavailable";
  const n = sheetLines(sheetData);
  el.dataset.state = state;
  el.querySelector("span").textContent = state === "in_sync" ? "Sheet in sync" : state === "differs" ? `Sheet differs: ${n} line${n === 1 ? "" : "s"}` : "Sheet check unavailable";
  el.title = state === "unavailable" ? sheetData.reason || "No Sheet export to compare with yet" :
    `Compared with the Sheet export of ${when || "an unknown date"}. Click for details and how to refresh it.`;
  el.hidden = false;
  $("budget-sheet-demo").hidden = !budgetDemo;
  $("budget-sheet-demo").textContent = sheetDemoDiffers ? "Demo: show the Sheet in sync" : "Demo: show a Sheet that differs";
}
function sheetBody(d) {
  const when = sheetDay(d.exported), diffs = d.diffs || [], onlyS = d.only_sheet || [], onlyT = d.only_taxtrace || [];
  const refresh = h("p", { class: "how" }, h("b", {}, "To refresh: "), d.refresh || "Export the Sheet's tabs as CSV over the files in budget/sheet-exports/, then run taxtrace budget check.");
  if (d.state !== "in_sync" && d.state !== "differs")
    return h("div", { class: "bbasis" }, h("p", { class: "none" }, "Nothing to compare yet."), h("p", { class: "how" }, d.reason || "There is no Sheet export or map."), refresh);
  const counts = `${finite(d.lines) ? d.lines : "—"} lines and ${finite(d.values) ? d.values : "—"} figures compared`;
  return h("div", { class: "bbasis" },
    h("p", {}, d.state === "in_sync" ? `The Sheet and the budget file agree: ${counts}.` : `${counts}; ${sheetLines(d)} line${sheetLines(d) === 1 ? "" : "s"} differ.`),
    diffs.length ? h("table", { class: "sheetd" }, h("thead", {}, h("tr", {}, h("th", {}, "Line"), h("th", {}, "When"), h("th", { class: "n" }, "Sheet"),
      h("th", { class: "n" }, "taxtrace"), h("th", { class: "n" }, "Difference"))),
      h("tbody", {}, diffs.map(x => h("tr", {}, h("td", {}, x.line), h("td", {}, x.period), h("td", { class: "n" }, cents(x.sheet)),
        h("td", { class: "n" }, cents(x.taxtrace)), h("td", { class: "n diff" }, cents(x.difference)))))) : null,
    onlyS.length ? [h("p", { class: "none" }, "Only in the Sheet"), h("ul", { class: "sheetl" }, onlyS.map(x => h("li", {}, x)))] : null,
    onlyT.length ? [h("p", { class: "none" }, "Only in taxtrace"), h("ul", { class: "sheetl" }, onlyT.map(x => h("li", {}, x)))] : null,
    h("p", { class: "how" }, when ? `Sheet export read: ${when}.` : "Sheet export date unknown."), refresh);
}
async function loadSheetCheck() {
  try { renderSheetBadge(await api("/api/budget/sheet?" + new URLSearchParams(budgetDemo ? { demo: "1", ...(sheetDemoDiffers ? { differs: "1" } : {}) } : {}))); }
  catch { renderSheetBadge({ state: "unavailable", reason: "The Sheet check couldn't be asked." }); }
}
$("budget-sheet").addEventListener("click", () => { if (sheetData) openModal({ title: "Sheet check", sub: "The Sheet's copy of the budget against this one", body: sheetBody(sheetData) }); });
$("budget-sheet-demo").addEventListener("click", () => { sheetDemoDiffers = !sheetDemoDiffers; loadSheetCheck(); });
async function loadBudget() {
  loadSheetCheck();  // not awaited: the badge fills in when it can
  loadCash();  // likewise: its own section above the lines
  const done = waiting($("budget-body"), "budget", "Adding up the budget", { skel: () => [h("div", { class: "skel-grid", "aria-hidden": "true" }, skelCards(6))] });
  try { renderBudget(await api("/api/budget?" + budgetQuery()).finally(done)); }
  catch (e) { budgetLoaded = false; $("budget-body").replaceChildren(oops(`Couldn't load the budget: ${e.message}`)); }
}
function setDemo(on) {
  budgetDemo = on; budgetView = "";
  try { localStorage.setItem("taxtrace-budget-demo", on ? "1" : "0"); } catch { /* fine */ }
  loadBudget();
}
$("budget-demo").addEventListener("click", () => setDemo(!budgetDemo));
$("budget-span").addEventListener("click", e => {
  const b = e.target.closest("button");
  if (!b || !budgetData) return;
  budgetView = b.dataset.v === "ytd" ? "ytd" : ($("budget-month").value || (budgetData.available.at(-1) || {}).month || "");
  loadBudget();
});
$("budget-month").addEventListener("change", e => { budgetView = e.target.value; loadBudget(); });
