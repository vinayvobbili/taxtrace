// -- Tuck, the mascot: an original squirrel who files things, drawn here in the theme's colours. Moods: hello (waves),
// reading (a receipt, eyes following the lines), cheer (hops, confetti), rest (dozes on an acorn), oops (a worried look),
// folder (carries one in), coin (holds a gold coin), clipboard (ticks a list), chart (holds up a bar chart, its bars
// growing), head (the face alone, for buttons). He goes
// where nothing else is: empty states, the loading panel, a finished to-do, and each screen's headline, beside it.
// -- Tuck's drawing (pure: tested on its own)
// headOnly: the face alone, in the mood's look (the chat's header and replies: reading while he thinks, cheer after)
function tuckSvg(mood = "hello", headOnly = false) {
  const head = mood === "head" || headOnly, looksDown = mood === "reading" || mood === "clipboard" || mood === "chart";
  const eyes = mood === "cheer" ? '<path class="tk-stroke" d="M43 47 Q47 41.5 51 47"/><path class="tk-stroke" d="M61 47 Q65 41.5 69 47"/>'
    : mood === "rest" ? '<path class="tk-stroke" d="M43 45.5 Q47 49.5 51 45.5"/><path class="tk-stroke" d="M61 45.5 Q65 49.5 69 45.5"/>'
    : `<g class="tk-eyes${looksDown ? " tk-read" : ""}">` + (looksDown
      ? '<ellipse class="tk-ink" cx="47" cy="47.5" rx="4" ry="4.4"/><ellipse class="tk-ink" cx="65" cy="47.5" rx="4" ry="4.4"/>'
        + '<circle class="tk-glint" cx="48.3" cy="46.2" r="1.3"/><circle class="tk-glint" cx="66.3" cy="46.2" r="1.3"/>'
      : '<ellipse class="tk-ink" cx="47" cy="46" rx="4" ry="5"/><ellipse class="tk-ink" cx="65" cy="46" rx="4" ry="5"/>'
        + '<circle class="tk-glint" cx="48.5" cy="44.2" r="1.6"/><circle class="tk-glint" cx="66.5" cy="44.2" r="1.6"/>') + "</g>";
  const mouth = mood === "cheer" ? '<path class="tk-ink" d="M50 58.5 Q56 69 62 58.5 Z"/><rect class="tk-tooth" x="53.8" y="58.4" width="4.4" height="3.2" rx=".8"/>'
    : mood === "oops" ? '<path class="tk-stroke" d="M50.5 62 Q53.25 59.5 56 62 Q58.75 64.5 61.5 62"/>'
    : '<rect class="tk-tooth" x="53.8" y="59.4" width="4.4" height="3.6" rx=".8"/><path class="tk-stroke" d="M50 58.6 Q53 61.6 56 58.6 Q59 61.6 62 58.6"/>';
  const face = '<path class="tk-fur" d="M38 41 L35 19 L52 30 Z"/><path class="tk-pink" d="M40 36 L38.5 25 L48 31 Z"/>'
    + '<path class="tk-fur" d="M74 41 L77 19 L60 30 Z"/><path class="tk-pink" d="M72 36 L73.5 25 L64 31 Z"/>'
    + '<path class="tk-tuft" d="M35 20 q-3 -3 -2 -6 M35 20 q1 -3.5 3 -5 M77 20 q3 -3 2 -6 M77 20 q-1 -3.5 -3 -5"/>'
    + '<circle class="tk-fur" cx="56" cy="48" r="22"/>'
    + '<g transform="rotate(-38 80 31)"><rect class="tk-pencil" x="72" y="29" width="16" height="4.2" rx="1"/><path class="tk-pencil" d="M88 29 L93 31.1 L88 33.2 Z"/>'
    + '<path class="tk-lead" d="M91.4 30.4 L93 31.1 L91.4 31.8 Z"/><rect class="tk-eraser" x="69.6" y="29" width="3" height="4.2" rx="1"/></g>'
    + '<path class="tk-visor" d="M33.5 37.5 Q56 23 78.5 37.5 L81.5 42.5 Q56 30 30.5 42.5 Z"/><path class="tk-band" d="M35.5 36.5 Q56 23.5 76.5 36.5"/>'
    + '<ellipse class="tk-cream" cx="56" cy="57" rx="11.5" ry="8"/><circle class="tk-cheek" cx="40" cy="55" r="3.8"/><circle class="tk-cheek" cx="72" cy="55" r="3.8"/>'
    + eyes + (mood === "oops" ? '<path class="tk-stroke" d="M42.5 41.5 L50 39.5 M62 39.5 L69.5 41.5"/>' : "")
    + '<ellipse class="tk-ink" cx="56" cy="52.6" rx="3.3" ry="2.4"/>' + mouth;
  if (head) return `<svg viewBox="27 12 66 62" aria-hidden="true">${face}</svg>`;
  const paws = { hello: '<ellipse class="tk-fur" cx="43" cy="81" rx="5" ry="8" transform="rotate(25 43 81)"/>'
      + '<g class="tk-wave"><ellipse class="tk-fur" cx="81" cy="63" rx="5.2" ry="10.5" transform="rotate(38 81 63)"/></g>',
    reading: '<path class="tk-paper" d="M41 69 h30 v27 l-3.75 3 -3.75 -3 -3.75 3 -3.75 -3 -3.75 3 -3.75 -3 -3.75 3 -3.75 -3 Z"/>'
      + '<path class="tk-rule" d="M46 76 h20 M46 81.5 h13 M46 87 h17"/><path class="tk-tick" d="M47 92 l2.2 2.2 4.4 -4.6"/>'
      + '<circle class="tk-fur" cx="41.5" cy="84" r="5"/><circle class="tk-fur" cx="70.5" cy="84" r="5"/>',
    cheer: '<ellipse class="tk-fur" cx="31" cy="63" rx="5.2" ry="10.5" transform="rotate(-38 31 63)"/>'
      + '<ellipse class="tk-fur" cx="81" cy="63" rx="5.2" ry="10.5" transform="rotate(38 81 63)"/>',
    rest: '<ellipse class="tk-nut" cx="56" cy="89" rx="9" ry="10"/><path class="tk-cap" d="M45.5 85 Q56 72 66.5 85 Z"/><path class="tk-stroke" d="M56 75.5 v-3.5"/>'
      + '<circle class="tk-fur" cx="46" cy="88" r="5"/><circle class="tk-fur" cx="66" cy="88" r="5"/>',
    oops: '<ellipse class="tk-fur" cx="38" cy="66" rx="5" ry="7.5" transform="rotate(-20 38 66)"/>'
      + '<ellipse class="tk-fur" cx="74" cy="66" rx="5" ry="7.5" transform="rotate(20 74 66)"/>',
    folder: '<path class="tk-folder-back" d="M37 74 h12 l3 4 h22 v22 h-37 Z"/><rect class="tk-paper" x="42" y="71" width="26" height="14" rx="1"/>'
      + '<path class="tk-rule" d="M46 76 h18 M46 80.5 h11"/><path class="tk-folder" d="M35.5 81 h40 l-2.5 19 h-35 Z"/>'
      + '<circle class="tk-fur" cx="38" cy="91" r="5"/><circle class="tk-fur" cx="73" cy="91" r="5"/>',
    coin: '<circle class="tk-coin" cx="56" cy="85" r="13"/><circle class="tk-coin-rim" cx="56" cy="85" r="9.5"/>'
      + '<text class="tk-coin-s tk-coin-big" x="56" y="90.6" text-anchor="middle">$</text>'
      + '<circle class="tk-fur" cx="43" cy="88" r="5"/><circle class="tk-fur" cx="69" cy="88" r="5"/>',
    clipboard: '<rect class="tk-board" x="41" y="68" width="30" height="34" rx="3"/><rect class="tk-paper" x="44" y="72" width="24" height="27" rx="1"/>'
      + '<rect class="tk-clip" x="50" y="65.5" width="12" height="6" rx="2"/><path class="tk-tick" d="M47 79 l2 2 3.6 -3.8 M47 87 l2 2 3.6 -3.8"/>'
      + '<path class="tk-rule" d="M55 79.5 h10 M55 87.5 h10 M47 94.5 h17"/>'
      + '<circle class="tk-fur" cx="41.5" cy="87" r="5"/><circle class="tk-fur" cx="70.5" cy="87" r="5"/>',
    chart: '<rect class="tk-board" x="38" y="68" width="36" height="32" rx="3"/><rect class="tk-paper" x="41" y="71" width="30" height="26" rx="1"/>'
      + '<rect class="tk-bar tk-bar1" x="45" y="85" width="5" height="9" rx="1"/><rect class="tk-bar tk-bar2" x="53.5" y="80" width="5" height="14" rx="1"/>'
      + '<rect class="tk-bar tk-bar3" x="62" y="75" width="5" height="19" rx="1"/><path class="tk-trend" d="M45 82 L52 77 L58 78.5 L67 71.5"/>'
      + '<circle class="tk-fur" cx="39" cy="88" r="5"/><circle class="tk-fur" cx="73" cy="88" r="5"/>' };
  const extra = mood === "cheer" ? '<g class="tk-conf"><rect class="c1" x="14" y="28" width="7" height="3.4" rx="1" transform="rotate(-24 17 30)"/>'
      + '<circle class="c2" cx="98" cy="22" r="2.8"/><rect class="c3" x="100" y="76" width="7" height="3.4" rx="1" transform="rotate(30 103 78)"/>'
      + '<circle class="c4" cx="16" cy="76" r="2.6"/><path class="c3" d="M24 12 l1.8 3.8 4 .8 -4 .8 -1.8 3.8 -1.8 -3.8 -4 -.8 4 -.8 z"/>'
      + '<circle class="tk-coin" cx="108" cy="46" r="7"/><text class="tk-coin-s" x="104.8" y="50">$</text></g>'
    : mood === "rest" ? '<text class="tk-z" x="84" y="26">z</text><text class="tk-z" x="92" y="16">z</text>'
    : mood === "oops" ? '<path class="tk-drop" d="M84 40 q3.5 5 0 7.5 q-3.5 -2.5 0 -7.5 z"/>' : "";
  const tail = "M70 99 C97 99 111 78 105 56 C100 37 82 29 76 42 C72 51 83 55 87 47";
  return '<svg viewBox="0 0 120 120" aria-hidden="true"><ellipse cx="56" cy="113" rx="34" ry="4.5" fill="currentColor" opacity=".1"/>'
    + `<g class="${mood === "cheer" ? "tk-hop" : "tk-me"}"><g class="tk-tail"><path class="tk-tail-o" d="${tail}"/><path class="tk-tail-f" d="${tail}"/><path class="tk-tail-s" d="${tail}"/></g>`
    + '<ellipse class="tk-dark" cx="44" cy="108" rx="9" ry="4.6"/><ellipse class="tk-dark" cx="68" cy="108" rx="9" ry="4.6"/>'
    + '<ellipse class="tk-fur" cx="56" cy="84" rx="24" ry="25"/><ellipse class="tk-cream" cx="56" cy="89" rx="15" ry="17"/>'
    + face + (paws[mood] || paws.hello) + `</g>${extra}</svg>`;
}
// -- end of Tuck's drawing
function tuck(mood = "hello", width = 108) {
  return Object.assign(h("span", { class: `tk tk-${mood}`, style: `width:${width}px` }), { innerHTML: tuckSvg(mood) });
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
const HEAD_POSES = { home: "reading", import: "folder", entry: "clipboard", budget: "coin", insights: "chart" };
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
function oops(message) { return tuckEmpty("oops", "Something went sideways", "Hm, that didn't work. Nothing was changed.", message); }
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
