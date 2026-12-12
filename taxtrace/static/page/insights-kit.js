// -- Insights: what every chart uses. SVG elements, money in short words, one tooltip that follows the pointer (inside
// the open dialog when there is one, since a dialog sits above the page), and a chart that redraws when its box resizes.
// The figures come worked out from /api/insights; the charts only draw them. Nothing here loads from the network.
const IX_NS = "http://www.w3.org/2000/svg";
function sv(tag, attrs = {}, ...kids) {
  const el = document.createElementNS(IX_NS, tag);
  for (const [k, v] of Object.entries(attrs)) if (v !== false && v != null) el.setAttribute(k, v);
  for (const kid of kids.flat()) if (kid != null && kid !== false) el.append(kid.nodeType ? kid : String(kid));
  return el;
}
// -- the money words (pure: tested on their own)
const ixK = v => {  // $135K, $8.7K, $900
  const a = Math.abs(v), sign = v < 0 ? "−" : "";
  return a >= 1000 ? `${sign}$${(a / 1000).toFixed(a >= 100000 || a % 1000 === 0 ? 0 : 1)}K` : `${sign}$${Math.round(a)}`;
};
const ixPct = (v, digits = 0) => `${(v * 100).toFixed(digits)}%`;
// a round step for gridlines (1, 2, 2.5 or 5 times a power of ten, from 500): at most `most` lines up to `top`
const ixStep = (top, most = 5) => {
  if (!(top > 0 && Number.isFinite(top))) return 1000;
  for (let ten = 100; ; ten *= 10) for (const m of [1, 2, 2.5, 5]) if (m * ten >= 500 && top / (m * ten) <= most) return m * ten;
};
// words split over lines of about n characters, for labels under bars
function ixWrap(text, n) {
  const lines = [];
  for (const word of text.split(" ")) {
    const last = lines.at(-1);
    if (last && (last + " " + word).length <= n) lines[lines.length - 1] = last + " " + word; else lines.push(word);
  }
  return lines;
}
// -- end of the money words
const ixCalm = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

// -- the tooltip: a title, then lines; beside the pointer, kept inside the window
const ixTipEl = h("div", { class: "ix-tip", role: "tooltip", hidden: true });
document.body.append(ixTipEl);
function ixTip(e, title, ...lines) {
  const home = document.querySelector("dialog[open]:last-of-type") || document.body;
  if (ixTipEl.parentNode !== home) home.append(ixTipEl);
  ixTipEl.replaceChildren(h("b", {}, title), ...lines.filter(l => l != null && l !== "").map(l => typeof l === "string" ? h("span", {}, l) : l));
  ixTipEl.hidden = false;
  const r = ixTipEl.getBoundingClientRect(), pad = 14;
  let x = e.clientX + pad, y = e.clientY + pad;
  if (x + r.width > innerWidth - 8) x = e.clientX - r.width - pad;
  if (y + r.height > innerHeight - 8) y = e.clientY - r.height - pad;
  ixTipEl.style.transform = `translate(${Math.max(8, x)}px, ${Math.max(8, y)}px)`;
}
function ixHide() { ixTipEl.hidden = true; }
const ixBig = text => h("span", { class: "big" }, text);
const ixNote = text => text ? h("span", { class: "note" }, text) : null;
function ixHover(el, title, ...lines) {
  el.addEventListener("pointermove", e => ixTip(e, typeof title === "function" ? title() : title, ...(typeof lines[0] === "function" ? lines[0]() : lines)));
  el.addEventListener("pointerleave", ixHide);
}

// -- a chart in a box: draw(box, width, height) runs now and again whenever the box's size changes
function ixMount(box, draw) {
  let w = 0, hgt = 0, queued = false;
  const run = () => {
    queued = false;
    const nw = Math.round(box.clientWidth), nh = Math.round(box.clientHeight);
    if (!nw || !nh || (nw === w && nh === hgt)) return;
    w = nw; hgt = nh;
    draw(box, w, hgt);
  };
  const ro = new ResizeObserver(() => { if (!queued) { queued = true; requestAnimationFrame(run); } });
  ro.observe(box);
  run();
  return () => ro.disconnect();
}
// a chart that can't be drawn for the year: why, in plain words, where it would be
function ixMissing(why) { return h("div", { class: "ix-none" }, h("span", { class: "ix-none-ico" }, "🧩"), html("p", {}, inline(why))); }
