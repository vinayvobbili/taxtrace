// -- Form 8843 for students: a short questionnaire; the server fills the IRS's own form (taxtrace files nothing). The
// answers are kept in this browser, except the passport number and the taxpayer ID, which are kept nowhere.
const F8843_KEEP = "8843-answers";
let f8843Info = null, f8843Ready = false, f8843Timer = 0, f8843Run = 0;
const f8843Secret = { tin: "", passport_number: "" };  // in memory only, for the PDF
let f8843A = {};

function f8843Input(key, label, opts = {}) {
  const el = h("input", { type: opts.type || "text", id: "f8843-" + key, autocomplete: "off", placeholder: opts.ph || "",
    ...(opts.min != null ? { min: opts.min, max: opts.max, inputmode: "numeric" } : {}) });
  el.value = opts.secret ? "" : (f8843A[key] ?? "");
  el.addEventListener("input", () => {
    if (opts.secret) f8843Secret[key] = el.value; else f8843A[key] = el.value;
    f8843Changed();
  });
  return h("label", { class: "f8-field" + (opts.wide ? " wide" : "") }, h("span", {}, label), el, opts.hint ? h("small", {}, opts.hint) : null);
}
function f8843Days(info) {
  return h("div", { class: "f8-years" }, ...info.prior_years.slice().reverse().map(y => {
    const el = h("input", { type: "number", min: 0, max: 366, id: "f8843-days-" + y, inputmode: "numeric", placeholder: "0" });
    el.value = (f8843A.days_present || {})[y] ?? "";
    el.addEventListener("input", () => { (f8843A.days_present ||= {})[y] = el.value; f8843Changed(); });
    return h("label", { class: "f8-year" }, h("b", {}, y), el, h("small", {}, "days"));
  }));
}
// each year's days on another visa in a year with any part as a student: before the student status began (H-4, B-2)
// or after it ended (a change to H-1B). They count towards the test, and line 4b leaves this year's out.
function f8843NotStudent(info) {
  const first = Number(f8843A.first_exempt_year) || info.year;
  const years = info.prior_years.slice().reverse().filter(y => y >= first && !(f8843A.gap_years || []).includes(y) || y === info.year);
  return years.map(y => {
    const el = h("input", { type: "number", min: 0, max: 366, id: "f8843-not-student-" + y, inputmode: "numeric", placeholder: "0" });
    el.value = (f8843A.not_student || {})[y] ?? "";
    el.addEventListener("input", () => { (f8843A.not_student ||= {})[y] = el.value; f8843Changed(); });
    // line 4b is this year's days less these: never taken as 0 in a first year or after a change this year
    const notStudentNow = !/^[FJMQ]/i.test((f8843A.visa || "F").trim());  // the 31 December status isn't a student one
    const needed = y === info.year && (y === first || notStudentNow || f8843A.changed_status || (f8843A.status_note || "").trim() || f8843EnteredOnAnother(info));
    const hint = needed ? "Needed for line 4b: the days before your student status began (on B-2 or H-4, say) or after it ended. 0 if you arrived as a student and kept it all year."
      : y === info.year ? "Before your student status began (a B-2 visit, say) or after it ended (a change to H-1B, say). Usually 0."
      : y === first ? "Before your student status began: on H-4, B-2 or another visa. 0 if you arrived as a student." : "Usually 0.";
    return h("label", { class: "f8-field" }, h("span", {}, `Days of ${y} in the US not as a student`), el, h("small", {}, hint));
  });
}
// line 11: the student visa's letter in each year before this one, where it wasn't the visa's own (J-1, then F-1)
function f8843Letters(info) {
  const first = Number(f8843A.first_exempt_year) || 0, years = [];
  for (let y = Math.max(first, info.year - 6); first && y < info.year; y++) if (!(f8843A.gap_years || []).includes(y)) years.push(y);
  if (!years.length) return null;
  const own = (f8843A.visa || "F").trim().slice(0, 1).toUpperCase() || "F";
  return h("div", { class: "f8-field wide" }, h("span", {}, "Visa held each year (line 11)"),
    h("div", { class: "f8-years" }, ...years.map(y => {
      const sel = h("select", { id: "f8843-visa-" + y }, ...["F", "J", "M", "Q"].map(l => h("option", { value: l, selected: ((f8843A.prior_visas || {})[y] || own) === l }, l)));
      sel.addEventListener("change", () => { (f8843A.prior_visas ||= {})[y] = sel.value; f8843Changed(); });
      return h("label", { class: "f8-year" }, h("b", {}, y), sel);
    })), h("small", {}, "If the visa changed during a year, attach a statement with the new visa and the date, as the form says."));
}
function f8843Gaps(info) {
  const first = Number(f8843A.first_exempt_year) || 0, years = [];
  for (let y = first + 1; y < info.year && first; y++) years.push(y);
  return years.length ? h("div", { class: "f8-gaps" }, h("span", {}, "Years with no part of the year in that status:"),
    ...years.map(y => {
      const on = (f8843A.gap_years || []).includes(y);
      return h("button", { type: "button", class: "chip" + (on ? " on" : ""), "aria-pressed": on, onclick: () => {
        const g = new Set(f8843A.gap_years || []); g.has(y) ? g.delete(y) : g.add(y); f8843A.gap_years = [...g]; f8843Draw(); f8843Changed();
      } }, y);
    })) : null;
}
// line 1a's visa isn't a student one and the entry was this year or has no date: the student status began here later
function f8843EnteredOnAnother(info) {
  const entry = (f8843A.entry_visa || "").trim(), when = (f8843A.entry_date || "").slice(0, 4);
  return !!entry && !/^[FJMQ]/i.test(entry) && (!when || Number(when) >= info.year);
}
// a student with J or Q teacher, trainee or researcher time: the 2-of-6 rule, a professional's to count. A J or Q visa
// is asked in any year, the first too (a researcher's form is Part II, not Part III)
function f8843Teacher(info) {
  const first = Number(f8843A.first_exempt_year) || 0;
  const jq = [f8843A.student_visa, f8843A.visa, f8843A.entry_visa].some(v => /^[JQ]/i.test((v || "").trim()));
  if (!first || (first >= info.year && !jq)) return null;
  const chip = (v, text) => h("button", { type: "button", class: "chip" + (f8843A.teacher_before === v ? " on" : ""), "aria-pressed": f8843A.teacher_before === v,
    onclick: () => { f8843A.teacher_before = v; f8843Draw(); f8843Changed(); } }, text);
  const since = first < info.year ? `Since ${first}` : `In ${info.year}`;
  return h("div", { class: "f8-field wide" }, h("span", {}, `${since}, were you in the US as a J or Q teacher, trainee or researcher rather than a student, for any part of a year?`),
    h("div", { class: "f8-gaps" }, chip("no", "No"), chip("yes", "Yes"), chip("unsure", "Not sure")),
    h("small", {}, "Those years follow another rule (2 of the 6 years before): yes or not sure means a professional should check lines 4b and 12."));
}
function f8843Card(icon, title, ...kids) {
  return h("section", { class: "card f8-card" }, h("h3", {}, h("span", { class: "f8-ico" }, icon), title), h("div", { class: "f8-grid" }, ...kids));
}
function f8843Intro(i) {
  const row = (ico, head, text) => h("li", {}, h("span", { class: "f8-ico" }, ico), h("div", {}, h("b", {}, head), " ", text));
  return h("section", { class: "card f8-intro" },
    h("h3", {}, "Do I need this, and when?"),
    h("ul", {},
      row("🎓", "Who files it.", `International students (non-resident aliens on an F-1, J-1, M-1 or Q-1 visa) who were in the United States during ${i.year} and leave their days as a student out of the residency count (usually the first 5 calendar years) file Form 8843, even with no income at all. It tells the IRS that those days don't count towards becoming a US tax resident.`),
      row("📅", "When.", `With a Form 1040-NR: April 15 if you had wages with US tax withheld, otherwise June 15. With no income, Form 8843 is due the same day as a 1040-NR would be, June 15. For ${i.year} that is ${i.due_no_wages} (${i.due_with_wages} if you had wages with tax withheld). When the day is a weekend or a holiday, it moves to the next business day. The ${i.year} form covers the calendar year, so you can fill it in after December 31, ${i.year}.`),
      row("📮", "Where.", `With a 1040-NR, attach it and mail them together to the address in the 1040-NR instructions. Alone, mail it to: ${i.mail_to}.`),
      row("⚠️", "What it is not.", "It does not replace a Form 1040-NR. If you earned money in the United States (a campus job, a taxable scholarship or stipend), you may need a 1040-NR too, and taxtrace does not prepare one. This is a helper: check every line against the form's instructions; you sign it and you mail it. taxtrace files nothing.")),
    h("p", { class: "f8-src" }, "Sources: the 2026 Form 8843 and its instructions (",
      h("a", { href: i.source, target: "_blank", rel: "noopener" }, "irs.gov/pub/irs-pdf/f8843.pdf"), ") and the 2025 ",
      h("a", { href: "https://www.irs.gov/pub/irs-pdf/i1040nr.pdf", target: "_blank", rel: "noopener" }, "Instructions for Form 1040-NR"),
      " (return due the 15th day of the 6th month after the tax year ends if no wages had US tax withheld)."));
}
function f8843Draw() {
  const i = f8843Info, root = $("f8843-root");
  const first = Number(f8843A.first_exempt_year) || "";
  const years = Array.from({ length: 9 }, (_, k) => i.year - k);
  const sel = h("select", { id: "f8843-first_exempt_year" }, h("option", { value: "" }, "Pick a year"),
    ...years.map(y => h("option", { value: y, selected: y === first }, y)));
  sel.addEventListener("change", () => { f8843A.first_exempt_year = sel.value; f8843A.gap_years = []; f8843Draw(); f8843Changed(); });
  const pdfBtn = h("button", { class: "btn go", id: "f8843-pdf", type: "button", onclick: f8843Pdf }, "Make my Form 8843 (PDF)");
  const body = [f8843Intro(i), h("div", { class: "f8-layout" },
    h("div", { class: "f8-form" },
      f8843Card("🙂", "About you", f8843Input("first_name", "First name and initial"), f8843Input("last_name", "Last name"),
        f8843Input("citizenship", "Country of citizenship", { hint: "More than one? Separate them with a comma." }),
        f8843Input("passport_country", "Country that issued your passport"),
        f8843Input("home_address", "Address in your home country", { wide: true }),
        f8843Input("us_address", "Address in the United States", { wide: true }),
        f8843Input("passport_number", "Passport number (optional)", { secret: true, hint: "Goes on the PDF only. Never saved here." }),
        f8843Input("tin", "US taxpayer ID, if you have one (optional)", { secret: true, hint: "Goes on the PDF only. Never saved here." })),
      f8843Card("🛂", "Your visa", f8843Input("visa", "Visa type on December 31", { ph: "F-1" }),
        f8843Input("entry_visa", "Visa you last entered the US on", { ph: "Same as your visa", hint: "Line 1a. Changed status without leaving (B-2 or H-4 to F-1, say)? The visa you entered on." }),
        f8843Input("student_visa", "Your student visa (F-1, J-1, M-1 or Q-1)", { ph: "Same as above", hint: "Only if neither visa above is one: your student visa before a change to H-1B, say, if you entered on another." }),
        f8843Input("entry_date", "Date you last entered the US", { type: "date", hint: "On your I-94 at i94.cbp.dhs.gov." }),
        f8843Input("status_note", f8843A.changed_status ? "Your status change (needed: it changed this year)"
          : /^[FJMQ]/i.test((f8843A.entry_visa || "F").trim()) ? "Only if your status changed" : "Your status change (needed: you entered on another visa)", { wide: true, hint: "The date of the change and your previous status, for example: changed 10/01/2026 from F-1. Line 1b shows your visa on December 31, then this." }),
        h("label", { class: "f8-check wide" }, h("input", { type: "checkbox", id: "f8843-with_1040nr", checked: !!f8843A.with_1040nr,
          onchange: e => { f8843A.with_1040nr = e.target.checked; f8843Draw(); f8843Changed(); } }),
          h("span", {}, "I'm attaching it to my Form 1040-NR. ", h("small", {}, "Lines 1a to 4a then point to the 1040-NR, and the address boxes stay empty: the form fills them only when it is mailed by itself.")))),
      f8843Card("📆", `Days in the United States`, h("p", { class: "f8-note" }, "Count every day you were here at any time of the day, in each calendar year."), f8843Days(i),
        ...f8843NotStudent(i)),
      f8843Card("🏫", "Your school", f8843Input("school", "School: name, address and telephone", { wide: true, ph: "Initech University, 100 Campus Way, Boulder, CO 80000, then its phone" }),
        f8843Input("director", "Program director: name, address and telephone", { wide: true, hint: "Usually the contact in your school's international student office." })),
      f8843Card("🧮", "Years as a student", h("label", { class: "f8-field" }, h("span", {}, "First calendar year in F, J, M or Q status"), sel,
        h("small", {}, "A student can exclude days for 5 calendar years; any part of a year counts as a year.")), f8843Gaps(i) || "", f8843Letters(i) || "", f8843Teacher(i) || ""),
      f8843Card("📝", "Permanent residence", h("label", { class: "f8-check wide" }, h("input", { type: "checkbox", id: "f8843-applied_green_card", checked: !!f8843A.applied_green_card,
        onchange: e => { f8843A.applied_green_card = e.target.checked; f8843Draw(); f8843Changed(); } }),
        h("span", {}, `In ${i.year} I applied, or took steps to apply, to become a permanent resident, or have a change of status pending`)),
        f8843A.applied_green_card ? f8843Input("green_card_note", "Explain (line 14)", { wide: true }) : "")),
    h("aside", { class: "f8-side" }, h("div", { class: "card f8-result", id: "f8843-result", "aria-live": "polite" }), pdfBtn,
      h("p", { class: "f8-note" }, f8843A.with_1040nr ? "The PDF is made on this computer. Print it and attach it to your 1040-NR: the form is signed only when it is mailed by itself."
        : "The PDF is made on this computer. Print it, sign it and date it by hand, and mail it yourself.")))];
  const who = f8843A.who;
  root.replaceChildren(h("p", { class: "f8-only" }, h("b", {}, ONLY8843), " ", h("a", { href: "#residency" }, "Not sure you need this? Check which return fits you first")), f8843Gate(who),
    ...(who === "visa" ? body : []));
  if (who === "visa") f8843Changed();
}
const ONLY8843 = "Only for international students on a student visa. US citizens and green card holders: you don't need this.";
function f8843Gate(who) {
  const pick = v => { f8843A.who = v; f8843Draw(); browserSet(F8843_KEEP, JSON.stringify(f8843A)); };
  const chip = (v, text) => h("button", { type: "button", class: "chip" + (who === v ? " on" : ""), "aria-pressed": who === v, onclick: () => pick(v) }, text);
  return h("section", { class: "card f8-card f8-gate" }, h("h3", {}, h("span", { class: "f8-ico" }, "🌍"), "Which one are you?"),
    h("div", { class: "f8-gaps" }, chip("visa", "I'm on a student visa (F-1, J-1, M-1 or Q-1)"), chip("citizen", "I'm a US citizen or green card holder")),
    who === "citizen" ? h("p", { class: "f8-note" }, "You don't file Form 8843. It is only for non-resident aliens who want to leave their days in the United States out of the residency count: students, and also teachers, trainees and people kept here by a medical condition (this helper does the student part).") : null,
    who === "visa" ? h("p", { class: "f8-note" }, "A student on one of these visas leaves their days out for the first 5 calendar years (any part of a year counts as a year) and files Form 8843 every year, even with no income. After that you usually count your days like anyone else and may become a tax resident, filing a regular Form 1040, unless you show you don't mean to stay (the form then needs a statement).") : null);
}
function f8843Body() { return { ...f8843A, ...f8843Secret, year: f8843Info.year }; }
function f8843Changed() {
  browserSet(F8843_KEEP, JSON.stringify(f8843A));
  clearTimeout(f8843Timer);
  f8843Timer = setTimeout(f8843Check, 250);
}
async function f8843Check() {
  const out = $("f8843-result"), run = ++f8843Run;
  if (!out) return;
  try {
    const d = await api("/api/8843/check", f8843Body());
    if (run !== f8843Run) return;
    const yr = f8843Info.year, tag = d.resident ? "warn" : "good";
    out.className = "card f8-result " + tag;
    out.replaceChildren(h("h3", {}, "Your days"),
      h("p", { class: "f8-big" }, h("b", {}, d.excluded), ` of your ${(f8843A.days_present || {})[yr] || 0} days in ${yr} you can exclude (line 4b)`),
      h("ul", {}, ...Object.entries(d.counted).sort().reverse().map(([y, n]) => h("li", {}, `${y}: ${n} counted`)),
        h("li", {}, h("b", {}, `Total ${d.total}`), " of the 183 the substantial presence test needs")),
      h("p", { class: "f8-verdict" }, d.resident ? "After the exclusion the test would still count you as a US tax resident this year."
        : d.unsure ? "Your days before your student status began decide this: see the note below."
        : "After the exclusion the test says you would not be a US tax resident this year."),
      ...d.notes.map(n => h("p", { class: "f8-warn" }, n)),
      d.over_five ? h("label", { class: "f8-check f8-intent" }, h("input", { type: "checkbox", id: "f8843-no_intent", checked: !!f8843A.no_intent,
        onchange: e => { f8843A.no_intent = e.target.checked; f8843Changed(); } }),
        h("span", {}, h("b", {}, "I don't intend to live in the US permanently. "), "Past 5 calendar years you can still leave your days out if you can show this. ",
          h("b", { class: "f8-attach" }, "Attach a signed statement of the facts to the form (a closer connection to your home country, no step to become a permanent resident)."))) : "");
    $("f8843-pdf").disabled = false;
  } catch (e) {
    if (run !== f8843Run) return;
    out.className = "card f8-result";
    out.replaceChildren(h("h3", {}, "Your days"), h("p", { class: "f8-need" }, e.message));  // names the answer that is missing, never its value
    $("f8843-pdf").disabled = true;
  }
}
async function f8843Pdf() {
  const btn = $("f8843-pdf");
  btn.disabled = true;
  try {
    const r = await fetch("/api/8843/pdf", { method: "POST", headers: { "X-Taxtrace-Token": TOKEN, "Content-Type": "application/json" }, body: JSON.stringify(f8843Body()) });
    if (!r.ok) throw new Error((await r.json()).error || r.statusText);
    const url = URL.createObjectURL(await r.blob());
    const a = h("a", { href: url, download: `form-8843-${f8843Info.year}.pdf` });
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  } catch (e) { $("f8843-result").append(h("p", { class: "f8-need" }, e.message)); } finally { btn.disabled = false; }
}
// Arriving from the Residency check with nothing filled in here yet: its days, first year, days not as a student and
// whether the status changed, for the same year, carry over, so the two can't disagree.
function f8843FromResidency() {
  if (Object.keys(f8843A.days_present || {}).length || f8843A.first_exempt_year) return;
  let rs;
  try { rs = JSON.parse(browserGet("residency-answers", "{}")) || {}; } catch { return; }
  if (Number(rs.year) !== f8843Info.year || !rs.first_year) return;
  Object.assign(f8843A, { days_present: { ...rs.days }, first_exempt_year: rs.first_year, gap_years: [...(rs.gap_years || [])],
    not_student: { ...(rs.not_student || {}) }, teacher_before: rs.teacher_before || "", changed_status: !!rs.changed_status,
    ...(rs.entry_visa ? { entry_visa: rs.entry_visa } : {}), ...(rs.entry_date ? { entry_date: rs.entry_date } : {}) });
}
async function loadForm8843() {
  if (f8843Ready) return;
  f8843Ready = true;
  try {
    f8843Info = await api("/api/8843/info");
    try { f8843A = JSON.parse(browserGet(F8843_KEEP, "{}")) || {}; } catch { f8843A = {}; }
    if ("days_not_exempt" in f8843A) {  // an earlier version's one answer, for this year
      if (f8843A.days_not_exempt !== "") f8843A.not_student = { [f8843Info.year]: f8843A.days_not_exempt, ...f8843A.not_student };
      delete f8843A.days_not_exempt;
    }
    f8843FromResidency();
    f8843Draw();
  } catch (e) { f8843Ready = false; $("f8843-root").replaceChildren(oops(`Couldn't load Form 8843: ${e.message}`)); }
}
