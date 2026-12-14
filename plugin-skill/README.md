# taxtrace

Look over your US tax return preparation from a conversation with Claude. taxtrace keeps your tax documents in a
folder on your own computer and reads them there, with every number traced to the page it came from. Claude can
tell you what is in the folder, which forms read cleanly, what is due soon, which tax-saving moves to make, how a
job change affects the year and which wash-sale windows are still open. It files nothing and it is not tax advice.

This plugin is taxtrace's skill: it tells Claude what each tool shows, in what order to look, and what it must never
do, such as guessing a masked name or amount. It includes no server and runs nothing by itself.

## Use it

Ask Claude things like:

- "What's left to do on my taxes, and what's due in the next two weeks?"
- "Which of my documents haven't been read yet?"
- "Did my 1099 and K-1 forms read cleanly?"
- "Which tax-saving moves should I make before the year ends?"
- "Which wash-sale windows are still open?"

## Where the tools come from

The tools that do the work come from taxtrace's MCP server, which is separate from this plugin and runs on your
computer (see Learn more). Without it, Claude can explain what taxtrace does but can't look at your folder. A chat
whose plugins run in the cloud can't reach your computer, so the tools aren't there.

## Your data

This plugin is a set of instructions: by itself it stores and sends nothing.

The taxtrace tools read your tax folder on your computer. What they return goes into your conversation, so Claude
receives it:

- Text from file and folder names, page headings, form checks and questions, to-do items and saved results is
  masked first. Digits become `#`, and any word that isn't on a list of words the IRS prints becomes `*`, one for
  each letter.
- Left readable: dates such as to-do due dates, deadlines and wash-sale dates, years, page numbers, form and line
  numbers, counts, pass or fail and done flags, the names of the tax-saving moves, single letters, and words on
  that IRS list.
- Masking follows rules, so it has limits. A name that is also an ordinary word on the list stays readable unless
  you add it to the file of extra words to mask in your tax folder. A masked word or figure keeps its length, which
  shows roughly how big a figure is.

The tools open no password-protected document and never ask your Keychain for a password. They don't change your
documents, to-do list or saved results. To read a scanned page, text recognition runs on your computer and may
keep a searchable copy in your tax folder. The tools send nothing over the network, and nothing goes to the
plugin's author or any analytics service. How long a conversation is kept depends on your Claude account's
settings.

## Learn more

The [documentation](https://github.com/vinayvobbili/taxtrace/blob/main/docs/README.md) covers the tax folder, the
page and the tools. taxtrace is open source (MIT) at [GitHub](https://github.com/vinayvobbili/taxtrace).
