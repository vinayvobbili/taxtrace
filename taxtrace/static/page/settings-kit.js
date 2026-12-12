// -- Settings: the small pieces its cards are made of, after jobwatch's Settings (a card with an icon tile and a line under
// its title, a setting as a label with its "i" and a line of help, a choice as a lit segment).
// A card: an icon tile, the title, a one-line subtitle, then its settings.
function setCard(id, emoji, title, sub, ...kids) {
  return h("div", { class: "card set-card", id: "set-" + id },
    h("div", { class: "set-head" }, h("div", { class: "set-orb", "aria-hidden": "true" }, emoji),
      h("div", { class: "t" }, h("h3", {}, title), h("p", { class: "set-sub" }, sub))), kids);
}
// One setting: its name with the "i" that explains it, its control, a line of help under it.
function setRow(id, label, control, help) {
  return h("div", { class: "set-row", id: "set-row-" + id }, h("div", { class: "set-name" }, h("b", {}, label), settingInfo(id)),
    control, help ? h("p", { class: "set-help" }, help) : null);
}
// A choice of a few: [[value, label, hint?]]; the one in use is lit. `pick(value)` runs on a press and may return a promise;
// an error shows under the choice, in words, until the next try.
function setChoice(options, value, pick, label) {
  const note = h("div", { class: "set-err", role: "alert", hidden: true });
  const box = h("div", { class: "seg set-seg", role: "radiogroup", "aria-label": label },
    options.map(([v, text, hint]) => h("button", { type: "button", role: "radio", "data-v": v, title: hint || null,
      "aria-checked": String(v === value), class: v === value ? "on" : "" }, text)));
  box.addEventListener("click", async e => {
    const b = e.target.closest("button");
    if (!b || b.classList.contains("on")) return;
    note.hidden = true;
    try { await pick(b.dataset.v); } catch (err) { note.textContent = `Couldn't save that: ${err.message}`; note.hidden = false; return; }
    for (const x of box.children) { x.classList.toggle("on", x === b); x.setAttribute("aria-checked", String(x === b)); }
  });
  return h("div", {}, box, note);
}
// An on/off switch, the Budget screen's look.
function setSwitch(on, text, pick) {
  const b = h("button", { class: "switch", type: "button", role: "switch", "aria-checked": String(on) }, h("span", { class: "knob" }), text);
  b.addEventListener("click", () => { const now = b.getAttribute("aria-checked") !== "true"; b.setAttribute("aria-checked", String(now)); pick(now); });
  return b;
}
const setFact = (label, value) => h("div", { class: "set-fact" }, h("span", {}, label), value);
