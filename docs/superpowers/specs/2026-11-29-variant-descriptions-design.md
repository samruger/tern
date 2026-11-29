# Variant descriptions — design (short)

2026-11-29. Approved in conversation ("yes go ahead with the descriptions").

**Intent.** Every variant gets a few plain sentences that say what it does, so that opening one, in the app or in the
terminal, explains it without reading its settings. They are editable, and all current variants (41) get one now.

**Goals.** A description per variant, shown on the app's variant page (with an edit button) and as the first line
under each name in the app's variants list. In the terminal it shows under the highlighted variant in the variants box,
and `n` there edits it. A new variant saved from a draft starts with one saying what it came from and what changed.

**Non-goals.** No change to settings, records, twins or the gate. The help's built-in list (DESC) stays as it is.

**Anti-goals.** Editing a description must never create a variant or touch a record. No commentary on whether a
variant makes money (the docs rule).

**Approach.** Stored apart from rules in `runtime/notes.json` ({"about": {key: text}}), via `names.Notes`. A rename
of your own variant moves it with the record key; built-ins keep their key. Engine op `describe` {variant, text} (the
app's signed path too: web ENGINE_OPS). At most 600 characters, printable, whitespace collapsed; an empty text clears
it. Status rows carry `about`. *(My calls: the file, the op name (`note` is taken), the 600-character limit, and the
default text for a new variant.)*

**Plan.** 1) `names.Notes` + engine op, rename, status, defaults for new and starter variants, with tests. 2) The
terminal: the variants box line and the `n` editor, with key hints and help. 3) The app: page, list and edit sheet, with
a browser test. 4) Write the 41 descriptions into runtime/notes.json. 5) README and Changes row.
