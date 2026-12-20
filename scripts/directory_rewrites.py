"""What the Claude directory's copy of the skill says instead of the full skill's talk of the Keychain, its passwords
and a model on the person's Mac (scripts/directory_text.py has the rule: no settings, credentials or other agents in
the plugin's text). The full skill keeps them. Each first string must be in the full skill exactly once, so a change
to one of these passages stops the build until its pair here is brought up to date."""

REWRITES = (
    ("""taxtrace's own reading of the documents (PDFs, OCR, passwords from the Keychain) runs on the user's \
computer, and
the server only returns what is left after masking. It opens no locked document and never asks the Keychain, so
you can't trigger a password prompt. Don't guess what was masked. If a question needs the real values, say so:
the user can open taxtrace's own page or ask the model that runs on their Mac.""",
     """taxtrace's own reading of the documents (PDFs, OCR) runs on the user's computer, and the server only returns
what is left after masking. It skips a locked document, so nothing you ask makes the user unlock one. Don't guess
what was masked. If a question needs the real values, say so: the user can open taxtrace's own page."""),
    ("""A locked PDF is reported as locked: the user reads it with
   `taxtrace`, which uses a password from their Keychain.""",
     """A locked PDF is reported as locked: the user reads it in
   taxtrace itself, on their computer."""),
)


def rewrite(skill: str) -> str:
    for old, new in REWRITES:
        if skill.count(old) != 1:
            raise SystemExit(f"scripts/directory_rewrites.py: the skill no longer has this passage once: {old!r}")
        skill = skill.replace(old, new)
    return skill
