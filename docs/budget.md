# Budget

`taxtrace budget` keeps a household budget against what your bank and card exports say was spent, and the page's
**Budget** tab shows it. It's separate from the return: nothing here is read as a tax document, and nothing is sent
anywhere.

## The files

Everything lives in the workspace's `budget/` folder (`~/TaxData/budget`, or under `$TAXTRACE_HOME`). taxtrace
never reads that folder as documents: the chat, the MCP tools and `taxtrace list` don't see it. Like the rest of the
workspace, it is refused inside a git repository.

- `budget-<year>.toml`, the plan: spending lines in four groups (fixed bills, daily essentials, family,
  discretionary), each with a monthly budget; a month can override it, and sub-lines can split a parent. Sinking
  funds have a monthly transfer, what they're planned to pay, an opening balance and an optional target.
- `rules.toml`, the payee rules: payee words to a line, a sub-line or a fund, or `exclude = true` for what isn't
  spending (card payments, transfers between your accounts, income, investments). `one_off = true` marks a one-off.
- `actuals/<yyyy-mm>.json`, written by `import`: a month's transactions and their per-line totals.

Raw exports are copied to a folder on this computer only, never the workspace (which you may sync):
`~/Library/Application Support/budget-private/statements/<yyyy-mm>/` on macOS, or `$TAXTRACE_BUDGET_PRIVATE`.
taxtrace refuses that folder inside the workspace or a git repository.

A plan, made up:

```toml
year = 2031
refunds = "net"   # a refund lowers its line; "exclude" leaves refunds out
near = 80         # percent used that turns a bar amber

[[lines]]
name = "Groceries"
group = "essentials"
icon = "🛒"
monthly = 480

[[lines]]
name = "Dining out"
group = "discretionary"
icon = "🍽️"
monthly = 280
cap = true

[[lines]]
name = "Utilities"
group = "fixed"
icon = "💡"
  [[lines.sub]]
  name = "Power"
  monthly = 120
  overrides = { "2031-01" = 165 }
  [[lines.sub]]
  name = "Water"
  monthly = 55

[[funds]]
name = "Travel"
icon = "✈️"
monthly = 260
opening = 520
planned = { "2031-07" = 1350 }
```

And its rules:

```toml
[[rules]]
match = ["Globex Grocery", "Soylent Market"]
line = "Groceries"

[[rules]]
match = "Initech Power"
line = "Power"

[[rules]]
match = ["Card Payment", "Initech Payroll"]
exclude = true

[[rules]]
match = "Umbrella County Tax"
exclude = true
one_off = true
```

Words match whole words in the payee, in any case, and the longest match wins: "Globex Grocery" beats "Globex".
A row no rule matches, which the export marks as a transfer, income or a payment, is left out; any other is
"unmatched", counted on its own until you write a rule for it.

## Commands

```
taxtrace budget init                                  # a made-up household in budget/sample/ to try
taxtrace budget status --dir ~/TaxData/budget/sample  # ...and what it looks like
taxtrace budget import march.csv --month 2031-03      # a month's bank or card export
taxtrace budget rules --unmatched                     # payees no rule matches yet
taxtrace budget rules --add "Globex Outlet -> Shopping"
taxtrace budget status                                # the year to date, line by line
taxtrace budget status --month 2031-03                # one month
taxtrace budget basis                                 # which lines have a recorded basis
taxtrace budget basis Groceries --method "average of the last three months, rounded up" \
    --period "2030-08 to 2030-10" --items-from groceries-2030.txt
taxtrace budget check                                 # a spreadsheet's copy against the budget file (see below)
```

- `basis` shows or sets how a line's budget was set (see below). With no line it lists which ones have one; with a
  line and nothing else it shows that line's; with `--method`, `--period`, `--note`, `--amount-per-month` or
  `--items-from` it writes them into the budget file (what is given replaces what was there, the rest stays;
  `--clear` removes it). `--items-from` reads the past payments from a pipe-separated or CSV transactions file with
  the importer's own readers and keeps each one's month, payee and amount, never the account.

- `import` reads a CSV by its column names, never by who issued it: a date, a description (or payee, merchant,
  name), and an amount or separate debit and credit columns; a status column marks pending rows. Whether spending
  is negative is read off the rows, or given with `--sign spend-negative|spend-positive`. It also reads
  pipe-separated transactions, one per line: `date | account | payee | category | amount | flags`, spending
  positive, flags such as PENDING, TRANSFER, INCOME or ONE-OFF. It prints counts only: rows read, lines skipped,
  new and already imported, pending, refunds, left out, unmatched.
- Importing the same file again changes nothing: it replaces what that file gave before, so a pending row that
  has since posted is counted once. The same rows from another file are skipped as duplicates.
- `--trial` marks a try-out month before the plan's year: it shows on its own and never in the year's totals.
- `status` prints each line's budget, spent, remaining, share used and pace (spending against the plan for the
  days gone by: 100% is on plan), with the monthly average for the year to date, then the funds' balances and the
  rows outside the lines.

## How a budget was set

A line, a sub-line or a fund can carry a `basis` table: the method in words (an average of the last months, a
quote, a round-up, a decision), the period it covers, a note, the monthly figure it came to, and the past payments
it came from. All of it is optional.

```toml
[[lines]]
name = "Groceries"
group = "essentials"
monthly = 400
  [lines.basis]
  method = "average of the last three months, rounded up"
  period = "2030-08 to 2030-10"
  amount_per_month = 395
  note = "Dinner parties not counted."
  items = [
    { month = "2030-10", payee = "Globex Grocery", amount = 410.50 },
    { month = "2030-09", payee = "Soylent Market", amount = 22.25 },
  ]
```

A sub-line's table is `[lines.sub.basis]`, a fund's `[funds.basis]`. The Budget tab's info icon on a card opens it.

## A rental property

A budget file can also hold `[[properties]]`: a property you rent out, with what comes in and what goes out. It is
kept apart from the household's lines, so it never changes the tiles, the group bar or the over count.

```toml
[[properties]]
name = "Initech Row 12"
  [[properties.income]]
  name = "Rent"
  monthly = 1500
  [[properties.costs]]
  name = "HOA"
  monthly = 90
  [[properties.costs]]
  name = "Property tax"
  monthly = 180
  funded_by = "Rental reserve"      # a sinking fund that pays for it: the card says so
```

Each income or cost is a line like any other: a `monthly` amount, optional `overrides`, `icon`, `cap` and `basis`
(`[properties.costs.basis]`; the property itself takes one too), and payee rules route payments to it by its name.
A rent deposit is money in: the importer leaves a deposit that no rule claims out of the spending (as any income),
and a rule such as `match = "Initech Tenant"`, `line = "Rent"` counts it as **received** on the Rent line, whichever
sign the export gives it. `funded_by` must name a sinking fund; it is a label (the cost still counts in the net).

The property's net is the income budgeted less the costs budgeted, a month and a year, and what was actually
received less what was spent in the period in view. `taxtrace budget status` prints each property's lines and its
net.

## Checking a spreadsheet's copy

If you also keep the budget in a spreadsheet (a Google Sheet, say) the two copies drift apart: you change a cap in one
and forget the other. `taxtrace budget check` reads CSV exports of the spreadsheet's tabs and lists every figure on
which they disagree with the budget file. It only reports: it never writes to either side and never signs in to
anything.

```
taxtrace budget check                          # the exports named in sheet-map.toml
taxtrace budget check --sheet ~/Downloads/tracker.csv   # use this export in place of the map's tracker.csv
taxtrace budget check --map other-map.toml --tolerance 1
```

It prints the counts first (lines and figures compared, differences), then the list: lines only in the spreadsheet,
lines only in taxtrace, and each figure that differs with its line, month (or "year"), the spreadsheet's figure,
taxtrace's and the difference (spreadsheet minus taxtrace). Amounts only. The exit code is 0 when they agree, 1 when
they differ and 2 when the map or an export can't be read (the message names the file and the column or row).
Differences up to the tolerance (0.50 by default; `--tolerance` or `tolerance =` in the map) count as the same.

Export each tab as CSV (in Google Sheets: File, Download, Comma-separated values) over the files in
`budget/sheet-exports/`, then run the check again. The check reads those files as they are, so it is only as fresh
as the last export; the Budget tab says which day that was.

The map, `sheet-map.toml` in the budget folder, says which column or row holds which line. A made-up one:

```toml
tolerance = 0.50                       # optional

[[sources]]
file = "sheet-exports/tracker.csv"     # relative to the map's folder
kind = "month-grid"                    # one row per month, one column per figure
month_column = "Month"                 # the header of the column that names the month
months = "2031-01..2031-12"            # optional: default is the plan's twelve months
total_row = "2031 total"               # optional: the row of yearly totals, compared with the plan's year
total = "Spending lines total"         # optional: the column holding every spending line's total
watch = ["budget", "CAP"]              # optional: a column ending in one of these words and not mapped
                                       # below is reported as only in the spreadsheet
ignore = ["Variance (actual - budget)"]  # optional: columns that `watch` should pass over (not lines)
  [sources.lines]                      # line, sub-line or property line -> its monthly budget column
  "Groceries" = "Groceries budget"
  "Dining out" = "Dining out CAP"
  "Power" = "Power budget"
  "Rent" = "Rent budget"
  [sources.transfers]                  # sinking fund -> its monthly transfer column
  "Travel" = "Travel transfer"
  [sources.planned]                    # sinking fund -> what it is planned to pay, by month
  "Travel" = "Travel spent plan"

[[sources]]
file = "sheet-exports/detail.csv"
kind = "year-table"                    # one row per line, with a yearly and/or a monthly figure
name_column = "Sub-line"               # the header of the column that names the row
annual_column = "Annual budget"        # compared with the plan's year
monthly_column = "Monthly budget"      # compared with the plan's usual monthly figure
  [sources.lines]                      # line -> the row's name
  "Power" = "Power"
  "Water" = "Water"
```

- A column or row is found by its words alone: case, emoji and punctuation don't matter, so a header written
  "💡 Power budget" matches `"Power budget"`. Two columns with the same words are refused.
- A tab's export can hold several tables or a title above the header: the header row is the first one that has the
  month column (or the name column). Rows below it whose month cell isn't a month (a total, a baseline) are skipped,
  except the `total_row`. A month is written 2031-03, 2031-03-01, 3/1/2031, Mar 2031 or March 2031.
- An amount is read from $1,250, -$40, (40) or 12.5. A blank cell is no budget (zero); a cell that isn't an
  amount is a read error naming its file, column and month.
- A line the map names that the budget file doesn't have is "only in the spreadsheet". A line, sub-line, property
  line or fund in the budget file that no source maps is "only in taxtrace" (a fund by its transfer, and by its
  planned spending when it plans any). A line with sub-lines is covered by its own column or by one for each sub-line.
- `taxtrace budget status` ends with one line, "Sheet check: in sync", "Sheet check: N differences, run taxtrace
  budget check" or "Sheet check: unavailable, run taxtrace budget check", once a `sheet-map.toml` is there.
- The map and the exports are private like the rest of the budget folder: git and the package build leave them out,
  and nothing lists them as documents or sends them to a model.

## The Budget tab

`taxtrace ui`, then **Budget**. Year to date by default (once the plan's year has a month imported; until then, the
latest month), or any imported month.

- Tiles: the budget so far (and per month and per year), spent (with the monthly average), what's left, pace
  against the plan, and how many lines are over.
- A small badge beside the period and layout controls, after a quiet check that never holds the page up: green
  **Sheet in sync**, amber **Sheet differs: N lines** or grey **Sheet check unavailable** (no `sheet-map.toml` or
  export yet). Clicking it opens a dialog with the counts, the differences (line, month, the spreadsheet's figure,
  taxtrace's, the difference), the lines on one side only, the day of the export it compared and how to refresh it
  (export the tabs again, see above). With Demo data on, a small link beside it switches between an invented
  spreadsheet that agrees and one that doesn't.
- "Where our money goes": spending by group as one bar, with the groups' colours: blue fixed bills, teal daily
  essentials, violet family, orange discretionary.
- A card per line, over-budget lines first: its icon, budget, spent, left, share used, a bar and a ring (green
  left, amber spent, red when over). A small **≡** icon beside "Spent" opens a dialog titled "<line> spent" with the
  payments behind that number for the selected month or the year to date: date, payee (flags for pending, refund
  and one-off), amount, newest first, and a total that equals the card's Spent figure; no payments says so. A group
  header's lists all its sub-lines' payments with the sub-line's name on each row. The rows load from this computer
  when opened. Account numbers are never shown: an account's digits become ••••.
- A line with sub-lines is a heading, not a card: a full-width header with its icon, group, total budget, spent and
  left, a thin bar and the year's figure, and under it one card per sub-line, the same card as any other line in
  the group's colour, over-budget ones first, each with its own payments. Payments that match the parent but no
  sub-line get a "Not split" card (only when there are some). The tiles, the group bar and the over count use the
  parent's totals, so nothing counts twice.
- Sinking funds: each balance against its target.
- Every card (lines, sub-lines, group headers and funds) has a small **i** icon beside its name. It opens a dialog
  titled with the line, "How this budget was set": the budget, the basis figure and period, the method and note,
  the past payments grouped by payee with their months (newest first), their total and the resulting monthly
  budget. A line with no basis says "No basis recorded yet" and how to add one. Esc, the × or a click outside
  closes it, and focus goes back to the icon.
- Numbers the page has no value for read as a dash, never NaN; a period with nothing imported says so.
- Not in the lines: pending, refunds, one-offs, what was left out and what matched no rule.
- Properties, after the spending lines and sinking funds: per property a header with its icon, rent in and costs
  a month, the net a month and a year (and a net tile), what was received and spent in the period in view, then a
  card per income or cost line in the same design: rent cards are green and say "received" and "still to come"
  (never "over"), costs say what fund pays for them. The info icons work as on any card.
- **Cards | Charts** beside the period toggle (remembered in the browser). Charts shows, for the month or year to
  date in view: a wide bar chart of budget against spent per line (spent turns red when over), the colour key, then
  a pie for spending by group type and a ring per line, a group's sub-lines under its name, then each property's
  net and one ring per rent or cost line. A ring is amber for spent and green for what remains, so a line with
  nothing spent is a calm green ring, and one red ring when the line is over; rent fills green. Each says "budget
  $X, spent $Y" from the data, hovering shows the amounts, and clicking a ring or a bar opens the payments behind it.
  A period with no budget and no spending says there is nothing to chart.
- **Demo data** shows a made-up household (with a rental property) instead of yours, to try the screen or take a
  picture of it.

## Cash on hand

The Budget tab opens with a **Cash on hand** section: the newest snapshot of the cash in each account, its as-of date
and how old it is, against your set-asides. Taxable cash less the sum of the set-asides' targets is what's free to
spend (a negative number is the shortfall); retirement cash is listed but never counted as spendable.

```
taxtrace cash --set 4821=18400 --label "Initech Checking" --date 2031-04-07   # --kind taxable is the default
taxtrace cash --set 0156=9500 --kind retirement --date 2031-04-07             # same day: added to that snapshot
taxtrace cash --bucket "April tax bill=12000:8000" --bucket "Rental reserve=10000"   # NAME=TARGET[:SETASIDE]
taxtrace cash                                                                 # the newest snapshot, masked
```

- An account is its last 4 characters only; a longer number is refused (and not echoed). Snapshots and set-asides are
  kept in the workspace's `cash/` folder, which is never read as documents; giving the same day or the same set-aside
  again replaces what it had. Count every account in one day's snapshot: the page shows the newest snapshot alone.
- The command prints amounts masked (`#`); the real amounts are on the page only, like the rest of the Budget tab. No
  MCP tool or chat path reads them. **Demo data** shows a made-up household's cash.

## Not yet

- Pasting a page of transactions copied from a website (`taxtrace budget paste`) waits for a sample of that page.
- OFX and QFX files, splitting one receipt across two lines, and paying an overspent line from a fund.
