"""Screenshots of the chat window on the made-up household: its greeting, a cloud answer with what was sent, and a
question with an amount answered on this Mac with the offer to ask Claude masked.

    python scripts/videos/chat_shots.py OUT_DIR

Builds the demo workspace (demo.py) in a temporary folder, serves `taxtrace ui` on a free port with the pretend
models (common.pretend_models), and writes, light and dark, at 1440 wide:

  chat-button-rest-THEME.png, chat-button-hover-THEME.png   the floating button, resting and rolled out
  chat-greeting-THEME.png   the window just opened
  chat-cloud-THEME.png      a question Claude answered, its "What Claude was sent" open
  chat-local-THEME.png      a question with an amount: the note, the local answer and the offer

It finds the window by its old markup (#fab, #input) or chatdock's (.cd-fab), so the same command shoots a page from
before the chat window was shared and after. Nothing reads ~/TaxData or calls a model. Needs playwright's Chromium.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402
from stories import ASK_CLOUD, ASK_LOCAL  # noqa: E402

FAB, INPUT, SEND = ".cd-fab, #fab", ".cd-pop textarea, #input", ".cd-pop .cd-send, #send"
START_OVER = ".cd-pop [aria-label='Start over'], #clear"
# the reply is written: the send button is no longer Stop, and a reply is on the page
ANSWERED = ("!document.querySelector('.cd-stop') && document.getElementById('send')?.textContent !== 'Stop'"
            " && !!document.querySelector('.cd-msg.cd-bot:not(.cd-waiting), .msg.bot:not(:has(.typing))')")


def ask(page, question: str) -> None:
    page.fill(INPUT, question)
    page.click(SEND)
    page.wait_for_function(ANSWERED, timeout=30_000)
    page.wait_for_timeout(900)  # the reply's rise-in and the mascot's cheer have played


def shoot(out: Path) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    wrote: list[Path] = []

    def save(page, name: str) -> None:
        path = out / name
        page.screenshot(path=str(path))
        wrote.append(path)

    with common.demo_running() as run:
        for scheme in ("light", "dark"):
            context = run.browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2,
                                              color_scheme=scheme)
            page = context.new_page()
            page.goto(run.url)
            page.wait_for_selector("#tab-entry")
            corner = {"x": 1080, "y": 780, "width": 360, "height": 120}
            page.wait_for_timeout(900)
            for state in ("rest", "hover"):
                if state == "hover":
                    page.hover(FAB)
                    page.wait_for_timeout(1100)  # the label has rolled out
                path = out / f"chat-button-{state}-{scheme}.png"
                page.screenshot(path=str(path), clip=corner)
                wrote.append(path)
            page.click(FAB)
            page.wait_for_timeout(700)  # the window's pop-in has played
            save(page, f"chat-greeting-{scheme}.png")
            ask(page, ASK_CLOUD)
            page.click("details.sent summary")
            page.wait_for_timeout(300)
            save(page, f"chat-cloud-{scheme}.png")
            page.click(START_OVER)
            ask(page, ASK_LOCAL)
            save(page, f"chat-local-{scheme}.png")
            context.close()
    return wrote


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] in ("-h", "--help"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    for path in shoot(Path(argv[0])):
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
