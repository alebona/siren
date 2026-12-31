# Changelog

## 1.7.1

- **A name that says what it does**: Siren is now listed as "Siren: Python Inline Values & Print Debugging". It is the same extension, with the same settings and commands.

## 1.7.0

- **Siren Pro is here, inside this extension.** It is optional and paid: the value of every variable beside the code without writing `siren(x)`, errors on the line where they happen, what changed since the last run, and all of it readable by your AI assistant if you allow it. Subscribe from the **Siren Pro** section of the side bar or at [getsiren.dev](https://getsiren.dev).
- **Everything that was free stays free.** Without a key, no part of Siren Pro follows your programs.
- **Siren has its own tab**, with your account, what is free and what is Pro, and the settings used most: the gear at the top of the side bar.

- **Unused functions and classes are looked up in the whole project**, so Django views, forms, models and migrations are no longer listed as unused. What nobody uses still is.
- **A new `.venv` gets Siren too.** If you set up an AI assistant and create the virtual environment later, Siren offers to enable it there. **Set up for AI assistants** now picks the project's `.venv` when a global Python is selected.
- `python -m siren.values --file app.py` no longer brings the values of `myapp.py`.
- The first `siren.memory()` says that it starts counting there, instead of showing `0.0B`.

## 1.6.3

A release about privacy. Updating is recommended.

- **What looks like a password, token or key is hidden before it is saved**, in the editor too, as `[hidden by Siren]`. Your own terminal still shows the real value. Many more names and key formats are recognized, and e-mails, CPF and card numbers are saved only in part. A secret in a variable with an ordinary name can still get through. `--show-secrets` is gone.
- **A new `.env.example` has only the names of the keys.** Values that take several lines and comments stay out.
- **Siren turns itself off in production**, when an environment variable such as `DJANGO_ENV=production` says so. `SIREN_ENABLED=1` keeps it on, `SIREN_ENABLED=0` turns it off anywhere.
- With **Enable everywhere**, the values of each project go only to that project's window and assistant.
- Captured values are erased when the editor closes, the file has a size limit, and only you can read it. Uninstalling Siren also removes what **Enable everywhere** added.
- Requests send credentials only to the site they were meant for, even when it redirects.
- Setting up AI assistants offers to add the connection files, which hold paths of your computer, to `.gitignore`.
- `siren.report()` and `siren.profile()` no longer do anything: their online service is closed. Code that still has them keeps working.

## 1.6.2

- **Removing calls leaves no spare parentheses.** `total = siren(x * 2)` goes back to `total = x * 2`. They stay only where they matter, as in `(a + b) * 2`. A call spread over several lines no longer keeps the rest of the file from being cleaned.
- **Organize imports finds your project's own modules in more places**: apps in `src/` or another subfolder, projects in a subfolder of the workspace, and folders the settings add to `sys.path`. They used to land with the third party ones.
- `python -m siren.imports --comments en|pt|es` writes the comment above each group, as `siren.imports.sectionComments` does in the editor. Files that already have them keep them.

## 1.6.1

- **Your `CLAUDE.md` stays yours.** **Set up for AI assistants** now writes its instructions to a `SIREN.md` of its own, much more detailed than before: the workflow, every call and command, Django, tests and notebooks, secrets, and what to do when something doesn't work. Claude Code, Cursor and Copilot find it through a small file in their own rules folder (`.claude/rules/`, `.cursor/rules/`, `.github/instructions/`). `AGENTS.md` gets a few lines only if you pick it.
- If 1.6.0 added a section to your `CLAUDE.md`, `.cursorrules` or `.github/copilot-instructions.md`, running **Set up for AI assistants** again takes it out and leaves the rest of the file as it was.

## 1.6.0

- **AI assistants can read from Siren directly.** **Set up for AI assistants** now asks if your assistant may read this project's captured values, code quality problems, your snippets and the names of keys missing from `.env`. It is off until you say yes, runs on your computer with no account or open port, and only reads. What the assistant reads goes to the company that runs it.
- **Passwords, tokens and keys arrive hidden**, by the name of the variable or the shape of the value. A secret in a variable with an ordinary name can still get through, and what your code prints in a terminal the assistant uses isn't hidden. Values in `.env` are never read. `python -m siren.values` hides them too; add `--show-secrets` to see them.
- New **Siren: Turn Off for AI Assistants** removes the connection and the instructions from the project.

## 1.5.5

- **Django class-based views from a template.** **New from Template... → django-views**, with a model name, writes `<name>_views.py` with a ListView, DetailView, CreateView, UpdateView and DeleteView for it, plus the `urls.py` routes and template names in a comment. Works from Django 1.8 on (Python 2.7 included).

## 1.5.4

- **Organize imports handles `try`/`except` imports.** A `try`/`except` (or `if`/`else`) that only imports, like the `ugettext`/`gettext` fallback in Django projects, is now part of the import block: it moves as a unit, kept exactly as written, into the group of its first import. Organizing used to stop at it, leaving every import below untouched.
- `from x import a as b` keeps a line of its own, as isort does, instead of being merged with `from x import c`.
- New `siren.imports.sectionComments`: a comment over each import group (`# Standard library`, `# Third party`, `# This project`), in VS Code's language. Off by default.
- The Marketplace page leads with what Siren is best at again, inline debugging without `print()`, with the other tools grouped as bonus tools.

## 1.5.3

- The Marketplace page presents Siren as the Python toolkit it has become, not only print-debugging, and links the new GitHub forms for bugs and ideas.

## 1.5.2

- The demo GIF shows on the Marketplace page (its link was missing the extension's folder).

## 1.5.1

- **Values stay visible next to GitLens.** On the line with the cursor, GitLens's blame used to push the `siren()` value off the right edge of the editor; the value now comes first.
- **No more red squiggle on `siren()` without an import.** When Pylance flags `"siren" is not defined`, Siren offers (once, or as a quick fix with `Ctrl+.`) to add a `__builtins__.pyi` to the project that declares it, the way Pylance and Pyright expect extra builtins to be declared. Also available as `Siren: Declare siren() for Pylance`.
- **`siren(` inside strings and docstrings no longer counts as a call** in the status bar count, the highlight and the Calls list. Removing calls already ignored them.
- **Commands work when another panel has focus.** Run current file, Remove from this file, Organize imports and Check this file used to say "open a Python file" when the last click was in a chat, terminal or other non-editor panel; they now use the Python file you were in.
- **Organize imports says what happened.** When the imports are already in order you get a message instead of a brief status bar note. When code comes before the imports, it tells you which line, instead of doing nothing silently. `__author__ = ...`-style lines between the docstring and the imports are fine and stay in place.

## 1.5.0

- **Set up for AI assistants** (Actions panel, or `Siren: Set Up for AI Assistants`): Claude Code, Cursor, Copilot and other agents learn to check code with `siren()` instead of guessing, read what it captured, and remove every call before they finish. It adds a short section to `CLAUDE.md`, `AGENTS.md`, `.cursorrules` or `.github/copilot-instructions.md` (your pick; running it again updates the section instead of adding another) and enables Siren for the project's Python, so the code the assistant runs reports to your editor too.
- **`python -m siren.values`** lists the values `siren()` captured, newest last, as text or `--json`, filtered with `--file`, or `--clear` before a run. It's how an AI assistant (or a script) sees what the code did.
- **Data**: `siren(df)` on a pandas or polars DataFrame shows "DataFrame 1,250 rows × 4 columns: date, product, ..." at the end of the line and the first rows on hover and in the output; Series and numpy arrays get a one-line summary too. Siren never imports these libraries itself.
- **Jupyter notebooks**: after Enable everywhere, the kernel has `siren()` without an import. Removing calls works on `.ipynb` files: every code cell is cleaned (cells with magics like `%time` included) while markdown, outputs and metadata are left alone.
- **Português e español**: the whole interface (Actions panel, commands, messages, settings, the snippet form) follows VS Code's display language in Brazilian Portuguese and Spanish. English stays the default.
- `@siren.trace` messages and `siren.info()` now point at your code: trace lines show at the decorated function, and `siren.info("...")` at the line that called it, without a `name =`. They used to show `siren/core.py` and `*args`.

## 1.4.0

- **Organize imports** (`Siren: Organize Imports`, Actions panel, or right-click): sorts and groups a file's imports the PEP 8 way, in the layout isort and Black use: `__future__`, standard library, third party, this project, relative, one blank line between groups. Splits `import a, b`, merges `from x import ...` lines for one module, wraps long ones in parentheses, keeps comments with their import, and never removes an import. It runs on the project's own Python, so **Python 2.7 projects work**, where isort and Ruff can't read the code. Turn it on at save with `siren.imports.organizeOnSave`, or `"editor.codeActionsOnSave": {"source.organizeImports.siren": "explicit"}`; set the wrap width with `siren.imports.lineLength` (79).
- **Snippets: Insert always goes into your code.** Clicking it right after using the snippet form (or another non-code tab) used to only copy the code to the clipboard; it now inserts at the cursor of the last file you were in. **New snippet** with nothing selected starts from the cursor's line.
- Code quality no longer reports unused functions in a module that calls them through `globals()` or `vars()`.

## 1.3.0

Built for framework projects, starting with Django.

- **Run Django server** (Actions panel, or `Siren: Run Django Server with Siren`): starts `manage.py runserver` in a new terminal with Siren loaded, so `siren()` in views, models and forms shows its value on each request, including in the autoreloader's child process. It appears when the project has a `manage.py`; set the arguments with `siren.django.runserverArgs`.
- **The status bar 🧜 opens a menu**: remove the calls from this file, from the whole workspace, or list them all.
- **Removing calls from the whole workspace** is fast on big projects and shows its progress: it only touches the files the Calls list knows about, instead of walking every folder (a virtualenv with an unusual name could mean thousands of files and no visible response).
- Removing calls works on files saved in Latin-1 or another encoding declared with `# -*- coding: ... -*-`, and writes them back in the same encoding. A file that can't be processed is reported and skipped instead of stopping the rest.
- **`@siren.trace` and `@siren.profile` work on framework views.** They used to replace the view with a `wrapper(*args, **kwargs)`: a Flask app with two traced routes failed to start and FastAPI answered 422. They now keep the function's name, docstring and signature, and await `async def` views.
- **Removing calls handles every way siren appears in code**: decorators (`@siren.trace`), attribute calls (`siren.diff(...)`), `siren(x)` inside an expression (`total = siren(compute())` becomes `total = compute()`; it used to delete the whole line) and `with siren.catch():` (the header goes, its block moves left). A use it can't remove safely is reported, not deleted.
- **Python 2.7**: unicode values (most Django strings) show as text (José) instead of `u'Jos\xe9'`, and `@siren.trace` no longer crashes on accented return values or exception messages (which also hid the original error).
- Tested end to end with each framework's own dev server and autoreloader: Django 5.1, Flask 3.1 and FastAPI 0.115 on Python 3.12 (Linux, Windows, macOS), and Django 1.11 and Flask 1.1 on Python 2.7, on every change.
- `siren-clean` skips virtualenvs whatever their name (`pyvenv.cfg`, `activate` scripts, `site-packages`) and accepts several files at once.

## 1.2.3

- The Calls list no longer misses `siren()` calls in two timing cases: a file edited while Siren was still reading it from disk (the older disk copy could overwrite the edit), and a new folder whose files arrive right after it's created (a `git checkout` or `pull`). Release 1.2.2 was never published, so its changes ship here.
- **Enable everywhere** (`Siren: Enable for This Python Environment`, also in the Actions panel): makes `siren()` work without an import in every program the project's Python runs, not only in VS Code terminals: servers, external terminals, task runners, scripts run by AI assistants. Their values show in the editor too. `Siren: Disable for This Python Environment` undoes it. It keeps working across extension updates.
- **Insert siren()** (`Ctrl+Alt+S`) no longer needs something typed first. With nothing selected it adds `siren()` and leaves the cursor between the parentheses: right there on a blank line, or on a new indented line below. A variable under the cursor comes pre-filled and selected, so you can keep it or type over it. With a selection, it still wraps it in `siren(...)`.

## 1.2.1

- New icon: a crystal mermaid tail rising from the water.
- Python 2.7: `siren()`, `label`, `@siren.trace`, `siren.diff`, `siren.breakpoint()` and `siren.memory()` no longer crash the program on accented text (`UnicodeEncodeError`), so values reach the editor again. Every Python-side feature is now tested on Python 2.7 in CI.
- Removing calls now works on Python 2 projects. A file that the selected Python can't compile as it stands (for example Python 2 code checked by Python 3) was always left untouched; Siren now works out where a `pass` is needed from the code's structure. Files with a `# -*- coding: utf-8 -*-` line no longer fail the check on Python 2.7.
- Shorter labels in the Actions panel, so none are cut off at the default sidebar width; the longer explanation now shows on hover.
- Better starting proportions for the sidebar sections: Actions gets the most room, and an empty Calls list no longer leaves a large gap.

## 1.2.0

- New **Calls** section in the Siren sidebar: every `siren()` call in the workspace, grouped by file, with its line and last captured value. Click one to jump to it. It updates as you edit (unsaved changes included), create and delete files, and skips `.venv`, `node_modules` and other installed code.
- The Siren icon in the activity bar shows how many calls the workspace has.
- **Run current file** (▶ at the top of Python editors, the Actions panel, or `Siren: Run Python File with Siren`): runs the file in a new terminal with Siren loaded, so its values show up with no setup.
- **Check this file**: code quality for the current file only (Actions panel, right-click menu, or `Siren: Check Code Quality in This File`), next to the existing workspace check.
- **Snippets form**: create or edit a snippet in one screen (name, tags and code together), saved with the button or Ctrl+S. **+** opens it empty or with the editor's selection; the pencil opens a snippet to edit, rename or retag. Replaces the chain of prompts and the separate Edit Tags and Rename menu items.
- **Check .env** with only one of the two files offers to create the other: a `.env.example` with the same keys and no values (no secrets copied), or a `.env` from the example.
- **Show captured values** explains why the list is empty when nothing has been captured yet, and offers to run the current file.
- The status bar shows this file's count and the workspace's (`🧜 2 · 7`). With none in the current file, it shows the workspace total and opens the Calls list.

## 1.1.0

- New **Actions** section at the top of the Siren sidebar: insert `siren()`, show or clear captured values, remove calls from the file or workspace, check code quality, check `.env`, and create a file from a template, each one click away.
- New command: `Siren: Check .env Against .env.example`.

## 1.0.3

- Removing `siren()` calls no longer skips a file when a call is the only line in a block (for example `for i in x: siren(i)`). Siren leaves a `pass` there and removes everything else; before, the whole file was left untouched.
- Removing calls keeps the file's own line endings. Before, a file with LF endings came back with CRLF on Windows (and the reverse elsewhere), so git showed every line as changed.
- Code quality no longer flags test classes and functions, decorated functions (`@app.get`, `@pytest.fixture`, ...) or `from __future__` imports as unused.

## 1.0.2

- New icon: a glowing mermaid tail rising from the water.

## 1.0.1

- Siren now has its own icon in the Marketplace and the Extensions panel.

## 1.0.0

First release of Siren as a VS Code extension. Everything the `siren-debug` Python package did now works inside the editor, with nothing to `pip install`.

- `siren(x)` values shown at the end of their line, with the last five on hover and a log in the Siren output channel.
- `Ctrl+Alt+S` wraps the selection in `siren(...)` or logs the variable under the cursor.
- Lines with `siren(...)` are highlighted, and the status bar counts them.
- Remove every `siren(...)` call from a file or the whole workspace, with a preview.
- Code quality checks in the Problems panel: unused imports and functions, bare `except:`, leftover breakpoints, TODOs, and high complexity.
- `.env` and `.env.example` compared as you edit, with a quick fix that adds a missing key.
- New file or package from a template, from the Explorer's right-click menu.
- Snippets sidebar: insert at the cursor with `{{name}}` fields as tab stops, copy, edit, tag, import and export.
- HTTP requests sidebar: send, save and edit requests, with the response opened beside the editor.
