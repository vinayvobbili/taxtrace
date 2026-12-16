// -- cash on hand: the newest snapshot of the cash per account against the set-asides (a tax bill, a reserve), from
// <workspace>/cash/ or a made-up household with Demo data. Real amounts, shown on this page only; taxable cash less the
// targets is what's free, and retirement cash is listed but never counted.
const ageText = d => d === 0 ? "today" : d === 1 ? "1 day old" : `${d} days old`;
function cashTile(cls, label, value, icon) {
  return h("div", { class: `stat ${cls}` }, h("div", { class: "num" }, value), h("div", { class: "lbl" }, si(icon), label));
}
function cashAccount(a) {
  return h("div", { class: `cash-acct ${a.kind}` }, h("span", { class: "acct" }, `…${a.last4}`), h("span", { class: "nm" }, a.label || "—"),
    h("span", { class: "badge" }, a.kind === "retirement" ? "Retirement · not spendable" : "Taxable"), h("b", {}, cents(a.amount)));
}
function cashBucket(b) {
  return h("div", { class: "card cash-bucket" }, h("div", { class: "cb-top" }, h("b", {}, b.name), h("span", {}, `${money(b.set_aside)} of ${money(b.target)} set aside`)),
    meter(b.set_aside, b.target, "income"));
}
function renderCash(d) {
  const el = $("budget-cash");
  if (d.source === "none") {
    el.replaceChildren(h("h2", { "data-ico": "💵" }, "Cash on hand"), h("div", { class: "card cash-empty" },
      h("p", { class: "how" }, "No cash recorded yet. Add each account's cash with ", h("code", {}, "taxtrace cash --set 1234=10000 --label \"Initech Checking\""),
        " (its last 4 characters only), and a set-aside with ", h("code", {}, "taxtrace cash --bucket \"April tax bill=12000:8000\""), ".")));
    return;
  }
  const short = d.free < 0, stale = d.age_days > 14;
  el.replaceChildren(h("h2", { "data-ico": "💵" }, "Cash on hand"),
    h("p", { class: "how cash-asof" + (stale ? " stale" : "") }, `As of ${sheetDay(d.as_of)} · ${ageText(d.age_days)}${stale ? ": count it again" : ""}`),
    h("div", { class: "hero b-stats cash-stats" }, cashTile("t-budget", "taxable cash", money(d.taxable), "🏦"),
      cashTile("t-spent", `set-asides to cover (${money(d.set_aside)} already put by)`, money(d.targets), "🎯"),
      cashTile("t-left" + (short ? " neg" : ""), short ? "short of the set-asides" : "free to spend", money(Math.abs(d.free)), "👛"),
      cashTile("t-pace", "retirement cash, not counted", money(d.retirement), "🌴")),
    d.buckets.length ? h("div", { class: "blines cash-buckets" }, d.buckets.map(cashBucket)) : null,
    h("div", { class: "card cash-accts" }, d.accounts.map(cashAccount)));
}
async function loadCash() {
  try { renderCash(await api("/api/cash?" + new URLSearchParams(budgetDemo ? { demo: "1" } : {}))); }
  catch (e) { $("budget-cash").replaceChildren(oops(`Couldn't load the cash: ${e.message}`)); }
}
