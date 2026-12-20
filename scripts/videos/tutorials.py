"""The four tutorials, about a minute each, every scene filmed in the page. Narration is short and plain; a scene's clip
is held as long as its voice, so every line is said over the screen it describes. Each opens on its own small problem,
turns to taxtrace once, and ends on a card naming the next step.

Dropped from the first set, because the page has no screen for them: the document's layout (outline and redact), the
form readings box by box and the MCP tools. What those showed that the page can show lives on in the steps below:
each entry-sheet value names its document and page, and the chat's "what was sent" panel shows the masking."""

from __future__ import annotations

from common import Scene, Video
from stories import (
    chat_cloud,
    chat_default,
    chat_masked_offer,
    chat_settings,
    entry_attention,
    entry_coming,
    entry_open,
    entry_sources,
    file_them,
    import_pick,
    import_recognised,
    moves,
    status,
    todo_list,
)

IMPORT = Video(
    name="taxtrace-01-import",
    subtitle="Step 1: import your documents",
    problem_art=[("odd_names", "Odd names"), ("passport", "A passport"), ("twice", "Twice over")],
    problem_say=("Your preparer sends the year's documents through their website. They arrive with names that say "
                 "nothing, a passport in with them, and some of them twice."),
    problem_cues=("names that say", "a passport", "some of them twice"),
    scenes=[
        Scene("Open the Import tab and choose the files your preparer sent. They stay on your own computer. Nothing "
              "is filed yet: first, the page reads what each file is.", import_pick, name="pick"),
        Scene("For each file, taxtrace shows its form, its tax year and whose it is, and the folder it will go to. "
              "A return you already filed goes with your filed returns. A passport is skipped, and so is a copy "
              "you already have.", import_recognised, name="recognised"),
        Scene("Press the button, and the rest are filed. Back on the Overview, they sit in their year's folder, "
              "each tagged with the form it holds.", file_them, name="filed"),
    ],
    max_seconds=100.0,
    closing=("Your documents, filed by year and form.", "Next: The entry sheet"),
    closing_say="Next, the entry sheet.",
)

ENTRY = Video(
    name="taxtrace-02-entry-sheet",
    subtitle="Step 2: the entry sheet, and where each value came from",
    problem_art=[("interview", "Question 14"), ("paper_hunt", "Paper hunt")],
    problem_say=("Your tax software walks you through its questions one at a time. For each one, you hunt through "
                 "your papers for the figure it wants."),  # opening on "Tax software", the voice says "Tac"
    problem_cues=("its questions", "you hunt"),
    scenes=[
        Scene("Open the Entry sheet tab. It lists everything your tax software will ask, in its order. At the top: "
              "how many values are ready to type, how many are estimates that can still change, and how many are "
              "still missing.", entry_open, name="top"),
        Scene("Each section is a form. Every value sits beside the document and page it was read from, so you can "
              "check it against the page before you type it in.", entry_sources, name="sources"),
        Scene("Choose Estimates and missing to see only what needs you. A section's link opens the to-do items "
              "about it on the Overview, so each gap has a next step.", entry_attention, name="attention"),
        Scene("Below the sections: the forms still to come, and the questions still open. Names, Social Security "
              "numbers and bank account numbers are left for you to type yourself.", entry_coming, name="coming"),
    ],
    max_seconds=100.0,
    closing=("Type each value with its page beside it.", "Next: To-do list and moves"),
    closing_say="Next, the to-do list and the year's moves.",
)

PLAN = Video(
    name="taxtrace-03-todo-and-moves",
    subtitle="Step 3: the to-do list and the year's moves",
    problem_art=[("due_dates", "Due dates"), ("loose_notes", "Loose notes"), ("missed_saving", "Missed saving")],
    problem_say=("Taxes come with dates all through the year. They live in your head, your to-dos are spread over "
                 "sticky notes, and a saving you could still make is easy to miss."),
    problem_cues=("dates all through", "sticky notes", "a saving"),
    scenes=[
        Scene("The Overview is where taxtrace opens. At the top: how many documents your workspace holds, which tax "
              "years, how many returns you have filed, and how many chat models are ready.", status, name="status"),
        Scene("Below, your to-do list, grouped by when each item is due. It is a plain file in your workspace, and "
              "ticking an item here marks it done in that file.", todo_list, name="todo"),
        Scene("Then the year's moves, ranked by what each one saves. Each says what to do, how much, and by when. "
              "The first tile adds up what could still come off your tax.", moves, name="moves"),
    ],
    max_seconds=100.0,
    closing=("Tick one off today.", "Next: Ask the chat"),
    closing_say="Tick one off today. Next, ask the chat.",
)

CHAT = Video(
    name="taxtrace-04-ask-the-chat",
    subtitle="Step 4: ask the chat, and see what it was sent",
    problem_art=[("tax_question", "Tax question"), ("private_doc", "Private papers"), ("cloud_chat", "Cloud chat")],
    problem_say=("Tax rules raise questions, and an AI chat is good at answering them. But your documents are full "
                 "of private details, and a chatbot online would see them all."),
    problem_cues=("raise questions", "private details", "a chatbot online"),
    scenes=[
        Scene("Click Tuck in the corner to open the chat, and ask about a rule or a form. A model on your own "
              "computer answers. Nothing you type leaves the machine.", chat_default, name="ask"),
        Scene("Who answers is set in Settings, and it starts as this computer only. You can turn on a cloud order: "
              "Claude first, then Google's Antigravity, then your computer. An online model is used only if you have "
              "set it up.", chat_settings, name="who"),
        Scene("With that on, ask again, and an online AI model called Claude answers. Above the answer is what "
              "Claude was sent: the town and the employer became stars.", chat_cloud, name="masked"),
        Scene("Ask something with an amount in it, and it still stays on your computer, and the page says why. Or "
              "ask Claude as well, with the amount masked, and see exactly what it gets.", chat_masked_offer,
              name="amount"),
    ],
    max_seconds=100.0,
    closing=("That's taxtrace. Start with your documents.", "Again: Import your documents"),
    closing_say="That's the tour. To begin, import your documents, as step one shows.",
)

TUTORIALS = {v.name: v for v in (IMPORT, ENTRY, PLAN, CHAT)}
