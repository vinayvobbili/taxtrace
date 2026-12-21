// -- The welcome walk-through: what each step says (onboard.js draws them). Short, plain words, made-up names only.
// A step: an icon and a Tuck pose, a title, a few short lines, an optional `go` (a button that opens the screen it is
// about) and `facts` (small chips). `where: true` adds this workspace's own folder. A test keeps `go` hashes real screens.
const WELCOME_STEPS = [
  { id: "hello", icon: "👋", pose: "hello", title: "Welcome to taxtrace",
    lines: ["taxtrace reads your own tax documents, files them by year and shows where every number came from.",
      "It files nothing with the IRS or anyone else, and it never signs or submits. You type the numbers into your tax software, and it tells you which ones."],
    facts: ["Reads", "Traces", "Files nothing"] },
  { id: "who", icon: "🧭", pose: "thinking", title: "Who it is for",
    lines: ["It is for people who file a resident return (Form 1040): a W-2, bank interest on a 1099-INT, a 1098-T, a mortgage 1098, brokerage forms and the like.",
      "Nonresident returns (Form 1040-NR) are not covered yet. Many international students are nonresident for tax purposes in their first years. If that is you, taxtrace can still file and read your documents, but it will not work out that return.",
      "International students on a student visa also have Form 8843 (a tab here: it fills the form, you sign and mail it); US citizens and green card holders don't need it.",
      "State returns: only North Carolina's D-400, for full-year residents. Other states, and part-year or nonresident state returns, are not covered. Anything it cannot read is flagged as a question for you."],
    facts: ["1040: yes", "1040-NR: not yet"] },
  { id: "folder", icon: "🗂️", pose: "folder", title: "Your tax folder",
    lines: ["Everything lives in one folder on your own computer, with one folder for each tax year (2026, 2025 and so on).",
      "Last year's filed return goes in prior-returns. Nothing is uploaded to a web site. Keep the folder out of any git repository: taxtrace refuses one inside it."],
    where: true, facts: ["2026/", "2025/", "prior-returns/"] },
  { id: "import", icon: "📥", pose: "receipts", title: "Bring your documents in",
    lines: ["On the Import screen, drop your files, a whole folder or a preparer's zip: a W-2, a 1098-T, a bank's 1099-INT.",
      "taxtrace shows what it recognises (form, year, owner) before anything is filed. You press File them, and each document goes to its year's folder. A form it cannot read yet is still filed by year."],
    go: { hash: "import", label: "Open Import" } },
  { id: "found", icon: "🔎", pose: "reading", title: "Read what it found",
    lines: ["The Overview lists your documents by folder, your to-dos by due date and the year's tax-saving moves.",
      "Each reading is checked: every value must trace back to its page, and a reading that fails is shown as a question, not a guess."],
    go: { hash: "home", label: "Open the Overview" } },
  { id: "entry", icon: "📝", pose: "clipboard", title: "The entry sheet",
    lines: ["The Entry sheet lists what the return asks for, section by section, in the order tax software asks it. Each value names the document and page it came from.",
      "A value marked Estimate can still change when a late or corrected form arrives. Missing ones tell you which document to look for."],
    go: { hash: "entry", label: "Open the Entry sheet" } },
  { id: "privacy", icon: "🛡️", pose: "hello", title: "Masked by default",
    lines: ["Your documents stay on this computer. If you ask the chat a question, a cloud model sees masked text only: digits become #, names and addresses become *.",
      "Social Security numbers, account numbers, passwords and keys never leave your computer. You can keep the chat on your own computer altogether, in Settings."],
    go: { hash: "settings", label: "See the privacy rules" }, facts: ["# digits", "* names", "Stays here"] },
];

// Where the walk-through is kept: this browser only. { step, status } with status "" (in progress), "skipped" or "done".
const WELCOME_KEY = "welcome";
function welcomeLoad() {
  let saved = {};
  try { saved = JSON.parse(browserGet(WELCOME_KEY, "{}")) || {}; } catch { /* a damaged value starts afresh */ }
  const step = Number.isInteger(saved.step) ? Math.min(Math.max(saved.step, 0), WELCOME_STEPS.length - 1) : 0;
  return { step, status: ["skipped", "done"].includes(saved.status) ? saved.status : "" };
}
const welcomeSave = state => browserSet(WELCOME_KEY, JSON.stringify(state));
// Where Settings' "Take the tour" starts: a finished or skipped walk begins again, an unfinished one resumes.
const welcomeStart = state => (state.status ? 0 : state.step);
// The Settings button's words, for where the walk would start; onboard.js refreshes it when the walk closes.
const welcomeLabel = state => !state.status && state.step > 0 ? `Resume the tour (step ${state.step + 1} of ${WELCOME_STEPS.length})` : "Take the tour";
// Opens by itself once: never seen (no saved state), and nothing in the workspace yet.
const welcomeIsDue = (stored, documents) => !stored && documents === 0;
