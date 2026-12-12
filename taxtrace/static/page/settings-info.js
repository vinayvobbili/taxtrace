// -- Settings: what each setting does, for the "i" beside it. They open in the reading window (reader.js), the arrows step
// from one setting to the next, in the order the cards show them. `where` says what a change touches and where it is kept.
const SETTING_INFO = [
  { id: "theme", title: "Theme", about: "System follows this computer's day and night; Light and Dark keep the page in one of them.",
    can: ["System switches by itself at sunset if your Mac does.", "Charts, dialogs and printed pages follow the choice."],
    where: "This browser only (kept under taxtrace-theme). Another browser starts on System." },
  { id: "width", title: "Page width", about: "How much of a wide monitor the page uses: Standard keeps lines short, Wide and Full spread the cards and charts out.",
    can: ["Insights shows three charts to a row at Wide and Full.", "Full has no limit; on a laptop it looks the same as Wide."],
    where: "This browser only (taxtrace-width)." },
  { id: "chat-order", title: "Who answers the chat", about: "The models the chat tries, in order; the first one that is ready answers, and if it can't, the next one does.",
    can: ["This Mac only: nothing leaves this computer. The model on this Mac is smaller, so check its answers against the IRS instructions.",
      "Claude, agy, then this Mac: Claude through your API key, then Antigravity (agy) with Claude, then your Mac's model. Cloud models see masked text only.",
      "Add agy with Gemini when Claude quota in agy runs out.",
      "A question with an identifier or a name from redact-terms.txt in it is always answered on this Mac, whatever the order."],
    where: "Saved in settings.json in your workspace and used by the running page at once. Without that file the page keeps what taxtrace ui or the service was started with. Keys are not set here: see the docs." },
  { id: "privacy", title: "What a cloud model sees", about: "Before a question reaches Claude or agy it is masked on this Mac. Masked: every digit and name becomes # and *. Amounts: money, rates, tax years and ordinary dates stay.",
    can: ["Amounts mode also sends the figures taxtrace saved (to-dos, moves, job change, stock sales), masked the same way.",
      "SSNs, EINs, account, routing and policy numbers, birth dates, names and addresses stay masked in both.",
      "It has no effect while the order is This Mac only."],
    where: "Saved in settings.json in your workspace and used at once. The shield in the top bar says which mode is on." },
  { id: "budget-layout", title: "Budget layout", about: "Whether the Budget screen shows its lines as cards or as charts.",
    can: ["The Budget screen's own Cards and Charts buttons change the same setting."],
    where: "This browser only (taxtrace-budget-layout)." },
  { id: "budget-demo", title: "Budget demo data", about: "Shows a made-up household's budget on the Budget screen instead of yours, for trying the screen or showing someone.",
    can: ["Nothing of yours is read or changed while it is on.", "The Budget screen's Demo data switch changes the same setting."],
    where: "This browser only (taxtrace-budget-demo)." },
  { id: "workspace", title: "Your workspace", about: "The folder where your documents and everything taxtrace works out from them are kept, outside any git repository.",
    can: ["To move it, set TAXTRACE_HOME, then restart: with the launchd service, run taxtrace service install again from the shell that has it.",
      "Put it in a synced folder (Google Drive for desktop, iCloud Drive) to have it backed up."],
    where: "Shown, not edited here: the page can't move your documents." },
  { id: "rules", title: "Privacy rules", about: "What the page and the chat do with your documents, in plain words.",
    can: ["The page listens on this computer only and answers only requests that carry its own token.",
      "Documents you import go to this page's own server and into your workspace, nowhere else.",
      "Claude and agy get masked text, never a file; agy is run with every tool denied.",
      "The Insights and Budget amounts stay on this page: they never go to the chat or a model.",
      "Passwords and API keys are never shown or entered on this page."],
    where: "Nothing to set: these hold whatever the settings above say." },
  { id: "about", title: "Version and updates", about: "The version of taxtrace this page is running, and how to get the next one.",
    can: ["The page never checks for updates by itself: nothing is fetched until you open a link.",
      "To update: run uv tool upgrade taxtrace (or pipx upgrade taxtrace), then restart the page or the service."],
    where: "Shown, not edited here." },
  { id: "keys", title: "Keyboard shortcuts", about: "The few keys the page answers to.",
    can: ["Press / from any screen to find a document by name.", "In a reading window the arrows step to the next item and Esc closes it."],
    where: "Nothing to set." },
];
const settingRead = s => ({ title: s.title, cls: "info-settings",
  main: [h("p", { class: "rd-lead" }, s.about), h("h4", {}, "What it does"), h("ul", { class: "rd-list" }, s.can.map(c => h("li", {}, c)))],
  side: [h("div", { class: "how" }, h("b", {}, "Kept: "), s.where)] });
// The "i" beside a setting's name: opens its explanation, the arrows step through every setting's.
function settingInfo(id) {
  const at = SETTING_INFO.findIndex(s => s.id === id), s = SETTING_INFO[at];
  return h("button", { class: "ibtn info", type: "button", title: `About ${s.title}`, "aria-label": `About ${s.title}`, "aria-haspopup": "dialog",
    onclick: () => openReader(SETTING_INFO, at, settingRead, { what: "setting" }) }, "i");
}
