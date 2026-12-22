// -- where a chat answer's figure comes from (cite.py): the field, its document and page, and a button that opens that page.
// The server traced it from the entry sheet; nothing here goes to a model. A PDF opens in a new tab at its page
// (the browser's own viewer, #page=N), a picture as it is; the document comes from /api/document with the page's token.
const CITE_TYPES = { pdf: "application/pdf", png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg" };
async function openCited(path, page, button) {
  const tab = window.open("", "_blank");  // opened on the click itself, or the browser blocks it after the fetch
  button.disabled = true;
  try {
    const r = await fetch(`/api/document?path=${encodeURIComponent(path)}`, { headers: { "X-Taxtrace-Token": TOKEN } });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || r.statusText);
    const type = CITE_TYPES[path.split(".").pop().toLowerCase()];
    if (!type) throw new Error("only a PDF or a picture opens here");
    const url = URL.createObjectURL(new Blob([await r.arrayBuffer()], { type }));  // its type set here, never sniffed
    if (tab) tab.location = url + (type === "application/pdf" && page ? `#page=${page}` : "");
    setTimeout(() => URL.revokeObjectURL(url), 60000);
    button.closest(".cite").querySelector(".cite-err").textContent = "";
  } catch (e) {
    tab?.close();
    button.closest(".cite").querySelector(".cite-err").textContent = `Couldn't open it: ${e.message}`;
  } finally { button.disabled = false; }
}
// Under a reply: the traced fields, each with its open button; or, when nothing matched, why no page is named.
function citeCard(cite) {
  if (!cite) return null;
  if (!cite.fields?.length) return h("div", { class: "cite none" }, h("span", { class: "cite-ico", "aria-hidden": "true" }, "🔎"),
    h("div", {}, h("b", {}, "No page to point to"), h("div", { class: "cite-why" }, cite.why)));
  return h("div", { class: "cite" }, h("div", { class: "cite-head" }, h("span", { class: "cite-ico", "aria-hidden": "true" }, "📍"),
    h("b", {}, "Where it comes from"), cite.year ? h("span", { class: "cite-year" }, cite.year) : null),
    h("ul", {}, cite.fields.map(f => h("li", {}, h("span", { class: "cite-text" }, f.text),
      f.opens ? h("button", { type: "button", class: "cite-open", title: `Open ${f.doc}${f.page ? ` at page ${f.page}` : ""}`,
        onclick: e => openCited(f.path, f.page, e.currentTarget) }, "📄 ", f.page ? `Open page ${f.page}` : "Open it")
        : h("span", { class: "cite-off" }, f.path ? "Open it from its folder" : "Not found in the workspace")))),
    h("div", { class: "cite-err", role: "status" }));
}
