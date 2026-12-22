// -- the chat's request (pure: tested on its own)
// All the page sends: the conversation's words and, for the offer's second try, masked. The server masks them for the
// cloud models and keeps a question with an identifier in it on this Mac (chat.py); nothing else of the page goes.
function chatBody(messages, extra = {}) {
  return JSON.stringify({ messages: messages.map(({ role, content }) => ({ role, content })), masked: !!extra.masked });
}
// -- end of the chat's request

// -- the chat: chatdock's window (/chatdock/chatdock.js), with Tuck, taxtrace's words and /api/chat
const SUGGESTED = ["What carries forward from last year's return into this one?",
  "Which document and page show my wages?",
  "When do I need to file an FBAR, and what goes on it?"];
const CHAT_SUB = "Tax rules and forms";  // fits the window's header line whole
const CHAT_MOODS = { idle: "hello", thinking: "reading", happy: "cheer" };  // Tuck's face for the window's moods
let chatSub = null;  // the line under the chat's name: what it's for, then who is answering
function chatTip() {  // the waiting bubble's rotating line, from Tuck's
  const [kind, ico, color, text] = nextLine();
  return { icon: icon(ico, 24), color, label: TUCK_KINDS[kind], text: text.replace(/\*\*/g, ""), em: (text.match(/\*\*(.+?)\*\*/) || [])[1] };
}
// Above a reply: what its model was sent (a cloud one: masked), and why it went where it did.
function chatAbove(entry) {
  return [entry.sent !== undefined ? h("details", { class: "sent" }, h("summary", {}, `What ${entry.by} was sent`), h("div", {}, entry.sent)) : null,
    entry.notes?.length ? h("div", { class: "tt-notes" }, entry.notes.map(n => h("span", { class: "pill warn" }, n))) : null];
}
// Under it: who answered, and after the model on this Mac, the offer to ask Claude with the values masked.
function chatMeta(entry, box) {
  const by = entry.by ? h("div", { class: "tt-notes" }, h("span", { class: "pill " + (entry.local ? "mine" : "cloud") }, entry.by)) : null;
  // cite.js: the document and page taxtrace traced, with a button to open it; with none and no model, the reply says why
  const cited = entry.cite?.fields?.length || entry.by !== "taxtrace (no model)" ? citeCard(entry.cite) : null;
  if (!(entry.offer && entry.local)) return [by, cited];
  return [by, cited, h("div", { class: "offer" },
    h("div", { class: "why" }, "The model on this Mac is much smaller than Claude: check its answer against the IRS instructions before acting on it."),
    h("button", { type: "button", title: `Claude gets: ${entry.offer}`, disabled: !!entry.offered,
      onclick: e => { entry.offered = true; e.currentTarget.disabled = true; box.ask(entry.question, { masked: true }); } },
    privacy === "amounts" ? "✦ Ask Claude, identifiers masked" : "✦ Ask Claude, amounts masked"), h("div", { class: "as" }, entry.offer))];
}
function chatEvent(ev, entry, box) {
  if (ev.note) (entry.notes ||= []).push(ev.note);
  if (ev.offer) entry.offer = ev.offer;
  if (ev.cite) entry.cite = ev.cite;
  if (ev.answering) {
    const a = ev.answering;
    Object.assign(entry, { local: a.local, by: a.label }, a.sent !== undefined ? { sent: a.sent } : {});
    entry.stats = { ...entry.stats, model: a.model };
    box.setWhere(`Answering: ${a.label}`);
  }
}
if (!VIEW_ONLY) ChatDock.dock({  // a view-only page has no chat
  names: { mascot: "Tuck", plain: "taxtrace" }, storageKey: "taxtrace-chat-",
  face: (mood, size) => Object.assign(h("span", { class: "tk", style: `width:${Math.round(size * .86)}px` }),
    { innerHTML: tuckSvg(CHAT_MOODS[mood] || "hello", true) }),
  greetArt: () => tuck("hello", 104),
  hello: () => {
    if (chatSub) chatSub.textContent = CHAT_SUB;
    return { intro: [h("b", {}, "Ask about your return"), h("br"), h("span", { class: "tk-only" }, "Hi, I'm Tuck, the squirrel for your paperwork. "),
      "Tax rules, forms, what a document is for, and which document and page a figure comes from."], suggestions: SUGGESTED };
  },
  where: el => { chatSub = el; el.textContent = CHAT_SUB; },
  titleTip: () => "Ask about your return: tax rules, forms, what a document is for, where a figure comes from",
  tip: chatTip, onEvent: chatEvent, above: chatAbove, meta: chatMeta,
  placeholder: "Ask a question…",
  footer: "It reads the document list, the entry sheet's labels and pages, and what you type. It can't open files or file anything.",
  request: ({ messages, extra, signal }) => fetch("/api/chat", { method: "POST", signal,
    headers: { "X-Taxtrace-Token": TOKEN, "Content-Type": "application/json" }, body: chatBody(messages, extra) }),
});

// which privacy mode the server runs in: "masked" (the default) or "amounts" (money kept, identifiers masked)
let privacy = "masked";
function showPrivacy(mode) {
  privacy = mode === "amounts" ? "amounts" : "masked";
  const amounts = privacy === "amounts";
  $("shield-text").textContent = amounts ? "Amounts mode: cloud models see amounts, never IDs or names" : "Cloud models see masked text only";
  $("shield").title = amounts
    ? "Amounts mode is on: Claude and agy see your amounts, rates and ordinary dates; SSNs, EINs, account numbers, birth dates and names become # and *. A question with an identifier in it is answered on this Mac."
    : "Before a question goes to Claude or agy, its amounts become # and names become *. A question with your values in it is answered on this Mac.";
  $("how-masked").hidden = amounts;
  $("how-amounts").hidden = !amounts;
}
