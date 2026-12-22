# Forms: W-2, 1098, 1098-T, 1099, Schedule E, Form 8995, and the international student pieces

## Form W-2

`taxtrace w2 "2026 W-2 Initech.pdf"` writes `forms/2026 W-2 Initech.json`: boxes 1 to 8, 10, 11, 12 (each code with its
amount), 16 to 19, the state in box 15, the employer's name and EIN, and the year.

The IRS's form and a payroll company's substitute hold the same boxes in different places, so each box is found by the
words of its label, and its value under or beside that label. Two or four copies on a page, or the same form on another
page, count once. If the copies show different wages, it asks, since that may be a second employer's.

Only the last four digits of the employee's Social Security number are kept. Box 13's checkboxes and box 14 aren't read:
the entry sheet says to type box 13 from the form.

It checks that box 4 is 6.2% of box 3 and box 6 at least 1.45% of box 5, and asks about what needs another form: box 8
(allocated tips), box 10 (Form 2441), box 11, code W in box 12 (Form 8889), a second state's row, and a corrected W-2c.

The entry sheet shows the W-2's boxes in place of the pay stub's estimate, `agi` uses box 1 for wages, and `d400` uses
box 17 for the state tax withheld. Box 10's dependent care benefits follow Form 2441: what's excluded is the smallest of
the benefits, the care expenses, each spouse's earned income and the year's limit, and the rest is wages on line 1e, so
a joint return with no earned income for the spouse excludes nothing (`agi --confirm care_expenses= spouse_earned=`). The tests read the words of the IRS's own page with made-up values printed on it
(`scripts/make-w2-fixture`).

## Form 1098

```bash
taxtrace 1098 2025            # every Form 1098 in <workspace>/2025
taxtrace 1098 2025 --layout   # also each value's text, masked, and where it sits
```

A lender's 1098 is a printed form too. Each box is found by its number and the first words of its label, matched
with the spaces taken out, since a lender's print can split a word ("M ortgage"). Its value is what sits under the
label, from the box's number to the next box's label beside it or below it. The lender's TIN, the borrower's (last
four digits only), the account number and the calendar year are read by their labels. The values go to
`<workspace>/forms/<document>.json`; the terminal gets which boxes hold amounts, the checks and the questions.

- Box 1 has to be there, and has to be under 15% of box 2's principal: more is a misread, not a mortgage.
- Box 10 (other) isn't interest. What the lender prints beside it (often taxes or insurance paid from escrow)
  decides where it goes, so it's a question, as are a refund of interest (box 4), insurance premiums (box 5),
  points (box 6), more than one property (box 9) and a corrected form.
- Box 8's address, or box 7's mark, says which property the interest is for: a rental's goes on Schedule E line 12,
  a home's on Schedule A. A 1098 with neither is a question.

## Form 1098-T

```bash
taxtrace 1098t 2026           # every Form 1098-T in <workspace>/2026
taxtrace 1098t 2026 --layout  # also the school and student (masked) and each value's place
```

Read like the 1098, from the IRS's current layout (Rev. 2026, irs.gov/pub/irs-pdf/f1098t.pdf): box 1 payments received
for qualified tuition and related expenses, box 4 adjustments made for a prior year, box 5 scholarships or grants, box
6 adjustments to scholarships or grants for a prior year, box 7 (checked when box 1 includes amounts for an academic
period beginning January to March of next year), box 8 (at least half-time student), box 9 (graduate student) and
box 10 (insurance contract reimbursements or refunds). Boxes 2 and 3 are reserved and never read. The school, the
student, the school's EIN, the last four digits of the student's TIN, the service provider's account number and the
calendar year (printed beside "Form 1098-T") are read by their labels. The values go to
`<workspace>/forms/<document>.json`; the terminal gets which boxes hold amounts, which of boxes 7, 8 and 9 are
checked, the checks and the questions. `get_form_checks` takes `form: "1098-T"`.

- Box 1 or box 5 has to hold an amount, the year has to be printed, and boxes 7, 8 and 9 have to be on the page.
- Scholarships (box 5) above the payments (box 1), or a box 5 with nothing in box 1 (a full scholarship), pass but are
  a question: the excess may be taxable income. A box 4 above box 1 can be right too, so it is only a question.
- Questions: a prior-year adjustment (box 4 or 6), insurance reimbursements (box 10), box 7 checked, box 9 checked (a
  graduate student can claim only the Lifetime Learning credit) and box 8 unchecked (the American Opportunity credit
  needs at least half-time), and a corrected form.

Education credits (the American Opportunity and Lifetime Learning credits, Form 8863) generally need US resident
status for tax purposes: a nonresident alien generally can't claim them. taxtrace only reads and checks the form; it
never files and doesn't work out the credit. The entry sheet lists each form's boxes under "Education (Form 1098-T)"
with that note, last year's school shows under "still to come", and `moves` lists the credit among what the return
settles.

To rebuild the test statements (the IRS's own page with made-up values for Initech University), see
`scripts/make-1098t-fixture`; `--pdfs FOLDER` also saves them as PDFs for a demo workspace.

## For international students

Five pieces for a student on an F-1, J-1, M-1 or Q-1 visa. None of them prepares a Form 1040-NR (a nonresident
return): taxtrace works out no nonresident tax, picks no treaty benefit and files nothing. They tell you which return
fits, fill the one form that is only paperwork, and hand your numbers to the tool you file with.

- **Residency check** (the Residency tab, or `taxtrace residency --year 2026 --days 300,280,120`): applies the
  substantial presence test and the 5-year student rule (IRS Publication 519) to a few answers and says which federal
  return fits: a 1040-NR with Form 8843, Form 8843 alone, a regular 1040, or see a professional, with the counting
  shown line by line. It refuses dual-status years, treaty choices, Form 8840 and resident elections. On another visa
  now, an H-1B say, answer for the student time too:
  `--visa other --before student --first-year 2023 --last-year 2026 --not-exempt 92`. Days in a student year on
  another visa count (H-4 or B-2 before the student visa began): give them by year, `--not-exempt 2025=243`. When the
  first student year's are missing and could decide the test, the answer is "see a professional".
- **Form 8843** (the Form 8843 tab, or `taxtrace 8843 fill answers.json out.pdf`): a short questionnaire that fills the
  IRS's own Form 8843 to print, sign and mail yourself. Only for international students on a student visa; US
  citizens and green card holders don't file it. Past the fifth calendar year a student's days count unless they
  show no intent to stay: the tab then offers that tick and reminds you to attach the signed statement. The passport
  number and taxpayer ID go on the PDF only and are kept nowhere; the other answers stay in this browser. It fills
  only the 2026 form, and attached to a 1040-NR it leaves the address boxes empty, as the form says.
- **Form 1042-S reader** (`taxtrace 1042s`): reads each box by where its label sits: income code, gross income,
  exemption code and tax rate, tax withheld, the payer and the country. Recipient name, address, taxpayer ID and
  account number are never read. The values go to the workspace's `forms` folder; `get_form_checks` takes
  `form: "1042-S"`. It is tested on a synthetic layout drawn from the IRS form, not on a real student's copy.
- **Form 1098-T reader**: see [Form 1098-T](#form-1098-t) above.
- **Nonresident hand-off sheet** (a card on the Entry sheet tab, or `taxtrace handoff 2026`): maps the W-2, 1042-S
  and 1099-INT amounts read to Form 1040-NR lines and Schedule OI items, lists the treaty articles to check as
  pointers only, and flags the common mistakes (a 1040 instead of a 1040-NR, education credits, Social Security tax
  withheld, bank interest, a missing Form 8843, a state return, a 1098-T with more scholarship than tuition, a 1042-S
  box 10 that isn't box 7a), income it can't place and forms with no year read. Take it into Sprintax, GLACIER Tax
  Prep, a campus VITA site or TaxAct. The MCP tool `get_handoff` returns the lines and flags with every value masked;
  `taxtrace handoff --masked` prints that same view.

North Carolina's Form D-400 is for full-year residents only, so a nonresident student's state return isn't prepared.

## Forms 1099-DIV and 1099-INT

```bash
taxtrace 1099 2025            # every consolidated 1099 statement in <workspace>/2025
taxtrace 1099 2025 --layout   # also the account and each box's label, with its value masked
taxtrace 1099 2025 --unlock   # also ask the Keychain for locked documents' passwords
```

Brokers' statements are seldom locked, so a locked document is skipped without asking the Keychain unless
`--unlock` is given: the folder's other locked files (a W-2, a return) never prompt.

A broker's consolidated statement prints each form as a column of rows under its title ("1099-DIV Dividends and
Distributions - 2025 ..."), the forms side by side: a box's id, its label, and the amount well right of the label.
A box id printed a little under its label's line is on that row. The year is the title's; the payer's TIN and the
account number are read by their labels. A statement printed twice counts once. The values go to
`<workspace>/forms/<document>.json`; the terminal gets which boxes hold amounts, the checks and the questions.

- The form's own arithmetic is checked: qualified dividends (1b), section 897 ordinary dividends (2e) and section
  199A dividends (5) are each part of the ordinary dividends (1a), and 2b, 2c, 2d and 2f part of the capital gain
  distributions (2a).
- Box 5 is Form 8995 line 6 (`qbi`).
- The boxes that change where an amount goes are questions: foreign tax paid (with box 8's country), a return of
  capital (box 3), tax withheld, liquidation distributions, exempt-interest dividends, and on a 1099-INT the early
  withdrawal penalty, Treasury interest (North Carolina doesn't tax it), tax-exempt interest and bond premium. So is
  a corrected form.

## Schedule E

```bash
taxtrace prior                 # also reads the filed returns' Schedule E: the property, lines 3 to 20, line 19's list
taxtrace 1098 2025
taxtrace rental --year 2025    # reads the answers and policies in <workspace>/2025, writes schedule-e/2025.json
```

`rental` puts one property's Part I together from what's been read, each line with where it came from:

- Rents and expenses from the answers typed into the preparer's questions ("Rental income = $1,200/month",
  "Repairs = $400/year"), under a rental heading. A month's amount is taken twelve times, and that's a question.
- Mortgage interest (line 12) from the 1098 whose box 8 is the property's address, and its box 10, when the lender's
  description says taxes or insurance paid from escrow, on line 16 or 9.
- Insurance (line 9) from the landlord policy's declarations page for the property: its annual premium. A policy new
  this year is a question: an earlier one's premium paid this year counts too.
- Depreciation (line 18) from the latest filed depreciation schedule `prior` saved, rolled forward without opening
  the return again (or `prior --project`'s, when it's newer). Rolled over more than one year, it's a question.

When the year's own return has been filed and read, each line is checked against its Schedule E: a rehearsal that
shows which lines the build and the preparer part on, and whether taxtrace's is more or less, never by how much.

What only you know is settled with `--confirm`, kept in `schedule-e/<year>-confirmed.json` for every later run:
`fair_rental_days=365`, `personal_use_days=0`, `rent_all_year=yes`, `rent=AMOUNT` (the rent every tenant paid in the
year, together, in place of the answers' monthly figure), `earlier_policy=AMOUNT` (a premium paid this year for a
policy before the one read, `0` for none), `dues=AMOUNT` (association dues, line 19), and `cleaning=AMOUNT` and
`repairs=AMOUNT` (the year's receipts added up, lines 7 and 14, a repair a tenant paid out of the rent among them).

A document goes with the property when its address has the same house number and street. A line the latest filed
Schedule E had that this year has nothing for (association dues on line 19) is a question, as are the fair rental
and personal use days. Locked documents are skipped without a Keychain prompt: answers and policies aren't locked.

## Form 8995

```bash
taxtrace qbi --year 2025            # writes qbi/2025.json from what k1, rental and prior saved
taxtrace qbi --year 2025 --layout   # also each K-1's Section 199A statement rows: what each is and its sign
taxtrace qbi --year 2025 --confirm k1_4567=business --confirm rental=not
```

`qbi` puts the simplified Form 8995 together from what's been saved, opening no document:

- Each partnership's qualified business income is its K-1's passive income or loss (boxes 1, 2, 3 and 10, less 12),
  the figure a preparer's Form 8995 carries, rather than the Section 199A statement's own total.
- The rental's is Schedule E's net from `rental`.
- A passive loss Form 8582 doesn't allow isn't qualified business income until a later year allows it. Each
  activity's amount is what the year's Form 8582 let through (its overall gain or loss, less what it carried on):
  the filed one when the year's return is read, otherwise the one `passive` worked out. With neither, the amounts
  are before that limit, and that's a question.
- Which businesses count follows last year's filed Form 8995: a partnership it listed (by its EIN's last four
  digits) that has income or a loss this year, and the rental if it listed a Schedule E. One it didn't list is a
  question for `--confirm k1_<last four>=business|not` (or `rental=`), kept in `qbi/<year>-confirmed.json`.
- Line 6 is the K-1s' REIT dividends and PTP income and the year's 1099-DIVs' section 199A dividends (box 5, from
  `taxtrace 1099`). Last year's losses carried on (lines 16 and 17) come in on lines 3 and 7. Lines 11 to 15 need taxable income, so
  the deduction is known only when line 10 is zero. The threshold for the simplified form follows the filing status
  `foreign --confirm filing=` kept; above it Form 8995-A applies, which taxtrace doesn't do yet.

When the year's own return has been filed and read, every line and business is checked against its Form 8995. A
business whose amount disagrees names the other figure the filed one matches (the Section 199A statement's total,
an aggregated group's, the filed Schedule E's net), so a rehearsal shows where a build and the preparer part ways.
The terminal gets which businesses are income or a loss, the checks and the questions, never an amount.
