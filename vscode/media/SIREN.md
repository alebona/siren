<!-- siren:start -->
# Siren: instructions for AI assistants

This project has [Siren](https://github.com/alebona/siren), a Python debugging extension for VS Code. It lets you see what the code really does: you mark an expression with `siren(...)`, run the code, and read the value it had. Use it instead of guessing, and instead of adding `print()`.

Written by the extension. Running **Siren: Set Up for AI Assistants** again updates the text between the `siren:start` and `siren:end` marks and leaves the rest of the file alone.

## Rules

1. **Check, don't guess.** When you aren't sure what a value is, what shape some data has or which branch runs, capture it and run the code before you change anything.
2. **Use `siren(x)`, not `print()`.** You get the file, the line and the expression with the value, and you can remove every call with one command.
3. **Don't import it.** `siren` is already available, like `len`. Never write `import siren` or `from siren import siren`, and never add it to `requirements.txt`, `pyproject.toml` or any other dependency list.
4. **Remove your calls before you finish.** Machines without the extension (CI, production, a colleague's computer) don't have `siren()`, so a call left behind raises `NameError` there.
5. **Leave the user's calls alone.** If a file already had `siren(...)` calls when you started, take out only yours, by hand.
6. **Don't expose secrets.** Never pass a password, token, key or personal data to `siren()`.

## The workflow

1. Before you edit, look for calls that are already there: `git grep -nw --untracked siren -- "*.py"`
2. Add `siren(...)` where the answer is: the inputs of the function, the value just before the wrong line, the condition of the branch.
3. Forget the values of earlier runs: `python -m siren.values --clear`
4. Run the code the way the project runs it: the script, the test, the request.
5. Read what was captured: the `siren_values` tool if you have it, or `python -m siren.values`.
6. Fix the code based on what you read. Repeat from step 3 to confirm the fix.
7. Remove your calls: `python -m siren.clean path/to/file.py`
8. Run the tests again, now without Siren, and check that `git diff` shows only the change you meant to make.

`python` here is always the project's own interpreter: the one in its virtual environment, if it has one (`.venv/bin/python`, or `.venv\Scripts\python.exe` on Windows).

### Example

`checkout()` returns the wrong total.

```python
def checkout(items, coupon):
    subtotal = siren(sum(i["price"] * i["qty"] for i in items), label="subtotal")
    discount = siren(coupon.rate) * subtotal
    return siren(subtotal - discount, label="total")
```

```text
$ python -m siren.values --clear
$ python -m pytest tests/test_checkout.py
$ python -m siren.values
shop/cart.py:2 [subtotal]  sum(i["price"]*i["qty"]foriinitems) = 200
shop/cart.py:3  coupon.rate = 15
shop/cart.py:4 [total]  subtotal-discount = -2800
```

The rate is `15`, not `0.15`: the bug is where the coupon is created, not in this function. Fix it there, run again to confirm, then `python -m siren.clean shop/cart.py`.

## What you can write in the code

### `siren(x)`: capture a value

It returns `x` unchanged, so it can go inside an expression without changing what the code does.

```python
siren(user)                              # a line of its own
total = siren(compute())                 # inside an assignment
if siren(user.is_active and has_access): # inside a condition
return siren(result)                     # on the way out
siren(order, label="before save")        # a label, to tell calls apart
siren(price, qty)                        # several values at once
```

In a loop, capture only the cases that matter:

```python
siren(row, if_equals=5)      # only when row == 5
siren(items, if_len_gt=100)  # only when len(items) > 100 (also: if_len_lt)
siren(error, if_true=True)   # only when error is truthy
siren(user, if_false=True)   # only when user is falsy: None, "", 0, []
```

DataFrames, Series and arrays (pandas, polars, numpy) are captured as their shape, their columns and the first rows, so you don't need `.head()`.

### `@siren.trace`: follow a function

Captures each call: arguments, return value, time, and the exception if it raises one. Works on `async def` too. This is the one to use for "is it called?", "with what?" and "how long does it take?".

```python
@siren.trace
def apply_discount(price, rate):
    ...
```

```text
shop/cart.py:7 [trace]  apply_discount = Calling apply_discount(price=200, rate=15)
shop/cart.py:7 [trace]  apply_discount = Returned from apply_discount -> -2800 [int] (0.000004s)
```

Below other decorators, put it right above `def`, so that it follows your function and not the wrapper. Long arguments and results are cut; use `siren(x)` for the whole value.

### `siren.info("text")`: mark that a line ran

```python
siren.info("cache miss")
```

### Output that goes only to the terminal

These print and are **not** listed by `siren.values` or `siren_values`. Read them in the output of the program (with pytest, add `-s`).

```python
siren.diff(before, after)  # what changed between two dicts, lists or objects
siren.memory()             # starts counting: the first call has no number to show
siren.memory(top=5)        # memory used since then, its peak, and the 5 lines that use most
with siren.catch():        # print the traceback, then raise the exception again
    risky_call()
siren.patch_requests()     # print every call made with requests (siren.patch_httpx() for httpx)
```

`siren.memory()` counts only what is created after its first call. Call it before and after the code you want to measure.

`siren.diff` changes nothing, but needs two separate objects: for something changed in place, keep a `copy.deepcopy()` from before.

### Don't use

- `siren.breakpoint()`: it can stop and wait for someone to type.
- `siren.report()`, `siren.profile()` and `siren.profile_block()`: they no longer do anything. To time a function, use `@siren.trace`.
- `quiet=True` and `siren.set_quiet(True)`: with them nothing is captured either.

## Reading the values

| Command | What it does |
| --- | --- |
| `python -m siren.values` | The last 20 values, newest last |
| `python -m siren.values -n 100` | The last 100 |
| `python -m siren.values --file app/views.py` | Only the ones from this file |
| `python -m siren.values --json` | As JSON: `file`, `line`, `name`, `value`, `label`, `ts` |
| `python -m siren.values --clear` | Forget them all; do it before a run, so you don't read old values |

Each line is `file:line [label]  expression = value`, with the spaces of the expression left out. The same values show up in the user's editor, at the end of each line of code.

### If you have Siren's tools (MCP)

The user may have allowed you to read from Siren directly. Then you have these tools, which only read:

| Tool | What it gives you |
| --- | --- |
| `siren_values` | The captured values. `file` filters, `limit` sets how many (up to 100) |
| `siren_quality` | Problems in the code: unused imports and functions, bare `except:`, leftover breakpoints, TODOs, complex functions. `path` narrows it down |
| `siren_snippets` | Code the user saved to reuse. Look here before you write a helper from scratch: `search` finds, `name` returns the code |
| `siren_env_missing` | Names of the keys in `.env.example` that `.env` doesn't have. Never the values |

If you don't have them, use the commands. Don't edit the MCP configuration yourself: that permission is the user's to give, with **Siren: Set Up for AI Assistants**.

## By kind of project

**Django, Flask, FastAPI.** Put `siren(...)` in the view, make the request, read the values. The development server reloads by itself after you edit. A test client works as well and leaves no server running.

```python
siren(form.errors)                    # why the form is invalid
siren(response.status_code)
siren(str(queryset.query))            # the SQL, without running it
siren(queryset.count(), label="found")
```

Showing a queryset itself (`siren(queryset)`) runs a query for its first rows. When you are counting queries, capture `str(queryset.query)` instead.

**Tests.** pytest hides what a passing test prints, but the values are captured all the same: read them with `python -m siren.values`. A test that checks what is printed (`capsys`, doctests) can fail because of Siren's own output; put the call somewhere else.

**Notebooks.** `siren(x)` prints in the output of the cell. `python -m siren.clean notebook.ipynb` removes the calls and keeps the outputs.

**Programs whose output is read by another program** (JSON, CSV or a protocol on stdout). Siren prints to stdout too and would break that output. Capture in a test or a separate script instead.

**Generators and iterators.** `siren(gen)` shows only the object and consumes nothing. To see what is inside, turn it into a list first, and use that list from there on.

**Python 2.7.** Siren works there too. Keep the syntax the project uses.

## Removing the calls

```text
python -m siren.clean --dry-run app/views.py   # show what would go, change nothing
python -m siren.clean app/views.py app/forms.py
```

It takes out `siren(...)` and `@siren.trace` and keeps the code inside: `total = siren(compute())` goes back to `total = compute()`. If the call was the only line of a block, it leaves a `pass`; delete the block if you created it only for this.

- **Always name the files you edited.** With no path, it cleans the whole folder you are in, including calls the user wants to keep.
- If it says `kept: this siren use can't be removed safely`, take that one out by hand. It happens with several values in one expression, such as `a, b = siren(1, 2)`.
- Confirm that nothing was left: `git grep -nw --untracked siren -- "*.py"`

## Other checks

They run on this computer and need nothing installed. Except for the two that sort imports, they change no files.

| Command | What it does |
| --- | --- |
| `python -m siren.quality lint PATH` | Bare `except:`, leftover breakpoints, TODOs |
| `python -m siren.quality deadcode PATH` | Unused imports, and functions and classes that no file of the project uses |
| `python -m siren.quality complexity PATH` | Complexity of each function; above 10 is marked `[HIGH]` |
| `python -m siren.envtool diff` | Keys that `.env` and `.env.example` don't share (names only) |
| `python -m siren.imports --check FILE` | Whether the imports are in PEP 8 order |
| `python -m siren.imports FILE` | Sorts the imports, **changing the file** |
| `python -m siren.imports --comments pt FILE` | The same, with a comment above each group (`# Biblioteca padrão`, `# Terceiros`, `# Projeto`). `en` and `es` work too |

Before you sort imports, look at other files of the project. If their import groups have those comments, use `--comments` in the same language. A file that already has them keeps them without the option. Run it from the root of the project, on files inside it: that is how it tells the project's own modules from installed libraries.

Exit code 1 means that something was found. "Isn't used in this project" isn't proof: only Python files are searched, and something can be called by name from a template, a configuration file or another project. Check before you delete a function. Don't fix what these commands find outside the task you were given; mention it.

## Secrets and personal data

- What looks like a password, token or key is saved as `[hidden by Siren]`, by the name of the variable or the shape of the value. The real one is never written to disk, so there is no option to show it. A secret in a variable with an ordinary name can still get through.
- What the program prints in the terminal is **not** hidden. Never pass to `siren()` a password, a token, a whole request header, or the settings of the project.
- Emails, CPF and card numbers are saved in part (`a***@example.com`). Names, addresses, phones and other personal data are not hidden. Capture only the field you need, or a count.
- To find out if a key is missing from `.env`, use `siren_env_missing` or `python -m siren.envtool diff`. Don't open `.env`.

## When something doesn't work

| What you see | What to do |
| --- | --- |
| `NameError: name 'siren' is not defined` | Siren isn't enabled for this Python. Check that you are using the project's interpreter. If you are, it was probably created after the set up, as a new `.venv` is: ask the user to accept when Siren offers to enable it, or to run **Siren: Set Up for AI Assistants** again in VS Code. Don't install anything |
| `No module named 'siren'` | The same |
| `No Siren values here: SIREN_VSCODE_EVENTS isn't set` | The same |
| `Siren is off: ... says this is production` | An environment variable marks this as a production server. Don't turn Siren on there: run the code in development |
| `No values captured yet` | The line never ran, or it ran in another Python (a container, a remote machine). Put a call at the start of the function, or `@siren.trace` on it |
| Old values in the list | Run `python -m siren.values --clear` before the program |
| The type checker or linter says `siren` is not defined | Expected. Don't add an import: the call is going away |

Siren doesn't reach code that runs in a container, a remote machine or a deployed server. There, use what the project already has for logging.

## Before you say you are done

- [ ] The fix was confirmed by running the code, not only by reading it.
- [ ] None of your `siren` calls is left, and the user's are where they were.
- [ ] No `import siren` and no new dependency.
- [ ] The tests pass without Siren.
- [ ] You told the user what you found, with the values that show it.
<!-- siren:end -->
