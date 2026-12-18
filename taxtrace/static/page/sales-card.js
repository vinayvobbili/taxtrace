// -- the stock sales card on Overview: the year's totals and only the wash sale windows still running; the sale by
// sale list opens in the reading window
// What the card says of the windows: each symbol still open, once, under the last day of its latest window (soonest
// first), and how many sales were washed, lost for good, or are clear.
function groupWindows(windows) {
  const until = new Map();
  for (const w of windows) if (w.open && !(until.get(w.symbol) >= w.until)) until.set(w.symbol, w.until);
  const open = [...new Set(until.values())].sort()
    .map(day => ({ until: day, symbols: [...until.keys()].filter(s => until.get(s) === day).sort() }));
  return { open, lost: windows.filter(w => w.lost_for_good).length,
    washed: windows.filter(w => w.bought.length && !w.lost_for_good).length,
    clear: windows.filter(w => !w.open && !w.bought.length).length };
}
function windowState(w) {
  const still = w.open ? `no buying to ${shortDay(w.until)}` : "";
  const state = w.lost_for_good ? "loss gone: bought in a retirement account" : w.bought.length ? "washed: bought back" : "";
  return [state, still].filter(Boolean).join(" · ") || "clear";
}
function salesRead(s) {
  return { title: `Sales at a loss, ${s.year}`, cls: "rd-sales",
    main: [h("ul", { class: "rd-sold" }, s.windows.map(w => h("li", { class: w.open ? "open" : w.bought.length ? "washed" : "" },
      h("b", {}, w.symbol), h("span", {}, `sold ${shortDay(w.sold)}`), h("span", { class: "st" }, windowState(w)))))] };
}
function salesCard(s) {
  const card = factsCard(`Stock sales${s.from_forms ? "" : " (not from a 1099-B yet)"}`, [["Short-term", usd(s.short)], ["Long-term", usd(s.long)],
    ["Net", usd(s.net)], ["Against other income", usd(s.allowed)], Number(s.carries_on) ? ["Carries on", usd(s.carries_on)] : null,
    ["Room for more losses", usd(s.room)]], s.questions);
  card.classList.add("sales-card");
  if (!s.windows.length) return card;
  const g = groupWindows(s.windows), count = (n, one, many, what) => n ? h("li", {}, `${n} ${n === 1 ? one : many}: ${what}`) : null;
  card.insertBefore(h("div", { class: "wash" },
    g.open.length ? h("div", { class: "wash-open", tabindex: "0", role: "group", "aria-label": "Open wash sale windows" },
      g.open.map(o => h("div", { class: "wash-group" }, h("span", { class: "wash-until" }, `⏳ No buying until ${shortDay(o.until)}:`),
        o.symbols.map(x => h("span", { class: "sym" }, x))))) : null,
    h("div", { class: "wash-foot" },
      h("ul", { class: "wash-done" }, count(g.lost, "loss gone", "losses gone", "bought in a retirement account"),
        count(g.washed, "sale washed", "sales washed", "bought back"), count(g.clear, "earlier sale", "earlier sales", "clear")),
      h("button", { class: "rd-open", type: "button", "aria-haspopup": "dialog", title: "See each sale at a loss",
        onclick: () => openReader([s], 0, salesRead, { what: "list" }) },
        s.windows.length === 1 ? "The sale" : `All ${s.windows.length} sales`))), card.querySelector(":scope > details"));
  return card;
}
