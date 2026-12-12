// The made-up household every chart in the mock draws: Sam and Robin Lindqvist, married filing jointly, two children,
// one rental (a duplex bought in June 2022). Nothing here is anyone's real data. The tax rules are 2026's published
// federal figures; the state is a made-up flat 4%.
// -- the mock's data (pure: tested on its own)
const IX_DATA = {
  household: "Sam and Robin Lindqvist",
  year: 2026,
  years: [2021, 2022, 2023, 2024, 2025, 2026],
  now: { wages: 210000, k401: 24500, hsa: 8750, interest: 6000, withheld: 19000, estimates: 2000, children: 2 },
  rules: {
    standard: 32200,  // 2026, married filing jointly
    bands: [[0, 0.10], [24800, 0.12], [100800, 0.22], [211400, 0.24], [403550, 0.32], [512450, 0.35], [768700, 0.37]],
    childCredit: 2200, ssBase: 184500, ssRate: 0.062, medicareRate: 0.0145,
    stateRate: 0.04, stateStandard: 25500,
  },
  rental: {
    name: "the Juniper Lane duplex", placed: "June 2022", basis: 247500,
    years: [  // the rent and each cost, in dollars, by year; depreciation is the year's share of the building's basis
      { year: 2022, rent: 15000, interest: 5000, propertyTax: 1400, insurance: 600, repairs: 400, depreciation: 4125 },
      { year: 2023, rent: 26000, interest: 9600, propertyTax: 2800, insurance: 1200, repairs: 800, depreciation: 9000 },
      { year: 2024, rent: 27600, interest: 9300, propertyTax: 2900, insurance: 1300, repairs: 900, depreciation: 9000 },
      { year: 2025, rent: 28800, interest: 9000, propertyTax: 3000, insurance: 1400, repairs: 900, depreciation: 9000 },
      { year: 2026, rent: 30000, interest: 8700, propertyTax: 3100, insurance: 1400, repairs: 800, depreciation: 9000 },
    ],
  },
  // the race: what came in and what was kept from tax, year by year
  race: [
    { key: "wages", label: "Wages", kind: "income", values: [128000, 141000, 155000, 172000, 190000, 210000] },
    { key: "rent", label: "Rent", kind: "income", values: [0, 15000, 26000, 27600, 28800, 30000] },
    { key: "interest", label: "Interest & dividends", kind: "income", values: [900, 1800, 4500, 6800, 6200, 6000] },
    { key: "gains", label: "Stock gains", kind: "income", values: [9000, 0, 2000, 11000, 4000, 7000] },
    { key: "standard", label: "Standard deduction", kind: "deduction", values: [25100, 25900, 27700, 29200, 31500, 32200] },
    { key: "k401", label: "401(k)", kind: "deduction", values: [19500, 20500, 22500, 23000, 23500, 24500] },
    { key: "hsa", label: "HSA", kind: "deduction", values: [7200, 7300, 7750, 8300, 8550, 8750] },
    { key: "mortgage", label: "Rental mortgage interest", kind: "deduction", values: [0, 5000, 9600, 9300, 9000, 8700] },
    { key: "depreciation", label: "Depreciation", kind: "deduction", values: [0, 4125, 9000, 9000, 9000, 9000] },
    { key: "rentalOther", label: "Rental tax, insurance, repairs", kind: "deduction", values: [0, 2400, 4800, 5100, 5300, 5300] },
  ],
  // the year's tax-saving moves: what each puts in, defers or deducts, and by when (federalOnly: no state deduction)
  moves: [
    { key: "k401", name: "Robin's 401(k) top-up", action: "Raise Robin's 401(k) for the last paychecks", amount: 10000, by: "Dec 31" },
    { key: "harvest", name: "Harvest a stock loss", action: "Sell the losing index fund; buy a different one, not back within 30 days", amount: 3000, by: "Dec 31" },
    { key: "repair", name: "Rental water heater", action: "Replace the duplex's water heater this year, a repair expense", amount: 2500, by: "Dec 31" },
    { key: "charity", name: "Give to charity", action: "Give up to $2,000: from 2026, joint filers deduct it without itemizing", amount: 2000, by: "Dec 31", federalOnly: true },
    { key: "proptax", name: "Prepay rental property tax", action: "Pay the duplex's second-half property tax before January", amount: 1550, by: "Dec 31" },
  ],
};
// -- end of the mock's data
