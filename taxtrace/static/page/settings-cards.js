// -- Settings: the cards. What the server holds (the chat's models and what they are shown) is saved with /api/settings;
// the page's own choices are kept in this browser (core.js). No key, password or Keychain item is read or shown here.
const DOCS = "https://github.com/vinayvobbili/taxtrace";
const RULES = ["The page runs on this computer only. Nothing about your documents is sent to a web site.",
  "Documents you import go to this page's own server and into your workspace, and nowhere else.",
  "Claude and agy are shown masked text, never a file: digits become #, names and addresses become runs of *.",
  "A question with an identifier or a name from redact-terms.txt in it is answered on this Mac only.",
  "Amounts in Insights and Budget stay on this page. They never go to the chat or a model.",
  "Passwords and API keys are never entered, shown or logged here; they stay in your Keychain."];

function lookCard() {
  return setCard("look", "🎨", "Look", "Colours and width; kept in this browser",
    setRow("theme", "Theme", setChoice([["", "System", "Follows this computer, day and night"], ["light", "Light"], ["dark", "Dark"]],
      browserGet("theme"), v => { setTheme(v); browserSet("theme", v); }, "Theme")),
    setRow("width", "Page width", setChoice([["", "Standard"], ["wide", "Wide"], ["full", "Full"]],
      browserGet("width"), v => { setWidth(v); browserSet("width", v); }, "Page width"), "Wide and Full are for a big monitor."),
    setRow("tuck", "Tuck's motion", setChoice([["lively", "Lively", "Tuck hops, tail-flicks and naps"], ["calm", "Calm", "Tuck stays still: only his face and his line change"]],
      browserGet("tuck-motion", "lively") === "calm" ? "calm" : "lively", v => setTuckMotion(v), "Tuck's motion"),
      "Lively is the default. The mascot button in the top bar still hides him altogether."));
}

function chatCard(s) {
  const privacyRow = setRow("privacy", "What a cloud model sees",
    setChoice([["masked", "Masked text", "Every digit and name becomes # and *"], ["amounts", "Amounts, identifiers masked", "Money, rates and ordinary dates stay"]],
      s.privacy, v => saveSetting({ privacy: v }), "What a cloud model sees"),
    "Claude and agy only. SSNs, account numbers, birth dates and names stay masked either way.");
  privacyRow.hidden = s.chat_order === "local";
  const order = setChoice(s.orders.map(o => [o.id, o.label, o.models.join(" > ")]), s.chat_order,
    async v => { await saveSetting({ chat_order: v }); privacyRow.hidden = v === "local"; }, "Who answers the chat");
  return setCard("chat", "💬", "Chat", "Who answers, and what they are shown; saved in your workspace",
    setRow("chat-order", "Who answers the chat", order, s.chat_order === "custom"
      ? `Started with its own order (${s.order.join(", ")}). Pick one to replace it.` : "The first model that is ready answers; a question with your values in it stays on this Mac."),
    privacyRow,
    h("p", { class: "set-help" }, "API keys are not set here. ", h("a", { href: `${DOCS}/blob/main/docs/chat.md`, target: "_blank", rel: "noopener" }, "How to set up Claude and agy"), "."));
}

function budgetCard() {
  return setCard("budget", "📊", "Budget", "How the Budget screen opens; kept in this browser",
    setRow("budget-layout", "Layout", setChoice([["cards", "Cards"], ["charts", "Charts"]], budgetLayout, v => setLayout(v), "Budget layout")),
    setRow("budget-demo", "Demo data", setSwitch(budgetDemo, "Show a made-up household", on => {
      if (budgetLoaded) setDemo(on); else { budgetDemo = on; browserSet("budget-demo", on ? "1" : "0"); }
    }), "For trying the screen. Your own budget is not touched."));
}

function workspaceCard(s) {
  const path = h("code", { class: "path" }, s.workspace);
  return setCard("workspace", "🗂️", "Workspace", "Where everything is kept; shown here, not edited",
    setRow("workspace", "Folder", path, s.workspace_exists ? "Your documents and what taxtrace works out from them." : "This folder doesn't exist yet: the Import screen creates it."),
    h("div", { class: "set-facts" }, setFact("To-do list", h("code", { class: "path" }, s.todo)),
      setFact("These settings", h("code", { class: "path" }, s.settings_file))));
}

// The welcome walk-through, again: it resumes where it was left, or starts over once it was finished or skipped.
function welcomeCard(s) {
  const state = welcomeLoad(), resumes = !state.status && state.step > 0;
  return setCard("welcome", "👋", "Welcome tour", "A short walk through what taxtrace does and how to start",
    h("div", { class: "set-row" }, h("button", { class: "btn go", type: "button", onclick: () => openWelcome(s.workspace) },
      resumes ? `Resume the tour (step ${state.step + 1} of ${WELCOME_STEPS.length})` : "Take the tour"),
      h("p", { class: "set-help" }, "Seven short steps: what it does, who it is for, your tax folder, importing, reading what it found, the entry sheet and privacy.")));
}

function aboutCard(s) {
  return setCard("about", "✨", "About taxtrace", "Version and updates",
    setRow("about", "Version", h("div", { class: "set-ver" }, h("b", {}, `taxtrace ${s.version}`)),
      "Update with uv tool upgrade taxtrace (or pipx upgrade taxtrace), then restart. This page never checks by itself."),
    h("div", { class: "set-links" }, h("a", { class: "btn", href: `${DOCS}/releases`, target: "_blank", rel: "noopener" }, "Release notes"),
      h("a", { class: "btn", href: "https://pypi.org/project/taxtrace/", target: "_blank", rel: "noopener" }, "On PyPI"),
      h("a", { class: "btn", href: `${DOCS}/tree/main/docs`, target: "_blank", rel: "noopener" }, "Docs")),
    setRow("keys", "Keyboard shortcuts", h("dl", { class: "rd-keys" }, KEYS.flatMap(([k, v]) => [h("dt", {}, h("kbd", {}, k)), h("dd", {}, v)]))));
}

function rulesCard() {
  return setCard("rules", "🛡️", "Privacy rules", "What the page and the chat do with your documents",
    setRow("rules", "In plain words", h("ul", { class: "rd-list" }, RULES.map(r => h("li", {}, r)))));
}
