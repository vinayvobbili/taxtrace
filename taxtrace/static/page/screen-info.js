// -- About this screen, after jobwatch's: the "i" just right of each screen's title opens the reading window with what the
// screen is for, what you can do on it, a tip, and the matching 1-minute tutorial on the taxtrace site (a link: nothing is
// fetched from the site until it is opened). The arrows step through the four screens.
const TUTORIALS = "https://vinayvobbili.github.io/taxtrace/";
const SCREEN_INFO = {
  home: {
    title: "Overview",
    about: "The whole workspace at a glance: what's due, the year's tax-saving moves, and every document filed by tax year.",
    can: ["Tick a to-do when it's done. An Undo stays at the bottom for 8 seconds.",
      "Open a to-do's details to read it in full; the arrows step to the next one.",
      "See the year's moves ranked by what each saves, with their deadlines.",
      "Find a document by name with the box above the folders (press / from any screen).",
      "Open a folder's \"more\" to see all of its documents.",
      "See which chat models are ready, and what each one is sent."],
    tip: "The to-do list is todo.md in your workspace. Edit it in any text editor; the page reads it again when it loads.",
    video: "plan",
  },
  import: {
    title: "Import",
    about: "Brings documents into your workspace: drop files, a folder or a zip, see what taxtrace recognises, then file them.",
    can: ["Drop files or a whole folder on the box, or use Choose files and Choose a folder.",
      "Check each file's form, tax year and owner before anything is filed.",
      "Pick the tax year when the file names don't say it.",
      "Press File them: each document goes to its year's folder, and filed returns go to prior-returns."],
    tip: "Nothing leaves this computer: the files go to this page's own server, and from there into your workspace.",
    video: "import",
  },
  entry: {
    title: "Entry sheet",
    about: "What the return asks for, section by section in the order its interview asks, each value with the document it came from.",
    can: ["Switch the tax year.", "Show only the estimates and missing values with the filter.",
      "Follow a section's to-do links to what is still open for it.",
      "See which forms are still to come and which questions are still open."],
    tip: "A value marked Estimate can still change when a late or corrected form arrives.",
    video: "entry",
  },
  budget: {
    title: "Budget",
    about: "Each budget line against what the bank and card exports say was spent, for the year to date or one month.",
    can: ["Switch between Year to date and one month.", "Press ≡ beside Spent to see the payments behind the number.",
      "Press i beside a line's name to see how its budget was set.", "Switch to Charts for the same numbers as pictures.",
      "Turn on Demo data to try it with a made-up household."],
    tip: "Lines over budget come first in each group, with an OVER badge; NEAR means close to it.",
  },
  insights: {
    title: "Insights",
    about: "Your returns as pictures: where each dollar went, how the years compare, the refund or bill, the brackets, the rental and the year's moves.",
    can: ["Pick the year the one-year charts show; the strip of years says which are here and why any is missing.",
      "Open any chart large; the arrows step to the next one.", "Play the race and watch each year overtake the last.",
      "Hover a band, bar or bubble for its amount, and for how a figure was worked out when no form printed it.",
      "Tick a move off to see what's still on the table (on this page only)."],
    tip: "Run taxtrace prior after importing an older return, and that year joins the charts. The amounts stay on this page: they never go to the chat or a model.",
  },
  settings: {
    title: "Settings",
    about: "Everything you can change, in one place: how the page looks, who answers the chat and what a cloud model is shown, the budget's layout, and where your workspace is kept.",
    can: ["Pick the theme and the page width; they are kept in this browser.",
      "Choose the chat's models: this Mac only, or Claude, agy and this Mac in order. It is saved in your workspace and used at once.",
      "Choose what Claude and agy see: masked text, or amounts with identifiers still masked.",
      "Press i beside a setting to read what it does, and the arrows to step to the next one.",
      "Read the privacy rules, the workspace's location, the version and the keyboard shortcuts."],
    tip: "API keys and passwords are never entered or shown here. They stay in your Keychain, set up with the commands in the docs.",
  },
};
const KEYS =[["/", "find a document by name"], ["← →", "step in a reading window"], ["Esc", "close a window"]];
function screenInfo(view) {
  const s = SCREEN_INFO[view];
  return { title: `About ${s.title}`, cls: `info-${view}`,
    main: [h("p", { class: "rd-lead" }, s.about), h("h4", {}, "What you can do"),
      h("ul", { class: "rd-list" }, s.can.map(c => h("li", {}, c)))],
    side: [tuck(HEAD_POSES[view] || "hello", 92), h("div", { class: "how" }, h("b", {}, "Tip: "), s.tip),
      s.video ? h("a", { class: "btn rd-video", href: `${TUTORIALS}#${s.video}`, target: "_blank", rel: "noopener" },
        "▶ Watch the 1-minute tutorial") : null,
      view === "home" ? h("dl", { class: "rd-keys" }, KEYS.flatMap(([k, v]) => [h("dt", {}, h("kbd", {}, k)), h("dd", {}, v)])) : null] };
}
for (const view of Object.keys(SCREEN_INFO)) {
  const b = h("button", { class: "ibtn info", type: "button", title: `About ${SCREEN_INFO[view].title}`,
    "aria-label": `About ${SCREEN_INFO[view].title}`, "aria-haspopup": "dialog" }, "i");
  b.addEventListener("click", () => { const views = Object.keys(SCREEN_INFO); openReader(views, views.indexOf(view), screenInfo, { what: "screen" }); });
  const h1 = $("view-" + view).querySelector(".pagehead h1");
  h1.insertBefore(b, h1.querySelector(".demo-note"));  // right after the words, before the budget's Demo data note
}
