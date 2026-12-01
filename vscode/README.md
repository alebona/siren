# Siren for VS Code

Your everyday Python toolkit for VS Code. See what your code does without `print()`: write `siren(x)`, run it, and the value shows at the end of that line; remove every call in one click when you're done. Then organize imports the PEP 8 way, catch leftover breakpoints and unused code, keep `.env` in sync, reuse snippets and test APIs, all without leaving the editor.

![Insert siren(), run the file, see the values inline, remove every call](media/demo.gif)

Nothing to `pip install`: the extension carries its own runtime and makes `siren` available to any Python program you start from a VS Code terminal or the Python debugger. Works on **Python 2.7 and 3**, in plain scripts, Django, Flask, FastAPI and Jupyter, and the interface speaks English, Português and Español.

## Quick start

1. Open a Python file, put the cursor on a variable and press `Ctrl+Alt+S` (`Cmd+Alt+S` on macOS). Siren adds `siren(variable)`.
2. Run the file from a new VS Code terminal (or **Run current file** in the Siren sidebar, or `F5`).
3. The value shows at the end of the line. Hover for the last five.
4. Done? Click the 🧜 count in the status bar and remove every call, from this file or the whole project.

| | |
| --- | --- |
| **Debug** | Values inline, `@siren.trace`, `siren.diff`, readable DataFrames and arrays |
| **Clean up** | Remove every call in one click, notebooks included, never breaking a block |
| **Code** | Organize imports (PEP 8, Python 2.7 too), code quality, `.env` drift, templates |
| **Tools** | Snippets with fill-in fields, an HTTP client, AI assistant setup |

## Django

In a project with a `manage.py`, **Run Django server** (Actions panel) starts `manage.py runserver` with Siren loaded. Put `siren(request.user)` or `siren(form.cleaned_data)` in a view, load the page, and the value shows at the end of that line in the editor, request after request. The autoreloader's restarts keep working. Change the arguments (port, settings module) with `siren.django.runserverArgs`.

Starting the server some other way (your own terminal, a run script)? Run **Enable everywhere** once and every process of the project's Python gets Siren.

## Debug

**Values inline.** Each `siren(...)` call shows its latest value at the end of its line. Hover to see the last five values (handy in loops). Every value is also logged to the **Siren** output channel (`Siren: Show Captured Values`).

```python
user = load_user(42)
siren(user)          🧜 user = {'id': 42, 'name': 'Alex', 'plan': 'pro'}
for i in range(3):
    siren(i, label="loop")   🧜 i = 2 (last of 3)
```

**Insert a call.** Press `Ctrl+Alt+S` (`Cmd+Alt+S` on macOS): Siren adds `siren()` with the cursor between the parentheses, ready to type (on a blank line, right there; otherwise on a new line below). With the cursor on a variable, its name comes pre-filled and selected. With an expression selected, it wraps it in `siren(...)`. It also adds `from siren import siren` if the file doesn't have it.

**Highlighted calls.** Lines with `siren(...)` or `@siren.*` decorators are tinted and marked in the scrollbar, and the status bar shows how many the current file has, so none slip into a commit.

**Remove them all.** Click the 🧜 count in the status bar to remove the calls from this file or from the whole workspace (or use `Siren: Remove siren() Calls from This File` / `...from Workspace`). The calls and their imports go; the workspace command first lists the files that will change and shows its progress. Files in Latin-1 or another declared encoding are written back in the same encoding. When a call is the only line in a block, such as a loop whose body is just `siren(i)`, Siren leaves a `pass` in its place so the code stays valid.

The rest of the API works too: `@siren.trace` logs a function's calls and return values, `siren.diff(a, b)` shows what changed between two objects, `siren.memory()` prints memory use, `with siren.catch():` prints a readable traceback, and `siren.breakpoint()` pauses and lists local variables.

## Data and notebooks

Tables and arrays read at a glance. `siren(df)` on a pandas or polars DataFrame shows its size and columns at the end of the line, with the first rows on hover and in the output; Series and numpy arrays get the same treatment:

```python
siren(sales)            🧜 sales = DataFrame 1,250 rows × 4 columns: date, product, qty, price
siren(sales["price"])   🧜 sales["price"] = Series 'price' 1,250 values (float64)
siren(matrix)           🧜 matrix = ndarray shape (3, 4) float64
```

In **Jupyter notebooks**, run **Enable everywhere** once with the notebook's Python selected: the kernel then has `siren()` without an import, and its output shows under the cell. Removing calls works on notebooks too: from a cell, click the 🧜 count, and every code cell is cleaned while markdown, outputs and metadata stay as they are.

## Coding with AI assistants

Code from Claude Code, Cursor or Copilot still has to be checked, and reading it isn't the same as seeing what it does. **Set up for AI assistants** (Actions panel) does two things:

- It adds a short section to the instruction files your assistants read (`CLAUDE.md`, `AGENTS.md`, `.cursorrules`, `.github/copilot-instructions.md`, your pick) telling them to check code with `siren(x)` instead of guessing, read the results with `python -m siren.values`, and remove every call with `python -m siren.clean` before they finish.
- It enables Siren for the project's Python, so the scripts and tests the assistant runs get `siren()` too, and their values show up in your editor next to the code.

`python -m siren.values` works for you too: the last 20 values (`-n 50` for more), `--file views.py` for one file, `--json` for scripts, `--clear` to start fresh.

## Organize imports

**Siren: Organize Imports** (Actions panel, or right-click in a Python file) sorts and groups the imports at the top of the file the way PEP 8 asks, in the same layout isort and Black use:

```python
from __future__ import print_function

import os
from datetime import datetime

from django.http import HttpResponse, JsonResponse

from shop.utils import format_price

from .forms import OrderForm
```

It splits `import a, b`, merges `from x import ...` lines for the same module, wraps long lines in parentheses, keeps comments with their import, and never removes an import or touches imports inside functions or `try` blocks. It runs on your project's interpreter, so it works on Python 2.7 code too. To run it on every save, set `siren.imports.organizeOnSave`, or add `"source.organizeImports.siren": "explicit"` to `editor.codeActionsOnSave`.

## Code quality

Python files are checked when you open or save them, and the results land in the **Problems** panel: unused imports and functions, bare `except:`, `pdb.set_trace()` or `breakpoint()` left in the code, TODO and FIXME comments, and functions whose cyclomatic complexity is above 10 (configurable). `Siren: Check Code Quality in Workspace` checks every file at once.

## .env drift

When a workspace folder has both `.env` and `.env.example`, Siren marks keys documented in `.env.example` but missing from `.env`, and keys set in `.env` that `.env.example` doesn't mention. A quick fix (`Ctrl+.`) adds the missing key to the other file.

## Templates

Right-click a folder in the Explorer and pick **New from Template...** to create a script with a `main()`, a class, a data class, a unittest file, or a package with `__init__.py`, `core.py` and tests.

## Snippets

The Siren sidebar keeps the code you reuse. Click a snippet to insert it at the cursor. **+** opens a form with the name, tags and code together (pre-filled with your selection, if any); the pencil opens the same form to edit one. Write `{{name}}` where a value changes: it becomes a field you fill in and move through with Tab. Snippets can be filtered, copied, and exported or imported as JSON.

## HTTP requests

Send a request from the sidebar (**New Request**: method, URL, optional JSON body) and the response opens beside your code, with status and headers on top and JSON pretty-printed. Save the ones you repeat. A saved request is a JSON file you can edit, with a **Send request** link at the top.

## How the runtime gets in

The extension adds its bundled `siren` package to `PYTHONPATH` for:

- integrated terminals opened after the extension starts (including **Run Python File**), and
- Python debug sessions (`debugpy`).

A `sitecustomize` module then registers `siren` as a builtin, so calls work even without the import. Any `sitecustomize` your environment already has still runs.

Terminals that were already open when the extension started don't get it; open a new one.

**Everywhere else.** Servers you start outside VS Code, external terminals, task runners and scripts that an AI assistant runs for you don't go through those terminals. Run **Siren: Enable for This Python Environment** (or **Enable everywhere** in the Actions panel) once per project: it adds a small `.pth` file to the project's interpreter (its virtualenv, or your user site-packages for a global Python), so every program that interpreter runs gets `siren()` without an import and reports its values to the editor. It keeps working when the extension updates. **Siren: Disable for This Python Environment** removes it.

Machines that don't have the extension (CI, production) never get the runtime, so remove the calls before you ship.

## Settings

| Setting | Default | |
| --- | --- | --- |
| `siren.injectRuntime` | `true` | Put the runtime on `PYTHONPATH` for terminals and debug sessions. |
| `siren.inlineValues` | `true` | Show values at the end of the line. |
| `siren.highlightCalls` | `true` | Highlight calls and show the status bar count. |
| `siren.addImport` | `true` | Add `from siren import siren` when inserting a call. |
| `siren.quality.enabled` | `true` | Check Python files on open and save. |
| `siren.quality.complexityThreshold` | `10` | Flag functions above this cyclomatic complexity. |
| `siren.imports.organizeOnSave` | `false` | Organize imports every time a Python file is saved. |
| `siren.imports.lineLength` | `79` | Longest import line before it's wrapped in parentheses (Black uses 88). |
| `siren.django.runserverArgs` | `["runserver"]` | Arguments after `manage.py` for **Run Django server**. |
| `siren.envCheck.enabled` | `true` | Compare `.env` with `.env.example`. |
| `siren.pythonPath` | `""` | Interpreter for Siren's checks and tools. Empty uses the Python extension's selected interpreter, then `python`. |

## Pylance

Pylance doesn't know that Siren adds `siren` as a builtin when your code runs, so it underlines calls made without an import. When that happens Siren offers to add a `__builtins__.pyi` to the project root (also a quick fix with `Ctrl+.`, or **Siren: Declare siren() for Pylance**), which is how Pylance and Pyright learn about extra builtins.

## Found a bug? Have an idea?

Open an [issue on GitHub](https://github.com/alebona/siren/issues/new/choose): there's a short form for each. English, Português or Español are all fine.

## Requirements

Python 2.7 or 3.6+ on your machine. The [Python extension](https://marketplace.visualstudio.com/items?itemName=ms-python.python) is optional; when it's installed, Siren uses the interpreter you selected there.
