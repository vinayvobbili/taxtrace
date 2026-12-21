// -- the nonresident hand-off sheet, under the entry sheet: where each W-2, 1042-S and 1099-INT amount goes on the
// 1040-NR, the treaty articles to check, the common mistakes, and where to file. Opens on a click; real values live here only.
let handoffOpen = false;
function handoffLines(d, group) {
  const rows = d.lines.filter(l => l.group === group);
  if (!rows.length) return null;
  return h("div", { class: "ho-group" }, h("h4", {}, d.groups[group]),
    h("table", { class: "etable" }, h("thead", {}, h("tr", {}, h("th", {}, "Where"), h("th", {}, "What"), h("th", { class: "num" }, "Value"), h("th", {}, "From"))),
      h("tbody", {}, rows.map(l => h("tr", {}, h("td", { class: "what" }, l.where), h("td", {}, l.what, l.note ? h("div", { class: "hint" }, l.note) : null),
        h("td", { class: "val" }, l.value || "—"), h("td", { class: "src" }, `${l.source}, ${l.doc} p${l.page}`))))));
}
function renderHandoff(d) {
  const flag = f => h("li", { class: "ho-flag " + f.kind.replace(/\W+/g, "-") }, h("b", {}, f.title + ". "), f.text, " ",
    f.url ? h("a", { href: f.url, target: "_blank", rel: "noopener" }, "IRS or state page") : null);
  const docs = Object.entries(d.documents).filter(([, n]) => n).map(([k, n]) => `${n} ${k}`).join(", ");
  return [h("p", { class: "hint" }, docs ? `Built from ${docs} read for ${d.year}. Take it into the tool you file with: taxtrace works out no tax and files nothing.`
      : `No W-2, 1042-S or 1099-INT read for ${d.year} yet: run taxtrace w2 and taxtrace 1042s.`),
    ...["income", "withheld", "treaty", "leave off"].map(g => handoffLines(d, g)),
    d.treaty.length ? h("div", { class: "ho-group" }, h("h4", {}, "Treaty articles to check (pointers only, your decision)"),
      h("ul", {}, d.treaty.map(t => h("li", {}, t)))) : null,
    h("div", { class: "ho-group" }, h("h4", {}, "Watch for"), h("ul", {}, d.flags.map(flag))),
    h("div", { class: "ho-group" }, h("h4", {}, "Where to file"),
      h("ul", {}, d.where_to_file.map(([n, t]) => h("li", {}, h("b", {}, n + ": "), t)), h("li", {}, d.sprintax_note))),
    h("div", { class: "ho-group" }, h("h4", {}, "What taxtrace won't do"), h("ul", {}, d.wont.map(w => h("li", {}, w)))),
    h("button", { class: "btn", type: "button", onclick: () => window.print() }, "Print this sheet")];
}
async function loadHandoff() {
  const body = $("handoff-body"), year = $("entry-year").value;
  try {
    body.replaceChildren(...renderHandoff(await api("/api/handoff" + (year ? `?year=${year}` : ""))));
  } catch (e) { body.replaceChildren(oops(`Couldn't build the hand-off sheet: ${e.message}`)); }
}
$("handoff-toggle").addEventListener("click", () => {
  handoffOpen = !handoffOpen;
  $("handoff-body").hidden = !handoffOpen;
  $("handoff-toggle").setAttribute("aria-expanded", handoffOpen);
  if (handoffOpen) loadHandoff();
});
$("entry-year").addEventListener("change", () => { if (handoffOpen) loadHandoff(); });
