# Privacy: the taxtrace plugin and extension

This covers the installs that add taxtrace to an AI assistant: the plugin for Codex, ChatGPT and GitHub Copilot CLI,
and the Gemini CLI extension.

## What the install holds

A skill (instructions for the assistant) and, except in the skills-only package for OpenAI's directory, the settings
that start taxtrace's MCP server on your computer. The skill stores and sends nothing by itself. The server is run by
[uv](https://docs.astral.sh/uv/), which downloads taxtrace and its dependencies from PyPI the first time.

## What the assistant receives

The taxtrace tools read your tax folder on your computer (`~/TaxData` unless `TAXTRACE_HOME` says otherwise). What
they return goes into your conversation, so the company that runs your assistant receives it:

- Text from file and folder names, page headings, form checks and questions, to-do items and saved results is masked
  first. Digits become `#`, and any word that isn't on a list of words the IRS prints becomes `*`, one for each letter.
- Left readable: dates such as due dates, deadlines and wash-sale dates, years, page numbers, form and line numbers,
  counts, pass or fail and done flags, the names of the tax-saving moves, single letters, and words on that IRS list.
- Masking follows rules, so it has limits. A name that is also an ordinary word on the list stays readable unless you
  add it to the file of extra words to mask in your tax folder. A masked word or figure keeps its length, which shows
  roughly how big a figure is.

## What never happens

The tools open no password-protected document and never ask your Keychain for a password. They don't change your
documents, to-do list or saved results. They send nothing over the network, and nothing goes to taxtrace's author or
any analytics service. How long a conversation is kept depends on your assistant's account settings.

## Questions

[Open an issue](https://github.com/vinayvobbili/taxtrace/issues).
