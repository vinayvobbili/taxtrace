// -- the budget: each line against what was spent, for the year to date (the default) or a month, from the workspace's
// budget folder, or a made-up household with Demo data. Amounts per line only; a line's payments load when opened.
const GROUP_ORDER = ["fixed", "essentials", "family", "discretionary"];
// -- number formatters: a missing, empty or non-finite value reads as a dash, never NaN or Infinity
const finite = v => v != null && v !== "" && typeof v !== "boolean" && Number.isFinite(Number(v));
const money = v => !finite(v) ? "—" : `${Number(v) < 0 ? "−" : ""}$${Math.abs(Number(v)).toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
const cents = v => !finite(v) ? "—" : `${Number(v) < 0 ? "−" : ""}$${Math.abs(Number(v)).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const pctText = v => !finite(v) ? "—" : `${Math.round(Number(v))}%`;
// the share of `whole` that `part` is, 0 to 1 (spending against no budget at all fills the bar), or null with nothing to say
const ratio = (part, whole) => !finite(part) ? null : finite(whole) && Number(whole) > 0 ? Math.max(0, Math.min(Number(part) / Number(whole), 1)) : Number(part) > 0 ? 1 : 0;
// -- end of the number formatters
let budgetDemo = false, budgetView = "", budgetData = null;
try { budgetDemo = localStorage.getItem("taxtrace-budget-demo") === "1"; } catch { /* fine */ }
function budgetQuery(extra = {}) {
  return new URLSearchParams({ ...(budgetView ? { view: budgetView } : {}), ...(budgetDemo ? { demo: "1" } : {}), ...extra });
}
function donut(part, whole, kind = "") {  // a ring: amber spent over green left, red when over; a fund's ring fills green
  const filled = ratio(part, whole) ?? 0, known = finite(whole) && Number(whole) > 0 && finite(part);
  const calm = kind === "fund" || kind === "income";  // a fund's or rent's ring fills green and is never an alarm
  const over = !calm && finite(whole) && finite(part) && Number(whole) >= 0 && Number(part) > Number(whole);
  const text = known ? `${Math.round(Number(part) / Number(whole) * 100)}%` : "—";
  const el = h("div", { class: `donut ${kind}${over ? " over" : ""}`, role: "img",
    "aria-label": known ? `${text} ${kind === "fund" ? "of the target" : kind === "income" ? "received" : "used"}` : "no budget" });
  el.innerHTML = `<svg viewBox="0 0 42 42"><circle class="track" cx="21" cy="21" r="15.915"/><circle class="arc" cx="21" cy="21" r="15.915" stroke-dasharray="0 100"/></svg>`;
  el.append(h("span", {}, text));
  requestAnimationFrame(() => requestAnimationFrame(() => el.querySelector(".arc").setAttribute("stroke-dasharray", `${(filled * 100).toFixed(1)} ${(100 - filled * 100).toFixed(1)}`)));
  return el;
}
function meter(part, whole, kind = "") {
  const filled = ratio(part, whole) ?? 0, bar = h("i", { style: "width:0" });
  requestAnimationFrame(() => requestAnimationFrame(() => { bar.style.width = `${(filled * 100).toFixed(1)}%`; }));
  const over = kind !== "income" && finite(part) && finite(whole) && Number(part) > Number(whole);
  return h("div", { class: "meter" + (kind === "income" ? " inc" : "") + (over ? " over" : "") }, bar);
}
function fig(label, value, cls = "") { return h("div", {}, h("dt", {}, label), h("dd", { class: cls }, value)); }
// -- one modal for the cards' info icons: a native <dialog> (Esc closes it, the page behind is inert and focus stays
// inside), closed too by its x or a click on the backdrop; focus goes back to the icon that opened it
function openModal({ title, sub, body, group = "" }) {
  const opener = document.activeElement;
  const dlg = h("dialog", { class: `bmodal ${group}`, "aria-labelledby": "bmodal-title" });
  const x = h("button", { class: "bmodal-x", type: "button", "aria-label": "Close" }, "×");
  dlg.append(h("div", { class: "bmodal-head" }, h("div", {}, h("h3", { id: "bmodal-title" }, title), sub ? h("p", {}, sub) : null), x),
    h("div", { class: "bmodal-body" }, body));
  x.addEventListener("click", () => dlg.close());
  dlg.addEventListener("click", e => { if (e.target === dlg) dlg.close(); });
  dlg.addEventListener("close", () => { dlg.remove(); if (opener && opener.isConnected) opener.focus(); });
  document.body.append(dlg);
  dlg.showModal();
  return dlg;
}
function nameRow(name, ...icons) { return h("div", { class: "bnamerow" }, h("b", {}, name), ...icons); }
function iBtn(kind, label, tip, onclick) {
  return h("button", { class: `ibtn ${kind}`, type: "button", title: tip, "aria-label": label, onclick }, kind === "pay" ? "≡" : "i");
}
const monthText = m => { const [y, n] = String(m).split("-").map(Number); const d = new Date(y, n - 1, 1);
  return Number.isNaN(d.getTime()) ? String(m) : d.toLocaleString("en-US", { month: "short", year: "numeric" }); };
function basisBody(x) {
  const b = x.basis;
  if (!b) return h("div", { class: "bbasis" }, h("p", { class: "none" }, "No basis recorded yet."),
    h("p", { class: "how" }, "A basis says how this budget was set and which past payments it came from. Add one with ",
      h("code", {}, `taxtrace budget basis "${x.name}" --method "..." --period "..." --items-from <file>`),
      ", or a ", h("code", {}, "basis"), " table under the line in the budget file."));
  const months = b.months || 0, avg = !finite(b.amount_per_month) && months && finite(b.total) ? b.total / months : null;
  const groups = new Map();
  for (const i of b.items) groups.set(i.payee, [...(groups.get(i.payee) || []), i]);
  return h("div", { class: "bbasis" },
    h("dl", { class: "bfig" }, fig("Budget", finite(x.monthly) ? `${money(x.monthly)} / month` : money(x.budget)),
      fig("Basis", finite(b.amount_per_month) ? `${money(b.amount_per_month)} / month` : avg != null ? `${money(avg)} / month` : "—"),
      fig("Period", b.period || (months ? `${months} month${months === 1 ? "" : "s"}` : "—"))),
    avg != null ? h("p", { class: "how" }, `No monthly figure was recorded, so ${money(avg)} is the average of the ${months} month${months === 1 ? "" : "s"} of payments below.`) : null,
    b.method ? h("p", {}, h("b", {}, "Method: "), b.method) : h("p", { class: "how" }, "No method recorded."),
    b.note ? h("p", {}, h("b", {}, "Note: "), b.note) : null,
    b.items.length ? h("div", { class: "blist-pay" }, [...groups].map(([payee, rows]) => h("div", { class: "bgrp" },
      h("div", { class: "bgrp-h" }, h("span", {}, payee), h("span", {}, cents(rows.reduce((s, r) => s + Number(r.amount), 0)))),
      rows.map(r => h("div", { class: "bgrp-r" }, h("span", {}, monthText(r.month)), h("span", {}, cents(r.amount)))))))
      : h("p", { class: "how" }, "No past payments recorded."),
    b.items.length ? h("div", { class: "btotal" }, h("span", {}, `${b.items.length} past payment${b.items.length === 1 ? "" : "s"}`),
      h("b", {}, cents(b.total))) : null,
    h("div", { class: "btotal res" }, h("span", {}, "Resulting monthly budget"),
      h("b", {}, finite(x.monthly) ? money(x.monthly) : money(x.budget))));
}
function basisBtn(x) {
  return iBtn("basis", `How the ${x.name} budget was set`, "How this budget was set", () =>
    openModal({ title: x.name, sub: "How this budget was set", body: basisBody(x), group: x.group ? `grp-${x.group}` : "" }));
}
// the Spent figure's info icon: the payments behind it for the selected view, in the same dialog as the basis. `ownOnly`
// is a parent's own payments (its "Not split" card), without its sub-lines'.
function paymentsModal(title, name, ownOnly = false, group = "", verb = "spent") {
  const body = h("div", { class: "pays-modal" }, h("p", { class: "how" }, h("span", { class: "spin" }), "Loading the payments… ", secsSince()));
  const dlg = openModal({ title: `${title} ${verb}`, sub: budgetData.label, body, group });
  api("/api/budget/payments?" + budgetQuery({ line: name })).then(d => {
    const rows = ownOnly ? d.payments.filter(p => p.line === name) : d.payments;  // a parent's own, not its sub-lines'
    const bucket = name === "unmatched" || name === "excluded";
    const counted = bucket ? rows : rows.filter(p => !p.excluded);
    const total = ownOnly ? counted.reduce((s, p) => s + Number(p.amount), 0) : d.total;
    dlg.querySelector(".bmodal-head p").textContent = `${budgetData.label} · ${rows.length} payment${rows.length === 1 ? "" : "s"}`;
    body.replaceChildren(rows.length ? h("table", { class: "pays" }, h("tbody", {}, rows.map(p => h("tr", {},
      h("td", { class: "d" }, shortDay(p.date)),
      h("td", { class: "p" }, p.payee, p.pending ? h("span", { class: "tagp" }, "pending") : null,
        p.refund ? h("span", { class: "tagp" }, "refund") : null, p.one_off ? h("span", { class: "tagp" }, "one-off") : null,
        p.excluded && !bucket ? h("span", { class: "tagp" }, "left out") : null,
        p.line && p.line !== name ? h("span", { class: "tagp" }, p.line) : null, p.account ? h("span", { class: "acct" }, p.account) : null),
      h("td", { class: "a" }, cents(p.amount))))))
      : h("p", { class: "how" }, "No payments in this period."),
      rows.length ? h("div", { class: "btotal", "data-total": finite(total) ? Number(total).toFixed(2) : "" }, h("span", {}, "Total"), h("b", {}, cents(total))) : null);
  }).catch(e => { body.replaceChildren(h("p", { class: "how" }, `Couldn't load them: ${e.message}`)); });
  return dlg;
}
function spentBtn(title, name, ownOnly = false, group = "", verb = "spent") {
  return iBtn("pay", `Payments behind ${title}`, "Payments behind this number", () => paymentsModal(title, name, ownOnly, group, verb));
}
function spentFig(x, name, ownOnly = false) {  // the Spent figure with its payments icon ("Received" for rent)
  const income = x.kind === "income";
  return h("div", {}, h("dt", {}, income ? "Received" : "Spent", spentBtn(x.name, name, ownOnly, x.group ? `grp-${x.group}${income ? " income" : ""}` : "",
    income ? "received" : "spent")), h("dd", {}, money(x.spent)));
}
function lineCard(x, i, ytd) {  // a line, or one sub-line of a group: the same card, in the group's colour
  const income = x.kind === "income", rental = !!x.kind;  // a rental property's rent (green, "received") or cost
  const group = rental ? { label: income ? "Rent in" : "Property cost" } : budgetData.groups[x.group] || { label: x.group };
  const left = x.remaining, unsplit = x.unsplit;  // "Not split": a parent's own payments, which has no budget of its own
  return h("div", { class: `card bcard grp-${x.group}${income ? " income" : ""}${x.over ? " over" : ""}${unsplit ? " unsplit" : ""}`, "data-line": x.name,
    "data-parent": x.parent || null, style: `animation-delay:${Math.min(i * 35, 420)}ms` },
    h("div", { class: "bhead" }, h("div", { class: "bico", "aria-hidden": "true" }, x.icon || "•"),
      h("div", { class: "bname" }, nameRow(x.name, unsplit ? null : basisBtn(x)), h("div", { class: "badges" }, h("span", { class: "badge" }, group.label),
        x.funded_by ? h("span", { class: "badge" }, `from ${x.funded_by}`) : null,
        x.cap ? h("span", { class: "badge cap" }, "CAP") : null, x.over ? h("span", { class: "badge over" }, "OVER") : null,
        x.near ? h("span", { class: "badge near" }, "NEAR") : null)),
      unsplit ? donut(0, 0) : donut(x.spent, x.budget, income ? "income" : "")),
    h("dl", { class: "bfig" }, fig(ytd ? "Budget so far" : "Budget", unsplit ? "none" : money(x.budget)),
      spentFig(x, unsplit ? x.parent : x.name, unsplit),
      unsplit ? fig("Left", "—") : income ? fig(left > 0 ? "Still to come" : "Extra", money(Math.abs(left)))
        : fig(left < 0 ? "Over by" : "Left", money(Math.abs(left)), left < 0 ? "neg" : "")),
    unsplit ? h("div", { class: "meter" }, h("i", { style: "width:0" })) : meter(x.spent, x.budget, income ? "income" : ""),
    h("div", { class: "bnote" }, h("span", {}, h("b", {}, pctText(x.pct)), income ? " received · pace " : " used · pace ", h("b", {}, pctText(x.pace))),
      unsplit ? h("span", {}, "avg ", h("b", {}, money(x.avg)), " / month")
        : ytd ? h("span", {}, "avg ", h("b", {}, money(x.avg)), " / month of ", h("b", {}, money(x.monthly)))
          : h("span", {}, h("b", {}, money(x.yearly)), " a year")));
}
function groupHead(x, i, ytd) {  // a parent line is a heading over its sub-lines' cards: its totals, no card of its own
  const group = budgetData.groups[x.group] || { label: x.group }, left = x.remaining;
  return h("div", { class: `card bghead grp-${x.group}${x.over ? " over" : ""}`, "data-group": x.name, style: `animation-delay:${Math.min(i * 35, 420)}ms` },
    h("div", { class: "bico", "aria-hidden": "true" }, x.icon || "•"),
    h("div", { class: "bname" }, nameRow(x.name, basisBtn(x)), h("div", { class: "badges" }, h("span", { class: "badge" }, group.label),
      x.cap ? h("span", { class: "badge cap" }, "CAP") : null, x.over ? h("span", { class: "badge over" }, "OVER") : null,
      x.near ? h("span", { class: "badge near" }, "NEAR") : null)),
    h("dl", { class: "bgfig" }, fig(ytd ? "Budget so far" : "Budget", money(x.budget)), spentFig(x, x.name),
      fig(left < 0 ? "Over by" : "Left", money(Math.abs(left)), left < 0 ? "neg" : "")),
    h("div", { class: "bgyear" }, h("b", {}, pctText(x.pct)), " used · ", h("b", {}, money(x.yearly)), " a year"),
    meter(x.spent, x.budget));
}
const urgency = x => x.over ? 0 : x.near ? 1 : 2;
function budgetLines(lines, ytd) {  // plain lines in a grid; each parent a header and a grid of its sub-lines, over-budget ones first
  const out = [], run = [];
  let n = 0;
  const flush = () => { if (run.length) out.push(h("div", { class: "blines" }, run.splice(0))); };
  for (const x of lines) {
    if (!x.subs) { run.push(lineCard(x, n++, ytd)); continue; }
    flush();
    const head = groupHead(x, n++, ytd), subs = [...x.subs].sort((a, b) => urgency(a) - urgency(b));
    out.push(h("div", { class: "bgroup" }, head, h("div", { class: "blines" }, subs.map(s => lineCard(s, n++, ytd)))));
  }
  flush();
  return out;
}
function propertyBlock(p, i, ytd) {  // a rental property: a header with what it nets, then a card per rent and cost line
  const t = p.totals, up = Number(t.monthly_net) >= 0;
  const head = h("div", { class: "card bghead prop grp-property", "data-property": p.name, style: `animation-delay:${Math.min(i * 35, 420)}ms` },
    h("div", { class: "bico", "aria-hidden": "true" }, p.icon || "🏘️"),
    h("div", { class: "bname" }, nameRow(p.name, basisBtn({ name: p.name, basis: p.basis, monthly: t.monthly_net, group: "property" })),
      h("div", { class: "badges" }, h("span", { class: "badge" }, "Rental property"))),
    h("dl", { class: "bgfig" }, fig("Rent in / month", money(t.monthly_income)), fig("Costs / month", money(t.monthly_costs)),
      fig("Net / month", money(t.monthly_net), up ? "pos" : "neg"), fig("Net / year", money(t.yearly_net), up ? "pos" : "neg")),
    h("div", { class: "bgyear nettile" + (up ? "" : " neg") }, h("small", {}, "net a month"), h("b", {}, money(t.monthly_net))),
    meter(t.income_received, t.income_budget, "income"),
    h("div", { class: "bgnote" }, `${ytd ? "Year to date" : "This month"}: received `, h("b", {}, money(t.income_received)), " of ", h("b", {}, money(t.income_budget)),
      " · costs ", h("b", {}, money(t.cost_spent)), " of ", h("b", {}, money(t.cost_budget)), " · net ", h("b", { class: Number(t.net) < 0 ? "neg" : "" }, money(t.net))));
  let n = 0;
  const costs = [...p.costs].sort((a, b) => urgency(a) - urgency(b));
  return h("div", { class: "bgroup" }, head, h("div", { class: "blines" }, [...p.income, ...costs].map(x => lineCard(x, n++, ytd))));
}
function fundCard(f, i) {
  const started = f.balance != null;
  return h("div", { class: "card bcard", style: `--gg: linear-gradient(135deg, #10b981, #0ea5e9); --gc: var(--b-ok); animation-delay:${Math.min(i * 35, 420)}ms` },
    h("div", { class: "bhead" }, h("div", { class: "bico", "aria-hidden": "true" }, f.icon || "•"),
      h("div", { class: "bname" }, nameRow(f.name, basisBtn(f)), h("div", { class: "badges" }, h("span", { class: "badge" }, "Sinking fund"),
        f.cap ? h("span", { class: "badge cap" }, "CAP") : null, f.over ? h("span", { class: "badge over" }, "OVERDRAWN") : null)),
      donut(started ? f.balance : 0, f.target, "fund")),
    h("dl", { class: "bfig" }, fig("Balance", started ? money(f.balance) : "—", started && f.balance < 0 ? "neg" : ""),
      fig("Target", money(f.target)), f.count ? spentFig({ name: f.name, spent: f.spent }, f.name) : fig("Spent", money(f.spent))),
    started ? meter(Math.max(f.balance, 0), f.target) : null,
    h("div", { class: "bnote" }, started ? h("span", {}, "in ", h("b", {}, money(f.transfers)), " · planned to pay ", h("b", {}, money(f.planned)))
      : h("span", {}, `Starts with the ${budgetData.year} plan`), h("span", {}, h("b", {}, money(f.monthly)), " / month")));
}
function otherCards(o) {
  const tile = (n, label, extra = null) => h("div", { class: "card" }, h("b", {}, n, extra), h("div", { class: "lbl" }, label));
  return h("div", { class: "bother" },
    tile(o.pending.count, `pending, counted in their lines (${money(o.pending.total)})`),
    tile(o.refunds.count, `refunds, ${budgetData.refunds === "net" ? "netted in their lines" : "left out"} (${money(-o.refunds.total)})`),
    tile(o.one_off.count, `one-off (${money(o.one_off.total)})`),
    tile(o.excluded.count, "left out: transfers, card payments, income", o.excluded.count ? spentBtn("Left out", "excluded") : null),
    tile(o.unmatched.count, `match no rule, from ${o.unmatched.payees} payee${o.unmatched.payees === 1 ? "" : "s"} (${money(o.unmatched.total)})`,
      o.unmatched.count ? spentBtn("Unmatched", "unmatched") : null));
}
function budgetEmpty(d) {
  $("budget-stats").replaceChildren();
  $("budget-where").textContent = `No budget yet in ${d.folder}.`;
  $("budget-body").replaceChildren(h("div", { class: "card bempty" }, tuck("hello", 118), h("h3", {}, "Set up your budget"),
    h("p", { class: "tk-only" }, "A budget is just receipts with a plan. Try the made-up household first — no real acorns needed."),
    h("ol", {}, h("li", {}, h("b", {}, "Try the made-up one: "), h("code", {}, "taxtrace budget init"), " writes a sample plan, rules and a month to a sample folder."),
      h("li", {}, h("b", {}, "Make it yours: "), "copy its ", h("code", {}, "budget-<year>.toml"), " and ", h("code", {}, "rules.toml"), " into ", h("code", {}, d.folder), " and put in your own lines and payees."),
      h("li", {}, h("b", {}, "Each month: "), "export your bank and card transactions as CSV and run ", h("code", {}, "taxtrace budget import <file> --month YYYY-MM"), "."),
      h("li", {}, h("b", {}, "Then: "), h("code", {}, "taxtrace budget rules --unmatched"), " lists payees to write rules for.")),
    h("button", { class: "btn go", type: "button", onclick: () => setDemo(true) }, "Show demo data")));
}
