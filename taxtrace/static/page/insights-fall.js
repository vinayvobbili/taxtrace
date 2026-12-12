// -- Insights: refund or owed, two waterfalls, each step a bar that drops (or climbs) from the last. The first takes
// everything that came in down to taxable income (line 15); the second takes the tax down through the credits and what
// was paid in to the last figure, a refund below the line or a bill above it. When the year had estimated payments, a
// what-if switch drops them to show the other ending. The steps come worked out from the server and always land.
const FALL_NOTES = {
  "401(k) and HSA": "Pay put away before tax: not income this year.",
  "Rental bills": "The rental's mortgage interest, property tax, insurance and repairs come off its rent.",
  "Depreciation": "A deduction for the building's wear: no money left the account for it.",
  "Adjustments": "Line 10: an IRA or HSA deduction, student loan interest and the like.",
  "Losses and limits": "Income a loss cancelled (a capital loss, a rental loss) or a limit took back.",
  "Adjusted gross income": "Form 1040 line 11: the figure many limits are measured against.",
  "Deductions": "The standard deduction (and any QBI deduction): line 11 less line 15.",
  "Itemized deductions": "Schedule A's deductions: line 11 less line 15.",
  "Taxable income": "Form 1040 line 15: what the brackets apply to.",
  "Tax on taxable income": "Line 16: the brackets on line 15 (qualified dividends and long-term gains at lower rates).",
  "Credits": "Credits cut the tax dollar for dollar (line 18 less line 22).",
  "Other taxes": "Line 23: self-employment tax, the additional Medicare tax and the like.",
  "Federal tax for the year": "Form 1040 line 24: the year's total tax.",
  "Withheld from pay": "What payroll sent the IRS through the year (line 25d, W-2 box 2).",
  "Estimated payments": "Payments made on top of withholding (line 26).",
  "Refundable credits": "Credits paid even past the tax (line 32).",
};

function makeWaterfall(host, year, { big = false } = {}) {
  const fall = year.waterfall;
  if (fall.missing) { host.replaceChildren(ixMissing(fall.missing)); return {}; }
  let without = false;
  const whatIf = fall.estimated ? h("button", { class: "switch", type: "button", role: "switch", "aria-checked": "false" },
    h("span", { class: "knob" }), "What if the estimated payments weren't made?") : null;
  const verdict = h("div", { class: "ix-verdict", "aria-live": "polite" });
  const box = h("div", { class: "ix-chartbox ix-fallbox" });
  host.replaceChildren(h("div", { class: "ix-fall-ctl" }, verdict, whatIf), box);
  whatIf?.addEventListener("click", e => {
    e.stopPropagation();
    without = !without; whatIf.setAttribute("aria-checked", String(without));
    box.replaceChildren(); draw(box, box.clientWidth, box.clientHeight);
  });

  function draw(el, W, H) {
    const tax = without ? fall.tax_without_estimates : fall.tax, end = without ? fall.end_without_estimates : fall.end;
    const side = W >= 760, pw = side ? (W - 24) / 2 : W, ph = side ? H : (H - 16) / 2;
    const taxable = fall.income.at(-1).value;
    const svg = sv("svg", { class: "ix-svg ix-fall", width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img",
      "aria-label": `From ${usd(fall.income[0].value)} in to taxable income of ${usd(taxable)}, then to a ${end >= 0 ? "refund" : "bill"} of ${usd(Math.abs(end))}` });
    svg.append(panel(fall.income, 0, 0, pw, ph, "From income to taxable income"),
      panel(tax, side ? pw + 24 : 0, side ? 0 : ph + 16, pw, ph, "From tax to the last figure"));
    el.replaceChildren(svg);
    verdict.className = "ix-verdict " + (end >= 0 ? "good" : "bad");
    verdict.replaceChildren(h("span", { class: "n" }, (end >= 0 ? "+" : "") + usd(Math.abs(end))),
      h("span", {}, end >= 0 ? "came back as a refund" : `was still to pay${year.projected ? ", as it stands" : ""}`));
  }

  function panel(steps, x0, y0, W, H, title) {
    const top = 34, bottom = 52, n = steps.length, slot = W / n, barW = Math.min(64, slot * 0.62);
    let level = 0, lo = 0, hi = 0;
    const runs = steps.map(st => {
      let from, to;
      if (st.kind === "start" || st.kind === "total") { from = 0; to = st.value; level = st.value; }
      else if (st.kind === "refund" || st.kind === "owe") { from = 0; to = -st.value; }  // a refund hangs below the line
      else { from = level; to = level + st.value; level = to; }
      lo = Math.min(lo, from, to); hi = Math.max(hi, from, to);
      return { ...st, from, to };
    });
    const y = v => y0 + top + (hi - v) / (hi - lo || 1) * (H - top - bottom);
    const g = sv("g", { class: "panel" });
    g.append(sv("text", { class: "ptitle", x: x0 + 2, y: y0 + 14 }, title), sv("line", { class: "zero", x1: x0, x2: x0 + W, y1: y(0), y2: y(0) }));
    runs.forEach((st, i) => {
      const cx = x0 + slot * i + slot / 2, yA = y(Math.max(st.from, st.to)), yB = y(Math.min(st.from, st.to));
      const bar = sv("g", { class: `wbar ${st.kind}`, style: `--i: ${i}` });
      bar.append(sv("rect", { class: "fill", x: cx - barW / 2, y: yA, width: barW, height: Math.max(2, yB - yA), rx: 6 }),
        sv("rect", { class: "shine", x: cx - barW / 2 + 2, y: yA + 1, width: barW - 4, height: Math.max(0, Math.min(14, (yB - yA) * 0.4)), rx: 5 }));
      const money = big ? usd : ixK, amount = st.kind === "owe" ? -st.value : Math.abs(st.value);
      bar.append(sv("text", { class: "val", x: cx, y: yA - 6, "text-anchor": "middle" }, (st.kind === "refund" ? "+" : "") + money(amount)));
      ixWrap(st.label, big ? 13 : 11).forEach((line, j) =>
        bar.append(sv("text", { class: "xl", x: cx, y: y0 + H - bottom + 16 + j * 13, "text-anchor": "middle" }, line)));
      ixHover(bar, st.label + (st.line ? ` (line ${st.line})` : ""), ixBig(st.kind === "refund" ? `${usd(st.value)} back`
        : st.kind === "owe" ? `${usd(-st.value)} to pay` : usd(Math.abs(st.value))),
      FALL_NOTES[st.label] || (st.kind === "refund" ? "Paid in more than the year's tax: the difference comes back (line 34)."
        : st.kind === "owe" ? "Paid in less than the year's tax: the rest is due with the return (line 37)." : ""));
      g.append(bar);
      const next = runs[i + 1];  // a dashed step from this bar's end to the next bar
      if (next && next.kind !== "refund" && next.kind !== "owe") {
        g.append(sv("line", { class: "step", x1: cx + barW / 2, x2: cx + slot - barW / 2, y1: y(st.to), y2: y(st.to) }));
      }
    });
    return g;
  }
  return { destroy: ixMount(box, draw) };
}
