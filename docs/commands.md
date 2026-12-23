# Commands

Early. What works today:

- `taxtrace redact`: masks a document down to its layout, so a layout can be studied (by a person or
  an AI assistant helping write a parser) without its values, names or places. Every digit becomes `#`,
  and every word the IRS's own publications don't use in lowercase becomes `*`s, so names, streets
  and towns go without anyone listing them.
- `taxtrace import`, `outline` and `unlock`: sort a preparer's export into the workspace, list the forms
  in each document, and check passwords kept in the Keychain.
- `taxtrace dates`: each page's dates beside their masked lines, birth dates kept out (see
  [Install, workspace and documents](https://github.com/vinayvobbili/taxtrace/blob/main/docs/workspace.md)).
- `taxtrace prior`: reads a filed return's carryforwards (see [Carryforwards](https://github.com/vinayvobbili/taxtrace/blob/main/docs/carryforwards.md#carryforwards)).
- `taxtrace k1`: reads each Schedule K-1 (Form 1065) face, every box and code, its statements, the Schedule
  K-3, and North Carolina's D-403 NC K-1 (see [K-1s](https://github.com/vinayvobbili/taxtrace/blob/main/docs/k1.md#k-1s)).
- `taxtrace passive`: each passive activity's year and the loss it carries in (see
  [Passive activities](https://github.com/vinayvobbili/taxtrace/blob/main/docs/passive.md#passive-activities)).
- `taxtrace 1098`: reads each Form 1098 mortgage interest statement (see [Form 1098](https://github.com/vinayvobbili/taxtrace/blob/main/docs/forms.md#form-1098)).
- `taxtrace 1098t`: reads each Form 1098-T tuition statement (see [Form 1098-T](https://github.com/vinayvobbili/taxtrace/blob/main/docs/forms.md#form-1098-t)).
- `taxtrace 1042s`, `residency`, `8843` and `handoff`: for international students on a visa, the Form 1042-S reader, the residency check, Form 8843 filled in to print and the nonresident hand-off sheet (see [For international students](https://github.com/vinayvobbili/taxtrace/blob/main/docs/forms.md#for-international-students)). None prepares a Form 1040-NR.
- `taxtrace 1099`: reads the 1099-DIVs, 1099-INTs and 1099-Bs on brokers' consolidated 1099 statements (see
  [Forms 1099-DIV and 1099-INT](https://github.com/vinayvobbili/taxtrace/blob/main/docs/forms.md#forms-1099-div-and-1099-int) and [Stock sales](https://github.com/vinayvobbili/taxtrace/blob/main/docs/planning.md#stock-sales)).
- `taxtrace rental`: puts the rental's Schedule E together, line by line (see [Schedule E](https://github.com/vinayvobbili/taxtrace/blob/main/docs/forms.md#schedule-e)).
- `taxtrace qbi`: Form 8995, the qualified business income deduction (see [Form 8995](https://github.com/vinayvobbili/taxtrace/blob/main/docs/forms.md#form-8995)).
- `taxtrace paystub`: reads a pay stub's income tax withheld, and projects the year's (see
  [Estimated tax](https://github.com/vinayvobbili/taxtrace/blob/main/docs/planning.md#estimated-tax)).
- `taxtrace estimates`: the year's withholding and estimated payments against the safe harbor, quarter by quarter
  (see [Estimated tax](https://github.com/vinayvobbili/taxtrace/blob/main/docs/planning.md#estimated-tax)).
- `taxtrace ira`: each spouse's IRA deduction and the Roth IRA's limit at the year's projected income (see
  [IRAs](https://github.com/vinayvobbili/taxtrace/blob/main/docs/planning.md#iras)).
- `taxtrace jobchange`: the year as the pay stub projects it, against leaving one job and starting another (see
  [A change of job](https://github.com/vinayvobbili/taxtrace/blob/main/docs/planning.md#a-change-of-job)).
- `taxtrace sales`: the year's stock sales for Schedule D, the wash-sale windows, and the room left for losses, read from each account's broker-exported Realized Gain/Loss CSV or the one all-accounts file; the room isn't called settled until `--confirm accounts_complete=yes`, and nothing is written when a file isn't understood or the run would drop accounts the saved year has (`--replace` overrides; see
  [Stock sales](https://github.com/vinayvobbili/taxtrace/blob/main/docs/planning.md#stock-sales)).
- `taxtrace cash`: cash on hand per account (last 4 characters only) against set-asides, shown on the Budget tab; prints masked (see
  [Cash on hand](https://github.com/vinayvobbili/taxtrace/blob/main/docs/budget.md#cash-on-hand)).
- `taxtrace moves`: the year's tax-saving moves, ranked by the dollars each saves, with deadlines (see
  [The year's moves](https://github.com/vinayvobbili/taxtrace/blob/main/docs/planning.md#the-years-moves)).
- `taxtrace itr`: reads India's income tax return (ITR-2): a property sale, the interest, the tax India kept (see
  [India's return](https://github.com/vinayvobbili/taxtrace/blob/main/docs/foreign.md#indias-return)).
- `taxtrace bank`: reads a foreign bank's statement of account: interest, a tax refund, balances (see
  [Bank statements](https://github.com/vinayvobbili/taxtrace/blob/main/docs/foreign.md#bank-statements)).
- `taxtrace fees`: what a brokerage charged, from Globex Brokerage monthly statements: per account (last four digits) and
  year, "Fees and Charges" from the December statement and, apart from it, the reinvestment fees on the statements
  given. A year without a December statement is named. With no paths it reads the workspace's `EJ-history` folder.
- `taxtrace costs`: totals a brokerage's annual "Summary of Your Costs Paid to ..." reports (`cost-summary-2023.pdf`,
  `cost-summary-trailing-12-months.pdf`): per year, a row per account (last four digits, CLOSED flag) with fees and
  charges, commissions, margin loan interest, insurance and total, then a lifetime total over the calendar years. The
  trailing-12-months report is shown apart. Each Total row is checked against its account rows, and missing years of
  2020-2025 are named. With no paths it reads the workspace's `EJ-history` folder.
- `taxtrace entry`: the year's entry sheet, to type into a filing site (see [Entry sheet](https://github.com/vinayvobbili/taxtrace/blob/main/docs/return.md#entry-sheet)).
- `taxtrace budget`: a household budget against your bank and card exports: `init`, `import`, `rules`, `basis`, `check` and `status`
  (see [Budget](https://github.com/vinayvobbili/taxtrace/blob/main/docs/budget.md#budget)).
- `taxtrace ui`: the workspace in the browser, with an Import screen (drop files in, filed as `import` files them), the entry sheet as a table, the Budget tab, the Insights tab's charts and a chat (see [Chat](https://github.com/vinayvobbili/taxtrace/blob/main/docs/chat.md#chat)).

- `taxtrace agi`: the year's federal adjusted gross income, against the filed return when there is one. Until the
  year's 1099-DIVs come, `--confirm ordinary_dividends=AMOUNT` (the broker's year-to-date total) fills line 3b and
  `qualified_dividends=AMOUNT` the qualified part; a 1099-DIV read for the year wins and the confirmed figures are left
  out (see
  [Adjusted gross income](https://github.com/vinayvobbili/taxtrace/blob/main/docs/return.md#adjusted-gross-income)).
- `taxtrace d400`: North Carolina's Form D-400 with Schedules S and A (see [Form D-400](https://github.com/vinayvobbili/taxtrace/blob/main/docs/return.md#form-d-400)).
- `taxtrace w2`: reads Form W-2s into the entry sheet, `agi` and `d400` (see [Form W-2](https://github.com/vinayvobbili/taxtrace/blob/main/docs/forms.md#form-w-2)).
- `taxtrace tax`: Form 1040's lines 12e to 24 with Form 1116's credit (see [Total tax](https://github.com/vinayvobbili/taxtrace/blob/main/docs/return.md#total-tax)).
- `taxtrace yoy`: a year against the one before (see [Year over year](https://github.com/vinayvobbili/taxtrace/blob/main/docs/return.md#year-over-year)).
- `taxtrace insights`: what the page's Insights tab can chart, year by year: which years have a whole return (filed,
  or built and projected), what each chart has, what was worked out from other lines (line 11 less line 15 for the
  deductions, line 33 less line 24 for the refund) and why a year or a part is missing. It prints no amounts. The
  charts themselves (where each dollar went, the years racing, refund or owed, the brackets, the rental's scorecard
  and the year's moves) are on the Insights tab of `taxtrace ui`, on this computer only: nothing of it goes to the
  chat or a model. The brackets for 2021 to 2026 are the IRS's yearly inflation adjustments (the sources are in
  `taxtrace/brackets.py`).
