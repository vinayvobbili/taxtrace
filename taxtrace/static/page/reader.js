// -- the reading window, after jobwatch's: what is read at length opens large (most of the window, two columns when it is
// wide), never in a cramped expander. The arrows (the buttons, or ← and → on the keyboard) step to the item before or after,
// "3 of 12"; Esc, the x or a click on the backdrop closes it, and focus goes back to what opened it. A native <dialog>: a
// new one opens above any open one, the page behind is inert and holds still (look.css).
// render(item, i) gives { title, tags: [nodes], main: [nodes], side: [nodes], cls }: side, when there is one, is the
// second column.
function openReader(items, at, render, { what = "item" } = {}) {
  const opener = document.activeElement, many = items.length > 1;
  const pos = h("span", { class: "rd-pos", "aria-live": "polite" });
  const step = (by, sign) => h("button", { class: "rd-step", type: "button", "aria-label": `${by} ${what}`, title: `${by} ${what} (${sign})` }, sign);
  const prev = step("Previous", "←"), next = step("Next", "→");
  const x = h("button", { class: "bmodal-x", type: "button", "aria-label": "Close", title: "Close (Esc)" }, "×");
  const title = h("h3", { id: "rd-title" }), tags = h("div", { class: "rd-tags" });
  const body = h("div", { class: "bmodal-body rd-body" });
  const dlg = h("dialog", { class: "bmodal reader", "aria-labelledby": "rd-title" },
    h("div", { class: "bmodal-head" }, h("div", { class: "rd-head" }, tags, title),
      h("div", { class: "rd-nav" }, many ? [prev, pos, next] : null, x)), body);
  const show = i => {
    at = Math.max(0, Math.min(i, items.length - 1));
    const r = render(items[at], at);
    dlg.className = `bmodal reader ${r.cls || ""}`;
    title.replaceChildren(r.title);
    tags.replaceChildren(...(r.tags || []));
    tags.hidden = !(r.tags || []).length;
    const side = (r.side || []).filter(Boolean);
    body.replaceChildren(h("div", { class: "rd-main" }, r.main), ...(side.length ? [h("div", { class: "rd-side" }, side)] : []));
    body.classList.toggle("two", side.length > 0);
    body.scrollTop = 0;
    pos.textContent = `${at + 1} of ${items.length}`;
    prev.disabled = at === 0; next.disabled = at === items.length - 1;
    // what had focus (a chart's button) went with the old item: keep it in the window, or the arrows stop working
    if (dlg.open && !dlg.contains(document.activeElement)) (next.disabled ? prev : next).focus();
  };
  prev.addEventListener("click", () => show(at - 1));
  next.addEventListener("click", () => show(at + 1));
  x.addEventListener("click", () => dlg.close());
  dlg.addEventListener("click", e => { if (e.target === dlg) dlg.close(); });
  dlg.addEventListener("keydown", e => {
    if (!many || e.altKey || e.metaKey || e.ctrlKey || e.target.closest("input, textarea, select")) return;
    const by = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (by) { e.preventDefault(); show(at + by); }
  });
  dlg.addEventListener("close", () => { dlg.remove(); if (opener && opener.isConnected) opener.focus(); });
  show(at);
  document.body.append(dlg);
  dlg.showModal();
  return dlg;
}
