// -- screens: the hash picks one (#import, #entry), anything else is the overview; #todo-<line> scrolls to that to-do card
const VIEWS = ["home", "import", "entry", "residency", "form8843", "budget", "insights", "settings"];
let entryLoaded = false, budgetLoaded = false;
function route() {
  const shown = VIEW_ONLY || VIEWS;  // a view-only page: its tabs only, the first by default
  const hash = decodeURIComponent(location.hash.slice(1)), view = shown.includes(hash) ? hash : shown[0];
  if (view === "entry" && !entryLoaded) { entryLoaded = true; loadEntry(); }
  if (view === "residency") loadResidency();
  if (view === "form8843") loadForm8843();
  if (view === "budget" && !budgetLoaded) { budgetLoaded = true; loadBudget(); }
  if (view === "settings") loadSettings();  // each visit: what the server says now
  if (view === "insights") loadInsights();  // each visit: the last charts stay while the new figures load behind them
  for (const v of VIEWS) {
    $("view-" + v).hidden = v !== view;
    if (v === view) $("tab-" + v).setAttribute("aria-current", "page"); else $("tab-" + v).removeAttribute("aria-current");
  }
  if (view !== "home" || !hash.startsWith("todo")) return;
  const card = document.querySelector(`[data-line="${CSS.escape(hash.slice(5))}"]`) || $("todo");
  card.scrollIntoView({ behavior: "smooth", block: "center" });
  card.classList.remove("flash"); void card.offsetWidth; card.classList.add("flash");
}
addEventListener("hashchange", route);

// -- import: files picked or dropped go to this server on this computer, which says what it recognises (a preview), then files them
const queue = [];  // [{file, rel, results: [...] | null, error, filed}]
let importing = false;
const importYear = () => $("import-year").value;
{
  const now = new Date().getFullYear(), sel = $("import-year");
  sel.append(h("option", { value: "" }, "From the names"), ...Array.from({ length: 8 }, (_, i) => h("option", { value: now - i }, now - i)));
}
async function send(item, dry) {
  const q = new URLSearchParams({ name: item.rel, ...(dry ? { dry: "1" } : {}), ...(importYear() ? { year: importYear() } : {}) });
  const r = await fetch(`/api/import?${q}`, { method: "POST", headers: { "X-Taxtrace-Token": TOKEN, "Content-Type": "application/octet-stream" }, body: item.file });
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || r.statusText);
  return data.results;
}
async function preview(items) {
  for (const item of items) Object.assign(item, { results: null, error: null, filed: false, t0: null });
  for (const item of items) {
    item.t0 = Date.now(); renderImport();  // its spinner counts the seconds from here; the ones after it wait
    try { item.results = await send(item, true); } catch (e) { item.error = e.message; }
    renderImport();
  }
}
function addFiles(found) {
  const fresh = found.filter(f => !queue.some(q => q.rel === f.rel && q.file.size === f.file.size));
  const items = fresh.map(f => ({ ...f, results: null, error: null, filed: false }));
  queue.push(...items);
  $("import-cheer").replaceChildren();
  renderImport();
  preview(items);
}
const STATUS = { recognised: "Recognised", unrecognised: "Check it", skipped: "Skipped", pending: "Reading…", error: "Failed" };
function resultCard(r, i) {
  const status = r.status;
  const dd = (v, none) => h("dd", v ? {} : { class: "none" }, v || none);
  return h("div", { class: "card res", "data-status": status, "data-file": r.source, style: `animation-delay:${Math.min(i * 40, 400)}ms` },
    h("div", { class: "top" }, r.form ? h("span", { class: "form", style: "--c:var(--accent)" }, r.form) : null,
      h("span", { class: "fname", title: r.source }, r.source),
      h("span", { class: "st" }, status === "pending" && r.t0 ? [h("span", { class: "spin" }), STATUS.pending, " ", secsSince(r.t0)]
        : status === "pending" ? "Waiting" : r.filed ? "Filed" : STATUS[status])),
    status === "pending" ? null : h("dl", {}, h("dt", {}, "Form"), dd(r.form, "not recognised"), h("dt", {}, "Tax year"), dd(r.year, "not found"),
      h("dt", {}, "Owner"), dd(r.owner, "not named"), h("dt", {}, r.filed ? "Filed to" : "Goes to"), dd(r.dest, "nowhere")),
    h("div", { class: "note" }, r.note));
}
function renderImport() {
  const cards = queue.flatMap(q => q.error ? [{ source: q.rel, status: "error", note: q.error }]
    : q.results ? q.results : [{ source: q.rel, status: "pending", t0: q.t0, note: q.t0 ? "Reading the file's name and folder…" : "Next in line." }]);
  const count = s => cards.filter(c => c.status === s).length, filed = cards.filter(c => c.filed).length;
  const settled = queue.every(q => q.results || q.error);
  $("import-results").replaceChildren(...cards.map(resultCard));
  $("import-stats").hidden = !cards.length;
  $("import-stats").replaceChildren(stat(cards.length, "files", "lead", "📂"), stat(count("recognised"), "recognised", "s-ok", "✅"),
    stat(count("unrecognised"), "to check", "s-check", "🔎"),
    stat(filed || count("skipped"), filed ? "filed" : "skipped", filed ? "s-ok" : "s-skip", filed ? "🗂️" : "⏭️"));
  const fileable = cards.filter(c => c.dest && !c.filed).length;
  $("import-go").disabled = importing || !settled || !fileable;
  $("import-go").replaceChildren(...(importing ? [h("span", { class: "spin" }), "Filing… ", secsSince(filingT0)]
    : [fileable ? `File ${fileable} document${fileable > 1 ? "s" : ""}` : filed ? "Filed" : "File them"]));
  $("import-clear").disabled = importing || !queue.length;
}
let filingT0 = 0;
async function fileThem() {
  importing = true; filingT0 = Date.now(); $("import-cheer").replaceChildren(); renderImport();
  for (const item of queue.filter(q => q.results && !q.filed)) {
    try { item.results = await send(item, false); item.filed = true; } catch (e) { item.error = e.message; }
    renderImport();
  }
  importing = false; renderImport(); load();
  const filed = queue.flatMap(q => q.filed ? q.results : []).filter(r => r.filed).length;
  if (filed) $("import-cheer").replaceChildren(h("div", { class: "card tk-banner" }, tuck("cheer", 58),
    h("div", {}, h("b", {}, `Filed ${filed} document${filed > 1 ? "s" : ""}.`), h("span", { class: "tk-only" }, " Tucked away by year, like acorns for winter!"))));
  if (filed) tuckReact("imported", $("import-cheer"));
}
$("import-go").addEventListener("click", fileThem);
$("import-clear").addEventListener("click", () => { queue.length = 0; $("import-cheer").replaceChildren(); renderImport(); });
$("import-year").addEventListener("change", () => { if (!importing) preview(queue.filter(q => q.file instanceof File && !q.filed)); });
$("choose-files").addEventListener("click", () => $("pick-files").click());
$("choose-folder").addEventListener("click", () => $("pick-folder").click());
$("pick-files").addEventListener("change", e => { addFiles([...e.target.files].map(file => ({ file, rel: file.name }))); e.target.value = ""; });
$("pick-folder").addEventListener("change", e => { addFiles([...e.target.files].map(file => ({ file, rel: file.webkitRelativePath || file.name }))); e.target.value = ""; });
async function walk(entry, out) {  // a dropped folder's files, each with its path from the folder dropped
  if (entry.isFile) { out.push({ file: await new Promise((ok, no) => entry.file(ok, no)), rel: entry.fullPath.replace(/^\//, "") }); return; }
  const reader = entry.createReader();
  for (;;) {
    const batch = await new Promise((ok, no) => reader.readEntries(ok, no));
    if (!batch.length) return;
    for (const e of batch) await walk(e, out);
  }
}
for (const type of ["dragenter", "dragover"]) $("drop").addEventListener(type, e => { e.preventDefault(); $("drop").classList.add("over"); });
for (const type of ["dragleave", "drop"]) $("drop").addEventListener(type, e => { if (type === "drop" || !$("drop").contains(e.relatedTarget)) $("drop").classList.remove("over"); });
$("drop").addEventListener("drop", async e => {
  e.preventDefault();
  const entries = [...e.dataTransfer.items].map(i => i.webkitGetAsEntry?.()).filter(Boolean);  // before any await: the list empties after
  const found = [];
  try {
    if (entries.length) for (const entry of entries) await walk(entry, found);
    else found.push(...[...e.dataTransfer.files].map(file => ({ file, rel: file.name })));
  } catch (x) { queue.push({ rel: "the dropped items", file: { size: 0 }, results: null, error: `Couldn't read them: ${x.message}` }); }
  addFiles(found);
});
// a file dropped outside the box would make the browser open it, and leave the page
for (const type of ["dragover", "drop"]) addEventListener(type, e => { if (!$("drop").contains(e.target)) e.preventDefault(); });
renderImport();
