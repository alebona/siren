# See Python variable values inline, without `print()`

Write `siren(x)`, run your code, and the value shows at the end of that line, right in the editor. When you're done, remove every call in one click.

![Insert siren(), run the file, see the values inline, remove every call](media/demo.gif)

Nothing to `pip install`: the extension carries its own runtime. Works on **Python 2.7 and 3.6+**, in plain scripts, Django, Flask, FastAPI and Jupyter. The interface speaks English, Português and Español.

## Quick start

1. Open a Python file, put the cursor on a variable and press `Ctrl+Alt+S` (`Cmd+Alt+S` on macOS). Siren adds `siren(variable)`.
2. Run the file from a new VS Code terminal (or **Run current file** in the Siren sidebar, or `F5`).
3. The value shows at the end of the line. Hover for the last five.
4. Done? Click the 🧜 count in the status bar and remove every call, from this file or the whole project.

## Values inline, as the code runs

Each `siren(...)` call shows its latest value at the end of its line. Hover to see the last five (handy in loops). Every value is also logged to the **Siren** output channel (`Siren: Show Captured Values`).

```python
user = load_user(42)
siren(user)          🧜 user = {'id': 42, 'name': 'Alex', 'plan': 'pro'}
for i in range(3):
    siren(i, label="loop")   🧜 i = 2 (last of 3)
```

`siren(x)` returns `x`, so it also works inside expressions: `total = siren(compute())`. `Ctrl+Alt+S` puts the cursor inside a new `siren()`, pre-fills the variable under the cursor, or wraps the selected expression. Lines with calls are tinted, so none slip into a commit.

## DataFrames and arrays at a glance

`siren(df)` on a pandas or polars DataFrame shows its size and columns, with the first rows on hover; Series and NumPy arrays get a one-line summary too:

```python
siren(sales)            🧜 sales = DataFrame 1,250 rows × 4 columns: date, product, qty, price
siren(sales["price"])   🧜 sales["price"] = Series 'price' 1,250 values (float64)
siren(matrix)           🧜 matrix = ndarray shape (3, 4) float64
```

In **Jupyter notebooks**, run **Enable everywhere** once with the notebook's Python selected: the kernel gets `siren()` without an import.

## Remove every call, safely

Click the 🧜 count in the status bar to remove the calls from this file or from the whole workspace. Their imports go too; notebooks are cleaned cell by cell. When a call is the only line in a block, such as a loop whose body is just `siren(i)`, Siren leaves a `pass` in its place so the code stays valid. Files in Latin-1 or another declared encoding are written back in the same encoding.

## Django and other servers

In a project with a `manage.py`, **Run Django server** (Siren sidebar) starts `manage.py runserver` with Siren loaded. Put `siren(request.user)` or `siren(form.cleaned_data)` in a view, load the page, and the value shows next to the code, request after request; the autoreloader keeps working. Set the port or settings module with `siren.django.runserverArgs`.

Starting a server some other way (your own terminal, a run script, Flask, FastAPI)? Run **Enable everywhere** once and every process of the project's Python gets Siren.

## More than `siren(x)`

`@siren.trace` logs a function's arguments, return value and time; `siren.diff(a, b)` shows what changed between two objects; `with siren.catch():` prints a readable traceback; `siren.memory()` prints memory use; `siren.breakpoint()` pauses and lists the local variables.

**AI assistants.** **Set up for AI assistants** teaches Claude Code, Cursor, Copilot and other agents to check code with `siren(x)` instead of guessing, read the values with `python -m siren.values`, and remove every call before they finish. The instructions go in a `SIREN.md` of their own, and your `CLAUDE.md` isn't touched: each assistant finds them through a small file in its own rules folder.

If you allow it, the assistant can also read from Siren directly, through a local MCP server: the captured values, code quality problems, your snippets, and the names of keys missing from `.env`. It is off until you say yes, needs no account and opens no port. What the assistant reads goes to the company that runs it, so what looks like a password, token or key is hidden before it is saved; a secret in a variable with an ordinary name can still get through, and what your code prints in a terminal the assistant uses isn't hidden. **Siren: Turn Off for AI Assistants** removes everything it added.

## Bonus tools

Small helpers for the rest of the day, all in the Siren sidebar:

- **Organize imports.** Sorts and groups the imports at the top of a file the PEP 8 way (standard library, third party, your project, relative), in the layout isort uses. A `try`/`except` that only imports moves as a unit; `from x import a as b` keeps its own line; turn on `siren.imports.sectionComments` for a `# Standard library`-style heading over each group. Works on Python 2.7 code. Run it on save with `siren.imports.organizeOnSave`.
- **Code quality.** Unused imports and functions, bare `except:`, leftover `breakpoint()` or `pdb.set_trace()`, TODOs and complex functions, in the Problems panel, for one file or the whole workspace.
- **.env drift.** Marks keys missing from `.env` or `.env.example`; a quick fix (`Ctrl+.`) adds them.
- **Snippets.** Save code you reuse and insert it with a click; `{{name}}` becomes a field you fill in with Tab.
- **HTTP requests.** Send a request from the sidebar and read the response beside your code; save the ones you repeat.
- **Templates.** Right-click a folder → **New from Template...** for a script, class, data class, test or package, or **django-views**: list, detail, create, update and delete views for a model, with the `urls.py` routes in a comment, ready to paste. Works from Django 1.8 on.

## How the runtime gets in

The extension adds its bundled `siren` package to `PYTHONPATH` for integrated terminals opened after it starts (including **Run current file**) and for Python debug sessions. A `sitecustomize` module then registers `siren` as a builtin, so calls work without the import; any `sitecustomize` your environment already has still runs. Terminals that were already open don't get it: open a new one.

**Everywhere else** (servers started outside VS Code, external terminals, scripts an AI assistant runs): **Enable everywhere** adds a small `.pth` file to the project's interpreter, so every program it runs gets `siren()` and reports to the editor. **Siren: Disable for This Python Environment** removes it. Machines without the extension (CI, production) never get the runtime, so remove the calls before you ship. If Siren does end up on a server that an environment variable marks as production, it turns itself off.

**Pylance** doesn't know that `siren` is a builtin at run time and underlines calls made without an import. Siren offers to add a `__builtins__.pyi` to the project root (or `Ctrl+.` on the underline), which is how Pylance and Pyright learn about extra builtins.

## Settings

| Setting | Default | |
| --- | --- | --- |
| `siren.injectRuntime` | `true` | Put the runtime on `PYTHONPATH` for terminals and debug sessions. |
| `siren.inlineValues` | `true` | Show values at the end of the line. |
| `siren.highlightCalls` | `true` | Highlight calls and show the status bar count. |
| `siren.addImport` | `true` | Add `from siren import siren` when inserting a call. |
| `siren.django.runserverArgs` | `["runserver"]` | Arguments after `manage.py` for **Run Django server**. |
| `siren.imports.organizeOnSave` | `false` | Organize imports every time a Python file is saved. |
| `siren.imports.lineLength` | `79` | Longest import line before it's wrapped in parentheses (Black uses 88). |
| `siren.imports.sectionComments` | `false` | A comment over each import group (`# Standard library`, `# Third party`, `# This project`). |
| `siren.quality.enabled` | `true` | Check Python files on open and save. |
| `siren.quality.complexityThreshold` | `10` | Flag functions above this cyclomatic complexity. |
| `siren.envCheck.enabled` | `true` | Compare `.env` with `.env.example`. |
| `siren.pythonPath` | `""` | Interpreter for Siren's checks and tools. Empty uses the Python extension's selected interpreter, then `python`. |

## Siren Pro

Optional and paid, it comes inside this extension and turns on with a key from [getsiren.dev](https://getsiren.dev):

![Siren Pro in the editor: the value of each variable at the end of its line](https://getsiren.dev/pro-valores.webp)

- **Every value beside the code, without writing `siren(x)`**, in scripts, Django, Flask, FastAPI and notebooks.
- **Errors on the line where they happen**, with the values that caused them.
- **What changed since the last run**, highlighted, with the value from before.
- **Your AI assistant can read all of it**, if you allow it.

What is free stays free. Without a key, Siren Pro does not follow your programs, and nothing is sent. With a key, about once a day the extension asks Dodo Payments, which looks after the subscriptions, whether the key is still active; your code and values are never sent. Needs Python 3.8 or newer.

This extension's code is open source, under the MIT licence. Siren Pro is the `pro/` folder of the published package, with a licence of its own, and its code isn't in the public repository.

## Found a bug? Have an idea?

Open an [issue on GitHub](https://github.com/alebona/siren/issues/new/choose): there's a short form for each. English, Português or Español are all fine.

## Requirements

Python 2.7 or 3.6+ on your machine. The [Python extension](https://marketplace.visualstudio.com/items?itemName=ms-python.python) is optional; when it's installed, Siren uses the interpreter you selected there.
