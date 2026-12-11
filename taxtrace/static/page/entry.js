// -- the entry sheet: each section's rows as a table (value, status, the document it came from), what is still to come,
// and links to the to-do items that mention a section
const ESTATUS = { ready: "Ready", estimate: "Estimate", missing: "Missing" };
let entryFilter = "", entryYear = "";
function todoLink(t) { return h("a", { class: "todolink", href: `#todo-${t.line}`, title: `To do: ${t.title}` }, "✓ ", h("span", {}, t.title)); }
function entryRow(r) {
  return h("tr", { "data-status": r.status },
    html("td", { class: "what" }, inline(r.what)), h("td", { class: "val" }, r.value || (r.status === "missing" ? "—" : "")),
    h("td", { class: "st" }, h("span", { class: "cnt " + r.status }, ESTATUS[r.status])), html("td", { class: "src" }, inline(r.source)));
}
function sectionCard(s, i) {
  const rows = s.rows.filter(r => !entryFilter || r.status !== "ready"), c = s.counts;
  const cls = c.missing ? "has-miss" : c.estimate ? "has-est" : "";
  return h("div", { class: `card sec ${cls}`, "data-section": s.title, style: `animation-delay:${Math.min(i * 40, 400)}ms` },
    h("div", { class: "sec-head" }, h("h3", {}, s.title), h("div", { class: "pills" },
      ...["ready", "estimate", "missing"].filter(k => c[k]).map(k => h("span", { class: "cnt " + k }, `${c[k]} ${k === "estimate" ? (c[k] > 1 ? "estimates" : "estimate") : k}`)))),
    h("table", { class: "etable" }, h("thead", {}, h("tr", {}, h("th", {}, "What"), h("th", { class: "num" }, "Value"), h("th", {}, "Status"), h("th", {}, "From"))),
      h("tbody", {}, rows.length ? rows.map(entryRow) : [h("tr", { class: "empty-row" }, h("td", { colspan: 4 },
        s.rows.length ? "Everything here is ready." : "Nothing for this year so far."))])),
    s.notes.length ? h("ul", { class: "sec-notes" }, s.notes.map(n => html("li", {}, inline(n)))) : null,
    s.todo.length || c.missing || c.estimate ? h("div", { class: "sec-foot" }, h("span", { class: "lbl" }, "To do"),
      ...(s.todo.length ? s.todo.slice(0, 3).map(todoLink) : [h("a", { class: "todolink warn", href: "#todo" }, "Nothing in your list yet: open it")])) : null);
}
function renderEntry(d) {
  const c = d.counts;
  $("entry-title").textContent = `for ${d.year}`;
  $("entry-where").textContent = d.file ? `Also written to ${d.file}. Re-run taxtrace entry ${d.year} after new documents are read.`
    : `Built now from what the other commands saved. taxtrace entry ${d.year} writes it to a file in the workspace.`;
  const yr = $("entry-year");
  yr.replaceChildren(...d.years.map(y => h("option", { value: y, selected: y === d.year }, y)));
  $("entry-todo").textContent = d.open_todo ? `${d.open_todo} open to-do item${d.open_todo > 1 ? "s" : ""}` : "To-do list";
  $("entry-stats").replaceChildren(stat(c.ready, "ready to type", "lead", "✍️"),
    stat(c.estimate, "estimates that can still change", "s-est", "🧮"),
    stat(c.missing, "missing: nothing read yet", "s-miss", "❓"),
    stat(d.coming.length, "forms still to come", d.coming.length ? "warn" : "good", "📬"));
  $("entry-sections").replaceChildren(...d.sections.map(sectionCard));
  $("entry-extra").replaceChildren(
    h("div", { class: "card" }, h("h3", {}, "Still to come"), h("p", { class: "hint" }, d.coming_note),
      d.coming.length ? h("ul", { id: "entry-coming" }, d.coming.map(x => h("li", {}, html("span", {}, inline(x.text)), ...x.todo.slice(0, 2).map(todoLink))))
        : h("div", { class: "ok", id: "entry-coming" }, "Nothing is waiting on a form.")),
    d.questions.length ? h("div", { class: "card" }, h("h3", {}, "Questions still open"),
      h("ul", { id: "entry-questions" }, d.questions.map(q => html("li", {}, inline(q))))) : []);
  $("entry-how").textContent = d.yourself;
}
let entryData = null;
async function loadEntry(year) {
  const done = waiting($("entry-sections"), "entry", "Building the entry sheet", { skel: () => skelCards(4, "tall") });
  try {
    entryData = await api("/api/entry" + (year ? `?year=${year}` : ""));
    done();
    renderEntry(entryData);
  } catch (e) { done(); entryLoaded = false; $("entry-sections").replaceChildren(oops(`Couldn't load the entry sheet: ${e.message}`)); }
}
$("entry-year").addEventListener("change", e => loadEntry(e.target.value));
$("entry-filter").addEventListener("click", e => {
  const b = e.target.closest("button");
  if (!b) return;
  entryFilter = b.dataset.f;
  for (const x of $("entry-filter").children) x.classList.toggle("on", x === b);
  if (entryData) $("entry-sections").replaceChildren(...entryData.sections.map(sectionCard));
});

