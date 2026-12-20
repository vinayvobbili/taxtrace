// -- feedback, after jobwatch's: a toast with an Undo, the seconds beside a spinner, and figures that count up
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;

// The toast: one line at the bottom, with an Undo for 8 s when the action has one (a click that changed something always
// has a way back). It is a popover, so it shows above an open dialog too. tone: "win" (green edge), "bad" (red) or none.
let toastEl = null, toastTimer = 0;
function toast(text, { undo = null, tone = "", label = "Undo", ms = 8000 } = {}) {
  if (!toastEl) { toastEl = h("div", { class: "toast", popover: "manual", role: "status" }); document.body.append(toastEl); }
  const close = () => { clearTimeout(toastTimer); if (toastEl.matches(":popover-open")) toastEl.hidePopover(); };
  const back = undo ? h("button", { class: "toast-undo", type: "button", onclick: async () => {
    close();
    try { await undo(); } catch (e) { toast(`Couldn't undo: ${e.message}`, { tone: "bad", ms: 12000 }); }
  } }, label) : null;
  back?.insertAdjacentHTML("afterbegin", '<svg class="ico" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    + 'stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 14L4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/></svg>');
  const x = h("button", { class: "toast-x", type: "button", "aria-label": "Dismiss", title: "Dismiss" }, "×");
  // with nothing to undo, `back` is null, which replaceChildren would write as the word "null"
  toastEl.replaceChildren(...[h("span", { class: "toast-text" }, text), back, x].filter(Boolean));
  toastEl.lastChild.addEventListener("click", close);
  toastEl.dataset.tone = tone;
  close();  // again from the top, so a second toast plays its rise-in and sits above a dialog opened since
  toastEl.showPopover();
  toastTimer = setTimeout(close, ms);
}

// The seconds beside a spinner: any element made here shows the whole seconds since t0, kept up to date by one shared
// timer that stops when none is left on the page. Tabular figures in a reserved width, so nothing beside it moves.
let secsTimer = 0;
const secsText = t0 => `${Math.max(0, Math.floor((Date.now() - t0) / 1000))} s`;
function secsSince(t0 = Date.now()) {
  const el = h("span", { class: "secs-tick", "data-t0": t0 }, secsText(t0));
  secsTimer ||= setInterval(() => {
    const live = document.querySelectorAll(".secs-tick[data-t0]");
    if (!live.length) { clearInterval(secsTimer); secsTimer = 0; return; }
    for (const x of live) x.textContent = secsText(Number(x.dataset.t0));
  }, 500);
  return el;
}

// A figure tile's whole number counts up from 0 as it appears (still under "reduce motion").
function countUp(el, n) {
  if (REDUCED || !Number.isInteger(n) || n <= 0) { el.textContent = String(n); return; }
  const start = performance.now(), dur = 600 + Math.min(500, n * 4);
  (function frame(now) {
    const k = Math.min(1, (now - start) / dur);
    el.textContent = String(Math.round(n * (1 - Math.pow(1 - k, 3))));
    if (k < 1) requestAnimationFrame(frame);
  })(start);
}

// The sticky header's height, for what sticks under it (the entry sheet's table heads): it wraps to two rows when narrow.
new ResizeObserver(([e]) => document.documentElement.style.setProperty("--head-h", `${Math.ceil(e.borderBoxSize[0].blockSize)}px`))
  .observe(document.querySelector("header"));
