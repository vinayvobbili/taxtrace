"""The chat's opt-in "amounts" mode: money reaches the cloud models, identifiers never do. Made-up data only."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from taxtrace import chat, cli, todo, workspace
from taxtrace.redact import redact_amounts

TODAY = date(2026, 6, 1)


def amounts(line: str, terms: list[str] | None = None) -> str:
    return redact_amounts(line, terms, today=TODAY).text


# -- what is kept: money, rates, ordinary dates

@pytest.mark.parametrize("line", [
    "Is $12,480 of interest taxable?",
    "I paid $1,234.56 and got back -$500",
    "a loss of ($2,000.00) and a gain of 12,480.00",
    "the fee was 523.40",
    "my W-2 $5,000 bonus",
    "a $85k salary and a $1.2M house",
    "the 22% rate and 7.65 % tax",
    "due 04/15/2026, or 2026-04-15",
    "tax year 2025 and Form 8949 line 1a",
])
def test_money_rates_and_ordinary_dates_are_kept(line):
    assert amounts(line) == line


def test_a_month_name_is_masked_like_any_name_but_its_day_and_year_are_kept():
    assert amounts("due April 15, 2026") == "due ***** 15, 2026"  # April, May and June are names too


def test_ocr_space_after_the_dollar_sign_is_still_an_amount():
    assert amounts("Wages $ 85,000.00") == "Wages $ 85,000.00"


def test_one_digit_may_stand_before_a_dollar_amount_but_is_masked_itself():
    assert amounts("box 1 $800") == "box # $800"


# -- what stays masked: every identifier, however it's written

@pytest.mark.parametrize("line, masked", [
    ("SSN 123-45-6789", "SSN ###-##-####"),
    ("SSN 123 45 6789", "SSN ### ## ####"),
    ("123456789", "#########"),
    ("$123456789", "$#########"),
    ("123,45,6789", "###,##,####"),
    ("123.45.6789", "###.##.####"),
    ("$123-45-6789", "$###-##-####"),
    ("$123.45.6789", "$###.##.####"),
    ("123 45 $6789", "### ## $####"),
    ("SSN 123-45-2019", "SSN ###-##-####"),  # an SSN's tail that looks like a year
    ("EIN 12-3456789", "EIN ##-#######"),
    ("$123,456,789", "$###,###,###"),  # nine digits: could be an SSN with commas
    ("1,234,567,890", "#,###,###,###"),
    ("routing 021000021", "routing #########"),
    ("Account 1,234,567", "Account #,###,###"),  # an account number that looks like an amount
    ("Policy no. 1,234,567.00", "Policy no. #,###,###.##"),
    ("Acct #4417$1,200", "Acct #####$#,###"),
    ("loan 250,000", "loan ###,###"),
    ("card 4111 1111 1111 1111", "card #### #### #### ####"),
    ("(303) 555-0142", "(###) ###-####"),
    ("ZIP 90210", "ZIP #####"),
    ("$ 1 2 , 4 8 0", "$ # # , # # #"),  # OCR spacing: no amount it can be sure of
    ("1234 5678 9,012", "#### #### #,###"),
    ("123-45-6789$1,200", "###-##-####$#,###"),  # an amount glued to an identifier goes with it
    ("1,200-45-6789", "#,###-##-####"),
    ("12,345-6789", "##,###-####"),
    ("account 5527018834 balance $4,250.75", "account ########## balance $4,250.75"),
])
def test_identifiers_stay_masked_in_any_format(line, masked):
    assert amounts(line) == masked


@pytest.mark.parametrize("digits", ["078051120", "219099999", "900701234", "123452019", "987650000"])
@pytest.mark.parametrize("shape", ["{a}{b}{c}", "{a}-{b}-{c}", "{a} {b} {c}", "{a}.{b}.{c}", "{a},{b},{c}",
                                   "{a} - {b} - {c}", "${a}{b}{c}", "${a}-{b}-{c}", "{a}{b}-{c}", "SSN: {a}{b}{c}.",
                                   "({a}) {b}-{c}", "{a}/{b}/{c}", "ITIN {a} {b} {c} $500", "{a} {b} ${c}",
                                   "{a} - {b} - ${c}", "{a}-{b}-${c}", "{a} {b} {d},{e}",
                                   "{a}{b}{d},{e}.00"])
def test_no_digit_of_a_nine_digit_identifier_gets_through_in_any_shape(digits, shape):
    out = amounts(shape.format(a=digits[:3], b=digits[3:5], c=digits[5:], d=digits[5], e=digits[6:]))
    kept = "".join(ch for ch in out.replace("$500", "") if ch.isdigit())
    assert kept == ""


def test_names_next_to_figures_are_masked_and_glued_ones_take_the_figure_with_them():
    assert amounts("Jordan Quillfeather $1,200") == "****** ************ $1,200"
    assert amounts("Quillfeather$1,200") == "************$#,###"
    assert amounts("$1,200Quillfeather") == "$#,###************"
    assert amounts("Pay $1,200 to Wex", ["Wex"]) == "Pay $1,200 to ***"
    assert amounts("Wex$1,200", ["Wex"]) == "***$#,###"


@pytest.mark.parametrize("line", [
    "born 05/12/2021", "DOB: 2021-05-12", "date of birth 3/4/2022", "birthday April 2, 2022",
    "Jordan was born in 2021", "age 2025",
])
def test_birth_dates_and_birth_years_stay_masked(line):
    assert not any(ch.isdigit() for ch in amounts(line))


def test_old_dates_stay_masked_even_without_a_birth_word():
    assert amounts("on 05/12/1984") == "on ##/##/####"
    assert amounts("on 05/12/84") == "on ##/##/##"


def test_an_email_an_address_and_a_street_number_are_masked():
    out = amounts("jo.quill77@example.com, 4417 Brambleworth Ct, Zentonville")
    assert not any(ch.isdigit() for ch in out)
    assert not any(word in out for word in ("quill", "Brambleworth", "Zentonville"))


# -- the chat in the amounts mode

@pytest.fixture
def runners(monkeypatch):
    calls: dict[str, tuple[str, list[dict]]] = {}

    def runner(name):
        def run(system, messages, settings):
            calls[name] = (system, messages)
            return iter([f"answer from {name}"])
        return run
    monkeypatch.setattr(chat, "RUNNERS", {b: runner(b) for b in chat.KNOWN})
    return calls


TODO_LIST = """\
## Estimated tax
- [ ] **{soon}** Pay $4,250.75 to Marlowe Credit Union, account 5527018834
  - [ ] ask Pemberton about 1,830.40
"""
MOVES_PLAN = {
    "year": 2026, "income": "187654.32", "open_saving": "3456.78",
    "moves": [{"key": "401k", "name": "Fill the 401(k)", "action": "raise the deferral to 17% of salary",
               "by": "2026-12-15", "amount": "9876.54", "saving": "2345.67", "done": False}],
    "at_the_return": [], "questions": ["EIN 12-3456789 isn't on the K-1 from Thistledown"],
}


@pytest.fixture
def home(workspace_home: Path) -> Path:
    (workspace_home / "2025").mkdir(parents=True)
    (workspace_home / "2025" / "1099 Marlowe acct 5527018834.pdf").write_bytes(b"%PDF-1.4 made up")
    (workspace_home / workspace.TERMS_FILE).write_text("Jordan\n")
    on = todo.today()
    (workspace_home / workspace.TODO).write_text(TODO_LIST.format(soon=(on + timedelta(days=3)).strftime("%a %-m/%-d")))
    (workspace_home / workspace.MOVES).mkdir()
    (workspace_home / workspace.MOVES / "2026.json").write_text(json.dumps(MOVES_PLAN))
    return workspace_home


def ask(question: str, privacy: str, masked: bool = False) -> list:
    return list(chat.answer(chat.clean([{"role": "user", "content": question}]), chat.Settings(order=("claude", "agy", "local"), privacy=privacy),
                            masked=masked))


def test_amounts_mode_sends_the_amount_and_the_saved_figures_and_no_identifier(home, runners):
    out = ask("Is $12,480 of interest from Marlowe taxable?", "amounts")
    assert list(runners) == ["claude"]
    system, sent = runners["claude"]
    assert sent[-1]["content"] == "Is $12,480 of interest from ******* taxable?"
    assert "amounts, percentages, tax years and ordinary dates, which are real" in system
    assert "9,876.54" in system and "2,345.67" in system and "4,250.75" in system and "1,830.40" in system
    assert "17%" in system and "2026-12-15" in system
    for identifier in ("5527018834", "3456789", "Marlowe", "Pemberton", "Thistledown", "Jordan"):
        assert identifier not in system
    assert "2025/1099 ******" in system  # the document list stays fully masked
    assert next(p for p in out if isinstance(p, dict) and "answering" in p)["answering"]["sent"] == sent[-1]["content"]


def test_amounts_mode_keeps_a_question_with_an_identifier_on_this_mac(home, runners):
    out = ask("My SSN is 123 45 6789: is $500 deductible?", "amounts")
    assert list(runners) == ["local"]
    assert "isn't an amount" in out[0]["note"]
    assert out[1] == {"offer": "My SSN is ### ## ####: is $500 deductible?"}
    runners.clear()
    ask("Did jordan pay $500?", "amounts")
    assert list(runners) == ["local"]
    runners.clear()
    ask("My SSN is 123 45 6789: is $500 deductible?", "amounts", masked=True)  # the offer, taken
    assert runners["claude"][1][-1]["content"] == "My SSN is ### ## ####: is $500 deductible?"


def test_the_default_mode_is_unchanged_and_sends_no_figures(home, runners):
    ask("Is $12,480 of interest taxable?", "masked")
    assert list(runners) == ["local"]
    runners.clear()
    ask("When is an FBAR due?", "masked")
    system, _ = runners["claude"]
    assert "What taxtrace worked out" not in system and "masked on their computer before reaching you: #" in system


def test_an_unknown_privacy_mode_is_refused():
    with pytest.raises(ValueError):
        chat.Settings(privacy="everything")
    assert cli.PRIVACY_CHOICES == chat.PRIVACY


def test_models_says_what_the_cloud_models_see(monkeypatch, capsys):
    monkeypatch.setattr(chat, "importlib_missing", lambda module: False)
    monkeypatch.setattr(chat, "keychain_has", lambda item: True)
    assert cli.main(["models", "--models", "claude", "--privacy", "amounts"]) == 0
    assert capsys.readouterr().out == "1 Claude (amounts, identifiers masked, claude-sonnet-5-5): ready\n"
