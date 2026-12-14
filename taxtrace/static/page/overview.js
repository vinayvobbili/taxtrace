// -- the page: totals, the workspace's folders and the models in order
const SHOWN = 7;
const HUES = ["linear-gradient(135deg,#14b8a6,#0ea5e9)", "linear-gradient(135deg,#6366f1,#a855f7)", "linear-gradient(135deg,#f59e0b,#ec4899)",
  "linear-gradient(135deg,#10b981,#84cc16)", "linear-gradient(135deg,#0ea5e9,#6366f1)", "linear-gradient(135deg,#ec4899,#8b5cf6)"];
// The form a file name points to, for its badge: [label, color].
const FORMS = [[/\bW-?2\b/i, "W-2", "#0ea5e9"], [/\b1099-?([A-Z]+)\b/i, m => `1099-${m[1].toUpperCase()}`, "#8b5cf6"], [/\b1099\b/i, "1099", "#8b5cf6"],
  [/\b1098-?T\b/i, "1098-T", "#f59e0b"], [/\b1098\b|mortgage/i, "1098", "#f59e0b"], [/\bK-?1\b/i, "K-1", "#ec4899"], [/\bK-?3\b/i, "K-3", "#ec4899"],
  [/return|1040|signed/i, "Return", "#14b8a6"], [/organizer/i, "Organizer", "#64748b"], [/15CA|TDS|challan|india/i, "India", "#f97316"]];
function badge(name) {
  for (const [re, label, color] of FORMS) {
    const m = name.match(re);
    if (m) return h("span", { class: "form", style: `--c:${color}` }, typeof label === "function" ? label(m) : label);
  }
  return h("span", { class: "form", style: "--c:#94a3b8" }, (name.split(".").pop() || "file").toUpperCase().slice(0, 4));
}
const folderKind = f => /^\d{4}$/.test(f.name) ? "Tax year" : f.name === "prior-returns" ? "Filed returns" : f.name ? "Folder" : "";
const docItem = d => h("li", { title: d }, badge(d), h("span", { class: "name" }, d));
// A folder's card: its first documents, or with a search typed, every one whose name has it; "and N more" opens them all.
function folderCard(f, i, q = "") {
  const docs = q ? f.documents.filter(d => d.toLowerCase().includes(q)) : f.documents, more = docs.length - SHOWN;
  const kind = folderKind(f);
  return h("div", { class: "card folder", style: `--hue:${HUES[i % HUES.length]}; animation-delay:${Math.min(i * 50, 400)}ms` },
    h("div", { class: "top" }, h("b", {}, f.name || "Loose files"),
      h("span", { class: "n", title: q ? `${docs.length} of ${f.documents.length} documents` : "documents" }, q ? `${docs.length}/${f.documents.length}` : docs.length)),
    kind ? h("div", { class: "kind" }, kind) : null,
    h("ul", {}, (q ? docs : docs.slice(0, SHOWN)).map(docItem),
      more > 0 && !q ? h("li", { class: "more" }, h("button", { type: "button", "aria-haspopup": "dialog", title: "See every document in this folder",
        onclick: () => openReader(foldersShown, foldersShown.indexOf(f), folderRead, { what: "folder" }) }, `and ${more} more`)) : null));
}
function folderRead(f, i) {
  return { title: f.name || "Loose files", cls: "rd-folder", tags: [h("span", { class: "tag sec" }, folderKind(f) || "Folder"),
    h("span", { class: "tag due", style: `--g:${["#0d9488", "#6366f1", "#d97706", "#0c9468", "#0ea5e9", "#db2777"][i % 6]}` },
      `${f.documents.length} document${f.documents.length === 1 ? "" : "s"}`)],
    main: [h("ul", { class: "rd-docs" }, f.documents.map(docItem))] };
}
// -- find a document by name: the box over the folders (/ from any screen goes to it); each folder shows what matches
let foldersData = [], foldersShown = [];
function drawFolders() {
  const q = $("doc-find").value.trim().toLowerCase();
  foldersShown = q ? foldersData.filter(f => f.documents.some(d => d.toLowerCase().includes(q))) : foldersData;
  const hits = foldersShown.reduce((n, f) => n + f.documents.filter(d => d.toLowerCase().includes(q)).length, 0);
  $("doc-find-n").textContent = q ? `${hits} match${hits === 1 ? "" : "es"}` : "";
  if (q && !foldersShown.length) return $("folders").replaceChildren(h("div", { class: "card empty find-none" },
    h("b", {}, "No document's name has that in it."), h("br"), "Try a form (W-2, 1099), a year or part of a name."));
  $("folders").replaceChildren(...foldersShown.map((f, i) => folderCard(f, foldersData.indexOf(f), q)));
}
$("doc-find").addEventListener("input", drawFolders);
$("doc-find").addEventListener("keydown", e => { if (e.key === "Escape" && e.target.value) { e.target.value = ""; drawFolders(); } });
addEventListener("keydown", e => {
  if (VIEW_ONLY || e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey || e.target.closest?.("input, textarea, select, [contenteditable]")
    || document.querySelector("dialog[open]")) return;
  e.preventDefault();
  if (location.hash && !location.hash.startsWith("#todo")) location.hash = "";
  requestAnimationFrame(() => { $("doc-find").focus(); $("doc-find").select(); });
});
// A figure tile: the number, then its label with an icon beside it, so a hand finds the tile without reading. A whole
// number counts up as it appears.
const si = ico => h("span", { class: "si", "aria-hidden": "true" }, ico);
function stat(num, lbl, cls = "", ico = "") {
  const n = h("div", { class: "num" }, num);
  if (typeof num === "number") countUp(n, num);
  return h("div", { class: "stat " + cls }, n, h("div", { class: "lbl" }, ico ? si(ico) : null, lbl));
}
async function load() {
  // the panel goes over the figure tiles at the top, where the eye is; the folders further down get skeletons of their own
  const done = waiting($("hero"), "status", "Looking through the workspace", { skel: () => skelCards(4, "stat") });
  const folderSkel = !$("folders").childElementCount;
  if (folderSkel) $("folders").replaceChildren(...skelCards(6));
  try {
    const s = await api("/api/status");
    done();
    const w = s.workspace, years = w.folders.filter(f => /^\d{4}$/.test(f.name)).map(f => f.name).sort();
    const returns = w.folders.find(f => f.name === "prior-returns")?.documents.length || 0, ready = s.models.filter(m => m.ready).length;
    $("where").textContent = w.path;
    $("hero").replaceChildren(stat(w.documents, "documents in the workspace", "lead", "📄"),
      stat(years.length ? `${years[0]}–${years.at(-1).slice(2)}` : "—", years.length ? `${years.length} tax years` : "no tax years yet", "", "📅"),
      stat(returns, "filed returns to carry forward from", returns ? "good" : "warn", "🗄️"),
      stat(`${ready}/${s.models.length}`, "chat models ready", ready ? "good" : "warn", "💬"));
    foldersData = w.folders;
    $("doc-find-box").hidden = !w.folders.length;
    if (w.folders.length) drawFolders();
    else $("folders").replaceChildren(tuckEmpty("hello", w.exists ? "No documents yet" : "Welcome to taxtrace",
      "Hi, I'm Tuck! Bring your tax documents in and I'll file them by year, then trace every number back to its page.",
      w.exists ? "Add some on the Import screen, or with " : "Create the workspace on the Import screen, or with ", h("code", {}, "taxtrace import <folder or zip>"), ".",
      h("br"), h("a", { class: "btn go", href: "#import", style: "display:inline-block;margin-top:10px" }, "Import documents")));
    $("models").replaceChildren(...s.models.map((m, i) => h("li", { class: m.ready ? "" : "off" }, h("span", { class: "num" }, i + 1),
      h("div", {}, h("div", { class: "name" }, m.label, h("span", { class: "pill " + (m.cloud ? "cloud" : "mine") }, m.cloud ? m.sees : "unmasked · this Mac")),
        h("div", { class: "why" }, m.ready ? m.model : m.why)))));
    showPrivacy(s.privacy);
  } catch (e) {
    done();
    if (folderSkel) $("folders").replaceChildren();
    $("where").textContent = `Couldn't load the workspace: ${e.message}`;
  }
}

// -- the to-do list: counts, then cards grouped by when they're due; a checkbox marks one done in todo.md
const TODO_GROUPS = [["overdue", "Overdue"], ["today", "Today"], ["week", "This week"], ["later", "Later"], ["undated", "No date"]];
const TODO_ICONS = { overdue: "⚠️", today: "☀️", week: "📆", later: "🕓", undated: "📌" };
const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
function inline(s) {  // **bold** and `code`, after escaping
  const esc = s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  return esc.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/`([^`]+)`/g, "<code>$1</code>");
}
function html(tag, attrs, markup) { const el = h(tag, attrs); el.innerHTML = markup; return el; }
function shortDay(iso) {
  const [y, m, d] = String(iso).split("-").map(Number), day = new Date(y, m - 1, d);
  if (Number.isNaN(day.getTime())) return String(iso || "—");
  return `${DAYS[day.getDay()]} ${m}/${d}${y === new Date().getFullYear() ? "" : "/" + y}`;
}
function dueLabel(t) {
  if (t.due == null) return "";
  const when = shortDay(t.due);
  const label = t.group === "overdue" ? `${when} · ${-t.days}d overdue` : t.group === "today" ? "Today" : when;
  return t.time ? `${label}, ${t.time}` : label;
}
const todoTags = t => [h("span", { class: "tag sec" }, t.section), t.due ? h("span", { class: "tag due" }, dueLabel(t)) : null];
const todoMore = t => [...t.notes.map(n => html("li", {}, inline(n))),
  ...t.subtasks.map(s => html("li", { class: "task" + (s.done ? " done" : "") }, inline(s.text)))];
// An item in the reading window: its whole text, then its notes and sub-tasks beside it; the arrows step through the list.
function todoRead(t) {
  const more = todoMore(t);
  return { title: html("span", {}, inline(t.title)), tags: todoTags(t).filter(Boolean), cls: `rd-todo g-${t.group}`,
    main: t.detail.length ? t.detail.map(p => html("p", {}, inline(p))) : [html("p", {}, inline(t.text))],
    side: more.length ? [h("h4", {}, [t.notes.length ? "Notes" : "", t.subtasks.length ? "Sub-tasks" : ""].filter(Boolean).join(" and ")),
      h("ul", { class: "more" }, more)] : [] };
}
let todoShown = [];  // the items in the order the page shows them, for the reading window's arrows
// Ticking an item: it is written to todo.md at once, and the toast's Undo (8 s) writes it back.
function todoUndo(t) {
  toast(h("span", {}, "Marked done: ", html("b", {}, inline(t.title))), { tone: "win", undo: async () => {
    await api("/api/todo/undo", { line: t.line, text: t.raw });
    await loadTodo();
    const back = document.getElementById(`todo-${t.line}`);
    if (back) { back.scrollIntoView({ behavior: REDUCED ? "auto" : "smooth", block: "center" }); back.classList.add("flash"); }
  } });
}
function todoCard(t, i) {
  const more = todoMore(t);
  const err = h("div", { class: "err", hidden: true });
  const card = h("div", { class: `card tcard g-${t.group}`, "data-line": t.line, id: `todo-${t.line}`, style: `animation-delay:${Math.min(i * 40, 400)}ms` },
    h("div", { class: "row" },
      h("input", { class: "chk", type: "checkbox", "aria-label": "Mark done", title: "Mark done", onchange: async e => {
        const box = e.currentTarget;
        box.disabled = true;
        try {
          await api("/api/todo/done", { line: t.line, text: t.raw });
          todoJustDone = true;
          todoUndo(t);
          const cheer = mascotOn() ? 1400 : 0;  // Tuck cheers in the card's place, then it goes
          if (cheer) card.append(h("div", { class: "tk-done", role: "status" }, tuck("cheer", 56), h("b", {}, pick(TUCK_DONE))));
          setTimeout(() => card.classList.add("gone"), cheer);
          setTimeout(loadTodo, cheer + 320);
        } catch (x) { box.checked = false; box.disabled = false; err.textContent = x.message; err.hidden = false; setTimeout(loadTodo, 2500); }
      } }),
      h("div", { class: "body" },
        h("div", { class: "tags" }, todoTags(t)),
        html("div", { class: "title" }, inline(t.title)),
        more.length || t.detail.length ? h("button", { class: "rd-open", type: "button", "aria-haspopup": "dialog", title: "Read it in full",
          onclick: () => openReader(todoShown, todoShown.indexOf(t), todoRead, { what: "to-do" }) }, [t.detail.length ? "Details" : "",
          t.notes.length ? `${t.notes.length} note${t.notes.length > 1 ? "s" : ""}` : "",
          t.subtasks.length ? `${t.subtasks.length} sub-task${t.subtasks.length > 1 ? "s" : ""}` : ""].filter(Boolean).join(" · ")) : null,
        err)));
  return card;
}
let todoJustDone = false;  // the last open item was just ticked: Tuck cheers instead of dozing
async function loadTodo() {
  try {
    const d = await api("/api/todo");
    const last = todoJustDone; todoJustDone = false;
    if (!d.exists || !d.items.length) {
      $("todo-stats").replaceChildren();
      $("todo-groups").replaceChildren(d.exists
        ? tuckEmpty(last ? "cheer" : "rest", "All clear", last ? "That was the last one — done and dusted! I'm off to bury an acorn."
          : "Nothing open. I'm napping on my acorn pile until the next deadline.", "Nothing open in ", h("code", {}, "todo.md"), ".")
        : tuckEmpty("hello", "No to-do list yet", "Deadlines are calmer with a list. Write one and I'll sort it by due date.",
          "Create ", h("code", {}, "todo.md"), " in the workspace, with ", h("code", {}, "## Section"), " headings and ", h("code", {}, "- [ ] text"), " items."));
      return;
    }
    const by = Object.fromEntries(TODO_GROUPS.map(([k]) => [k, d.items.filter(t => t.group === k)]));
    todoShown = TODO_GROUPS.flatMap(([k]) => by[k]);
    $("todo-stats").replaceChildren(...TODO_GROUPS.map(([k, label]) => {
      const s = stat(by[k].length, label, "", TODO_ICONS[k]); s.classList.add("g-" + k); return s;
    }));
    $("todo-groups").replaceChildren(...TODO_GROUPS.filter(([k]) => by[k].length).map(([k, label]) =>
      h("div", { class: `tgroup g-${k}` }, h("h3", {}, label, h("span", { class: "n" }, by[k].length)),
        h("div", { class: "tcards" }, by[k].map(todoCard)))));
  } catch (e) { $("todo-groups").replaceChildren(oops(`Couldn't load the to-do list: ${e.message}`)); }
}

// -- the year's moves, ranked by what each saves, then the job change and stock sales, as those commands saved them
const usd = v => `${Number(v) < 0 ? "−" : ""}$${Math.abs(Number(v)).toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
function moveCard(m, i) {
  return h("div", { class: "card tcard" + (m.done ? " did" : ""), style: `animation-delay:${Math.min(i * 40, 400)}ms` },
    h("div", { class: "row" }, h("span", { class: "rank" }, i + 1),
      h("div", { class: "body" },
        h("div", { class: "tags" }, h("span", { class: "tag save" }, `saves ${usd(m.saving)}`),
          h("span", { class: "tag due" }, `by ${shortDay(m.by)}`), m.done ? h("span", { class: "tag sec" }, "done") : null),
        h("div", { class: "title" }, h("b", {}, m.name)),
        h("div", { class: "action" }, `${m.action} (${usd(m.amount)})`))));
}
function factsCard(title, facts, notes = []) {
  return h("div", { class: "card tcard" }, h("div", { class: "title" }, h("b", {}, title)),
    h("dl", { class: "facts" }, facts.filter(Boolean).flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, v)])),
    notes.length ? h("details", {}, h("summary", {}, `${notes.length} to check`),
      h("ul", { class: "more" }, notes.map(n => html("li", {}, inline(n))))) : null);
}
function caseCard(c) {
  return factsCard(c.name[0].toUpperCase() + c.name.slice(1), [["Paychecks left", c.paychecks], ["Wages", usd(c.wages)],
    c.balance == null ? null : [Number(c.balance) < 0 ? "Refund" : "Owed with the return", usd(Math.abs(c.balance))],
    c.room == null ? null : ["401(k) room left", usd(c.room)],
    Number(c.social_security_back) ? ["Social Security back", usd(c.social_security_back)] : null,
    Number(c.loan_cost) ? ["An unpaid loan costs", usd(c.loan_cost)] : null]);
}
function salesCard(s) {
  const windows = s.windows.map(w => [`${w.symbol} sold ${shortDay(w.sold)}`, w.lost_for_good ? "loss gone: bought in a retirement account"
    : w.bought.length ? "washed: bought back" : w.open ? `no buying to ${shortDay(w.until)}` : "clear"]);
  return factsCard(`Stock sales${s.from_forms ? "" : " (not from a 1099-B yet)"}`, [["Short-term", usd(s.short)], ["Long-term", usd(s.long)],
    ["Net", usd(s.net)], ["Against other income", usd(s.allowed)], Number(s.carries_on) ? ["Carries on", usd(s.carries_on)] : null,
    ["Room for more losses", usd(s.room)], ...windows], s.questions);
}
async function loadPlan() {
  try {
    const d = await api("/api/moves");
    $("plan").hidden = d.year == null;
    if (d.year == null) return;
    const open = d.moves ? d.moves.moves.filter(m => !m.done) : [], next = open.map(m => m.by).sort()[0];
    $("plan-title").textContent = `Moves for ${d.year}`;
    $("plan-stats").replaceChildren(stat(usd(d.moves ? d.moves.open_saving : 0), "could still come off the tax", "lead", "💰"),
      stat(open.length, open.length === 1 ? "move still open" : "moves still open", "", "🎯"),
      stat(next ? shortDay(next) : "—", "the next deadline", "", "⏰"),
      stat(d.sales ? usd(d.sales.room) : "—", "room for stock losses", "", "📉"));
    $("plan-moves").replaceChildren(...(d.moves ? d.moves.moves.map(moveCard) : []));
    $("plan-facts").replaceChildren(
      ...(d.moves && d.moves.questions.length ? [factsCard("What the moves still need", [], d.moves.questions)] : []),
      ...(d.jobchange ? d.jobchange.cases.map(caseCard) : []), ...(d.sales ? [salesCard(d.sales)] : []));
  } catch (e) { $("plan").hidden = false; $("plan-moves").replaceChildren(oops(`Couldn't load the moves: ${e.message}`)); }
}

