// -- Settings: loading and saving. Each visit asks the server what it holds now (GET /api/settings: it looks at no model and
// no Keychain item); a change to the chat's models or what they are shown is saved with POST /api/settings, and the
// running page uses it at once. The cards are in settings-cards.js.
async function saveSetting(change) {
  const s = await api("/api/settings", change);
  showPrivacy(s.privacy);  // the shield in the top bar and the Overview's explanation follow the new mode
  toast(h("span", {}, "Saved in your workspace's settings.json"), { tone: "win", ms: 3000 });
  return s;
}
async function loadSettings() {
  const grid = $("settings-cards");
  if (!grid.childElementCount) grid.replaceChildren(...skelCards(4));
  try {
    const s = await api("/api/settings");
    grid.replaceChildren(lookCard(), chatCard(s), budgetCard(), workspaceCard(s), rulesCard(), welcomeCard(s), aboutCard(s));
    $("settings-where").textContent = "How the page looks, who answers the chat and what it is shown, and where everything is kept.";
  } catch (e) {
    grid.replaceChildren();
    $("settings-where").textContent = `Couldn't load the settings: ${e.message}`;
  }
}
