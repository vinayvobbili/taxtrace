"""The videos' stories: each scene's narration and what the mouse does while it is said, and the tour itself.

Short, plain sentences a first-time viewer follows: every short word is said in full or explained the first time
(an "online model like Claude"), and nothing is named that the video has not shown. Every scene is filmed in the
real `taxtrace ui` on the made-up household (demo.py): the Overview (status, to-do list, moves), the Import screen
(files chosen with the file picker), the Entry sheet, the Budget on its demo data, and the chat with its "what was
sent" panel. Nothing is filmed that the page cannot show: no terminal, no command output. A control is ringed in
teal just before it is pressed, so the viewer sees what is about to change. A scene that needs the page in a state
(files already chosen, say) sets it up before `rec.begin()`, so its clip opens on that state.
"""

from __future__ import annotations

from cards import WAYS
from common import Demo, Scene, Video

ASK_CLOUD = "I live in Boulder and my employer is Initech. Which form shows my wages for 2026?"
ASK_LOCAL = "My wages were 120,000 dollars. Is box 1 right?"
PICKED = 4  # the files the picker is given (demo.INCOMING)


# -- finding things on the page, and showing what is about to be pressed -----------------------------------------------

def folder(rec, name: str):
    return rec.page.locator(".folder", has_text=name).first


def result(rec, status: str):
    """The Import screen's card for the first file with that status (recognised, skipped...)."""
    return rec.page.locator(f"#import-results .res[data-status={status}]").first


def section(rec, title: str):
    return rec.page.locator("#entry-sections .sec", has_text=title).first


RING = """(el) => { el.style.transition = 'box-shadow .3s, outline-color .3s'; el.style.outline = '4px solid #14b8a6';
  el.style.outlineOffset = '4px'; el.style.borderRadius = el.style.borderRadius || '12px';
  el.style.boxShadow = '0 0 0 12px rgba(20,184,166,.22), 0 0 30px 8px rgba(20,184,166,.5)'; }"""
UNRING = "(el) => { el.style.outline = ''; el.style.boxShadow = ''; }"


def press(rec, target, after: float = 0.9, hold: float = 0.8) -> None:
    """Ring a control in teal, glide onto it, stay a moment, then press it: the viewer sees what is about to change
    before the screen does. The ring goes once it is pressed."""
    loc = rec.page.locator(target).first if isinstance(target, str) else target
    loc.evaluate(RING)
    rec.point_at(loc)
    rec.hold(hold)
    rec.click(loc, after=0.1)
    loc.evaluate(UNRING)
    rec.hold(after)


def hide_fab(rec) -> None:
    """The chat button floats over the page's bottom-right corner: out of the way where the scene isn't about it."""
    rec.page.evaluate("document.querySelector('.cd-fab').style.visibility = 'hidden'")


def go(rec, view: str, *, quietly: bool = False) -> None:
    """Open a screen: ring and click its tab, or (before the clip begins) just go there."""
    hide_fab(rec)
    if view == "entry":  # its sticky table headers count as sliced when the next section starts at the frame's edge
        rec.page.add_style_tag(content="#view-entry th { position: static !important; }")
    if quietly:
        rec.page.evaluate("view => { location.hash = view === 'home' ? '' : view; }", view)
        rec.page.wait_for_timeout(300)
    else:
        press(rec, f"#tab-{view}")


# -- the Import screen ------------------------------------------------------------------------------------------------

def choose_files(rec, d: Demo, *, quietly: bool = False) -> None:
    """Pick the preparer's files in the file dialog (the dialog itself is the browser's; its answer is set here), and
    wait until the page has said what it makes of each."""
    files = [str(p) for p in d.run.incoming]
    if quietly:
        rec.page.set_input_files("#pick-files", files)
    else:
        with rec.page.expect_file_chooser() as chooser:
            press(rec, "#choose-files", after=0.3, hold=0.6)
        chooser.value.set_files(files)
    rec.page.wait_for_function(
        f"document.querySelectorAll('#import-results .res').length >= {PICKED}"
        " && !document.querySelector('#import-results .spin')", timeout=20000)
    rec.hold(0.5)


def import_pick(rec, d: Demo) -> None:
    """From the Overview to the Import tab, choose the files: the page reads what each one is."""
    rec.hold(0.8)
    go(rec, "import")
    choose_files(rec, d)
    rec.scroll_to("#import-stats")
    rec.point_at("#import-stats .stat.lead")
    rec.hold(0.8)


def import_recognised(rec, d: Demo) -> None:
    """The files are chosen: what the page says of each, and what it skips."""
    go(rec, "import", quietly=True)
    choose_files(rec, d, quietly=True)
    rec.scroll_to("#import-stats")
    rec.begin()
    rec.hold(0.6)
    for status in ("recognised", "skipped"):
        rec.point_at(result(rec, status).locator("dl, .note").first)
        rec.hold(0.9)
    rec.point_at(rec.page.locator("#import-results .res", has_text="Return").first.locator("dd").nth(2))
    rec.hold(0.9)
    rec.point_at(rec.page.locator("#import-results .res", has_text="Passport").first.locator(".note"))
    rec.hold(0.8)


def file_them(rec, d: Demo) -> None:
    """Press the button, wait for Filed, then see the documents by folder on the Overview."""
    go(rec, "import", quietly=True)
    choose_files(rec, d, quietly=True)
    rec.scroll_to("#import-stats")
    rec.begin()
    rec.hold(0.4)
    press(rec, "#import-go", after=0.3)
    rec.page.wait_for_function("document.getElementById('import-go').textContent === 'Filed'", timeout=20000)
    rec.hold(0.6)
    go(rec, "home")
    hide_fab(rec)
    rec.scroll_to("#folders")
    rec.hold(0.5)
    rec.point_at(folder(rec, "2026"))
    rec.hold(0.5)
    rec.point_at(folder(rec, "2026").locator(".form").first)
    rec.hold(0.8)


# -- the Entry sheet --------------------------------------------------------------------------------------------------

def entry_open(rec, d: Demo) -> None:
    """From the Overview to the Entry sheet: the counts at its top."""
    rec.hold(0.8)
    go(rec, "entry")
    rec.page.wait_for_selector("#entry-sections .sec")
    rec.hold(0.6)
    for stat in ("lead", "s-est", "s-miss"):
        rec.point_at(f"#entry-stats .stat.{stat}")
        rec.hold(0.9)


def entry_sources(rec, d: Demo) -> None:
    """A section's rows: the value, its status, and the document and page it was read from."""
    go(rec, "entry", quietly=True)
    rec.page.wait_for_selector("#entry-sections .sec")
    rec.begin()
    rec.hold(0.6)
    wages = section(rec, "W-2")
    rec.scroll_to(wages)
    rec.point_at(wages.locator("tbody tr").first.locator(".val"))
    rec.hold(0.8)
    rec.point_at(wages.locator("tbody tr").first.locator(".src"))
    rec.hold(1.0)
    rec.point_at(wages.locator("tbody tr").nth(1).locator(".src"))
    rec.hold(0.8)


def entry_tour(rec, d: Demo) -> None:
    """The tour's Entry sheet: from the Overview, a value and its source, then only what needs the person."""
    rec.hold(0.4)
    go(rec, "entry")
    rec.page.wait_for_selector("#entry-sections .sec")
    wages = section(rec, "W-2")
    rec.scroll_to(wages)
    rec.point_at(wages.locator("tbody tr").first.locator(".val"))
    rec.hold(0.8)
    rec.point_at(wages.locator("tbody tr").first.locator(".src"))
    rec.hold(1.2)
    rec.scroll_to("#entry-filter")
    press(rec, "#entry-filter button[data-f=attention]", after=0.6)
    rec.point_at("#entry-sections .sec .cnt.missing")
    rec.hold(1.0)


def entry_attention(rec, d: Demo) -> None:
    """Only the rows that need the person, and the link from a section to the to-do items about it."""
    go(rec, "entry", quietly=True)
    rec.page.wait_for_selector("#entry-sections .sec")
    rec.begin()
    rec.hold(0.6)
    press(rec, "#entry-filter button[data-f=attention]", after=0.6)
    rec.point_at("#entry-sections .sec .cnt.missing")
    rec.hold(0.8)
    press(rec, rec.page.locator("#entry-sections .sec-foot a.todolink[href^='#todo-']").first, after=1.4)
    rec.hold(0.6)


def entry_coming(rec, d: Demo) -> None:
    """What is still to come, and what the sheet leaves for the person to type."""
    go(rec, "entry", quietly=True)
    rec.page.wait_for_selector("#entry-sections .sec")
    rec.begin()
    rec.hold(0.6)
    rec.scroll_to("#entry-extra")
    rec.point_at("#entry-extra .card h3")
    rec.hold(0.8)
    rec.point_at("#entry-coming li")
    rec.hold(1.0)
    rec.point_at("#entry-how")
    rec.hold(1.0)


# -- the Overview -----------------------------------------------------------------------------------------------------

def overview(rec, d: Demo) -> None:
    """The top of the page: what the workspace holds, the to-do list, the year's moves."""
    hide_fab(rec)
    rec.hold(0.6)
    for tile in (1, 2):
        rec.point_at(f"#hero .stat:nth-child({tile})")
        rec.hold(0.7)
    rec.scroll_to("#todo")
    rec.point_at("#todo .tcard")
    rec.hold(1.0)
    rec.scroll_to("#plan")
    rec.point_at("#plan .stat.lead")
    rec.hold(0.6)
    rec.point_at("#plan-moves .tcard .tag.save")
    rec.hold(0.8)
    rec.point_at("#plan-moves .tcard:nth-child(2) .tag.save")
    rec.hold(0.8)


def status(rec, d: Demo) -> None:
    """The workspace's counts, tile by tile."""
    hide_fab(rec)
    rec.hold(0.8)
    for tile in range(1, 5):
        rec.point_at(f"#hero .stat:nth-child({tile})")
        rec.hold(0.9)


def todo_list(rec, d: Demo) -> None:
    """The to-do list: its counts by due date, a card's details, and one ticked off (Tuck cheers)."""
    hide_fab(rec)
    rec.scroll_to("#todo")
    rec.hold(0.5)
    rec.point_at("#todo-stats .stat >> nth=0")
    rec.hold(0.7)
    rec.point_at("#todo .tcard .tag.due")
    rec.hold(0.8)
    press(rec, "#todo .g-today .tcard .chk", after=1.4)
    rec.hold(0.6)


def moves(rec, d: Demo) -> None:
    """The year's moves: what could still come off the tax, then each move with its saving and its deadline."""
    hide_fab(rec)
    rec.scroll_to("#plan")
    rec.hold(0.5)
    rec.point_at("#plan-moves .tcard .tag.save")
    rec.hold(0.8)
    rec.point_at("#plan-moves .tcard .action")
    rec.hold(1.0)
    rec.point_at("#plan-moves .tcard:nth-child(2) .tag.save")
    rec.hold(0.8)
    rec.point_at("#plan-stats .stat.lead")
    rec.hold(1.0)


# -- the Budget -------------------------------------------------------------------------------------------------------

def budget(rec, d: Demo) -> None:
    """The Budget tab, switched to its demo household: the totals, and where the money went."""
    rec.hold(0.4)
    go(rec, "budget")
    press(rec, "#budget-demo", after=1.0)
    rec.page.wait_for_selector("#budget-stats .stat.t-left")
    rec.point_at("#budget-stats .stat.t-left")
    rec.hold(1.0)
    rec.scroll_to("#budget-body .card.mix")
    rec.point_at("#budget-body .card.mix .mixbar")
    rec.hold(1.2)


# -- Insights ---------------------------------------------------------------------------------------------------------

def insights(rec, d: Demo) -> None:
    """The Insights tab: the filed years at its top, then the charts."""
    rec.hold(0.4)
    go(rec, "insights")
    rec.page.wait_for_selector("#insights-cards .ix-card")
    rec.point_at("#insights-strip")
    rec.hold(0.8)
    rec.scroll_to("#insights-cards .ix-card >> nth=0")
    rec.hold(1.4)
    rec.scroll_to("#insights-cards .ix-card >> nth=2")
    rec.hold(1.4)


# -- the chat ---------------------------------------------------------------------------------------------------------

def wait_for_answer(rec) -> None:
    """The chat has finished writing its reply (the button is Send again, not Stop)."""
    rec.page.wait_for_function("!document.querySelector('.cd-stop')", timeout=20000)
    rec.hold(0.8)


CHAT_INPUT, CHAT_SEND = ".cd-pop textarea", ".cd-pop .cd-send"


def ask(rec, question: str) -> None:
    rec.click(CHAT_INPUT, after=0.3)
    rec.type(CHAT_INPUT, question, delay=0.03, after=0.5)
    rec.click(CHAT_SEND, after=0.4)
    wait_for_answer(rec)


def open_chat(rec) -> None:
    """Click Tuck, the chat button in the corner."""
    press(rec, ".cd-fab", after=0.9, hold=0.7)


def show_sent(rec) -> None:
    press(rec, "details.sent summary", after=1.4, hold=0.5)


CLOUD_ORDER = "#set-row-chat-order button[data-v=cloud]"  # "Claude, then agy, then this Mac"


def cloud_on(rec) -> None:
    """Before a clip begins: turn the cloud order on in the Settings tab, and come back to the Overview. The default
    answers on this computer only, so a scene that shows an online model has to turn one on first."""
    go(rec, "settings", quietly=True)
    button = rec.page.locator(CLOUD_ORDER)
    button.click()
    rec.page.wait_for_selector(f"{CLOUD_ORDER}.on")
    go(rec, "home", quietly=True)
    rec.page.evaluate("document.querySelector('.cd-fab').style.visibility = ''")
    rec.page.wait_for_timeout(400)


def chat_default(rec, d: Demo) -> None:
    """As installed: ask about a form, and the model on this computer answers."""
    open_chat(rec)
    ask(rec, ASK_CLOUD)


def chat_settings(rec, d: Demo) -> None:
    """Where an online model is turned on: the Settings tab's order, this Mac only until it is pressed."""
    go(rec, "settings")
    rec.page.wait_for_selector(CLOUD_ORDER)
    rec.scroll_to("#set-chat")
    rec.point_at("#set-row-chat-order button[data-v=local]")
    rec.hold(1.4)
    press(rec, CLOUD_ORDER, after=0.8, hold=1.0)
    rec.point_at("#set-row-privacy")
    rec.hold(1.0)


def chat_cloud(rec, d: Demo) -> None:
    """With the cloud order on, a question with nothing private in it: Claude answers, and the page shows what it
    was sent."""
    cloud_on(rec)
    rec.begin()
    open_chat(rec)
    ask(rec, ASK_CLOUD)
    show_sent(rec)


def chat_local(rec, d: Demo) -> None:
    """A question with an amount in it: the model on this computer answers, and the page says why."""
    open_chat(rec)
    if rec.page.locator(".cd-pop [aria-label='Start over']").first.is_visible():  # an earlier scene's question
        rec.click(".cd-pop [aria-label='Start over']", after=0.6)
    ask(rec, ASK_LOCAL)
    rec.point_at(".pill.warn")
    rec.hold(1.0)
    rec.point_at(".offer button")
    rec.hold(0.8)


def chat_local_asked(rec, d: Demo) -> None:
    """The tour's version: the chat already open with the question typed (the scene before showed how), so the clip
    starts at Send and the answer lands while its line is said."""
    cloud_on(rec)
    rec.page.click(".cd-fab")
    rec.page.fill(CHAT_INPUT, ASK_LOCAL)
    rec.page.wait_for_timeout(400)
    rec.begin()
    rec.hold(0.5)
    press(rec, CHAT_SEND, after=0.3, hold=0.5)
    wait_for_answer(rec)
    rec.point_at(".pill.warn")
    rec.hold(1.0)


def chat_masked_offer(rec, d: Demo) -> None:
    """The offer: ask Claude too, with the amount masked, and look at what it was sent."""
    cloud_on(rec)
    rec.begin()
    chat_local(rec, d)
    press(rec, ".offer button", after=0.4, hold=0.4)
    wait_for_answer(rec)
    show_sent(rec)


# -- the tour ---------------------------------------------------------------------------------------------------------

DEMO = Video(
    name="taxtrace-demo",
    subtitle="From a folder of documents to an entry sheet, on your own computer.",
    problem_art=[("pdf_folder", "PDF folder"), ("page_hunt", "Page hunt"), ("cloud_chat", "Cloud chat")],
    problem_say=("Your tax software asks for numbers that live in your documents. Often that means a folder of PDFs, "
                 "a hunt through the pages for each figure, and a chatbot you'd rather not show it all to."),
    problem_cues=("folder of PDFs", "hunt through", "a chatbot"),
    scenes=[
        Scene("This is taxtrace, open in your browser, on your own computer. At the top, what your workspace holds. "
              "Then your to-do list, and the year's tax-saving moves, ranked by the dollars each one saves.",
              overview, name="overview"),
        Scene("When new tax documents arrive, open the Import tab and choose the files. taxtrace shows what it makes "
              "of each one: the form, the tax year and whose it is. A passport, or a copy you already have, is "
              "skipped.", import_pick, name="import"),
        Scene("One button files the rest. The Overview then lists your documents by folder, one for each tax year, "
              "each tagged with the form it holds. None of them leaves your computer.", file_them, name="filed"),
        Scene("Then the entry sheet: everything your tax software will ask, in the order it asks. Each value names "
              "the document and page it came from. Choose Estimates and missing, and only the rows that need you "
              "are left.", entry_tour, name="entry"),
        Scene("For questions about tax rules and forms, click Tuck to open the chat. A model on your own computer "
              "answers, so your question goes nowhere.", chat_default, name="chat"),
        Scene("If you want an online model too, turn it on in Settings. The order is then Claude, Google's "
              "Antigravity, and your computer.", chat_settings, name="settings"),
        Scene("Now names and towns become stars before a question goes to Claude, and the page shows exactly what "
              "was sent.", chat_cloud, name="masked"),
        Scene("A question with an amount in it still stays on your computer, and the page says why.",
              chat_local_asked, name="chat-local"),
        Scene("The Budget tab sets each spending line against what your bank and card exports say was spent. Here it "
              "is with its demo data, a made-up household.", budget, name="budget"),
        Scene("And the Insights tab charts the returns you have filed: where the money went, and how each year "
              "compares.", insights, name="insights"),
    ],
    max_seconds=180.0,
    closing=("Every number, traced to its page.", "Next: Import your documents", WAYS),
    closing_say=("To get taxtrace, ask Claude Code to install it for you, or follow the install guide on its GitHub "
                 "page. Next, a closer look at importing your documents."),
)

TOUR = {DEMO.name: DEMO}
