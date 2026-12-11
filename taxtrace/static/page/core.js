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

// -- theme: System (follows the computer, day and night) unless Light or Dark is picked here (kept in this browser)
const THEMES = { "": ["◐", "Theme: System"], light: ["☀", "Theme: Light"], dark: ["☾", "Theme: Dark"] };
function setTheme(t) {
  t = t in THEMES ? t : "";
  if (t) document.documentElement.dataset.theme = t; else delete document.documentElement.dataset.theme;
  $("theme").textContent = THEMES[t][0];
  $("theme").title = $("theme").ariaLabel = `${THEMES[t][1]} (click to change)`;
}
try { setTheme(localStorage.getItem("taxtrace-theme") || ""); } catch { setTheme(""); }
$("theme").addEventListener("click", () => {
  const next = { "": "light", light: "dark", dark: "" }[document.documentElement.dataset.theme || ""];
  setTheme(next);
  try { localStorage.setItem("taxtrace-theme", next); } catch { /* fine */ }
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
