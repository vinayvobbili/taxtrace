// Refund or owed: two waterfalls, each step a bar that drops from the last. The first takes everything that came in
// down to taxable income; the second takes the tax down through the credit and what was paid in to the last figure,
// a refund below the line or a bill above it. A what-if switch drops the estimated payment to show the other ending.
const FALL_NOTES = {
  "401(k) and HSA": "Pay put away before tax: not income this year.",
  "Rental bills": "The duplex's mortgage interest, property tax, insurance and repairs come off its rent.",
  "Depreciation": "A deduction for the building's wear: no money left the account for it.",
  "Adjusted gross income": "Form 1040 line 11: the figure many limits are measured against.",
  "Standard deduction": "Bigger than what the Lindqvists could itemize, so they take it.",
  "Taxable income": "Form 1040 line 15: what the brackets apply to.",
  "Tax on taxable income": "Line 16: 10%, 12%, then 22% on the last slice.",
  "Child tax credit": "Two children: a dollar-for-dollar cut in the tax.",
  "Withheld from pay": "What payroll sent the IRS through the year (W-2 box 2).",
  "Estimated payment": "A payment made on top of withholding.",
};

function makeWaterfall(host, { big = false } = {}) {
  let estimates = true;
  const whatIf = h("button", { class: "switch", type: "button", role: "switch", "aria-checked": "false" },
    h("span", { class: "knob" }), "What if we skip the estimated payment?");
  const verdict = h("div", { class: "ix-verdict", "aria-live": "polite" });
  const box = h("div", { class: "ix-chartbox ix-fallbox" });
  host.replaceChildren(h("div", { class: "ix-fall-ctl" }, verdict, whatIf), box);
  whatIf.addEventListener("click", e => {
    e.stopPropagation();
    estimates = !estimates; whatIf.setAttribute("aria-checked", String(!estimates));
    box.replaceChildren(); draw(box, box.clientWidth, box.clientHeight);
  });

  function draw(el, W, H) {
    const f = ixYear(IX_DATA), fall = ixWaterfall(IX_DATA, f, { estimates });
    const side = W >= 760;
    const pw = side ? (W - 24) / 2 : W, ph = side ? H : (H - 16) / 2;
    const svg = s("svg", { class: "ix-svg ix-fall", width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: "img",
      "aria-label": `From ${usd(f.gross)} in to taxable income of ${usd(f.taxable)}, then to a ${fall.end >= 0 ? "refund" : "bill"} of ${usd(Math.abs(fall.end))}` });
    svg.append(panel(fall.income, 0, 0, pw, ph, "From income to taxable income"),
      panel(fall.tax, side ? pw + 24 : 0, side ? 0 : ph + 16, pw, ph, "From tax to the last figure"));
    el.replaceChildren(svg);
    verdict.className = "ix-verdict " + (fall.end >= 0 ? "good" : "bad");
    verdict.replaceChildren(h("span", { class: "n" }, (fall.end >= 0 ? "+" : "") + usd(Math.abs(fall.end))),
      h("span", {}, fall.end >= 0 ? "back as a refund" : "still to pay in April"));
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
    const g = s("g", { class: "panel" });
    g.append(s("text", { class: "ptitle", x: x0 + 2, y: y0 + 14 }, title));
    g.append(s("line", { class: "zero", x1: x0, x2: x0 + W, y1: y(0), y2: y(0) }));
    runs.forEach((st, i) => {
      const cx = x0 + slot * i + slot / 2, yA = y(Math.max(st.from, st.to)), yB = y(Math.min(st.from, st.to));
      const bar = s("g", { class: `wbar ${st.kind}`, style: `--i: ${i}` });
      bar.append(s("rect", { class: "fill", x: cx - barW / 2, y: yA, width: barW, height: Math.max(2, yB - yA), rx: 6 }),
        s("rect", { class: "shine", x: cx - barW / 2 + 2, y: yA + 1, width: barW - 4, height: Math.max(0, Math.min(14, (yB - yA) * 0.4)), rx: 5 }));
      const money = big ? usd : usdK, amount = st.kind === "owe" ? -st.value : st.value;
      bar.append(s("text", { class: "val", x: cx, y: yA - 6, "text-anchor": "middle" },
        (st.kind === "refund" ? "+" : "") + money(amount)));
      wrapWords(st.label, big ? 13 : 11).forEach((line, j) =>
        bar.append(s("text", { class: "xl", x: cx, y: y0 + H - bottom + 16 + j * 13, "text-anchor": "middle" }, line)));
      bar.addEventListener("pointermove", e => showTip(e, st.label, h("span", { class: "big" },
        st.kind === "refund" ? `${usd(st.value)} back` : st.kind === "owe" ? `${usd(-st.value)} to pay` : usd(st.value)),
        FALL_NOTES[st.label] || (st.kind === "refund" ? "Paid in more than the year's tax: the difference comes back."
          : st.kind === "owe" ? "Paid in less than the year's tax: the rest is due with the return." : "")));
      bar.addEventListener("pointerleave", hideTip);
      g.append(bar);
      const next = runs[i + 1];  // a dashed step from this bar's end to the next bar
      if (next && next.kind !== "refund" && next.kind !== "owe") {
        g.append(s("line", { class: "step", x1: cx + barW / 2, x2: cx + slot - barW / 2, y1: y(st.to), y2: y(st.to) }));
      }
    });
    return g;
  }

  const unmount = mount(box, draw);
  return { destroy: unmount };
}
