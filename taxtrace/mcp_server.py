"""MCP server exposing taxtrace to an AI assistant: the workspace, its documents and its to-do list, masked.

Every tool is read-only and returns masked text only (see review.py): digits are #, words that could identify
someone are *s. A client that is a cloud model never sees an amount, name, ID or account number, and taxtrace's own
reading of the documents runs on this computer.
"""

from __future__ import annotations

from typing import Annotated, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from . import __version__, review, workspace

server = MCPServer(
    "taxtrace",
    instructions=(
        "Reads a person's tax workspace (their own documents, folder by folder, kept on their computer) and gives "
        "back only MASKED text: # stands for a digit and a run of * for a word that could identify someone (a name, "
        "a street, a town). No tool returns an amount, name, ID or account number; never guess what was masked, and "
        "tell the person to open the page (taxtrace ui) or ask the local model for the real values. "
        "get_status counts the tax years, folders and documents, and how many were read; list_documents names "
        "each document (masked) with an id; get_document_outline lists a document's pages by masked heading, which "
        "forms it holds; get_form_checks says which Form 1042-S, 1098, 1098-T, 1099-DIV, 1099-INT and K-1 readings "
        "passed their checks (every value traced to its page) and which failed or raised a question; "
        "get_todo lists the person's "
        "money and tax to-dos by due date (the dates are real, the wording masked); get_moves lists the year's "
        "tax-saving moves in rank order with their deadlines (amounts and savings masked); "
        "get_jobchange compares the year with a change of job against the year without one, and get_sales "
        "summarizes the year's stock sales and wash-sale windows (dates real, amounts masked); get_handoff maps a "
        "nonresident student's W-2, 1042-S and 1099-INT to Form 1040-NR lines, with the mistakes to watch for. "
        "taxtrace never files anything and these tools change nothing."
    ),
    version=__version__,
    website_url="https://github.com/vinayvobbili/taxtrace",
)

READ = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)

Form = Literal["1042-S", "1098", "1098-T", "1099", "k1"]
Only = Literal["all", "read", "unread"]

DocId = Annotated[int, Field(ge=1, description=(
    "The document's id from list_documents (its place in the workspace, from 1). Ids change when documents are "
    "added or removed, so list again after an import."))]


def _call(fn, *args, **kwargs):
    """Run a review function; a ToolError, so the model reads what to fix instead of a bare failure."""
    try:
        return fn(*args, **kwargs)
    except review.ReviewError as e:
        raise ToolError(str(e)) from None
    except workspace.InsideGitRepo:  # its message holds the workspace's path, which names the person
        raise ToolError("the workspace is inside a git repository, so taxtrace won't read it: move it out, or point "
                        "TAXTRACE_HOME somewhere else") from None


@server.tool(annotations=READ)
def get_status() -> dict:
    """What the person's workspace holds, as counts: tax years (folders named for one), each folder's number of
    documents, how many documents taxtrace has read, how many files it saved per kind of reading, and whether a
    to-do list exists. Names are masked. Start here; for the documents themselves use list_documents, for the
    to-dos use get_todo."""
    return _call(review.status)


@server.tool(annotations=READ)
def list_documents(
    only: Annotated[Only, Field(description=(
        "all (default), read (taxtrace has saved something from it) or unread (nothing saved yet: the ones still "
        "to read)."))] = "all",
) -> dict:
    """The workspace's documents, each with an id, its folder and file name (masked), its kind (pdf, csv, ...) and
    whether it was read. Nothing is opened, so no password is asked for. The id is what get_document_outline and
    get_form_checks take. For counts only use get_status."""
    rows = [r for r in _call(review.listing) if only == "all" or r["read"] == (only == "read")]
    return {"count": len(rows), "documents": rows}


@server.tool(annotations=READ)
def get_document_outline(
    id: DocId,
    start: Annotated[int, Field(ge=1, description="The first page to list (default 1).")] = 1,
    limit: Annotated[int, Field(ge=1, le=review.MAX_PAGES, description=(
        "How many pages to list from start (default 40, at most 200)."))] = 40,
    lines: Annotated[int, Field(ge=1, le=5, description=(
        "How many of each page's first lines to show, masked (default 2: on a tax form they name the form)."))] = 2,
) -> dict:
    """A document's pages, each with its first lines masked: which forms and worksheets it holds, and in what
    order. A password-protected document is reported as locked, not opened (taxtrace's own commands read it with
    a password from the Keychain). To see how the forms in it checked out use get_form_checks; to find the id,
    list_documents."""
    return _call(review.outline, id, start, limit, lines)


@server.tool(annotations=READ)
def get_form_checks(
    form: Annotated[Form, Field(description=(
        "Which form to read: 1042-S (a nonresident's foreign-person income), 1098 (mortgage interest), "
        "1098-T (a school's tuition statement), "
        "1099 (the 1099-DIVs and 1099-INTs on a broker's statement) or k1 (the federal Schedule K-1 face)."))],
    id: Annotated[int | None, Field(ge=1, description=(
        "Only this document (its id from list_documents). Omit to read every PDF in the workspace, which "
        "can take a while."))] = None,
) -> dict:
    """Read the forms of one kind in the workspace's PDFs and report how their checks came out, never a value: per
    form its document id, page, tax year, how many checks passed of how many, the ones that failed and the
    questions it leaves the person (box names and masked quotes). Every value taxtrace reads is traced to its page
    and rejected if its text isn't there, so a failed check means a value to look at by hand. Locked documents
    are skipped and counted. For a document's other pages use get_document_outline."""
    return _call(review.checks, form, id)


@server.tool(annotations=READ)
def get_todo(
    days: Annotated[int | None, Field(ge=0, le=366, description=(
        "Only the overdue items and those due within this many days from today. Omit for every open item, "
        "soonest first, undated last."))] = None,
) -> dict:
    """The person's open money and tax to-dos from todo.md in their workspace, soonest first: section, due date,
    days left, group (overdue, today, week, later, undated), and the text, notes and sub-tasks masked (the dates
    are real; the wording is masked, so ask the person what an item says if it matters). Nothing is changed:
    the person ticks items on the taxtrace page. For the documents use list_documents."""
    return _call(review.todo_list, days)


@server.tool(annotations=READ)
def get_moves(
    year: Annotated[int | None, Field(ge=2000, le=2100, description=(
        "The tax year (default: the latest year `taxtrace moves` saved)."))] = None,
) -> dict:
    """Use to see which tax-saving actions matter most this year and by when. Returns the moves as `taxtrace moves`
    ranked them (most dollars first): each one's name, what to do, its deadline (real), whether it's done, and its
    amount and saving masked, so the order and the dates are what you can read. Also the items left for the return
    and the questions the plan still has. Read-only: nothing is worked out or changed here, and no amount is ever
    returned; if no plan is saved for the year the result says so, and the person runs `taxtrace moves` to
    create or refresh it. For the to-dos use get_todo; for stock-sale detail use get_sales."""
    return _call(review.moves_list, year)


@server.tool(annotations=READ)
def get_jobchange(
    year: Annotated[int | None, Field(ge=2000, le=2100, description=(
        "The tax year (default: the latest year `taxtrace jobchange` saved)."))] = None,
) -> dict:
    """Use when the person is changing jobs and wants the two scenarios side by side. Returns the year with a change
    of job against the year without one, as `taxtrace jobchange` saved it: the leave and start dates, the rollover
    deadline, how many paychecks are left, whether a 401(k) limit is passed and which quarters fall short of the
    safe harbor (all real), and per case (stay or leave) its wages, withholding, Social Security, 401(k), loan, tax
    and balance masked, plus the questions left. Read-only: nothing is worked out or changed here and no amount is
    returned; if no comparison is saved for the year the result says so, and the person runs `taxtrace jobchange`
    to create or refresh it. For the year's ranked actions use get_moves."""
    return _call(review.jobchange_list, year)


@server.tool(annotations=READ)
def get_sales(
    year: Annotated[int | None, Field(ge=2000, le=2100, description=(
        "The tax year (default: the latest year `taxtrace sales` saved)."))] = None,
) -> dict:
    """Use to check the year's stock sales and which wash-sale windows are still open. Returns the sales as
    `taxtrace sales` saved them: Schedule D and Form 8949 totals by box, the loss allowed and carried, and the room
    left for losses (all amounts masked), and the wash-sale windows with their real sale and end dates, whether
    each is still open and lost for good, and the purchases inside it (real dates, masked symbol and account).
    Also the questions left. Read-only: nothing is worked out or changed here and no amount, symbol or account is
    returned unmasked; if no sales are saved for the year the result says so, and the person runs `taxtrace sales`
    to create or refresh them. For the year's ranked actions use get_moves."""
    return _call(review.sales_list, year)


@server.tool(annotations=READ)
def get_handoff(
    year: Annotated[int | None, Field(ge=2000, le=2100, description=(
        "The tax year (default: the latest year with a W-2 or 1042-S read)."))] = None,
) -> dict:
    """Use for a nonresident student (F-1 or J-1) who files with Sprintax, GLACIER Tax Prep, a campus VITA site or
    TaxAct. Returns the hand-off sheet from the W-2s, 1042-Ss and 1099-INTs taxtrace has read: each item's Form 1040-NR
    line or Schedule OI entry, the form and box it came from and its document and page (values and names masked, never
    an amount), the treaty articles to check as pointers only, and the mistakes to watch for (a 1040 instead of a
    1040-NR, education credits, Social Security tax withheld, bank interest, a missing Form 8843, a state return).
    Read-only: taxtrace works out no tax, picks no treaty benefit and files nothing. For the entry sheet's other
    sections use get_status and get_form_checks."""
    from . import nonres_web

    return _call(nonres_web.masked_view, year)


def main() -> None:
    server.run()


if __name__ == "__main__":
    main()
