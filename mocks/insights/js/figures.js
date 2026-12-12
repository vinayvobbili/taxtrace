// Every figure the charts show, worked out from the mock's data, so the charts can't disagree with each other: the
// Sankey's flows add up at every node, the waterfall lands on the refund, the ladder holds the taxable income.
// -- the mock's figures (pure: tested on their own)
function ixBands(taxable, bands) {  // how far the income climbs each bracket: its slice and the tax on it
  return bands.map(([from, rate], i) => {
    const to = i + 1 < bands.length ? bands[i + 1][0] : Infinity;
    const filled = Math.max(0, Math.min(taxable, to) - from);
    return { from, to, rate, filled, tax: Math.round(filled * rate) };
  });
}

function ixRental(rental) {  // each year's cash costs, what was taxed, the cash kept and the depreciation so far
  let accumulated = 0;
  return rental.years.map(y => {
    const cash = y.interest + y.propertyTax + y.insurance + y.repairs;
    accumulated += y.depreciation;
    return { ...y, cash, costs: cash + y.depreciation, taxed: y.rent - cash - y.depreciation, kept: y.rent - cash, accumulated };
  });
}

function ixYear(data) {  // the year's return, line by line, and where the money went
  const n = data.now, r = data.rules, rent = ixRental(data.rental).find(y => y.year === data.year);
  const gross = n.wages + rent.rent + n.interest, pretax = n.k401 + n.hsa;
  const agi = n.wages - pretax + rent.taxed + n.interest;
  const taxable = Math.max(0, agi - r.standard);
  const bands = ixBands(taxable, r.bands);
  const onIncome = bands.reduce((s, b) => s + b.tax, 0);
  const credit = Math.min(n.children * r.childCredit, onIncome);
  const federal = onIncome - credit;
  const ficaWages = n.wages - n.hsa;  // a payroll HSA skips Social Security and Medicare; the 401(k) doesn't
  const fica = Math.round(Math.min(ficaWages, r.ssBase) * r.ssRate) + Math.round(ficaWages * r.medicareRate);
  const state = Math.round(Math.max(0, agi - r.stateStandard) * r.stateRate);
  const paid = n.withheld + n.estimates;
  const top = bands.filter(b => b.filled > 0).at(-1);
  const next = bands[bands.indexOf(top) + 1];
  return {
    year: data.year, gross, pretax, rentCash: rent.cash, depreciation: rent.depreciation, rent: rent.rent, agi, taxable,
    standard: r.standard, bands, onIncome, credit, federal, fica, state, paid, refund: paid - federal,
    takeHome: gross - pretax - rent.cash - federal - fica - state,
    topRate: top.rate, room: next ? next.from - taxable : 0, nextRate: next ? next.rate : null,
    marginal: top.rate + r.stateRate,
  };
}

function ixSankey(data, f = ixYear(data)) {  // nodes in columns, links between them: every node's in equals its out
  const n = data.now, kept = f.taxable - f.federal - f.state - f.fica;
  const nodes = [
    { id: "wages", label: "Wages", col: 0, hue: "wages" }, { id: "rent", label: "Rent", col: 0, hue: "rent" },
    { id: "interest", label: "Interest & dividends", col: 0, hue: "interest" },
    { id: "gross", label: "Everything that came in", col: 1, hue: "gross" },
    { id: "pretax", label: "401(k) and HSA", col: 2, hue: "pretax", end: true },
    { id: "rentCash", label: "Rental bills", col: 2, hue: "rentCash", end: true },
    { id: "depreciation", label: "Depreciation", col: 2, hue: "depreciation" },
    { id: "standard", label: "Standard deduction", col: 2, hue: "standard" },
    { id: "taxable", label: "Taxable income", col: 2, hue: "taxable" },
    { id: "takeHome", label: "Take-home", col: 3, hue: "takeHome" },
    { id: "federal", label: "Federal income tax", col: 3, hue: "federal" },
    { id: "fica", label: "Social Security & Medicare", col: 3, hue: "fica" },
    { id: "state", label: "State income tax", col: 3, hue: "state" },
  ];
  const links = [
    ["wages", "gross", n.wages], ["rent", "gross", f.rent], ["interest", "gross", n.interest],
    ["gross", "pretax", f.pretax], ["gross", "rentCash", f.rentCash], ["gross", "depreciation", f.depreciation],
    ["gross", "standard", f.standard], ["gross", "taxable", f.taxable],
    ["depreciation", "takeHome", f.depreciation], ["standard", "takeHome", f.standard], ["taxable", "takeHome", kept],
    ["taxable", "federal", f.federal], ["taxable", "fica", f.fica], ["taxable", "state", f.state],
  ].map(([source, target, value]) => ({ source, target, value }));
  for (const node of nodes) {
    const into = links.filter(l => l.target === node.id).reduce((s, l) => s + l.value, 0);
    const out = links.filter(l => l.source === node.id).reduce((s, l) => s + l.value, 0);
    node.value = Math.max(into, out);
  }
  return { nodes, links, total: f.gross };
}

// two runs of steps: income down to taxable, then the tax down to the end; `estimates` off is the what-if without them
function ixWaterfall(data, f = ixYear(data), { estimates = true } = {}) {
  const end = data.now.withheld + (estimates ? data.now.estimates : 0) - f.federal;
  return {
    income: [
      { label: "Everything that came in", value: f.gross, kind: "start" },
      { label: "401(k) and HSA", value: -f.pretax, kind: "down" },
      { label: "Rental bills", value: -f.rentCash, kind: "down" },
      { label: "Depreciation", value: -f.depreciation, kind: "down" },
      { label: "Adjusted gross income", value: f.agi, kind: "total" },
      { label: "Standard deduction", value: -f.standard, kind: "down" },
      { label: "Taxable income", value: f.taxable, kind: "total" },
    ],
    tax: [
      { label: "Tax on taxable income", value: f.onIncome, kind: "start" },
      { label: "Child tax credit", value: -f.credit, kind: "down" },
      { label: "Federal tax for the year", value: f.federal, kind: "total" },
      { label: "Withheld from pay", value: -data.now.withheld, kind: "pay" },
      ...(estimates ? [{ label: "Estimated payment", value: -data.now.estimates, kind: "pay" }] : []),
      { label: end >= 0 ? "Refund" : "Still to pay", value: end, kind: end >= 0 ? "refund" : "owe" },
    ],
    end,
  };
}

function ixMoves(data, f = ixYear(data)) {  // each move's saving at the household's own rates, the biggest first
  const fed = f.topRate, state = data.rules.stateRate;
  return data.moves.map(m => ({ ...m, rate: m.federalOnly ? fed : fed + state,
    saving: Math.round(m.amount * (m.federalOnly ? fed : fed + state) / 10) * 10 }))
    .sort((a, b) => b.saving - a.saving);
}

// "Rent passed the 401(k)": each pass between one year and the next into the top `top` places (the rest is noise)
function ixOvertakes(series, years, top = 5) {
  const rank = i => [...series].sort((a, b) => b.values[i] - a.values[i]).map(s => s.key);
  const out = [];
  for (let i = 1; i < years.length; i++) {
    const before = rank(i - 1), after = rank(i);
    for (const s of series) {
      const passed = series.filter(o => o !== s && before.indexOf(s.key) > before.indexOf(o.key)
        && after.indexOf(s.key) < after.indexOf(o.key) && s.values[i] > 0 && after.indexOf(s.key) < top);
      if (passed.length) out.push({ year: years[i], key: s.key, label: s.label, passed: passed.map(o => o.label) });
    }
  }
  return out;
}
// -- end of the mock's figures
