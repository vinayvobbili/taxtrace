// -- Tuck does tricks, has moods and reacts. Wherever he is on the page he is a button (tuck() in tuck.js): a click or
// Enter plays a trick, never the one just played, and he says a line in a bubble. A pose with a prop plays with it first
// (the magnifier sweeps, the calculator taps, a receipt unrolls). Clicks in quick succession go from a giggle to dizzy to
// grumpy, and now and then there is a party hat. The page's events move him too (tuckReact): an import filed, a refund or
// a bill on Insights, an error. Left alone, the headline's Tuck has an idle cycle: he glances about, flicks his tail and
// takes up another prop now and then (TUCK_STAND_INS), and after a few quiet minutes he dozes off on an acorn; the next
// move of the mouse or a key wakes him with a start.
// He never covers a figure: the drawing moves inside its own box, the bubble goes on the side with the fewest figures and
// controls under it (and takes no clicks), the loose bits (acorns, coins, confetti) fly a moment and are gone. All of it
// goes after TUCK_STAY_MS, on Esc, or with its Tuck. Under prefers-reduced-motion, or with the setting at "calm"
// (localStorage taxtrace-tuck-motion: "lively" or "calm"), a trick is a change of face and the line, nothing moving,
// and there is no idle cycle. Nothing is sent, saved or logged.
// -- Tuck's tricks (pure: tested on their own)
const TUCK_STAY_MS = 4200, TUCK_QUICK_MS = 900, TUCK_PARTY_ODDS = 1 / 20, TUCK_IDLE_MS = 26000, TUCK_NAP_MS = 180000;
const TUCK_TRICKS = ["hop", "spin", "flip", "tail", "wiggle", "acorn", "coins", "confetti"];
// each act's look (his face meanwhile: "" keeps the pose's own), the loose bits it throws, and a party hat
const TUCK_ACTS = {
  hop: { look: "joy" }, spin: { look: "happy" }, flip: { look: "joy" }, tail: { look: "happy" }, wiggle: { look: "giggle" },
  acorn: { look: "joy", bits: ["acorn", 7] }, coins: { look: "joy", bits: ["coin", 10] }, confetti: { look: "joy", bits: ["confetti", 24] },
  giggle: { look: "giggle" }, dizzy: { look: "dizzy" }, grumpy: { look: "grumpy" }, party: { look: "joy", hat: true, bits: ["confetti", 28] },
  play: { look: "" }, shiver: { look: "worried", bits: ["drop", 4] },
};
// the props he takes up in turn at each headline (its own pose first)
const TUCK_STAND_INS = { reading: ["magnifier", "receipts"], folder: ["receipts"], clipboard: ["writing", "calculator"],
  coin: ["calculator"], chart: ["magnifier", "writing"], hello: ["thinking"] };
const TUCK_SAYS = [
  "Every number has a page it came from. I keep the map!",
  "One year per folder. Tidy acorns, calm April!",
  "A good receipt is worth its weight in acorns.",
  "Small steps: one form at a time, and it adds up!",
  "Checked twice, filed once. That's the squirrel way.",
  "You're doing great. Paperwork fears you now!",
  "Stretch your paws, sip some water, then onward!",
  "No form left behind!",
  "Future you will thank you for this tidy pile.",
];
const TUCK_PROP_SAYS = {
  reading: ["Reading every line, so you don't have to!", "Hmm, this receipt checks out."],
  magnifier: ["A closer look at the fine print!", "Aha! Every figure traced to its page."],
  calculator: ["Tap, tap, tap... it adds up!", "Counting twice, just to be sure."],
  receipts: ["So many receipts! I'll sort them by year.", "This one's long. Good thing I'm patient!"],
  writing: ["Jotting that down for later.", "A note today saves a search in April!"],
  folder: ["Filing this one away, nice and neat.", "Into the right year's folder it goes!"],
  coin: ["Shiny! Every dollar has a story.", "A penny saved is a penny traced!"],
  clipboard: ["Tick, tick, tick. Love a good list!", "Checking it off, one line at a time."],
  chart: ["Look at those bars grow!", "Pictures make the numbers friendlier."],
  thinking: ["Hmm, let me think about that...", "A good question deserves a good think."],
};
const TUCK_EGG_SAYS = {
  giggle: ["Hee hee! That tickles!", "Stop it, my tail is ticklish!"],
  dizzy: ["Whoa... the forms are spinning!", "So many stars! Which way is April?"],
  grumpy: ["Okay, okay... back to the paperwork!", "Hmph! These receipts won't sort themselves."],
  party: ["Surprise! A party for showing up today!", "Hats on! Paperwork deserves a party too!"],
};
// The page's events: the pose and face he takes, what he does, the bits he throws and what he says (no amounts, ever).
const TUCK_REACTIONS = {
  imported: { pose: "folder", act: "hop", look: "joy", bits: ["acorn", 8],
    says: ["All tucked in! Every file has its year now.", "Filed and squirrelled away. Nice work!"] },
  refund: { pose: "coin", act: "hop", look: "joy", bits: ["coin", 12],
    says: ["A refund! Some of it comes back to you.", "Paid in more than the tax: money coming home!"] },
  owe: { pose: "calculator", act: "play", look: "think",
    says: ["A bit still to pay. The year's moves may trim it.", "Some left to pay. Let's see what can lower it."] },
  error: { pose: "oops", act: "shiver", look: "worried", says: [] },
};
// The act for the `streak`th click in a row on a Tuck in `pose`, after `last`; `roll` is a random number in [0, 1).
function tuckPick(streak, pose, last, roll) {
  if (streak >= 7) return "grumpy";
  if (streak >= 5) return "dizzy";
  if (streak >= 3) return "giggle";
  if (TUCK_PROP_SAYS[pose] && last !== "play") return "play";  // a prop: he plays with it, a trick the next time
  if (last !== "party" && roll < TUCK_PARTY_ODDS) return "party";
  const pool = TUCK_TRICKS.filter(t => t !== last);
  return pool[Math.floor(roll * pool.length) % pool.length];
}
// What he says with an act, never the line just said.
function tuckSay(act, pose, lastLine, roll) {
  const pool = ((act === "play" && TUCK_PROP_SAYS[pose]) || TUCK_EGG_SAYS[act] || TUCK_SAYS).filter(l => l !== lastLine);
  return pool[Math.floor(roll * pool.length) % pool.length];
}
// The idle cycle's next step for a headline Tuck put in `anchor` and showing `shown`: a nap once nothing has moved for
// TUCK_NAP_MS, else every third step the next prop in turn, a glance about or a tail flick between.
function tuckIdleNext(anchor, shown, step, idleMs) {
  if (idleMs >= TUCK_NAP_MS) return { pose: "rest", act: "nap" };
  const poses = [anchor, ...(TUCK_STAND_INS[anchor] || [])], now = shown === "rest" ? anchor : shown;
  if (step % 3 === 0 && poses.length > 1) return { pose: poses[(poses.indexOf(now) + 1) % poses.length], act: "swap" };
  return { pose: now, act: step % 3 === 1 ? "glance" : "tail" };
}
// -- end of Tuck's tricks
const TUCK_MOTION_KEY = "taxtrace-tuck-motion";
const tuckState = { last: null, line: "", at: -Infinity, streak: 0, live: null, step: 0, input: Date.now(), napping: null };
const tuckReacted = new Map();
const tuckCalm = () => REDUCED || document.documentElement.dataset.tuckMotion === "calm";
// The setting: "lively" (the default) or "calm" (a still Tuck: faces and lines only), kept in this browser.
function setTuckMotion(v) {
  if (v === "calm") document.documentElement.dataset.tuckMotion = "calm"; else delete document.documentElement.dataset.tuckMotion;
  try { localStorage.setItem(TUCK_MOTION_KEY, v === "calm" ? "calm" : "lively"); } catch { /* fine */ }
}
try { if (localStorage.getItem(TUCK_MOTION_KEY) === "calm") document.documentElement.dataset.tuckMotion = "calm"; } catch { /* fine */ }
addEventListener("storage", e => { if (e.key === TUCK_MOTION_KEY) setTuckMotion(e.newValue); });
function tuckPaint(el, pose, look = "", hat = false) {
  el.dataset.shown = pose;
  el.innerHTML = tuckSvg(pose, false, look, hat);
}
let tuckLive = null;  // the screen reader's line: what he says, said once
function tuckTell(line) {
  tuckLive ||= document.body.appendChild(h("div", { class: "tk-live", role: "status", "aria-live": "polite" }));
  tuckLive.textContent = line;
}
// Plays `act` on Tuck `el` in `pose` (and `look`, else the act's), says `line`, throws `bits`; all of it undone after
// TUCK_STAY_MS, back to the pose he had.
function tuckPlay(el, { pose, act, line = "", look, bits }) {
  tuckClear();
  const spec = TUCK_ACTS[act] || {}, back = el.dataset.shown || el.dataset.pose, still = tuckCalm();
  tuckPaint(el, pose, look ?? spec.look ?? "", !!spec.hat);
  void el.offsetWidth;  // the same act again plays again
  el.dataset.trick = still ? "still" : act;
  const host = el.closest("dialog, [popover]") || document.body;
  const layer = h("div", { class: "tk-fx", "aria-hidden": "true" }), bubble = line ? h("div", { class: "tk-say" }, line) : null;
  if (bubble) layer.append(bubble);
  host.append(layer);
  if (bubble) { tuckPlace(bubble, el); tuckTell(line); }
  const thrown = bits || spec.bits;
  if (thrown && !still) tuckThrow(layer, el, ...thrown);
  const moved = () => bubble && tuckPlace(bubble, el);
  addEventListener("scroll", moved, true);
  addEventListener("resize", moved);
  const timer = setTimeout(tuckClear, TUCK_STAY_MS);
  // his spot can leave under him: another screen, a panel done loading, a dialog over him, Tuck hidden
  const watch = setInterval(() => {
    const top = [...document.querySelectorAll("dialog[open]")].pop();
    if (!el.isConnected || !el.getClientRects().length || !mascotOn() || (top && !top.contains(el))) tuckClear();
  }, 250);
  tuckState.live = { el, end() {
    clearTimeout(timer); clearInterval(watch);
    removeEventListener("scroll", moved, true); removeEventListener("resize", moved);
    layer.remove();
    delete el.dataset.trick;
    if (el.isConnected) tuckPaint(el, back);
  } };
}
function tuckClear() {
  const live = tuckState.live;
  tuckState.live = null;
  live?.end();
}
function tuckClick(el) {
  if (!mascotOn()) return;
  const now = Date.now();
  tuckState.streak = now - tuckState.at < TUCK_QUICK_MS ? tuckState.streak + 1 : 1;
  tuckState.at = now;
  if (tuckState.napping === el) tuckState.napping = null;
  const pose = el.dataset.shown && el.dataset.shown !== "rest" ? el.dataset.shown : el.dataset.pose || "hello";
  const act = tuckPick(tuckState.streak, pose, tuckState.last, Math.random()), line = tuckSay(act, pose, tuckState.line, Math.random());
  tuckState.last = act;
  tuckState.line = line;
  tuckPlay(el, { pose, act, line });
}
// An event on the page: `near` is the Tuck to react (a .tk), or something on a screen, whose headline Tuck reacts; once
// a few seconds per kind, so a year switched back and forth doesn't make him jump each time.
function tuckReact(kind, near = null) {
  const r = TUCK_REACTIONS[kind];
  if (!r || !mascotOn() || tuckState.live) return;
  const el = near?.matches?.(".tk") ? near
    : (near?.closest?.(".view") || document.querySelector(".view:not([hidden])"))?.querySelector(".tk-head > .tk");
  if (!el?.isConnected || !el.getClientRects().length) return;
  const now = Date.now();
  if (now - (tuckReacted.get(kind) || 0) < 6000) return;
  tuckReacted.set(kind, now);
  if (tuckState.napping === el) tuckState.napping = null;
  const pool = r.says.filter(l => l !== tuckState.line), line = pool[Math.floor(Math.random() * pool.length)] || "";
  if (line) tuckState.line = line;
  tuckPlay(el, { pose: r.pose, act: r.act, look: r.look, bits: r.bits, line });
}
// The bubble goes beside its Tuck: the first of left, below, above and right that covers no figure (a number on the
// page) and no control, else the one over the least, kept inside the window.
function tuckBusy(el) {
  const rects = [], range = document.createRange();
  for (const c of document.querySelectorAll("button, a[href], input, select, textarea, summary, [role=button]")) {
    if (c === el) continue;
    const r = c.getBoundingClientRect();
    if (r.width && r.height && r.bottom > 0 && r.top < innerHeight) rects.push([r, 1]);
  }
  const walk = document.createTreeWalker(document.querySelector("main") || document.body, NodeFilter.SHOW_TEXT,
    { acceptNode: n => /\d/.test(n.data) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP });
  for (let n, i = 0; (n = walk.nextNode()) && i < 2500; i++) {
    range.selectNodeContents(n);
    const r = range.getBoundingClientRect();
    if (r.width && r.height && r.bottom > 0 && r.top < innerHeight) rects.push([r, 4]);  // a figure weighs most
  }
  return rects;
}
function tuckPlace(bubble, el) {
  const r = el.getBoundingClientRect(), w = bubble.offsetWidth, tall = bubble.offsetHeight, gap = 10, edge = 8;
  const wide = document.documentElement.clientWidth, within = (v, size, room) => Math.max(edge, Math.min(v, room - size - edge));
  const busy = tuckBusy(el), mid = r.left + r.width / 2, face = r.top + r.height * .4;
  const shared = (x, y, c) => Math.max(0, Math.min(x + w, c.right) - Math.max(x, c.left)) * Math.max(0, Math.min(y + tall, c.bottom) - Math.max(y, c.top));
  const tries = [["left", r.left - w - gap, face - tall / 2], ["below", mid - w / 2, r.bottom + gap],
    ["above", mid - w / 2, r.top - tall - gap], ["right", r.right + gap, face - tall / 2]].map(([side, x, y]) => {
    const left = within(x, w, wide), top = within(y, tall, innerHeight);
    return { side, left, top, cost: busy.reduce((sum, [c, weight]) => sum + weight * shared(left, top, c), 0) + 1000 * shared(left, top, r) };
  });
  const best = tries.reduce((a, t) => t.cost < a.cost ? t : a);
  const across = best.side === "above" || best.side === "below";
  Object.assign(bubble.style, { left: `${Math.round(best.left)}px`, top: `${Math.round(best.top)}px` });
  bubble.dataset.side = best.side;
  bubble.style.setProperty("--tail", `${Math.round(within(across ? mid - best.left : face - best.top, 6, across ? w : tall))}px`);
}
// Loose bits from Tuck's middle: acorns and coins tossed up and falling, confetti popping, a bead or two of worry.
function tuckThrow(layer, el, kind, n) {
  const r = el.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2, wide = document.documentElement.clientWidth;
  for (let i = 0; i < n; i++) {
    const side = i % 2 ? 1 : -1, reach = r.width * (.3 + Math.random() * .8);
    const dx = Math.max(10 - x, Math.min(side * reach, wide - x - 24));
    const dy = kind === "drop" ? 16 + Math.random() * 30 : -40 + Math.random() * 110;
    const bit = h("i", { class: `tk-bit tk-bit-${kind} c${i % 4}` });
    bit.style.cssText = `left:${x}px;top:${y}px;--dx:${dx.toFixed(0)}px;--dy:${dy.toFixed(0)}px;`
      + `--turn:${(side * (90 + Math.random() * 240)).toFixed(0)}deg;animation-delay:${(Math.random() * .2).toFixed(2)}s`;
    layer.append(bit);
  }
}
// -- the idle cycle: only the headline Tuck of the screen in view, only while the page is seen and nothing else of his
// is on show (the loading panel and an empty state have their own Tuck: one to watch at a time)
function tuckIdle() {
  if (document.hidden || !mascotOn() || tuckCalm() || tuckState.live) return;
  const el = document.querySelector(".view:not([hidden]) .tk-head > .tk");
  const r = el?.getBoundingClientRect();
  if (!r || !r.width || r.bottom < 0 || r.top > innerHeight || el.closest(".view").querySelector(".wait, .tk-empty, .bempty")) return;
  const next = tuckIdleNext(el.dataset.pose, el.dataset.shown || el.dataset.pose, tuckState.step++, Date.now() - tuckState.input);
  if (next.act === "nap") {
    if (tuckState.napping !== el) { tuckState.napping = el; tuckPaint(el, "rest"); }
    return;
  }
  el.dataset.idle = next.act;
  if (next.act === "swap") setTimeout(() => { if (!tuckState.live) tuckPaint(el, next.pose); }, 420);
  setTimeout(() => delete el.dataset.idle, 1700);
}
setInterval(tuckIdle, TUCK_IDLE_MS);
function tuckWake() {
  const el = tuckState.napping;
  tuckState.napping = null;
  if (!el?.isConnected || tuckState.live) return;
  tuckPaint(el, el.dataset.pose, "surprised");
  el.dataset.idle = "wake";
  setTimeout(() => { delete el.dataset.idle; if (!tuckState.live && el.dataset.shown === el.dataset.pose) tuckPaint(el, el.dataset.pose); }, 1300);
}
for (const kind of ["pointermove", "pointerdown", "keydown", "wheel"]) {
  addEventListener(kind, () => { tuckState.input = Date.now(); if (tuckState.napping) tuckWake(); }, { passive: true, capture: true });
}
// a click, Enter or Space on any Tuck; his eyes follow the pointer over him
document.addEventListener("click", e => {
  const el = e.target.closest?.(".tk[role=button]");
  if (el) tuckClick(el);
});
document.addEventListener("keydown", e => {
  const el = e.target.closest?.(".tk[role=button]");
  if (el && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); tuckClick(el); }
});
document.addEventListener("pointermove", e => {
  const el = e.target.closest?.(".tk[role=button]");
  if (!el || tuckCalm()) return;
  const r = el.getBoundingClientRect(), dx = e.clientX - (r.left + r.width * .47), dy = e.clientY - (r.top + r.height * .4);
  const far = Math.max(Math.hypot(dx, dy), r.width / 3);
  el.style.setProperty("--look-x", `${(dx / far * 1.6).toFixed(2)}px`);
  el.style.setProperty("--look-y", `${(dy / far * 1.6).toFixed(2)}px`);
});
document.addEventListener("pointerout", e => {
  const el = e.target.closest?.(".tk[role=button]");
  if (el && !el.contains(e.relatedTarget)) { el.style.removeProperty("--look-x"); el.style.removeProperty("--look-y"); }
});
// Esc puts the bubble away first, unless the focus is somewhere that wants it
addEventListener("keydown", e => {
  if (e.key !== "Escape" || !tuckState.live) return;
  const at = document.activeElement, ours = !at || at === document.body || at.matches(".tk[role=button]");
  tuckClear();
  if (ours) { e.preventDefault(); e.stopImmediatePropagation(); }
}, true);
