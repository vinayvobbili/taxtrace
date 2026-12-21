// -- The welcome walk-through (steps in onboard-steps.js): a large dialog that opens by itself the first time, in a
// workspace with no documents, and any time from Settings. Skippable (Skip, Esc, the x), resumable (the step you were on is
// kept in this browser), one short card at a time with Tuck. Nothing here reads or sends a document.
let welcomeOpen = null;
function openWelcome(workspacePath = "") {
  if (welcomeOpen) return;
  const opener = document.activeElement, state = welcomeLoad();
  let at = welcomeStart(state);
  const dlg = h("dialog", { class: "bmodal welcome", "aria-labelledby": "welcome-title" });
  const body = h("div", { class: "bmodal-body wl-body" }), dots = h("div", { class: "wl-dots", role: "list" });
  const x = h("button", { class: "bmodal-x", type: "button", "aria-label": "Close", title: "Close (Esc): you can come back from Settings" }, "×");
  const back = h("button", { class: "btn", type: "button" }, "Back"), next = h("button", { class: "btn go", type: "button" });
  const skip = h("button", { class: "wl-skip", type: "button" }, "Skip the tour");
  const title = h("h3", { id: "welcome-title" }), count = h("p", {});
  dlg.append(h("div", { class: "bmodal-head" }, h("div", {}, title, count), x), body,
    h("div", { class: "wl-foot" }, skip, dots, h("div", { class: "wl-nav" }, back, next)));

  const last = () => at === WELCOME_STEPS.length - 1;
  function leave(status) { welcomeSave({ step: at, status }); dlg.close(); }
  function draw() {
    const s = WELCOME_STEPS[at];
    title.textContent = s.title;
    count.textContent = `Step ${at + 1} of ${WELCOME_STEPS.length}`;
    body.replaceChildren(h("div", { class: "wl-card" },
      h("div", { class: "wl-art" }, h("span", { class: "wl-orb", "aria-hidden": "true" }, s.icon), tuck(s.pose, 110)),
      h("div", { class: "wl-text" }, s.lines.map(l => h("p", {}, l)),
        s.where ? h("div", { class: "set-fact" }, h("span", {}, "Your folder"),
          h("code", { class: "path" }, workspacePath || "~/TaxData")) : null,
        s.facts ? h("div", { class: "wl-chips" }, s.facts.map(f => h("span", { class: "pill" }, f))) : null,
        s.go ? h("button", { class: "btn wl-go", type: "button", onclick: () => { leave(""); location.hash = s.go.hash; } }, s.go.label) : null)));
    const keepFocus = dots.contains(document.activeElement);  // the dots are redrawn: a keyboard user stays on one
    dots.replaceChildren(...WELCOME_STEPS.map((p, i) => h("button", { class: "wl-dot" + (i === at ? " on" : i < at ? " seen" : ""), type: "button",
      role: "listitem", "aria-label": `Step ${i + 1}: ${p.title}`, "aria-current": i === at ? "step" : null, onclick: () => { at = i; draw(); } })));
    if (keepFocus) dots.children[at].focus();
    back.disabled = at === 0;
    next.textContent = last() ? "Done" : "Next";
    skip.hidden = last();
    welcomeSave({ step: at, status: "" });
  }
  back.addEventListener("click", () => { at = Math.max(0, at - 1); draw(); });
  next.addEventListener("click", () => { if (last()) leave("done"); else { at += 1; draw(); } });
  skip.addEventListener("click", () => leave("skipped"));
  x.addEventListener("click", () => dlg.close());
  dlg.addEventListener("click", e => { if (e.target === dlg) dlg.close(); });
  dlg.addEventListener("keydown", e => {
    if (e.key === "ArrowRight" && !last()) { at += 1; draw(); } else if (e.key === "ArrowLeft" && at) { at -= 1; draw(); }
  });
  dlg.addEventListener("close", () => { dlg.remove(); welcomeOpen = null;
    const start = document.getElementById("welcome-start"); if (start) start.textContent = welcomeLabel(welcomeLoad()); if (opener && opener.isConnected) opener.focus(); });
  document.body.append(dlg);
  welcomeOpen = dlg;
  draw();
  dlg.showModal();
}
// On a first visit to an empty workspace, open it. Asks the server for the workspace's path and document count only.
async function welcomeMaybe() {
  let stored = true;
  try { stored = localStorage.getItem("taxtrace-" + WELCOME_KEY) !== null; } catch { /* no storage: don't nag */ }
  if (stored || VIEW_ONLY) return;
  try {
    const w = (await api("/api/status")).workspace;
    if (welcomeIsDue(stored, w.documents)) openWelcome(w.path);
  } catch { /* the page shows its own error */ }
}
