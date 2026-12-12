// -- Tuck on the page (his drawing is tuck-art.js, his tricks and reactions tuck-tricks.js)
// Tuck in a pose (tuck-art.js), `width` pixels wide. He is a button wherever he is: a click or Enter plays a trick
// (tuck-tricks.js). data-pose is the pose he was put in; the class stays plain (a pose's name may be a part's class).
function tuck(mood = "hello", width = 108) {
  return Object.assign(h("span", { class: "tk", style: `width:${width}px`, "data-pose": mood, role: "button", tabindex: "0",
    "aria-label": "Tuck, the squirrel: press for a trick", title: "Click me! I know a few tricks." }), { innerHTML: tuckSvg(mood) });
}
const mascotOn = () => document.documentElement.dataset.mascot !== "off";
function setMascot(on) {
  if (on) delete document.documentElement.dataset.mascot; else document.documentElement.dataset.mascot = "off";
  const b = $("mascot");
  b.setAttribute("aria-pressed", String(on));
  b.title = on ? "Tuck, the squirrel: in empty states, waits and finished to-dos (click to hide him)" : "Tuck is hidden (click to bring him back)";
  b.ariaLabel = on ? "Hide Tuck, the squirrel" : "Show Tuck, the squirrel";
}
$("mascot").innerHTML = tuckSvg("head");
// each screen's headline gets a small Tuck at its right, in the screen's pose
const HEAD_POSES = { home: "reading", import: "folder", entry: "clipboard", budget: "coin", insights: "chart", settings: "thinking" };
for (const [view, mood] of Object.entries(HEAD_POSES)) $("view-" + view).querySelector(".pagehead").append(tuck(mood, 84));
try { setMascot(localStorage.getItem("taxtrace-mascot") !== "off"); } catch { setMascot(true); }
$("mascot").addEventListener("click", () => {
  setMascot(!mascotOn());
  try { localStorage.setItem("taxtrace-mascot", mascotOn() ? "on" : "off"); } catch { /* fine */ }
});
// -- Tuck's lines (pure: tested on their own)
// What Tuck says while the page waits: US tax tips and money tips that hold every year (no year's limits or amounts),
// and a joke now and then. [kind, icon, accent, words with one **key phrase**]
const TUCK_KINDS = { tax: "Tax tip", money: "Money tip", joke: "Tuck's joke" };
const TUCK_LINES = [
  ["tax", "coin", "var(--accent)", "A **credit** cuts your tax dollar for dollar; a deduction only trims the income it's figured on."],
  ["tax", "calendar", "var(--b-fixed)", "An extension gives you more time **to file**, not more time to pay."],
  ["tax", "chart", "var(--accent-2)", "Your top bracket's rate falls only on **the last slice** of income, never on all of it."],
  ["tax", "calendar", "var(--good)", "Hold a stock **more than a year** and its gain is long-term, taxed at lower rates."],
  ["tax", "receipt", "var(--b-discretionary)", "Sold at a loss? Buy it back **within 30 days**, before or after, and it's a wash sale."],
  ["tax", "receipt", "var(--b-family)", "Got a form marked **CORRECTED**? It takes the place of the first one."],
  ["tax", "check", "var(--accent)", "Itemize only when your deductions **beat the standard deduction**."],
  ["tax", "calendar", "var(--b-fixed)", "Estimated tax is due **four times a year**, not once in April."],
  ["tax", "folder", "var(--good)", "Keep tax records **at least three years** after you file; some need longer."],
  ["tax", "receipt", "var(--accent-2)", "Pre-tax 401(k) deferrals are why **W-2 box 1** can be lower than boxes 3 and 5."],
  ["tax", "shield", "var(--b-family)", "Interest on US Treasuries is taxed federally but **free of state income tax**."],
  ["money", "coin", "var(--good)", "Pay yourself first: **automate your savings** on payday."],
  ["money", "shield", "var(--b-fixed)", "An **emergency fund** turns a surprise bill into an errand."],
  ["money", "chart", "var(--accent)", "HSA money goes in pre-tax, grows untaxed and **comes out tax-free** for medical costs."],
  ["money", "coin", "var(--b-discretionary)", "A Roth IRA gives no deduction now, but **qualified withdrawals are tax-free**."],
  ["money", "star", "var(--accent-2)", "Start early and let **compound growth** do the heavy lifting!"],
  ["joke", "acorn", "var(--b-discretionary)", "I **squirrel away** every receipt. You never know which one counts!"],
  ["joke", "star", "var(--accent)", "My green eyeshade? **Pure accountant chic.**"],
  ["joke", "coin", "var(--good)", "A penny saved is a penny… **traced to its source**!"],
  ["joke", "acorn", "var(--b-family)", "Rounding? Never. I **round up documents** instead."],
  ["joke", "folder", "var(--b-fixed)", "Tidy folders, calm April. **One year per folder** is my whole secret."],
  ["joke", "receipt", "var(--accent-2)", "W-2, 1099, 1098 — I **count forms** the way other squirrels count nuts."],
];
const TUCK_DONE = ["Done and dusted!", "Filed and filed away!", "One less acorn to carry!", "Crossed off — happy tail flick!", "Nutty good work!",
  "That's one for the books!"];
const ICONS = {
  acorn: '<path d="M5 10h14"/><path d="M6.5 10c0 5.5 2.8 9.4 5.5 10.5 2.7-1.1 5.5-5 5.5-10.5"/><path d="M5 10c1-3.6 3.8-5.6 7-5.6s6 2 7 5.6"/><path d="M12 4.4V2"/>',
  receipt: '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2z"/><path d="M9 8h6M9 12h6M9 16h3"/>',
  coin: '<circle cx="12" cy="12" r="9"/><path d="M14.6 9.4c-.5-.9-1.5-1.4-2.6-1.4-1.5 0-2.6.8-2.6 2s1 1.7 2.6 2 2.6.8 2.6 2-1.1 2-2.6 2c-1.1 0-2.1-.5-2.6-1.4M12 6.5V8M12 16v1.5"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
  check: '<circle cx="12" cy="12" r="9"/><path d="M8 12.2l2.8 2.8L16 9.5"/>',
  star: '<path d="M12 3l2.6 5.6 6 .7-4.5 4.1 1.2 6L12 16.4l-5.3 3 1.2-6-4.5-4.1 6-.7z"/>',
  chart: '<path d="M3 20h18"/><path d="M6 20v-6M11 20V8M16 20v-9M21 4l-5 4-5-3-5 4"/>',
  shield: '<path d="M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6z"/><path d="M9 12l2 2 4-4"/>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
};
const icon = (name, size = 22) => `<svg class="ico" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">${ICONS[name]}</svg>`;
let tuckLast = -1;
function nextLine(lines = TUCK_LINES) {  // a random one, never the one just shown
  let i = Math.floor(Math.random() * lines.length);
  if (i === tuckLast && lines.length > 1) i = (i + 1) % lines.length;
  tuckLast = i;
  return lines[i];
}
// The seconds the panel expects: the last run's, kept in this browser, if it's believable; else the screen's guess.
function waitExpected(saved, guess) {
  const n = Math.round(Number(saved));
  return n >= 2 && n <= 900 ? n : guess;
}
// The line under the bar: "6 / 18 seconds", then "Still working, 19 s" once past the estimate.
function waitCount(s, expected) { return s > expected ? `Still working, ${Math.floor(s)} s` : `${Math.floor(s)} / ${expected} seconds`; }
// -- end of Tuck's lines
// A line as the panel shows it: its icon in a soft circle, a small label for its kind, then the words, the key phrase in
// the line's accent. A screen reader reads "Tax tip: ..." in that order.
function waitTip([kind, ico, color, text]) {
  return [html("span", { class: "wait-ico" }, icon(ico, 24)), h("span", { class: "wait-kind" }, TUCK_KINDS[kind]),
    html("span", { class: "wait-text" }, inline(text))];
}
// Skeleton cards: grey stand-ins in the shape of what is on its way: "card" (a folder or budget card), "tall" (an entry
// sheet section) or "stat" (a figure tile).
function skelCards(n, shape = "card") {
  const lines = shape === "stat" ? [h("i", { class: "t" }), h("i", { class: "s" })]
    : [h("i", { class: "t" }), h("i", { class: "s" }), h("i", { class: "l" }), h("i"), h("i", { class: "s" }),
      shape === "tall" ? [h("i", { class: "l" }), h("i"), h("i", { class: "s" }), h("i", { class: "l" }), h("i")] : null, h("i", { class: "b" })];
  return Array.from({ length: n }, () => h("div", { class: `card skel-card ${shape}`, "aria-hidden": "true" }, lines.map(l => l && (Array.isArray(l) ? l.map(x => x.cloneNode()) : l.cloneNode()))));
}
const pick = list => list[Math.floor(Math.random() * list.length)];
// An empty state: Tuck (in a mood) beside a title, his own line (shown only with him) and the plain words.
function tuckEmpty(mood, title, says, ...body) {
  return h("div", { class: "card empty tk-empty" }, tuck(mood), h("div", { class: "t" }, h("b", {}, title),
    says ? h("p", { class: "tk-only" }, says) : null, body.length ? h("p", {}, ...body) : null));
}
function oops(message) {  // Tuck in it frets a moment once it is on screen (tuckReact)
  const card = tuckEmpty("oops", "Something went sideways", "Hm, that didn't work. Nothing was changed.", message);
  if (typeof tuckReact === "function") setTimeout(() => tuckReact("error", card.querySelector(".tk")), 300);
  return card;
}
// -- the loading panel: skeleton cards in the spot at once; a wait past a second adds the panel over them, Tuck perched
// on it, the seconds against the last run's (kept in this browser; the screen's guess the first time), then "still
// working" past it, and a new line every 10 s (the first at once). Only into an empty spot: data already on screen stays
// there while it refreshes. Call the function it returns when the content is in (or the load failed): it takes the
// skeletons and the panel away.
const WAIT_SHOW_MS = 1000, WAIT_ROTATE_MS = 10000;
function waiting(spot, key, what, { guess = 4, skel = () => skelCards(6) } = {}) {
  if (spot.childElementCount) return () => {};
  const t0 = Date.now(), store = `taxtrace-wait-${key}`;
  let expected = guess, tick = null, turn = null;
  try { expected = waitExpected(localStorage.getItem(store), guess); } catch { /* fine */ }
  const wrap = h("div", { class: "wait-wrap" }), placeholders = skel();
  spot.replaceChildren(wrap, ...placeholders);
  const start = setTimeout(() => {
    const fill = h("i"), secs = h("div", { class: "secs" }), tip = h("div", { class: "wait-tip" });
    const bar = h("div", { class: "wait-bar", role: "progressbar", "aria-label": what, "aria-valuemin": "0", "aria-valuemax": String(expected) }, fill);
    const panel = h("div", { class: "wait", role: "status", "aria-label": what }, tuck("reading", 84), h("p", { class: "what" }, what), tip, bar, secs);
    const step = () => {
      const s = (Date.now() - t0) / 1000;
      panel.classList.toggle("long", s > expected);
      if (s <= expected) { fill.style.width = `${Math.min(s / expected * 100, 96).toFixed(1)}%`; bar.setAttribute("aria-valuenow", String(Math.floor(s))); }
      else bar.removeAttribute("aria-valuenow");
      secs.textContent = waitCount(s, expected);
    };
    const rotate = () => {  // new nodes, so the change-in plays again for each line
      const line = nextLine();
      tip.style.setProperty("--c", line[2]);
      tip.replaceChildren(...waitTip(line));
    };
    step(); rotate();
    tick = setInterval(step, 500); turn = setInterval(rotate, WAIT_ROTATE_MS);
    wrap.append(panel); wrap.classList.add("up");
  }, WAIT_SHOW_MS);
  return () => {
    clearTimeout(start); clearInterval(tick); clearInterval(turn);
    wrap.remove();
    for (const p of placeholders) p.remove();
    try { localStorage.setItem(store, ((Date.now() - t0) / 1000).toFixed(1)); } catch { /* fine */ }
  };
}
