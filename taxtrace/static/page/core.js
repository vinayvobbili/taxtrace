const $ = id => document.getElementById(id);
function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid != null && kid !== false) el.append(kid.nodeType ? kid : String(kid));
  return el;
}
async function api(path, body) {
  const r = await fetch(path, { method: body ? "POST" : "GET", headers: { "X-Taxtrace-Token": TOKEN, "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined });
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || r.statusText);
  return data;
}

// -- theme: System (follows the computer, day and night), Light or Dark, picked in the header (kept in this browser)
const THEMES = ["", "light", "dark"];
function setTheme(t) {
  t = THEMES.includes(t) ? t : "";
  if (t) document.documentElement.dataset.theme = t; else delete document.documentElement.dataset.theme;
  for (const b of $("themes").children) b.setAttribute("aria-pressed", String(b.dataset.t === t));
}
try { setTheme(localStorage.getItem("taxtrace-theme") || ""); } catch { setTheme(""); }
$("themes").addEventListener("click", e => {
  const t = e.target.closest("button")?.dataset.t;
  if (t === undefined) return;
  setTheme(t);
  try { localStorage.setItem("taxtrace-theme", t); } catch { /* fine */ }
});

// -- page width: Standard, Wide or Full, for a wide monitor (kept in this browser)
function setWidth(w) {
  if (w) document.documentElement.dataset.width = w; else delete document.documentElement.dataset.width;
  for (const b of $("widths").children) b.classList.toggle("on", b.dataset.w === (w || ""));
}
try { setWidth(localStorage.getItem("taxtrace-width") || ""); } catch { setWidth(""); }
$("widths").addEventListener("click", e => {
  const w = e.target.closest("button")?.dataset.w;
  if (w === undefined) return;
  setWidth(w);
  try { localStorage.setItem("taxtrace-width", w); } catch { /* fine */ }
});
