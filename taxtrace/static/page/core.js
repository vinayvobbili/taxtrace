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

// -- the page's own choices are kept in this browser (localStorage, "taxtrace-<name>"); the Settings tab (settings.js)
// is where they are changed. Applied here, first, so the page opens in the right colours.
function browserGet(name, fallback = "") { try { return localStorage.getItem("taxtrace-" + name) || fallback; } catch { return fallback; } }
function browserSet(name, value) { try { localStorage.setItem("taxtrace-" + name, value); } catch { /* not kept: fine */ } }

// theme: System (follows the computer, day and night), Light or Dark
const THEMES = ["", "light", "dark"];
function setTheme(t) {
  t = THEMES.includes(t) ? t : "";
  if (t) document.documentElement.dataset.theme = t; else delete document.documentElement.dataset.theme;
}
setTheme(browserGet("theme"));

// page width: Standard, Wide or Full, for a wide monitor
function setWidth(w) {
  if (w) document.documentElement.dataset.width = w; else delete document.documentElement.dataset.width;
}
setWidth(browserGet("width"));
