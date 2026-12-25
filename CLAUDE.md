# CLAUDE.md — working on Stashy

This file is for Claude: the rules, map and pitfalls of this project.
`DEVLOG.md` is the app's development history, in order: each code decision
with a developer's reasoning behind it, written to teach (see "After each
piece of work"). `plans/` holds what is planned. Keep all three current. Don't copy one
into another. `CLAUDE.local.md` (gitignored) holds facts true only on the
user's computer: which stash holds real data, and the port. Read it too.

## What Stashy is

A local, single-user personal finance app, a simplified Quicken with a
squirrel mascot, aimed at younger users. It uses Django 6.1 on Python 3.14
with SQLite, and Waitress serves it (started by `Stashy.bat`). Each
**stash** is a fully separate database with its own 4-digit PIN and owner
name. The user is learning from this project, so explain the "why" in plain
terms.

## Hard rules

- **Stay inside this folder** (the scratchpad is fine for throwaway scripts).
  **Never run git on your own**, not even read-only commands that change
  state. The one exception: when the user says "go commit", stage the
  listed files and commit them with the agreed message (since 03/10/2026).
  Push only when the user asks for it. Never run any other git step: tell
  the user the exact command instead.
  **Nothing that costs money.** Free PyPI and CDN downloads are fine.
- **One stash holds real data** (named in `CLAUDE.local.md`). Back it up
  before any schema change or data fix with
  `finance.backup.backup_now(<stash dir>/db.sqlite3, <stash dir>, tag="before_…")`
  (it names the file `<stash>_backup_<tag>_<time>`, so two stashes never get
  the same name; the user asked, 03/10/2026), or use Settings → Back up now.
  Never a plain file copy. Never write to it for a
  demo. The `test` stash is disposable.
- **Everything committed stays free of personal data.** `DEVLOG.md`,
  `plans/`, `README.md`, this file, code comments and tests never name real
  balances or totals, payees, banks, places, account names or the real
  stash/owner. Write "the real stash", and use made-up examples ("Alex",
  "Lidl", "Groceries"). Personal specifics go in `CLAUDE.local.md` or
  nowhere.
- **Don't kill running processes.** The user's own Stashy runs on the
  `PORT` from `.env` (see `CLAUDE.local.md`). Test servers use a spare
  port, e.g. 8765.
- `.env` is the user's own file. Suggest changes to it, never make them.

## Commands

```
.venv\Scripts\python.exe manage.py test                          # full suite, ~85 s (1,635 tests on 24/12/2026)
.venv\Scripts\python.exe manage.py test finance.tests.test_reminders  # one module (audit: `test audit`)
.venv\Scripts\python.exe manage.py migrate --database <stash>    # one stash (Stashy.bat does all, with backups)
.venv\Scripts\python.exe manage.py reset_pin <owner name>        # real, visible action - ask first
.venv\Scripts\ruff.exe check .  /  ruff.exe format .      # must stay clean (pyproject.toml; it skips only the data folder `./stashes`)
.venv\Scripts\coverage.exe run manage.py test; .venv\Scripts\coverage.exe report
check.bat                                                        # ruff check + format check + full suite in one go (the user double-clicks it)
```

- `Stashy.bat` → `scripts/bootstrap.py`: install requirements, create
  `.env` (a copy of `.env.example` with a new `SECRET_KEY`; an empty key
  stops Stashy), back up and migrate every stash, run `collectstatic`, take the
  quarterly backup, then serve with Waitress. It opens the browser at
  `http://stashy.localhost:<PORT>/` (browsers resolve `*.localhost` themselves,
  and `base.py` always allows that name). Python can't resolve it, so code
  that calls the server itself uses `127.0.0.1`.
- Waitress doesn't auto-reload, so remind the user to restart Stashy.bat
  after code changes.
- `scripts/dev/` holds five developer tools (four since 17/11/2026,
  `js_checks/` since 19/12/2026), not part of the
  app, so no test scans them. Each says how to run it in its docstring;
  run them as `.venv\Scripts\python.exe scripts\dev\<name>.py`.
  - `rewrap_comments.py <root>`: lists comments and docstrings over 72
    columns; `--apply` rewraps them, and writes a file only after checking
    that its code is unchanged and its comments keep their words in order.
    Run `ruff format .` afterwards (it puts a one-line docstring's closing
    quotes back on the text line, so that line must fit in 72 with them).
  - `apply_edits.py <edits module>`: many exact-text edits across files
    (`EDITS = [(path, old, new)]`), each `old` must occur exactly once, a
    file with a mistake is left untouched, and each file keeps its own
    CRLF or LF endings.
  - `find_history_notes.py <root>`: dates, "Phase N", plan and finding
    codes inside comments and docstrings only (the rule is under
    "Comments and docstrings"). Tests legitimately keep their pointers.
  - `find_retelling_comments.py <root>`: comments whose words mostly
    appear in the code below them, a pointer for a human to read.
  - `js_checks/` (needs Node.js): checks for the plain JavaScript, which
    has no test framework here. `node scripts/dev/js_checks/run.js` loads
    the real files from `finance/static/finance/js` into a small fake page
    (`domstub.js`) and runs 43 checks; the two "exactly as before" ones
    need a copy of the older scripts as a second argument and are skipped
    without it. `.venv\Scripts\python.exe scripts\dev\js_checks\mutate.py`
    puts old bugs back into a temporary copy, one at a time, and fails if
    a check doesn't notice. Run both after changing a script, and add a
    check (and a row in `mutate.py`'s table) for new behaviour. They are
    not part of the app or of `manage.py test`.
- `requirements.txt` pins every library in `.venv`, also the ones other
  libraries pull in (its commented group, plan 07), so a fresh install gets
  the versions the tests ran with. `requirements-dev.txt` adds ruff and
  coverage. Stashy.bat reinstalls whenever `requirements.txt` changes.
- A plain `manage.py shell` sees the empty placeholder database. To reach a
  stash, run first: `from finance import db_router; from finance.stashes import
  registry; registry.ensure_registered('test');
  db_router.set_current_stash_alias('test')`.
- To read real data safely, open SQLite read-only:
  `sqlite3.connect('file:stashes/<stash>/db.sqlite3?mode=ro', uri=True)`.

## Architecture map

- `installer/`: the Windows program, the normal way of running Stashy since
  25/12/2026. `launcher.py` (data folders, upgrade, serve), `window.py`,
  `build.py` (`build.bat`; its own `.venv`), `install.ps1` (build.py turns it
  into the .bat), and `checks/` (window, port, installer, built program; run all
  four after a build, they are not in the test suite). Its settings are
  `stashy/settings/program.py`. Data is never in the program's folder:
  stashes in `Stashy data` beside it, the rest in `%LOCALAPPDATA%\Stashy`
  (the user, 25/12/2026: harder to delete by accident than Documents).
  `Stashy.bat` stays for working on the code.
- `stashy/`: `settings/base.py` (the app; every folder path is named once
  at its top: `STASHES_DIR`, `STATIC_ROOT`, `LOG_DIR`) and `settings/test.py`
  (picked by `manage.py test` itself: MD5 hasher, plain static storage, no
  log file). Also URLs, `storage.py` (fingerprinted static names that skip
  the vendored `.map` references), `key_range.py` (the one "can the database hold
  this number as a key?" check: `as_id()`, `SafeModelMultipleChoiceField` and the
  admin all call it) and `formats/en` (European formats).
- `SECURE_CSP` (`base.py`) is the Content-Security-Policy:
  a page loads only what Stashy serves, plus `data:` pictures (Bootstrap's
  CSS) and `style=`. The browser blocks the rest. Don't widen it for a new
  script or asset: serve the file from Stashy. A button that stops
  answering is worth a look at the browser console, for a "Content
  Security Policy" line.
- `DEBUG` defaults to off. Errors go to the console and to `logs/stashy.log`
  (rotating). `finance/templates/404.html` and `500.html` are the friendly
  pages (layout: `error_base.html`, beside them); the 500 page gets no
  context, so it uses only static files and plain links.
- `finance/`: the whole app.
  - `models.py`: Profile, Account, Category, Payee, Transaction,
    ImportBatch, Reminder, ExchangeRate, Reconciliation. One file, in
    sections with banner comments (Names, Profile, Accounts, Categories,
    Payees, Transactions, Imports, Reminders, Exchange rates,
    Reconciliations): a new model or helper goes in its section. It is not a
    `models/` package (the user's call, 13/11/2026): the models refer to
    each other, and a package would invite import loops.
    `TransactionQuerySet` (`in_range`, `reportable`, `of_kind`,
    `for_account`) is what every report query is built from. The reminder
    rules live on the model: `mark_entered()`, `skip()`,
    `apply_to_series()`; `Reminder.objects.not_done()` is the database's version of
    `status()`'s "paid or skipped". `payee_summaries()` gives the Payees page its
    figures.
  - `services/`: `accounts.py` (`open_account()` saves a new account
    with its opening-balance transaction, D1; `transfer()` makes a
    transfer's two legs, D7, and refuses the same account or two
    currencies: the Add account form, the welcome wizard, the admin's
    Add account and the Transfer form all go through them),
    `importing.py` (`read_file()` → `PendingImport`, `save_import()` →
    `ImportResult`, `import_file()` does both; raises `ImportFileError`. A
    missing date or account stops the file; a missing payee, category or
    amount is asked about, and the file waits in the local-memory cache for
    the answer, never on disk. One `ImportBatch` per account), `ofx.py` (`read_transactions()`: an OFX or QFX
    file's bank and card transactions, standard library only. A date with
    an offset is moved to UTC and the day is the one it lands on: that rule
    and the amount rule must not change, because the importer's duplicate
    check compares dates and amounts), `reconciliation.py` (`reconcile()`, raises
    `UnacceptedDifferenceError`, or `AmountTooBigError` for a gap or an
    opening balance over the limit) and `rates.py` (`RateTable`,
    `convert_balances()`, `fetch_latest_rates()`). Plain functions, no
    HTTP. Each one that writes runs in its own `atomic(using=<stash>)`. An import's Reconciled cell means
    reconciled unless it is blank, `n`, `no`, `false`, `0`, `u`,
    `unreconciled`, `uncleared`, or a "cleared" mark (`c`, `cleared`, `*`):
    only R-like values reconcile, since cleared only means the bank has it.
  - `views/`: one module per area (`dashboard`, `accounts`, `categories`,
    `payees`, `transactions`, `reminders`, `imports`, `exports`, `reports`,
    `settings`, `api`, `auth` for picker/login/forgot-PIN, `welcome` for the
    4-step wizard), plus `_helpers.py` (what several views share:
    `apply_sort`, `next_sort_keys`, `paged`, `safe_next`, `plural`, and the
    Transactions sort columns that the page and its export share. They have no leading
    underscore, since the module's name already says "internal"; a view
    never imports another view's private names). `finance/urls.py` imports
    the modules, not the views; there are no re-exports in
    `views/__init__.py`.
  - **A function view builds `context` first and ends with
    `return render(request, "<template>", context)`.** A value that is a
    calculation is worked out in a named variable above the context, and a
    key that only sometimes belongs is a plain `if` (or the page's own
    helper, like `_step_context()` in the welcome wizard). A test checks
    every `render()` call in `views/` (S42).
  - `filters.py` reads a page's filters from its address, once for the
    page and its export: `filtered_transactions()` (Transactions, built
    from `_transaction_date_range()` and `_category_filter()`) and
    `report_filters()` (Reports). A view or an export never reads those
    filters itself, so a downloaded file always matches the page. The
    range keys are constants beside `resolve_range()` (`DEFAULT_RANGE_KEY`,
    `EARLIEST_RANGE_KEY`, `CUSTOM_RANGE_KEY`): never type `"custom"`
    anywhere else (a test checks).
  - A memo is searched with `filters.memo_contains()` and a name through
    `name_key__contains`, never `icontains`: SQL's LIKE ignores case for
    A-Z only.
  - Ids read from a URL or a form go through `as_id()` / `as_ids()`
    (`ids.py`: plain ASCII digits that fit SQLite, else None), never
    `str.isdigit()` and never straight into a lookup: a bad id then answers
    like one that doesn't exist (404, a message, or the filter ignored). A
    lookup by None finds nothing. A multi-choice field uses
    `SafeModelMultipleChoiceField` (`forms/_base.py`), never Django's own: SQLite
    refuses an id over 2**63 - 1 in `pk__in`, and the subclass turns that into
    the usual "not a valid choice" error (plan 03, S106). A ModelForm's
    many-to-many field gets it through `Meta.field_classes`.
  - Transaction lists page at `TRANSACTIONS_PER_PAGE` (1,000) through
    `paged()`, only when the range is longer than a year or open (the
    account register always is). The count and total cover every page;
    exports ignore `page`. `paged()` ends every order with `-pk`, so tied
    rows never repeat or vanish across pages; the transactions export ends
    its order the same way (`ordered_with_ties_broken()`), so it matches
    the page.
  - Column sorting: `apply_sort()` takes a dict of column key -> list of
    field names, or of expressions. The Payment and Deposit headers sort
    their own side (keys `payment` and `deposit`, `AMOUNT_SORT_COLUMNS`):
    an expression that is NULL on the other side, written so ascending
    puts the biggest first, which `_order_by()` sorts with NULLs last in
    both directions. There is no shared `amount` key any more.
  - The Transactions table has fixed column widths (`stashy.css`, the
    `<colgroup>`): one line per row, long text cut off with "…" and shown on
    hover (a cell that changes must change its `title` too). Rows past
    `_FIRST_ROWS` wait in `<template data-later-rows>` and
    `transaction-rows.js` adds them; anything that needs every row calls
    `window.stashyShowAllRows()` first.
  - A list table that marks the clicked row has `data-row-mark`
    (`row-mark.js`, loaded on every app page): ↑/↓ move the mark, and the
    browser remembers it per page. A row is named by its `data-pk`,
    `data-cat-id` or first link, so give a new list's rows one of them.
  - The Transactions page's Edit mode: rows carry raw values as `data-`
    attributes, and `transaction-quick-edit.js` builds a row's controls
    from the one `<template id="quick-edit-controls">` as the row comes near
    the screen (`IntersectionObserver`; built rows get `.quick-edit-ready`).
    One class on the table, `.editing`, decides what shows (`stashy.css`).
    Never put per-row `<select>`s back in the server HTML (that was 8.10's
    slowness). A date box added by script calls `window.stashyDatepicker()`
    (it returns the picker); Edit mode does that on first focus. While
    editing, the filters' `<fieldset>` is disabled and the links that
    reload the page are locked (8.10b). A row saves when any control with
    `.quick-edit-cell` changes (the Payment and Deposit boxes have no
    `data-field`, so never key on that), one save at a time per row
    (`queueSave()`), and an empty amount is sent as empty so the form
    refuses it.
  - Date-range forms: a date box with `data-range-date` switches its
    form's `range` select to "custom" as you type (`stashy.js`), without
    submitting. Dates typed into a URL are read with
    `regional.parse_date()` (the stash's format, or YYYY-MM-DD).
    Transactions has "All dates" (`range=""`, ignores the date boxes)
    instead of Reports' "Earliest to date".
    A custom range on Reports (and its exports) must lie between the years
    1900 and 2100 and cover at most 100 years (`DateRangeFilterForm.clean()`,
    S93); a bad one shows the warning banner and the default filters. Stored
    dates have the same limits (`finance/limits.py`, see Domain rules).
  - **A report's table is built once**, by its builder in
    `report_tables.py` (`spending_table()`, ..., `watched_expenses_table()`),
    and the Reports page and its export both call it, so the two can't
    drift. A builder takes a `ReportInputs` (the filters `report_filters()`
    read, the `RateTable` and the profile, plus the few sums two reports
    share, each worked out once per page load; `views/_helpers.report_inputs()`
    builds it for the page and the export) and returns the table, or
    None when there is nothing to show. `report_tables.py` imports no view,
    form or Django (a test checks).
  - Report exports: one view, `exports.export_report`, at
    `reports/export/<slug>/`. A new one is a builder in `report_tables.py`
    and one entry in `REPORT_EXPORTS` (named arguments, one per line:
    `build`, `layout`, `filename`, and `amount_label`, `total_label` or
    `empty_message` only where they differ). `total_label` is the closing
    row's name, the one the page's table gives it ("Net" on Income & expense
    vs average).
  - The Reports page (`views/reports.py`) is a loop over `REPORT_CARDS`:
    one small function per report, which shapes that report's chart data
    (floats for Chart.js, the stat row's arrows) and returns the context
    keys its card in `reports/reports.html` reads. No two cards may add the
    same key (a test checks). A card does no report maths.
  - Reminders: every link from the list carries `?next=` with its filter,
    and the views go back there (`_list_url()`, `BackToListMixin`).
    `safe_next()` accepts only a path that starts with "/".
  - Settings: the page saves preferences; `check_rates`, `create_backup`
    and `save_watched_expenses` are their own POST URLs.
  - `tips.py`: the help-card tips (`*_TIPS`).
  - `markup.py`: `item_name()`, a name inside a sentence in italics (the
    `item_name` filter too), for messages built with `format_html`. A model
    a sentence names has `readable_name` (and `readable_kind`: "payee",
    "category", "account" or ""; a reminder also `series_name`). `__str__`
    stays the short form the audit log and admin show.
  - `forms/`: one module per area, like `views/` (`accounts`, `categories`,
    `payees`, `transactions`, `reminders`, `imports`, `filters` for the
    date-range form Transactions and Reports share, `settings`, `auth`), and
    `_base` for what they share (`BootstrapFormMixin`, `DateInput`,
    `PlausibleDateField`, `SafeModelMultipleChoiceField`,
    `use_regional_dates`). `forms/__init__.py` re-exports nothing: import the
    real module (`from ..forms.accounts import AccountForm`). A plain `Form`
    takes its Bootstrap classes from `BootstrapFormMixin` as a ModelForm does
    (`control_size = "sm"` for a filter bar); no form styles itself by hand.
    In `forms/auth.py`: `PinField` and
    `PinConfirmMixin`: every PIN box uses `stashes.security.pin_validator`.
    A page that asks for the PIN again while logged in uses `CurrentPinForm`,
    which checks it
    through `security.check_pin()`, so wrong PINs count toward the lockout;
    reaching it logs out (`views/settings.py`, `_log_out_after_lockout()`).
    `check_pin()` takes its own write lock and re-reads the lockout, PIN and
    recovery code first (`request.stashy_profile` is read before the request's
    lock), and checks through `_check()`, which never re-saves the hash (a
    re-save would log you out). `backup_now()` never overwrites a backup. For the same reason, forms that
    edit the Profile save only their own columns (`ProfileColumnsOnlyMixin`).
  - `reporting.py`: all report maths. `_totals_by_category()` is the one
    place amounts are added up per category (converted, signed): a new
    report calls it, it never writes the loop again. A page-wide warning
    like `currencies_without_a_rate()` lives here too, not in a view. `currency.py`: the currency list and
    `format_money()`, plain data that imports no model (a test checks);
    the rates are in `services/rates.py`. `money.py`: Decimal helpers,
    `parse_amount`.
    `limits.py`: the limits on stored dates, numbers and amounts (see
    Domain rules).
    `regional.py`: date and number formats per user.
  - A stash's data can be moved (Settings → Data folder,
    `stashes/location.py`). Its folder under `stashes/` then holds
    `location.txt`; `registry.stash_path()` is the data folder,
    `stash_entry()` the folder under `stashes/`. Never open a stash whose
    `data_is_missing()`: SQLite would create an empty database. A request
    holds its stash through `stashes/gate.py`, and a move closes that gate,
    so nothing is saved into the database left behind. What every
    launch does to each stash is `stashes/upkeep.py`, shared by
    `bootstrap.py` and the program.
  - `stashes/` package: `registry.py` (stash folders, aliases,
    `create_stash()`, `restore_stash()` = restore + migrate, keeping
    today's PIN, recovery code and lockout (the user's call) and refusing an
    empty or damaged backup before anything is replaced, owner names,
    `reset_pin_directly()`; a stash's folder name is made from its owner name
    and doubles as its connection alias, so the reserved names in
    `folder_names.py` (`default`, the picker's placeholder, and Windows
    device names like `con`) get the "-2" suffix a duplicate gets, S105. What
    counts as a stash is `folder_names.stash_folders()`, used by
    `list_stashes()` and by `scripts/bootstrap.py` (S110): a hand-made folder
    with a reserved name isn't one. `folder_names.py` and the `__init__.py`
    files above it are standard library only, because bootstrap imports them
    before Django is configured (a test checks, for `backup.py` too), so any
    new rule about which folders are stashes goes there) and `security.py` (PIN rule, lockout, recovery
    codes; a right recovery code works during a lockout). `security.set_pin()` is the one
    place a PIN is saved, and it checks the rule. `restore_stash()` runs under one lock
    (one restore at a time) and refuses a call inside a transaction on that stash.
    `StashError` is in `stashes/__init__.py`. `registry` imports
    `security`, never the reverse. `text.py`: `possessive()`.
    `db_router.py`, `middleware.py`,
    `backup.py` (standard library only, since bootstrap imports it before
    Django; copies go through SQLite's backup API, never a file copy).
    A stash's folder layout is named once: `backup.backups_folder()` for the
    backups folder, `folder_names.DB_FILE_NAME` for the database file (never a
    bare string).
  - `starter_categories.py` reads `starter_categories.xlsx`, which sits
    beside it in `finance/` (S70, 16/11/2026). A new
    subcategory always takes its main category's type: create it with
    `Category.create_subcategory()`. `Category.objects.main_categories()`
    = top-level, never a transfer category.
  - `templatetags/stashy_format.py`: the `money`, `moneyc`, `sdate` and
    `diff_tint` filters.
  - `templates/finance/`: a folder per area (`accounts/`, `categories/`,
    `dashboard/`, `imports/`, `payees/`, `reminders/`, `reports/`,
    `settings/`, `transactions/`, `welcome/`), each page keeping its full
    name (`transactions/transaction_list.html`). A new page goes in its
    area's folder. At the top sit the two frames, `base.html` (the app, with
    the sidebar) and `mascot_base.html` (the squirrel and a card: the picker,
    the PIN pages, the welcome wizard and the error pages, each with the
    light/dark switch), and the two pages every area uses
    (`form_page.html` for an add or edit form, `delete_page.html` for an
    "are you sure"); a test lists them. A form that needs more extends
    `form_page.html` and fills its `form_top` block
    (`reminders/reminder_form.html`). `includes/` holds only pieces
    several areas use. Thin layouts sit with their pages:
    `welcome/welcome_base.html`, and `error_base.html` beside `404.html`
    and `500.html` (Django finds those two by exact name).
    `registration/` stays, because Django's login looks there.
    `mascot_base.html` uses nothing from the context: the 500 page gets none.
  - **A form field is drawn by `includes/form_field.html`** (label, box,
    help and errors). A hand-laid field (the reconcile page, the payee box,
    the category dropdown) uses `includes/field_help.html` and
    `field_errors.html`: all three give the help and error elements the ids
    Django's `aria-describedby` names, so never write `{{ field.errors }}`
    loops of your own. A help or label text belongs to the form, not the
    template. `test_pages.py` (`accessibility_gaps()`) fails a page with a
    control or button that has no name, or a `for=`/`aria-*` that points at
    nothing.
  - **JavaScript lives only in files** (`static/finance/js/`): no inline
    `<script>`, no `on…=` attribute and no `javascript:` link in a template
    (a test checks; the Content-Security-Policy relies on it). A page
    asks a script for something with a `data-` attribute:
    `data-auto-submit` (a filter that sends its form when it changes),
    `data-confirm="Question?"` and `data-select-all="name"` (`stashy.js`),
    `data-payee-autofill` (`payee-autofill.js`), and, set on a field by its
    form class, `data-options-follow`, `data-disables`, `data-hide-rows` and
    `data-unit-follows` (`forms.js`, which `form_page.html` loads; another
    field is named by its form field name). Data a script reads from the
    page goes in with `json_script`, never `|safe`. `theme-init.js` is the
    one script in `<head>` (it sets the theme before the page paints, and
    gives `stashyThemeColor()` for the browser's `theme-color`).
    `stashy.js` gives `stashyGetJson()`, the one GET for a suggestion list:
    null for any failure.
    `format.js` (`stashyNumber()`, `stashyMoney()`) loads on every app page;
    Chart.js and `charts.js` load only where there is a chart (the dashboard
    and Reports, through `includes/chart_scripts.html`). Cancel on a form
    or delete page is a real link, `{{ cancel_url }}`, which the view gives
    (`CancelLinkMixin` for the class views): never `history.back()`.
- `docs/`: the public online demo that GitHub Pages serves (21/12/2026):
  saved copies of real pages with made-up data, plus copies of the static
  files and a `demo.js` that blocks anything needing a server. Generated:
  never edit it by hand, and never build it from a real stash. It is a
  snapshot, so rebuild it after a visible change the user wants shown.
- `audit/`: signal-based audit log (every save and delete of finance
  models). `audit.context.system_action(reason)` marks automatic changes;
  `audit.context.audit_suspended()` writes nothing for this request only
  (never disconnect the signals: that is process-wide). The audit app
  imports nothing from `finance` (a test checks); its admin takes one mixin
  from the project package, `stashy.admin_mixins`.
- **Multi-stash routing:** the session's `stash` → `StashSelectionMiddleware`
  → a ContextVar in `db_router` → `StashRouter`. `db_router.use_stash(alias)`
  sets it for a block and puts back the previous one afterwards.
  - `default` is `_picker.sqlite3`, an empty placeholder.
  - Every stash is its own connection alias named after its folder.
  - Sessions are signed cookies, because they must work before a stash is
    chosen. A login ends when the browser closes
    (`SESSION_EXPIRE_AT_BROWSER_CLOSE`, the user's call, 14/11/2026).
  - `transaction.atomic()` and `on_commit()` go to `default` unless given
    `using=<stash alias>`; use `router.db_for_write(Model)`. The router
    doesn't choose a transaction's connection.
  - Stash aliases have `ATOMIC_REQUESTS=False`. `StashAtomicRequestMiddleware`
    (last in the chain, in `process_view`) wraps the view in a transaction on
    the *active* stash only. A view that must not hold the write lock (network
    calls, backup, restore) uses `@transaction.non_atomic_requests` and wraps
    any writes of its own in `atomic(using=...)` (see `check_rates`).
- **Login by default:** Django's `LoginRequiredMiddleware`. A page that must
  work without a login (picker, PIN login, forgot PIN, logout) is marked
  `@login_not_required`. A class view that overrides `dispatch()` loses the
  mark its parent had, so give it again with `method_decorator`. A new view
  needs no login decorator.
- Middleware chain: StashSelection → Auth → LoginRequired → RequireStash (picker or the
  last-stash cookie, which is unsigned, so it counts only if `registry.is_stash()` finds
  its exact name; the session's stash is checked the same way) → AuditContext → RegionalPreferences (sets
  `request.stashy_profile`) → RequireSetup (welcome wizard) → … →
  StashAtomicRequest.
- Exports: pass real values (`Decimal`, `date`, `None`) to
  `_export_response()` (`views/exports.py`, which holds the writers),
  never `str()`. The writers format them, escape
  formula-like text in CSV and keep text as text in XLSX, where they also drop
  the control characters a worksheet can't hold (openpyxl refuses the cell, so
  one odd memo was a 500 page; S107).
- `/admin/login/` redirects to the stash PIN login (`admin_login`), so the
  lockout covers every login, and `/admin/password_change/` to Change PIN.
- Every `ModelAdmin` carries `stashy.admin_mixins.HandMadeRequestMixin`,
  so a request no admin page sends isn't a 500 page: a value in a list's
  address that SQLite or the calendar can't hold redirects to the plain
  list and is logged (S112); `regex`, `iregex` and `range` lookups in an
  address are refused with a 400 (S115); an autocomplete dropdown skips a
  selected value that can't be a key, whether it came from the Add
  page's address or a form posted again with errors (S113); a bulk
  action with such an id warns and changes nothing (S114). The
  finance admins get it through `StashyModelAdmin` in `finance/admin.py`,
  which also has the History redirect; a test checks that every registered
  admin has it ahead of `ModelAdmin`, so a new admin class inherits
  `StashyModelAdmin`.
- Secrets shown once (a new recovery code) go in the local-memory cache,
  never the signed-cookie session.
- "Does this link stay on this site?" is answered by `same_site.stays_on_this_site()`
  only (`safe_next()` and the stash middleware call it); a test fails for any other call
  of Django's `url_has_allowed_host_and_scheme`.
- Tests: `finance/tests/test_<area>.py`, one module per area, named after the
  code they test (`views/<area>.py`; `reporting.py` → `test_reporting.py`,
  `filters.py` → `test_filters.py`, `report_tables.py` →
  `test_report_tables.py`, while the Reports page is `test_reports.py`; the reminder rules on the
  model → `test_reminder_rules.py`, while the Reminders pages are
  `test_reminders.py`; Django settings, logging and code-wide rules →
  `test_project.py`), plus `audit/tests.py`.
  - `settings/test.py` makes a temporary `STASHES_DIR` per run holding one
    stash, `settings.TEST_STASH` ("tester"). `apps.py` registers it like any
    stash; its database is the runner's in-memory one. The folder is deleted
    at exit (`atexit`), so a `-Wa` run ends with no `ResourceWarning`. App
    code never asks whether it's under test (a test checks).
  - `finance/tests/base.py`: every database test derives from `StashTestCase`
    (or `LoggedInTestCase`, `LoggedInWithAccountTestCase`,
    `LoggedInAsSuperuserTestCase`, `AlexsStashTestCase`). Its queries go to the
    test stash and its client starts with that stash chosen, so requests run
    the real middleware. `default` is off limits unless a class adds it to
    `databases`, so a test's own `atomic()` needs `using=settings.TEST_STASH`.
    Shared test helpers live there too (`LEAKED_TEMPLATE_SYNTAX`,
    `leaked_syntax_in()`, `csv_rows()`, `csv_upload()`, `post_import()`,
    `get_and_count_queries()`, `ofx_file()`, `imported_modules()`,
    `StarterCategoriesFileMixin`): a test module
    never imports from another test module, so a second copy of anything goes
    here instead.
  - Build shared data in `setUpTestData`; log in (and anything about the
    client, mocks or temp files) in `setUp`.
  - `TemporaryStashesMixin` gives a test extra real stash aliases in a temp
    folder, registered the way the app does it: `make_stashes()` first, then
    `create_stash(owner, pin)` for a whole one (it allows the alias, and
    unregisters and deletes the stash afterwards). A class that needs one
    stash for all its tests builds it once in `setUpClass` and copies it back
    in `setUp` (`ResetPinCommandTests`), since migrating is the slow part.
  - `RenderCheckTests` (`test_pages.py`) visits every URL name in
    `finance/urls.py`. A new URL name must render as an HTML page or go on its
    `NOT_A_PAGE` list with a reason (JSON, a file, POST only); otherwise the
    test fails. It also fails on leaked template syntax, `{{` and `}}`
    outside `<script>` blocks included.

## Domain rules (settled with the user; don't change them silently)

- Money is always `Decimal`. SQLite sums decimals as floats, so quantize
  every aggregate with `money.to_cent()`: a balance, a page's total, a
  payee's total (a plain `.quantize(CENT)` rounds half-even and keeps a
  `-0.00`). Floats only at the JSON/chart boundary.
- An opening balance is a real transaction (D1), so a balance is simply the
  sum of transactions. Every account owns one `[Account name]` Transfer
  category (D7).
- Transfers and opening balances never count as income or spending. **A
  category's type decides income vs. spending, never the amount's sign.**
- Report maths adds a category's amounts **signed** and flips the sign
  once at the end, through `reporting._as_shown()`: a refund shrinks its
  category, one that beats the spending shows negative (spent 40, refunded
  100 = -60, the dashboard's rule), and a refund-only month's spending is
  -50 (S50, 14/11/2026). Never `abs()` in report maths; income keeps its
  sign.
- Transaction numbers are one sequence shared by every account and restart
  each year (D9). They are editable, and duplicates are allowed.
- **Stored values have limits** (`finance/limits.py`, 19/11/2026): a date
  from 1900 to 2100, a reminder interval of at most 120, a transaction
  number of at most 999,999,999, an amount of at most 9,999,999,999.99,
  an exchange rate that fits its column. A model column carries them as
  validators, so every ModelForm and the admin get them; a plain form's
  date box is a `PlausibleDateField` (a test fails for a date column or
  a plain-form date box without the limit). The importer counts a row
  outside them as unreadable (a Num over the limit is "no number"),
  `parse_amount()` returns None for a too-big amount, and a rate or a
  date fetched from the network is checked before it is stored. They
  apply on save and import only: a stored row outside a limit still
  lists and reports, and asks for a value inside it when someone saves
  it. `Transaction.next_number()` leaves out a stored number above the
  limit and never goes past it. A new limit is a constant and a
  validator there, not a copy elsewhere (the money and rate column sizes are
  `AMOUNT_MAX_DIGITS`, `AMOUNT_DECIMAL_PLACES` and `RATE_*`; a test fails for a
  literal `max_digits=`). SQLite doesn't enforce
  `max_digits`, so a number too big for its column that gets stored
  breaks every page that reads it: a sum of two amounts is checked too
  (`reconcile()` refuses a gap or an opening balance over the limit).
- Payees and categories that differ only in upper/lower case are the same
  one. The spelling already saved wins (decided 27/09/2026). The database
  enforces it through a hidden `name_key` column (`models.name_key()`, a
  `casefold()`, set by `save()`). Look names up with
  `Payee.objects.named()`/`.resolve()` or `name_key=name_key(x)`, never
  `name__iexact` or `Lower()`: SQLite folds only A-Z, so Cyrillic slips past.
  Sort on `name_key` too (dropdowns, the Payee and Category columns,
  `Meta.ordering`), never on `name` or `Lower(name)`; in Python use `name_key` or
  `category_name_order()`, never `.lower()`. The system payees are
  recognised through it: `Payee.is_system`, `Payee.SYSTEM_KEYS`.
- The one-level subcategory rule and the duplicate-name messages live in
  `Category.clean()`/`Payee.clean()`, so forms and the admin share them.
- Reports convert through `RateTable` (main currency, latest known rate).
  The vs-average reports need at least two earlier periods ("No earlier
  data to compare with." otherwise). Within them, empty periods count as
  real zeros, and a category with no earlier activity averages **0**
  (plan 04 R6, 03/10/2026, replacing the 16/09 "no average" rule). Rows
  carry `no_earlier_activity`: the page shows "—" for that average but
  fills in the difference and draws the dot at 0, and the export writes
  0.00. For a main category, its subcategories' earlier activity counts.
- `save()` side effects run only when they matter: `Account.save()` syncs
  its transfer category for a new account or a changed name;
  `Reminder.save()` regenerates occurrences on a full save or when
  `update_fields` includes a `SCHEDULE_FIELDS` name. Regeneration drops
  only previews: open occurrences dated from the earlier of the old and
  the new due date (`save()` reads the stored one first). An open
  occurrence before that is an unpaid earlier period and stays (S51).
- Imports go at the top of the module. One that must stay inside a
  function gets a `# Imported here: <why>` comment (a test checks `finance`, `audit`,
  `stashy`, `scripts` and `manage.py`, nested imports too).
  They sit in four groups, Python's own, Django, other libraries, then
  Stashy's own, with two blank lines after the last one (ruff's `I` rule
  enforces it: `ruff check --fix .` sorts). No group labels: the sorter
  would misplace them.
- Code that changes audited data goes through model `save()`/`delete()`,
  never `queryset.update()`/`bulk_create()`, and automatic logic runs inside
  `system_action("reason")`.

## Comments and docstrings

- A module starts with a docstring: what it is for and what it must not
  do. Keep a comment that explains something you can't see from the code
  (the reason, a trap); trim one that retells the next lines; never strip a
  docstring.
- Application code describes a rule in words: no dates, no "Phase N", no
  plan or finding codes (S75, R4, L1) and no "the user's call". That history
  is DEVLOG.md's. D1 to D10 are the exception, the names of settled rules.
  A test's docstring may start with the plan item it came from, as
  `finance/tests/__init__.py` explains.
- Comments and docstrings wrap at 72 columns (ruff's W505, `max-doc-length`
  in `pyproject.toml`; code lines may run to `line-length`). A one-line
  docstring has to fit in 72 with its quotes, because `ruff format` keeps
  the closing quotes on the text line. A dash used as punctuation (" - ")
  must not start a line, where it would read as a bullet.
- Code lines wrap at 99 (`line-length`: PEP 8 lets a team agree on up to
  99, no more; S43, 20/11/2026). `ruff format` does the wrapping. A line it
  can't split (E501) gets one of two fixes, never `noqa: E501`: a long message
  or help text becomes adjacent string literals split at a space, and a
  long f-string gets its calculation in a named variable above it.

## UI conventions

- Dates are DD/MM/YYYY, weeks start on Monday, amounts look like
  `10 000.50`, and the time zone is Europe/Sofia. These are defaults: each
  stash's Profile can override them, so always format through `regional` or
  the template filters (`sdate`, `moneyc`), never with a hard-coded
  `strftime`. That rule is for complete dates (day, month and year, as
  on Transactions). Short, decorative dates chosen for a page's look may
  keep a fixed style: the dashboard's "Thursday, 12 November", "Since 1
  November" and Due-soon tiles, and Reports' weekly columns ("28 Sep")
  (the user, 12/11/2026). Show times only where they matter (import
  history, audit log). "Today" is `timezone.localdate()` (the stash's time zone), never
  `date.today()`; only `backup.py` uses the computer's clock (a test
  checks).
- **Each page keeps its own agreed filter defaults.**
  - Transactions: "This year" (also for a `?range=` it doesn't know).
  - Reports: This month · no subtotal · Last 3 periods · All accounts.
  - Reminders: "This month".
  Never change or harmonize them without agreement.
- Charts colour by meaning: green income, red expense, blue net
  (`--stashy-net`). Stacked pieces are split by `--stashy-chart-line`, which
  also draws the average dots. There's no category palette except where
  series need their own identity (Watched-expenses lines, the dashboard
  donut). A category with no earlier activity gets its average dot at 0
  (R6); only the "No earlier data" case draws no dots.
- The report titles in `reports/reports.html` are the user's own wording. Never
  rewrite them.
- Use `stashy.css` tokens only: a colour is written in the two token blocks
  at the top of the file, never in a rule (a test checks). Everything must
  work in light and dark mode, and no asset may load from the internet (a
  test enforces this). Popovers open on hover and focus.
- Polish (empty states, copy, spacing, symbols vs. codes) is Claude's to fix
  without asking. Ask only about genuine forks that change behaviour or data.

## How the user works with Claude

- **Plans:** `plans/NN_*.md` are numbered and never deleted, and
  `plans/README.md` indexes them. `plans/` and `DEVLOG.md` are committed
  (since 27/09/2026), so the personal-data rule above applies to them.
  - 01, upgrade plan: done.
  - Renumbered on 10/10/2026 so the numbers follow the order of the work.
    Older DEVLOG entries and plan 02 use the old numbers (their "plan 03"
    is today's 04, their "plan 04" today's 06). On 23/10/2026 the .exe plan
    moved again, from 05 to 06, to make room for the admin plan, so
    entries from 10/10 to 22/10 call the .exe "plan 05";
    `plans/README.md` explains.
  - **02, architecture cleanup:** F1–F58 findings, 8 phases, all done
    (05/10/2026). Item 3.6 closed as saved for later and moved to plan 03's
    last phase (10/10/2026).
  - **03, structure review** (the developer's side, making the code fit):
    S1–S148 in 6 phases: Phases 1 to 5 are done (Phase 4 on 27/11/2026;
    Phase 5 in parts A and B on 19/12/2026, C on 21/12/2026 and D on
    24/12/2026, when the Content-Security-Policy began to block), 6 is
    planned only.
    Start a phase, or a part of one, when the user names it.
    Q1 (S7) is answered yes; Q2 (S9, Content-Security-Policy) is answered:
    report-only first (21/12/2026), then blocking (24/12/2026). "Add to
    03: …" (something odd in
    the code) means file it as the next S number, check it against the code
    and propose a phase, but don't start it. While the user reads the code
    file by file (since 24/10/2026), everything they ask for during that
    read goes into 03 the same way, even a change they'd see on screen, and
    nothing gets fixed until they say so. **Phase 6 (migrations in git
    and the user's `git rm -r --cached staticfiles .idea`) always stays the
    last phase:** new phases go before it.
  - **04, fixes and changes plan** (the user's side: what they see and
    use): collects the user's bugs and changes until plan 03 is done.
    "Add to 04: …" means file it and don't start it, unless the user says
    "fix R<n> now".
  - **05, the admin's look:** Stashy's fonts and colours for Django's admin,
    still recognisable as the admin (bark-brown top bar, gold "Admin" tag),
    and one light/dark switch shared with the website. 2 phases, planned
    only; comes after 04, but start a phase when the user names it. "Add to
    05: …" (something about the admin) means file it as the next AD number
    and don't start it.
  - **06, Windows .exe packaging:** idea stage, starts after 05. Don't
    start it, but keep new folder paths (data, logs) defined in one place
    in the settings, so moving them out of the program folder stays easy.
  - **07, dependency upgrade:** Python 3.12 → 3.14, Django 6.1 → 6.1.3,
    every library pinned; done 14/11/2026. It ran before 03, so its number
    is out of order. The old environment waits in `venv.bak` (gitignored)
    until Stashy has run fine for a couple of weeks.
- **Big requests:** fold them into the plan first, and ask genuine forks
  as a short numbered list. Implement only once the user names the phase.
  When the user hands a technical choice back ("your call"), decide it, mark
  it "Claude's call" with a one-line reason in the plan, and mention it
  once.
- **After each piece of work:**
  - Tick the plan's checkboxes.
  - Add a DEVLOG.md entry: what changed, the developer's reasoning behind
    each code decision, and a short teaching note. Entries follow the
    app's development in order and are never rewritten afterwards. Code
    that later changes or disappears stays in its old entry; a later entry
    says why it went. "The user asked for it" is reason enough (the user,
    10/10/2026).
  - Keep README.md accurate for anything the user can see.
  - Update this file if the architecture or the rules changed.
  - List the new files the user needs to `git add`. Migrations are kept
    out of git for now (the user's choice, 01/10/2026; `.gitignore` has
    `**/migrations/*.py`), so don't list them. Discussion parked in plan 03's
    last phase (it was plan 02's item 3.6).
  - Report, and let the user choose what comes next. The report ends with
    **"What to check"**: every change the user can see or should try
    themselves (page, what to do, what they should see). Write "nothing
    visible" when that's true. (Asked for 03/10/2026.) When the change
    affects how pages look, its last line is
    `Worth a visual check: <pages> - run /visual-check <pages>` (24/10/2026).
  - Suggest a commit: a short **Summary** line and a short **Description**
    (Copilot-style: one sentence or a few short bullets). The description
    starts with "Plan N, Phase M:", plus ", Part X" only when the phase
    really was split into parts. Never add a `Co-Authored-By` line. List
    the exact files the commit will include right with the message. Run
    `git` only after the user says "go commit" (see the git rule above).
- **The user writes dates as DD/MM/YYYY**, and so should plans and DEVLOG.

## Verification (no browser, except /visual-check)

- Run the full suite and report its real result, and keep `ruff check .`
  and `ruff format --check .` clean.
- A change to static files or `STORAGES` needs the real `collectstatic`
  (Stashy.bat runs it at every launch; if it fails, Stashy doesn't start).
  Never into the live `staticfiles/`: use a scratch `STATIC_ROOT`.
- For front-end work, fetch the rendered HTML with the test client and read
  it. Look for leaked `{#`, `#}`, `{%` or `%}` (Django's `{# #}` comments
  are single-line only; a multi-line one renders as visible text). Never
  claim a visual result: say it's untested visually, and end "What to
  check" with the visual-check line. Bootstrap's table-cell background
  and text colour beat a lone class, so scope rules like `.table td.x`.
- **A browser only through `/visual-check`,** which only the user starts.
  It runs the visual-checker agent, the one agent with a browser (it needs
  Node.js). On Stashy it must:
  - never run `Stashy.bat` (it backs up and migrates every stash), and
    never touch the user's own Stashy on `PORT`;
  - start its own throwaway server, with DEBUG on so pages use the current
    static files rather than the last `collectstatic` build:
    `DEBUG=True .venv/Scripts/python.exe manage.py runserver 127.0.0.1:8765 --noreload`
    (Git Bash syntax). The variable beats `.env` for that one process only,
    and `--noreload` keeps the server to one process, so stopping it is
    clean;
  - choose only the `test` stash in the picker, and type a PIN only there:
    wrong PINs count toward a stash's lockout. The `test` stash's PIN
    belongs in `CLAUDE.local.md`; without it, stop at the PIN screen and
    say so.
- "Everywhere" claims need a grep for the raw pattern (e.g.
  `Category.objects`), not just for callers of the shared helper.
- Line numbers in plans drift. Search by function name.

Last upgrade check: 14/11/2026
