// -- Residency check for students on a visa: a few answers in chips and boxes; the server applies the substantial
// presence test and the 5-year student rule (residency.py) and says which federal return fits, line by line. The
// answers (days and years only, nothing that names anyone) are kept in this browser.
const RS_KEEP = "residency-answers";
const RS_FIRST = 1991;  // the earliest first year the check takes (residency.py)
let rsA = null,rsTimer = 0, rsRun = 0;
const RS_TONE = { "1040nr": "nr", "8843_only": "nr", none: "nr", "1040": "res", professional: "pro" };
const RS_ICON = { "1040nr": "📄", "8843_only": "📨", none: "🌿", "1040": "🏠", professional: "🧭" };

function rsYear() { const d = new Date(); return d.getMonth() >= 9 ? d.getFullYear() : d.getFullYear() - 1; }  // from October, this year's return is next
// v2: "away on 1 January" and "left for good" start unanswered (null), never a pressed No
function rsDefaults() {
  return { v: 2, year: rsYear(), visa: "student", before: "", green_card: "no", days: {}, gap_years: [], us_income: true, last_year: "",
    changed_status: false, both_student: false, away_jan1: null, left_for_good: null, teacher_before: "", not_student: {},
    entry_visa: "", entry_date: "" };
}
// the years the picker offers: up to this calendar year (none with no days yet), four of them
function rsYears() { const top = Math.min(rsYear() + 1, new Date().getFullYear()); return [0, 1, 2, 3].map(k => top - k); }
// the years of the three asked about with any part on a student visa: each one's days on another visa count
function rsStudentYearsShown() {
  const y = Number(rsA.year), first = Number(rsA.first_year), last = rsLastYear();
  if (!rsWasStudent() || !first || !last) return [];
  return [y, y - 1, y - 2].filter(yr => yr >= first && yr <= last && !rsA.gap_years.includes(yr));
}
// the last entry as Form 8843's line 1a asks it: on B-2 or H-4 (not a student visa), that year's other-visa days count
function rsEntryOnAnother() { const v = (rsA.entry_visa || "").trim(); return !!v && !/^[FJMQ]/i.test(v); }
function rsEntryYear() { return Number((rsA.entry_date || "").slice(0, 4)) || 0; }
function rsNotStudentHint(yr) {
  const first = Number(rsA.first_year), last = rsLastYear(), entered = rsEntryYear();
  if (rsEntryOnAnother() && (yr === entered || (!entered && yr === Number(rsA.year) && rsA.visa === "student")))
    return `You entered on ${rsA.entry_visa.trim().toUpperCase()}${entered ? ` in ${yr}` : ""}: the days from that entry to your change of status. Needed.`;
  if (rsA.visa === "other" && yr === last) return yr === first
    ? "Before your student visa began (a B-2 visit, say) and from the day your status changed to the end of that year: both count."
    : "From the day your status changed to the end of that year.";
  if (yr === first) return `Before your student visa began: on H-4, B-2 or another visa${yr === last ? ", or after a change to another one" : ""}. Needed: 0 if you arrived on it.`;
  if (yr === Number(rsA.year) && rsA.changed_status && !rsA.both_student) return "Your status changed this year: the days on the other visa. Needed.";
  return yr === last ? "After a change to another visa. Usually 0." : "Usually 0.";
}
function rsNotStudent() {
  return rsStudentYearsShown().map(yr => h("label", { class: "rs-field" }, h("span", {}, `Days of ${yr} in the US not as a student`),
    rsNumber("rs-not-exempt-" + yr, rsA.not_student[yr], v => { rsA.not_student[yr] = v; rsSave(); rsChanged(); }, `Days of ${yr} not as a student`),
    h("small", {}, rsNotStudentHint(yr))));
}
function rsWasStudent() { return rsA.visa === "student" || (rsA.visa === "other" && rsA.before === "student"); }
function rsLastYear() { return rsA.visa === "other" ? Number(rsA.last_year) || "" : Number(rsA.year); }  // the last year with student days
function rsSave() { browserSet(RS_KEEP, JSON.stringify(rsA)); }
function rsSet(k, v, redraw = true) { rsA[k] = v; rsSave(); if (redraw) rsDraw(); rsChanged(); }

function rsChips(key, options) {
  return h("div", { class: "rs-chips", role: "group" }, ...options.map(([v, text]) => {
    const on = rsA[key] === v;
    return h("button", { type: "button", class: "chip" + (on ? " on" : ""), "aria-pressed": on, onclick: () => rsSet(key, v) }, text);
  }));
}
function rsYesNo(key, question, hint) {
  return h("div", { class: "rs-q" }, h("span", {}, question), rsChips(key, [[true, "Yes"], [false, "No"]]), hint ? h("small", {}, hint) : null);
}
function rsNumber(id, value, onInput, label) {
  const el = h("input", { type: "number", id, min: 0, max: 366, inputmode: "numeric", placeholder: "0", value: value ?? "", "aria-label": label });
  el.addEventListener("input", () => onInput(el.value));
  return el;
}
function rsText(id, key, label, opts = {}) {
  const el = h("input", { type: opts.type || "text", id, value: rsA[key] || "", placeholder: opts.ph || "", "aria-label": label });
  el.addEventListener("input", () => { rsA[key] = el.value; rsSave(); rsChanged(); });
  el.addEventListener("change", () => rsDraw());  // the hints and questions that follow from it
  return h("label", { class: "rs-field" }, h("span", {}, label), el, opts.hint ? h("small", {}, opts.hint) : null);
}
function rsCard(icon, title, ...kids) {
  return h("section", { class: "card rs-card" }, h("h3", {}, h("span", { class: "rs-ico" }, icon), title), ...kids);
}
function rsDays() {
  const y = Number(rsA.year);
  return h("div", { class: "rs-years" }, ...[y, y - 1, y - 2].map(yr => h("label", { class: "rs-year" }, h("b", {}, yr),
    rsNumber("rs-days-" + yr, rsA.days[yr], v => { rsA.days[yr] = v; rsSave(); rsChanged(); }, `Days in the US in ${yr}`), h("small", {}, "days"))));
}
function rsStudentYears() {
  const y = Number(rsA.year), first = Number(rsA.first_year) || "", last = rsLastYear();
  const pick = (id, key, value, years) => {
    const sel = h("select", { id }, h("option", { value: "" }, "Pick a year"), ...years.map(v => h("option", { value: v, selected: v === value }, v)));
    sel.addEventListener("change", () => { rsA.gap_years = []; rsSet(key, sel.value); });
    return sel;
  };
  const gaps = [];
  for (let g = first + 1; first && g < last; g++) gaps.push(g);
  return rsCard("🎓", "Years on a student visa",
    h("label", { class: "rs-field" }, h("span", {}, "First calendar year you were in the US on an F, J, M or Q visa"),
      pick("rs-first-year", "first_year", first, Array.from({ length: y - RS_FIRST + 1 }, (_, k) => y - k)),
      h("small", {}, "Any part of a year counts as a whole year: arriving in August makes that year your first.")),
    rsA.visa === "other" ? h("label", { class: "rs-field" }, h("span", {}, "Last calendar year with any part on that visa"),
      pick("rs-last-year", "last_year", last, [y, y - 1, y - 2]), h("small", {}, `Pick ${y} if your status changed during ${y}.`)) : null,
    gaps.length ? h("div", { class: "rs-q" }, h("span", {}, "Years since then with no day at all in the US on one of these visas:"),
      h("div", { class: "rs-chips" }, ...gaps.map(g => {
        const on = rsA.gap_years.includes(g);
        return h("button", { type: "button", class: "chip" + (on ? " on" : ""), "aria-pressed": on, onclick: () => {
          const s = new Set(rsA.gap_years); s.has(g) ? s.delete(g) : s.add(g); rsA.gap_years = [...s].sort(); rsSave(); rsDraw(); rsChanged();
        } }, g);
      })), h("small", {}, "Usually none.")) : null,
    rsText("rs-entry-visa", "entry_visa", "Visa you last entered the US on", { ph: "Same as your student visa",
      hint: "As on Form 8843 line 1a. Changed status without leaving (B-2 or H-4 to F-1, say)? The visa you entered on." }),
    rsText("rs-entry-date", "entry_date", "Date you last entered the US", { type: "date", hint: "On your I-94 at i94.cbp.dhs.gov." }),
    first && (first < last || /^[JQ]/i.test((rsA.entry_visa || "").trim())) ? h("div", { class: "rs-q" }, h("span", {}, `${first < last ? "Since" : "In"} ${first}, were you in the US as a J or Q teacher, trainee or researcher rather than a student, for any part of a year?`),
      rsChips("teacher_before", [["no", "No"], ["yes", "Yes"], ["unsure", "Not sure"]]),
      h("small", {}, "Those years follow another rule (2 of the 6 years before), so yes or not sure means a professional should count them.")) : null);
}
function rsDraw() {
  const root = $("residency-root"), y = Number(rsA.year);
  const yearSel = h("select", { id: "rs-year" }, ...rsYears().map(v => h("option", { value: v, selected: v === y }, v)));
  yearSel.addEventListener("change", () => { Object.assign(rsA, { days: {}, last_year: "", gap_years: [], not_student: {} }); rsSet("year", Number(yearSel.value)); });
  const asks = rsA.green_card === "no" && rsA.visa !== "teacher" && !(rsA.visa === "other" && rsA.before === "teacher");  // the days decide
  const form = h("div", { class: "rs-form" },
    rsCard("📅", "The tax year", h("label", { class: "rs-field" }, h("span", {}, "The year you're filing for"), yearSel)),
    rsCard("🪪", "Green card", rsChips("green_card", [["no", "No green card"], ["all_year", "Held one all year"], ["in_year", "Got it or gave it up this year"]])),
    rsA.green_card === "no" ? rsCard("🛂", "Your visa now", rsChips("visa", [["student", "Student: F-1, J-1, M-1 or Q-1 (or F-2, J-2, M-2 with one)"],
      ["teacher", "J or Q teacher, trainee or researcher"], ["other", "Another visa now (H-1B, B-2 and so on), even if you were a student before"]]),
      rsA.visa === "other" ? h("div", { class: "rs-q" }, h("span", {}, `At any time in ${y - 2} to ${y}, before this visa, were you in the US as a:`),
        rsChips("before", [["student", "Student (F, J, M or Q)"], ["teacher", "J or Q teacher, trainee or researcher"], ["neither", "Neither"]]),
        h("small", {}, "Student days don't count towards the test the way days on your visa now do.")) : null) : null,
    rsA.green_card === "no" && rsWasStudent() ? rsStudentYears() : null,
    asks ? rsCard("🗓️", "Days in the United States",
      h("p", { class: "rs-note" }, "Count every day you were here at any time of the day. Your I-94 travel history at i94.cbp.dhs.gov lists your entries and exits."),
      rsDays(), ...rsNotStudent()) : null,
    asks ? rsCard("✈️", `During ${y}`,
      rsYesNo("changed_status", "Did your visa status change (F-1 to H-1B, say)?"),
      rsA.visa === "student" && rsA.changed_status ? rsYesNo("both_student", "Were both visas student visas (F-1 to J-1, say)?",
        "If not, enter the days you weren't a student under Days in the United States.") : null,
      rsYesNo("away_jan1", "Were you outside the US on January 1, arriving or coming back later?", "A winter trip home that ran past New Year counts."),
      rsYesNo("left_for_good", "Did you leave the US for good?"),
      rsYesNo("us_income", "Did you have US income?", "Wages, a taxable scholarship or stipend, or anything on a Form 1042-S. Bank interest alone doesn't count.")) : null);
  root.replaceChildren(h("div", { class: "rs-layout" }, form,
    h("aside", { class: "rs-side" }, h("div", { class: "card rs-result", id: "rs-result", "aria-live": "polite" }, h("p", { class: "rs-note" }, "Answer the questions to see which return fits.")))));
}
function rsBody() {
  const days = {}, notStudent = {}, y = Number(rsA.year), asked = rsStudentYearsShown();
  for (const yr of [y, y - 1, y - 2]) if (rsA.days[yr] !== "" && rsA.days[yr] != null) days[yr] = rsA.days[yr];
  for (const yr of asked) if (rsA.not_student[yr] !== "" && rsA.not_student[yr] != null) notStudent[yr] = rsA.not_student[yr];
  return { ...rsA, days, not_student: notStudent };
}
function rsChanged() { clearTimeout(rsTimer); rsTimer = setTimeout(rsCheck, 250); }
function rsShow(d) {
  const tone = RS_TONE[d.outcome] || "pro", out = $("rs-result");
  const to8843 = ["1040nr", "8843_only"].includes(d.outcome) || (d.outcome === "1040" && rsA.visa === "student");
  out.className = `card rs-result ${tone}`;
  out.replaceChildren(
    h("div", { class: "rs-verdict" }, h("span", { class: "rs-badge" }, RS_ICON[d.outcome] || "🧭"), h("b", {}, d.headline)),
    h("h4", {}, "How it was counted"), h("ol", { class: "rs-steps" }, d.steps.map(s => h("li", {}, s))),
    d.notes.length ? h("ul", { class: "rs-flags" }, d.notes.map(n => h("li", {}, n))) : "",  // replaceChildren would show a null as text
    to8843 ? h("a", { class: "btn go rs-go", href: "#form8843" }, "Fill in Form 8843 →") : "",
    d.outcome === "1040nr" ? h("p", { class: "rs-note" }, "A 1040-NR needs your W-2, 1042-S and 1099-INT amounts: the ",
      h("a", { href: "#entry" }, "hand-off card on the Entry sheet"), " maps them to its lines. taxtrace does not prepare the return.") : "",
    h("details", { class: "rs-wont" }, h("summary", {}, "What this check never decides"), h("ul", {}, d.wont.map(w => h("li", {}, w)))),
    h("p", { class: "rs-disclaimer" }, d.disclaimer, " ", h("a", { href: d.source, target: "_blank", rel: "noopener" }, "IRS Publication 519")));
}
async function rsCheck() {
  const run = ++rsRun, out = $("rs-result");
  if (!out) return;
  try {
    const d = await api("/api/residency", rsBody());
    if (run === rsRun) rsShow(d);
  } catch (e) {
    if (run !== rsRun) return;
    out.className = "card rs-result";
    out.replaceChildren(h("p", { class: "rs-need" }, h("b", {}, "Still needed: "), e.message));
  }
}
function loadResidency() {
  if (rsA) return;
  let saved = {};
  try { saved = JSON.parse(browserGet(RS_KEEP, "{}")) || {}; } catch { saved = {}; }
  // an earlier version (no v) saved its pressed default No as an answer: test what was saved, before the defaults
  // (which carry v) are merged in
  if (!saved.v) Object.assign(saved, { away_jan1: null, left_for_good: null });
  rsA = { ...rsDefaults(), ...saved, v: 2 };
  if ("days_not_exempt" in rsA) {  // an earlier version's one answer, for the last student year
    if (rsA.days_not_exempt !== "" && rsLastYear()) rsA.not_student = { [rsLastYear()]: rsA.days_not_exempt, ...rsA.not_student };
    delete rsA.days_not_exempt;
  }
  if (!rsYears().includes(Number(rsA.year))) Object.assign(rsA, { year: rsYear(), days: {}, last_year: "", gap_years: [], not_student: {} });
  rsDraw(); rsChanged();
}
