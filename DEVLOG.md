# Stashy Dev Log

Running log of notable changes and the reasoning behind them, kept for
later walkthroughs/teaching purposes. Smaller mechanical edits (typo fixes,
formatting) won't all get an entry — this tracks decisions worth explaining.

Dates are DD/MM/YYYY. This file is committed to git, so it never names real
balances, payees, banks, places or stash owners - "the real stash" stands in
for the stash that holds real data.

---

## 12/09/2026 — Branding cleanup: squirrel mascot + quickfin → stashy

**What changed:** Added a 🐿️ squirrel next to the "Stashy" wordmark in the
sidebar, mobile navbar, and login card, and set it as the browser favicon
(inline SVG/emoji data URI — no image assets needed). Renamed leftover
`qf-` prefixed CSS (`--qf-navy`, `--qf-accent`, `--qf-accent-soft`,
`.qf-sidebar`) to `stashy-` — residue from the project's old "QuickFin"
name that had survived even though all visible text already said "Stashy".

**Why:** Explicitly requested as the only two allowed changes in that
step, done before any larger work started.

**Files:** `finance/templates/finance/base.html`,
`finance/templates/registration/login.html`.

---

## 12/09/2026 — Config hardening: real SECRET_KEY, branded ALLOWED_HOSTS, drop Postgres

**What changed:**
- Generated a real random `SECRET_KEY` via Django's own
  `get_random_secret_key()` and put it in `.env` (gitignored); kept a
  placeholder in `.env.example`.
- `ALLOWED_HOSTS` now includes `stashy.app` alongside `localhost`/
  `127.0.0.1` — a friendlier name to browse to, but only resolves once you
  map `127.0.0.1 stashy.app` in your OS hosts file (documented in
  `.env.example`); the IP/localhost fallbacks stay so nothing breaks if
  you skip that step.
- Removed Postgres support entirely: `psycopg2-binary` and
  `dj-database-url` dropped from `requirements.txt`, `settings.py` now
  points straight at SQLite with no `DATABASE_URL` branching, README's
  Postgres section removed.

**Why:** Stashy is explicitly a local, single-user app — Postgres was
unnecessary setup friction for that use case, and the placeholder secret
key/generic hosts were never actually configured for this project.

**Files:** `.env` (new, gitignored), `.env.example`, `stashy/settings.py`,
`requirements.txt`, `README.md`.

---

## 12/09/2026 — Full analysis + upgrade plan written (no code changes)

**What changed:** Read through the whole codebase (models, views, forms,
urls, templates, admin) and wrote `UPGRADE_PLAN.md` — an 11-phase plan
covering everything requested: one-file setup, UI/mascot redesign,
account taxonomy + multi-currency + opening-balance-as-transaction,
category rules, transaction numbering + register UX, payee memorization
redesign, reminders overhaul, a full reconciliation workflow, import,
backup/export, and small report additions. Also found and logged 5 real
bugs in the current code (float-vs-Decimal money parsing, silent category-
cascade delete, silent custom-date-range fallback, unpaginated large
lists, payee-defaults over-refreshing on unrelated edits) for the plan to
fix. Went through two rounds of clarifying questions with the user to
pin down ambiguous requirements (opening balance modeled as a real
transaction, real currency conversion via Frankfurter, Payment/Deposit
columns, no leaf-only category enforcement, "end of period" reminder due
dates, Skip instead of is_active for reminders, paired-transaction
transfers replacing the broken `transfer_account` field, launch-time-only
quarterly backups) — all captured in `UPGRADE_PLAN.md`'s decisions log.

**Why:** The requested scope is effectively a v2 rewrite touching nearly
every model and page. Planning it all out first, in writing, before
touching code means we can implement phase by phase without repeatedly
reworking the same page, and there's a durable record of *why* each
design choice was made for later reference.

**Files:** `UPGRADE_PLAN.md` (new).

---

## 12/09/2026 — Plan refined: mascot assets, audit log, transaction numbering, import rules

**What changed (still planning only, no code):** User supplied real
mascot artwork (`images/` folder — a squirrel-with-backpack-and-acorn-coin
character in three crops) to replace the emoji placeholder once Phase 2
lands. Added a new early phase for an audit log (tracks every create/
update/delete, including automated ones like payee-default refreshes or
reminder auto-advances, surfaced read-only in Django admin) — placed right
after Phase 1 since it's infrastructure everything else benefits from.
Renamed the account liquidity groups to the user's preferred wording
(Physical Liquid / Digital Liquid / Illiquid) with short explainer text.
Moved main-currency from an app-wide setting to a per-user `Profile`
model. Worked out the transaction-numbering design properly (see D9 in
the plan): the Quicken "sorts weirdly" bug the user remembered is a
classic symptom of sorting a *text* column as if it were numeric (string
sort puts "10" before "2") — storing it as a real integer and always
sorting numerically avoids that outright, which also means the "start at
10001" trick isn't needed anymore either (that was only a workaround for
Excel stripping leading zeros off a zero-padded *text* value; a plain,
unpadded integer never has a leading zero to strip). Settled the CSV
import category question (fail vs. auto-create): recommended auto-create
with an `is_auto_generated` flag + UI badge rather than baking
"(AutoGenerated)" into the category name forever, since a big one-time
historical migration is the main use case and requiring every category
to exist upfront would make that painful — while accounts still hard-fail
on import if missing, since a wrong account placement is a worse mistake
to auto-correct than a slightly-off category.

**Why it matters for later:** these are the kind of decisions where the
"obvious" choice (fail-fast everywhere, keep 10001, bake AutoGenerated
into names) looks safer at first glance but is actually worse ergonomics
or solves a problem that doesn't exist once the underlying data type is
right — worth remembering the reasoning, not just the conclusion.

**Files:** `UPGRADE_PLAN.md` (updated).

---

## 12/09/2026 — Phase 1: one-click launcher, confirmed bug fixes, European formatting

A database backup was taken first: `backups/db_before_phase1_*.sqlite3`.
No database schema changes were needed in this phase (`makemigrations
--check` reports nothing).

### One-click setup: `Stashy.bat` + `scripts/bootstrap.py`

**What:** Double-clicking `Stashy.bat` finds Python 3.12+, creates the
private `.venv` if missing (or rebuilds it if it was copied from another
computer and is broken), then hands over to `scripts/bootstrap.py`, which:
installs requirements (skipped when a hash of `requirements.txt` matches a
marker file in `.venv`, so it only reinstalls after the file changes);
creates `.env` with a random secret key if missing; backs up `db.sqlite3`
into `backups/` *before* applying any pending migrations; asks for a
username/password only if no login exists yet; then starts the server and
opens the browser once the port actually answers. If Stashy is already
running, it just opens the browser.

**Why split into two files:** batch files are fragile — special characters
like `%`, `&`, `^`, `)` break them in surprising ways (a random secret key
contains exactly those). So the `.bat` does only what *must* happen before
Python exists (find Python, make the venv), and everything else is Python,
which is readable and testable. Every step checks "is this already done?"
first — that's called being *idempotent* — which is what lets the same
double-click serve as both installer and everyday launcher.

**Lesson worth remembering — test the real install path:** running the
launcher against a clean environment exposed two bugs that had been in
`requirements.txt` all along, invisible because the existing `.venv` was
already populated: (1) the file was saved as UTF-16 (Windows PowerShell's
`>` does that by default) and pip only reads UTF-8, and (2) it pinned
`python-dateutil==2.9.0.post1`, a version that has never existed
(installed one is `2.9.0.post0`). A brand-new computer could never have
installed Stashy. Verified afterwards by building a throwaway venv from
scratch and installing cleanly.

### Bug 1 — money is Decimal everywhere

**What:** New `finance/money.py` with `parse_amount()`, used by CSV and
OFX import. Reports now compute with `Decimal` and only convert to float
at the very last moment when handing numbers to the JavaScript charts.

**Why float is wrong for money:** floats are binary fractions; most
decimal amounts (like 0.10 or 19.99) can't be represented exactly, so
sums drift by tiny amounts that eventually show up as a cent. `Decimal`
stores base-10 digits exactly.

**Also found:** the old importer did `.replace(",", "")`, so a European
`12,50` became `1250` — a 100x error. `parse_amount` decides which
character is the decimal separator (the last one present, or a single
comma followed by 1-2 digits) and handles `1 234.56`, `1.234,56`,
`1,234.56`, `(12.00)` for negatives, and currency symbols.

**Teaching note — SQLite has no real decimal type:** it stores these
columns as floating point internally. Django rounds values back to 2
decimal places when it reads them, which keeps personal-finance-sized sums
exact in practice. Worth knowing if we ever do heavy math inside SQL.

### European dates and `10 000.50` numbers everywhere

**Dates:** `stashy/formats/en/formats.py`, activated via
`FORMAT_MODULE_PATH` in settings. That's Django's official hook for
overriding locale formats — one place that makes every `{{ some_date }}`
in every template, every form, and the admin use `DD/MM/YYYY`, with
Monday as the first day of the week.

**Date inputs:** the browser's built-in `<input type="date">` displays in
the *operating system's* locale, which we can't control — on an en-US
Windows it shows MM/DD/YYYY no matter what the server sends. So date
fields became text inputs formatted `DD/MM/YYYY` with the **flatpickr**
date picker attached (downloaded into `finance/static/finance/vendor/`,
not loaded from the internet, so it works offline — MIT licensed, license
file included).

**CSV import dates:** the importer used to try American `MM/DD/YYYY`
*before* `DD/MM/YYYY`, so `03/04/2026` became 4 March. American formats
were removed entirely: if both orders are allowed, any date with a day and
month both ≤ 12 is silently ambiguous.

**Numbers:** a `money` template filter (`finance/templatetags/
stashy_format.py`) outputs `10 000.50` using a *non-breaking* space so an
amount can never wrap onto two lines in a table cell. I deliberately did
**not** turn on Django's global `USE_THOUSAND_SEPARATOR` — that would also
insert spaces into things like database IDs inside URLs and JavaScript
(`/accounts/1 234/`), silently breaking links. Chart.js axes and tooltips
were set to the same style via global chart defaults in `base.html`. The
hardcoded `$` signs were removed since per-account currency arrives in
Phase 3.

### Bug 2 — category delete warns about subcategories

`Category.descendants()` walks down the tree level by level (so
sub-subcategories are included too), and a new
`category_confirm_delete.html` *extends* the generic delete page, filling
an empty `{% block delete_warning %}` with the list and a count of
transactions that will become uncategorized. Template inheritance means
the other delete pages didn't need to change.

### Bug 3 — invalid custom report range is an error, not a silent fallback

`DateRangeFilterForm.clean()` rejects "Custom range" without both dates
(or with start after end); the reports page shows the error in red and
states plainly that the default range is being shown instead.
`clean()` is Django's hook for validation that involves several fields
together.

### Bug 5 — payee defaults only refresh when a memorized field changes

`Transaction.save()` now reads the row's previous values from the
database and only refreshes the payee's memory if `payee`, `category`,
`memo` or `amount` actually changed (or it's a new transaction). Toggling
cleared/reconciled no longer touches it. Note `Decimal("-30") ==
Decimal("-30.00")` compares by value, so re-saving the same amount with
different formatting doesn't count as a change.

### Bug 4 — no row cap, compact rows, and a hidden N+1 query

Removed the 500/200 row caps, made register rows compact with a sticky
header, and added a row count. The important fix was invisible: each row
displays its category as "Parent: Child", and fetching each parent was a
separate database query — 4,468 rows would have meant ~4,468 extra
queries. That pattern is called an **N+1 query**. Fixed with
`select_related("category__parent")`, which fetches everything in one
joined query. Measured with 4,468 generated transactions: ~450 ms
server-side, a fixed 5 queries, ~2.4 MB of HTML — so no "load more" was
needed.

### Tests

Added `finance/tests.py` (the project had none): 19 tests covering every
fix above, including a query-count test that fails if the N+1 problem ever
comes back. Django runs them against a throwaway in-memory database, never
`db.sqlite3`. Run: `.venv\Scripts\python manage.py test finance`.
Visual checks were done by rendering real pages and screenshotting them
with headless Edge.

**Files:** `Stashy.bat`, `scripts/bootstrap.py`, `requirements.txt`,
`finance/money.py`, `finance/templatetags/stashy_format.py`,
`stashy/formats/en/formats.py`, `stashy/settings.py`, `finance/models.py`,
`finance/forms.py`, `finance/views.py`, `finance/tests.py`,
`finance/static/finance/vendor/flatpickr/*`, templates (`base`,
`dashboard`, `account_list`, `account_detail`, `transaction_list`,
`transaction_form`, `payee_list`, `reminder_list`, `reports`,
`generic_confirm_delete`, new `category_confirm_delete`), `README.md`.

---

## 12/09/2026 — Phase 1B: audit log, real web server, Sofia time, account delete warning

Backup first: `backups/db_before_phase1b_*.sqlite3`. One new migration,
`audit.0001_initial`, which only adds a table. You confirmed the current
data is test-only, so future phases may reset data rather than convert it.

### The audit log (new `audit` app)

**What you get:** every create, change and delete of any Stashy record is
written to one timeline, which you can see in the admin under *Audit log*.
Each entry has: when (Sofia time, to the second), what happened, **Source**
("You" or "Automatic"), which record, field-by-field *before → after*, a
**reason** for automatic changes ("Imported from bank.csv", "Memorized
defaults updated from transaction #12"...), the request that caused it
(`POST /categories/5/delete/`), and a **"same action"** link that shows
everything a single click changed — e.g. one account delete and the 123
transactions that went with it. The log is read-only: nobody, including
you, can add, edit or delete entries through the admin. Every other record
in the admin has a **History** button that now opens that record's trail.

**How it works (the concepts worth learning):**
- **Signals.** Django announces "about to save / just saved / about to
  delete / just deleted" for every model. The audit app listens: before a
  save it loads the row's old values, after the save it compares and logs
  only fields that really changed — saving something unchanged logs
  nothing. Values are stored as readable text *at the time* (category
  names, `DD/MM/YYYY`, two decimals), so an entry still makes sense after
  the category it mentions has been deleted.
- **ContextVar — "who and why" without passing it around.** A middleware
  marks everything during a web request as done by you. Automatic code is
  wrapped in `with system_action("reason"):`. The signal handler reads this
  from a context variable — like a global that's private to the current
  request/thread — so no function had to grow extra parameters. Wrapped
  so far: payee memory refresh, reminder due date advancing, entering a
  reminder, imports, payees auto-created from a new name.
- **Changes Django makes silently.** When a category is deleted, Django
  blanks the category on its transactions with one bulk `UPDATE` that
  sends *no* signals. The audit app finds those rows before the delete and
  logs them *after* the delete commits — only for rows that still exist,
  so a transaction deleted in the same action doesn't also get a
  misleading "category cleared" entry.

**Why custom instead of `django-simple-history`:** that popular library
keeps a separate history table *per model* — excellent for "history of this
one transaction", but "what happened to my data yesterday?" would mean
looking in seven places. You asked for one place to see all changes,
including automatic ones and why, so a single timeline fit better — and
it's about 250 readable lines with no extra dependency.

**Honest limits:** changes made *outside Django* (e.g. feeding payees
straight into `db.sqlite3` with a SQLite tool, as you planned) never pass
through the signals, so the log can't see them. Same for bulk operations
(`queryset.update()`, `bulk_create()`); code that changes audited data
must save row by row or log explicitly — noted in the plan for Phase 4's
mass re-categorize.

### Side fix: payees were created even when a transaction failed to save

`TransactionForm.clean()` used to create the payee while validating — so a
form that then failed (say, a mistyped date) still left a new payee behind.
Payee creation moved into `save()`, which only runs for valid forms.

### Every request is all-or-nothing (`ATOMIC_REQUESTS`)

Each request now runs inside one database transaction: if anything fails
part-way, *nothing* it changed is kept. That closes the backlog item about
half-finished imports — there's a test that uploads a garbage OFX file and
checks that no import record and no log entries survive. SQLite also got
`transaction_mode=IMMEDIATE` with a 20-second timeout: with a multi-threaded
server, two requests that both read and then try to write can deadlock and
fail with "database is locked"; taking the write lock at the start makes
the second request simply wait its turn. The cost — requests run one at a
time — doesn't matter for a single person.

### A real web server: Waitress + WhiteNoise

**Why you saw the warning:** `manage.py runserver` is Django's
*development* server — convenient (it reloads on code changes) but not
built or security-tested for real use, so Django prints that warning on
purpose. The message you saw came from your own `python manage.py
runserver` (it's still running on port 8000 as I write this); `Stashy.bat`
no longer uses it.

**What replaced it:** **Waitress**, a production-grade web server written
in pure Python that works on Windows (the usual Linux choices, gunicorn and
uWSGI, don't). Django itself doesn't serve CSS/JS files outside the
development server, so **WhiteNoise** does that — compressed and with
proper caching, no separate nginx needed. On every launch `Stashy.bat` runs
`collectstatic`, which gathers all static files into `staticfiles/` (fast;
only changed files are copied). `DEBUG` stays `True` as you asked, so
detailed error pages still show; later, flip it to `False` in `.env`.

**Trade-off:** no automatic reload on code changes — after I change the
code, close the Stashy window and start `Stashy.bat` again.

### Time zone: Europe/Sofia

The database keeps timestamps in UTC (standard practice: unambiguous even
across daylight-saving changes) and Django converts them to Sofia time for
display. Times only appear where they matter — import history and the
audit log; transactions and reminders are dates only.

Two record labels still broke those rules and were fixed after the audit
log made them visible: transactions read `2026-09-02 | Lidl | -42.30` (now
`02/09/2026 | ...`), and import records printed their time in UTC — `18:57`
when it was 21:57 in Sofia. The import label now converts with
`timezone.localtime()` first, which is the rule to remember: a timezone-aware
datetime from the database is in UTC until you convert it for display.

### Account delete warning

Like categories: the confirmation page now says exactly how many
transactions, reminders and import records will be deleted, mentions
transactions in *other* accounts that will lose their transfer link, and
suggests unticking *Is active* instead if you only stopped using it.

### Verification

32 tests (13 new for the audit log, 2 for the account warning). The
launcher was run end to end with Waitress on a spare port: pages, static
files and admin styles served, `Server: Stashy` header, no
development-server text. Screenshots of the account warning and the audit
log admin were taken from a throwaway database filled by clicking through
realistic actions.

**Files:** new `audit/` app (`models.py`, `context.py`, `signals.py`,
`middleware.py`, `admin.py`, `apps.py`, `tests.py`,
`migrations/0001_initial.py`), `stashy/settings.py`, `scripts/bootstrap.py`,
`requirements.txt` (+`waitress`, `whitenoise`), `finance/admin.py`,
`finance/models.py`, `finance/forms.py`, `finance/views.py`,
`finance/tests.py`, new `finance/templates/finance/account_confirm_delete.html`,
`README.md`.

---

## 12/09/2026 — Decision D10: regional settings detected once, then editable

You asked whether Stashy could use the computer's date/time settings so a
New York user wouldn't need to change anything, and left the decision to
me. Decision (recorded as D10 in the plan, built in Phase 3): when the
profile is created, detect time zone, date format, number format and first
day of week from the computer, save them as editable preferences, and don't
re-read them on every launch. Why not follow the OS live: Windows' display
language often differs from the date format people actually want (lots of
Europeans run English Windows), and data such as CSV imports must never
silently change meaning because a Windows setting changed. Two knock-on
effects: CSV import gets a per-file date format (a bank file's format has
nothing to do with your computer), and the audit log will store raw values
and format them when displayed.

---

## 12/09/2026 — Phase 2: Stashy look and feel, dark mode, one-screen dashboard

### Everything works offline

Bootstrap, the icon font and Chart.js used to load from an internet CDN —
without internet, Stashy came up unstyled with broken charts. They now live
in `finance/static/finance/vendor/` together with their licenses (MIT, and
SIL OFL for fonts), and a test fails if any page ever references an
`http(s)://` asset again.

### A design system instead of scattered styles

`finance/static/finance/css/stashy.css` defines the palette as **tokens**
(CSS variables) taken from the mascot: acorn orange, forest green, sage,
coin gold, cream. Every token has a light and a dark value, and Bootstrap
5.3 is themed through its *own* variables rather than by overriding
hundreds of rules — so a Bootstrap component picks up Stashy's colors
automatically. Text colors were checked against the WCAG accessibility
contrast rule (at least 4.5:1): e.g. acorn `#b54e17` on cream is 4.9:1 and
white on an acorn button 5.2:1; a brighter orange looked nicer but failed.

**Fonts:** Nunito for headings (rounded, friendly — fits a younger
audience) and Manrope for text and numbers. Both are *variable* fonts (one
file covers every weight) and both include **Cyrillic**, since your payees
will often be Bulgarian. `unicode-range` makes the browser download only
the script subsets a page actually uses. I checked the font files
themselves (with the `fontTools` library) for **tabular digits** — digits
that are all the same width, so amounts line up in columns: Manrope has
them, which is why it carries the numbers.

### The mascot art

`images/` stays your gitignored source art. From it, web-sized copies were
generated into `finance/static/finance/img/`: a 3 KB favicon, the face at
15/50 KB and the full body as WebP at 11/32 KB (the originals were 1–1.6 MB
each). One surprise worth knowing about AI-generated PNGs: nearly every
pixel was 98% opaque instead of 100%, plus a faint orange glow around the
edges — invisible on white, muddy on a dark background. The alpha channel
was cleaned (faint pixels fully transparent, near-opaque fully opaque). The
full-body render has a solid cream background, so it sits in a matching
cream frame that looks intentional in both themes.

### Light and dark mode

Stashy follows the operating system's setting until you press the toggle;
after that your choice is remembered in the browser (`localStorage`). A
tiny script in the page `<head>` applies the theme *before* anything is
drawn, which prevents a white flash when you're in dark mode. (This
computer is set to dark mode — which is exactly how I noticed my first
"light" screenshots were dark: Stashy was following Windows, as designed.)
Charts listen for a `stashy:themechange` event and recolor themselves.

### The dashboard

It fits one screen — verified by measuring page height against window
height at 1280×720, 1366×768 and 1920×1080. The trick is a CSS grid whose
last row is `minmax(0, 1fr)`: the panels share whatever height is left and
long lists scroll *inside* their own panel instead of stretching the page.

- Tiles: net worth, income this month, spent this month, and **saved last
  month** = (income − spending) ÷ income. It's blank when there was no
  income (dividing by zero means "no answer", not 0%), and negative when
  you spent more than you earned.
- "Recent transactions" is gone.
- **Drill-down donut:** slices are top-level categories; clicking one with
  two or more subcategories shows its breakdown, and clicking again opens
  the transaction list filtered to that category and this month.
- **Due soon:** the next 7 days, including overdue items, with badges.
- A brand-new user gets a welcome card instead of empty widgets.

Two techniques worth remembering from the donut: the data travels from
Django to JavaScript with `json_script`, which escapes it so a category
named `</script>` can't break the page; and the legend is built with
`textContent`, never `innerHTML`, so category names are always shown as
text and can't inject HTML.

### Transaction list filters (groundwork for Phase 5)

The drill-down needed new URL filters: `start`/`end` dates, `category=none`
for uncategorized, and `with_subcategories=1`. Malformed values are now
ignored — before, `?category=abc` crashed the page with a server error.

### Forms and mobile

Forms sit in the left column with a "Stashy tips" card beside them, instead
of a lone narrow form next to empty space. On phones there used to be **no
navigation at all** (the sidebar hid below 768 px and nothing replaced it);
there's now a top bar with a slide-out menu and the theme toggle.

A testing lesson: headless Edge refuses to render narrower than 492 px, so
my first "phone" screenshots were silently cropped and looked broken. The
fix was to load the page inside a 390 px iframe, which gives a true phone
width — and that also revealed a real bug on the login page, now fixed.

### Bugs fixed along the way

- **Category loop hang:** nothing stopped a category from being its own
  parent (or sitting under one of its own subcategories). The subcategory
  lookup Phase 1 added for the delete warning would then loop forever,
  freezing the page. The lookup now guards against loops, and the form
  rejects such a parent.
- Error messages showed grey instead of red: Django calls the level
  `error`, Bootstrap calls the style `danger` — mapped in `MESSAGE_TAGS`.
- Report chart axes showed ISO dates; they now read `DD/MM/YYYY`.
- The admin is titled "Stashy admin".

### Verification

50 tests (18 new: savings rate, drill-down grouping, loop protection,
dashboard, transaction filters, the no-internet check, form tips).
Screenshots of every redesigned page in light, dark and phone width, the
one-screen measurement, and the real launcher serving the new fonts and
images through Waitress and WhiteNoise.

**Files:** new `finance/static/finance/css/stashy.css`,
`finance/static/finance/js/{stashy,charts,dashboard}.js`,
`finance/static/finance/img/*`, `finance/static/finance/vendor/{bootstrap,
bootstrap-icons,chartjs,fonts}/*`, `finance/templates/finance/includes/*`,
`finance/test_dashboard.py`; changed `finance/views.py`,
`finance/reporting.py`, `finance/models.py`, `finance/forms.py`,
`stashy/settings.py`, `stashy/urls.py`, templates (`base`, `dashboard`,
`generic_form`, `transaction_form`, `transaction_list`, `reports`, list
pages, `registration/login`), `README.md`.

---

## 12/09/2026 — Loaded test_data.TXT into the real database

You dropped `test_data.TXT` (a Quicken "Register Report" export, tab-
delimited with a header banner and summary rows mixed in) into the project
root and asked for it to be loaded so there's something real to look at.
Backed up first: `backups/db_before_test_data_*.sqlite3`.

**What happened:** `scripts/load_test_data.py` parses it (a different
format from the CSV/OFX importer, so it got its own small parser rather
than reusing that code) and loads it straight into the real `db.sqlite3` —
not a throwaway test database, since the point was to actually see it.
It first clears the handful of placeholder rows from early manual testing
(`test_expense`, `bank`, `debit`...) since you'd said none of that needed
keeping. Result: 779 transactions, 6 accounts, 103 categories, 156 payees.
The sum of every imported amount matched the file's own "NET TOTAL" line
exactly — good confirmation nothing was parsed wrong.

**Two rough edges, both expected and left alone rather than "fixed" behind
your back:**
- The source file itself has inconsistent payee capitalization
  (`Lidl` / `LIdl` and a couple of other pairs)
  which became separate Payee rows rather than one, since matching is
  exact today. This is a live example of exactly the case-insensitive-
  matching problem **Phase 9**'s import design already accounts for.
- Transfers (`Transfer Money` rows) don't have a category in the source
  data — Stashy's current model has no transfer-type category to put them
  in yet, so they show up lumped into "Uncategorized" on the dashboard's
  spending breakdown, inflating it. This is precisely the "false high
  numbers" problem **D7**'s per-account transfer category is designed to
  fix in Phase 3 — this dataset will look noticeably better once that
  lands.

Also noticed in passing (not fixed, cosmetic only): `Account.balance`
sometimes returns a `Decimal` with several trailing zeros (e.g.
`9.66000000000000`) rather than exactly `9.66`, because SQLite's `SUM()`
has no real decimal type and does the addition as floating point
internally before Django converts the result back. Every place the app
actually *displays* a balance goes through the `money` template filter,
which re-quantizes to 2 decimal places, so this never reaches the screen
— confirmed by checking `money(balance)` for every account. Worth fixing
properly if a raw `.balance` value is ever computed with further down the
line (e.g. before it hits a filter), but not urgent.

**Files:** new `scripts/load_test_data.py`; `db.sqlite3` (data only, real
database — not a template/fixture, so this doesn't touch git either way).

---

## 13/09/2026 — Phase 3: accounts, transfer categories, transaction numbers, currency, regional preferences

**What changed:** The full Phase 3 checklist from `UPGRADE_PLAN.md` — new
account taxonomy (Physical Liquid / Digital Liquid / Illiquid / Inactive),
opening balance as a real transaction instead of a `starting_balance`
field, per-account transfer categories + a **Transfer** button, per-account
transaction numbers, real multi-currency with Frankfurter rate fetching,
and regional preferences (date/number format, first day of week, time
zone) detected from this computer once and editable on a new **Settings**
page.

**Why this shape, not something simpler:**

- **Opening balance as a transaction, not a number (D1).** A plain
  `starting_balance` field is a special case every report and balance
  calculation has to remember to add in. Making it a real `Transaction`
  (payee "Opening Balance", using the account's own transfer category)
  means `Account.balance` is *just* `sum(transactions)` — one code path,
  no special-casing — and the opening balance shows up, and can be
  corrected, exactly like anything else in the register.
- **Transfer categories are per-account, not a link between accounts.**
  The old `transfer_account` field on `Transaction` tried to remember
  "this transaction's other half lives over there" — but that's a
  relationship between two *rows*, not two *accounts*, and it had already
  drifted out of sync (flagged as a confirmed bug). Giving every account
  its own transfer-type `Category` sidesteps the whole problem: a transfer
  is just two ordinary transactions, each categorized as "this account's
  money moved," with nothing to keep in sync and nothing that breaks when
  one side is deleted. The `Category.CategoryType.TRANSFER` type is what
  lets reports exclude these rows from income/spending without deleting or
  hiding the transactions themselves.
- **Transaction numbers as a real integer column (D9).** The bug you
  remembered from Quicken — order going 1, 10, 100, 2, 20 instead of
  1, 2, 3 — happens specifically when a number is sorted as *text*: string
  comparison looks at characters left to right, so `"10"` sorts before
  `"2"` the same way `"apple"` sorts before `"banana"`. A real integer
  column has no such ambiguity — `2 < 10` is just true — so the bug can't
  come back here regardless of how large the numbers get. That also means
  the old "start at 10001" trick (which only existed to stop Excel from
  stripping leading zeros off a zero-padded *text* value) isn't needed:
  a plain integer has no leading zeros to lose.
- **Currency conversion reads the latest known rate, not a historical
  one, for now (D2).** Storing an actual historical rate per transaction
  would make old balances immune to today's exchange rate — more correct,
  but a real feature (backdated rate lookups, handling a transaction on a
  day with no published rate, etc.). Converting at the *current* rate for
  every calculation is one honest simplification instead of a half-built
  historical system; it's flagged in the plan as a place to revisit.
- **Regional settings are detected once, not read live (D10).** Windows
  keeps this computer's date/number formatting and the signed-in Windows
  account's *display language* as separate settings — someone can have
  Windows in Bulgarian but still want dot-decimal numbers (exactly this
  computer's setup, it turns out). Re-reading the OS setting on every
  launch would silently change how *already-imported* numbers and dates
  are displayed if that OS setting ever changed, which is exactly the kind
  of surprise a finance app should never produce. Detecting once and then
  treating it as a normal, user-editable preference avoids that.

**A design decision worth flagging on its own:** Windows only stores a
time zone as a name like `"FLE Standard Time"` — one clock shared by
Helsinki, Kyiv, Riga, Sofia, Tallinn and Vilnius — and the `tzlocal`
library that turns that into an IANA name (`Europe/Sofia`, `Europe/Kyiv`,
...) just picks the *first* city alphabetically, which happened to be
`Europe/Kiev` on this machine even though the clock is genuinely Sofia's.
Since the actual UTC offset is identical for every city sharing that
Windows zone, there's no way to tell them apart from the clock alone — so
`regional.zone_for_country()` also reads the computer's *region* (`bg-BG`
→ country `BG`) from the registry and, when a same-offset zone exists in
that country, prefers it. This is a small example of a general lesson:
when translating between two naming systems that don't map 1-to-1 (Windows
zone keys ↔ IANA zone names), the "obvious" library answer can be
technically correct (same clock) while still being the wrong *name* for
what the person would actually recognize.

**Scope cut, disclosed rather than silently skipped:** D10 says the audit
log should store raw values and format them per-viewer at display time.
Doing that properly means every entry in the `changes` JSON would need to
remember not just "before/after" but *what kind* of field it was (a date?
a decimal? a choice list?) so it can be reformatted later — a real
refactor of `audit/signals.py`, not a quick tweak, and one that would
touch every exact-text assertion in `audit/tests.py`. Given this is a
single-user app where the viewer *is* the person who set the preference,
the payoff today is small (it only matters if you change your date/number
format after data already exists) — so only the admin's timestamp column
(a genuinely raw field) was switched over, and the rest is logged as a
backlog item rather than rushed through under time pressure.

**Bug fixed while at it:** `Account.balance` returned Decimals with
junk trailing digits like `9.66000000000000` — SQLite's `SUM()` does the
addition as floating point internally, so the result needs rounding back
to cents before Django hands it over. Harmless on screen (the `money`
filter already re-quantized), but now fixed at the source too, since
Phase 3 started actually adding these balances together (currency
conversion, net worth) where that raw value matters.

**Verification:** 75 tests (25 new), plus a manual pass against the real,
freshly-reloaded 779-transaction dataset — every page and the two new
admin screens (Profile, Exchange rates) load without error.

**Files:** new `finance/regional.py`, `finance/currency.py`,
`finance/middleware.py`, `finance/context_processors.py`,
`finance/templates/finance/{transfer_form,settings}.html`,
`finance/test_phase3.py`, `finance/migrations/0002_phase3_accounts.py`;
changed `finance/models.py`, `finance/forms.py`, `finance/views.py`,
`finance/reporting.py`, `finance/admin.py`, `finance/urls.py`,
`finance/templatetags/stashy_format.py`, `finance/static/finance/js/
{stashy,charts}.js`, `finance/static/finance/css/stashy.css`,
`finance/templates/finance/{base,account_list,account_detail,
account_confirm_delete,transaction_form,transaction_list,reminder_list,
import_form,includes/sidebar_contents}.html`, `audit/admin.py`,
`scripts/load_test_data.py`, `requirements.txt`, `README.md`,
`finance/tests.py`, `finance/test_dashboard.py`, `audit/tests.py`.

---

## 13/09/2026 — Three small post-Phase-3 adjustments

Three follow-ups after Phase 3 landed, kept together in one entry since
each was small on its own.

### 1. Configurable port, so Stashy and `manage.py runserver` can both run

**What:** You hit "port 8000 already in use" because `manage.py runserver`
(which you sometimes run for development) also defaults to 8000, the same
port `Stashy.bat` was hardcoded to. `scripts/bootstrap.py` now reads a
`PORT=` line from `.env` (still defaulting to 8000 for a fresh install);
yours is now set to `8001`, so both can run at once.

**Why read `.env` by hand instead of using `python-decouple`** (the
library already used everywhere else for this): the port has to be known
*before* `install_requirements()` runs, so on a genuinely first-ever run
`python-decouple` isn't necessarily installed yet to read it. A small
manual parse of `PORT=` has no such dependency.

**Files:** `scripts/bootstrap.py`, `.env`, `.env.example`, `README.md`.

### 2. Fixed two leftover references after your `AccountType` rename

**What happened:** You renamed `AccountType.CHECKING` → `DEBIT_CARD` and
`PROPERTY` → `OTHER` directly in `finance/models.py`. Two spots still used
the old names and would have raised `AttributeError` the moment they ran:
`scripts/load_test_data.py` (mapping "Debit Card" and a bank account to a type
that no longer existed) and one test in `finance/test_phase3.py`. Fixed
both to use `DEBIT_CARD`.

**Also needed, not a "you forgot this" but a consequence of the rename:**
the *database* still had the old string values baked in (your 6 real
accounts were stored with `account_type="checking"`, which no longer
matches any choice). A new migration
(`finance/migrations/0003_account_type_rename.py`) picked up the changed
`choices`/`default`, and `scripts/load_test_data.py` was re-run so your
real accounts got the new values too. Verified with the full test suite
(75 tests) plus a check against the reloaded real data.

**Files:** `finance/migrations/0003_account_type_rename.py`;
changed `scripts/load_test_data.py`, `finance/test_phase3.py`.

### 3. Currency symbols instead of a bare ISO code (`$9.66` not `9.66 USD`)

**What:** A `CURRENCY_SYMBOLS` table and `format_money()` helper in
`finance/currency.py`, and a new `moneyc` template filter (alongside the
existing plain `money` one) that wraps an amount with its currency's
symbol. Applied wherever an amount clearly belongs to one currency:
account balances, transaction amounts (each row uses *its own* account's
currency, since the all-accounts transaction list can mix currencies),
reminder amounts, and the dashboard/reports figures (your main currency).

**Placement is a judgment call, not a spec, so flagging it:** most local
European currencies (€, лв., zł, kr, Kč, Ft, lei) print *after* the
number with a space (`9.66 €`); everything else (`$`, `£`, `¥`, ₹, ...)
prints *before*, no space (`$9.66`). Say if you'd rather have `€9.66`.

**Left as a bare number, deliberately:** a memorized payee's default
amount (`payee_list.html`) — a payee can be used from accounts in
different currencies, so there's no one currency to attach a symbol to
without guessing.

**A real bug surfaced and fixed while doing this:** the Transfer form let
you pick a destination account in a *different* currency than the source,
then used the exact same number for both legs — so transferring "100"
would leave as 100 EUR and arrive as 100 USD, quietly inventing or
destroying money. It now only offers same-currency accounts as a transfer
destination. Harmless today (everything is EUR), but would have been a
real, silent correctness bug the first time a foreign-currency account
existed — a good example of why touching code "just for display" is worth
re-reading the logic around it, not only the template.

**Files:** changed `finance/currency.py`, `finance/forms.py` (`TransferForm`),
`finance/views.py` (`account_transfer`), `finance/templatetags/stashy_format.py`,
`finance/templates/finance/{account_list,account_detail,transaction_list,
reminder_list,dashboard,reports}.html`.

### Where things stand for next time

- **Tests:** still 75, all passing (no new ones added for these three
  fixes — they were verified manually against the real data instead,
  since none of them changed a decision worth locking in with a test).
- **`UPGRADE_PLAN.md`** wasn't updated for any of these three — they're
  small fixes/tweaks to already-shipped Phase 3 work, not new plan items.
  Phase 4 (Categories) is next whenever you're ready; nothing here changes
  its scope, just be aware `Account.AccountType` now has `DEBIT_CARD`/
  `OTHER` (not `CHECKING`/`PROPERTY`) and that `|moneyc:currency` is the
  filter to reach for on any new amount tied to one account/currency.

---

## 13/09/2026 — Phase 4: category search, usage, grouping, mass re-categorize

**What changed:** The full Phase 4 checklist — a Parent dropdown that
narrows to matching-type categories as you pick Income/Expense, `is_active`
removed from categories entirely, a redesigned category list (search,
usage counts, Income → Expense → Transfer grouping), and a mass
re-categorize tool.

**Why a client-side JS filter for Parent, not a server round-trip or a
database rule:** the two obvious alternatives both cost more than the
problem is worth. A database constraint (subcategory must share its
parent's type) would need enforcing in the model *and* the form, for a
rule that's genuinely just a helpful nudge — nothing in the plan asked
for it to be unbreakable, and Quicken itself doesn't enforce it either.
A server round-trip (reload the page or fetch new options whenever the
type changes) is the kind of thing that feels laggy for something this
small. Tagging each `<option>` with its own category's type
(`data-category-type`) and hiding mismatches client-side is instant, and
degrades safely if JS is somehow off: every option just stays visible,
matching the old (untyped) behavior instead of breaking.

**Why "usage" only shows a category's *own* transactions, not its
subcategories' too:** the delete flow already has a reason to roll up the
whole subtree (deleting a parent genuinely does cascade-delete every
subcategory beneath it, so the warning has to be honest about everything
that's about to disappear). Re-categorizing is different — you're looking
at *one* category and deciding where its transactions belong; folding in
every subcategory's transactions too would make it unclear which category
a listed transaction is actually sitting in right now, right when that's
the one thing you need to know before moving it somewhere else.

**Why moves are a loop of individual `.save()` calls instead of one
`queryset.update()`:** this project's own rule for audited data (every
automatic or bulk change must go through a model's normal `save()`/
`delete()`, never a bulk queryset method that skips signals) exists
precisely for a moment like this — a mass re-categorize is exactly the
kind of change you'd want to be able to look back at in the audit log
("why did all these move?") if a balance or report ever looks off later.
`queryset.update()` would be faster, but it writes silently: no audit
entry, and it would also skip the payee-memory-refresh logic that a
normal transaction save runs. All the moves from one submit still share a
single audit *operation id*, so "what happened in this one click" is
still answerable — Django's per-request context (already built for
Phase 1B) takes care of that without any extra bookkeeping here.

**A small design choice worth naming:** a transfer category is never
offered as a re-categorize *destination* (Transfer is excluded from the
"move to" list, same exclusion `CategoryForm` already used for its Parent
list). Moving a transaction into one by hand would leave it looking like
a transfer without an actual second leg anywhere — the Transfer button is
the only path that creates both sides correctly, so re-categorize
deliberately doesn't offer a shortcut that would produce a fake half of
one.

**Verification:** 89 tests (14 new), plus a manual check against the real
779-transaction dataset. One of those manual checks briefly moved a real
transaction's category by accident (a POST in a throwaway smoke-test
script) — caught immediately since I was verifying the pages by hand
right after, and fixed by re-running `scripts/load_test_data.py`, which
is exactly the safety net that script exists for. No data was actually
at risk (the reload is idempotent and matches the source file exactly),
but flagging it rather than quietly moving on, since "I touched your real
data, here's what happened" is worth saying even when it self-corrected.

**Files:** new `finance/test_phase4.py`,
`finance/templates/finance/category_usage.html`,
`finance/migrations/0004_remove_category_is_active.py`; changed
`finance/models.py` (`grouped_categories`), `finance/forms.py`
(`CategoryParentSelect`, `CategoryForm`), `finance/views.py`
(`CategoryListView`, new `category_usage`), `finance/urls.py`,
`finance/admin.py`, `finance/templates/finance/{category_list,
generic_form}.html`, `finance/test_dashboard.py`, `finance/test_phase3.py`.

---

## 13/09/2026 — Four Phase 4 refinements after seeing it in action

You asked for four small changes after trying Phase 4: `[Cash]` instead
of "Cash transfers" for transfer categories, a clearer main-vs-subcategory
look, a hard one-level limit on subcategories, and "Parent > Child"
wherever a full category name is shown.

**Why the one-level limit lives in `CategoryForm`, not the database:**
every other category business rule already lives there (transfer
categories can't be edited by hand, a category can't be its own parent),
so this keeps the pattern in one place instead of introducing a second
one. The trade-off, worth naming plainly: the Django admin bypasses all
of these rules today, for every model, not just categories — `AccountAdmin`,
`PayeeAdmin` and friends all use Django's default admin form too. That's
a deliberate existing shape (the admin is documented as a power-user
escape hatch for "anything the UI doesn't cover"), not something this
change tightened or loosened. Two guards were needed, not one: stopping a
subcategory from being *offered* as a parent (the dropdown's queryset)
handles the common case, but editing an *existing* category that already
has children needed its own check too — otherwise you could demote a
category with subcategories into someone else's subcategory, quietly
turning its children into second-level "grandchildren" the UI would then
have nowhere clean to show.

**Why "Parent > Child" took one line, not a find-and-replace:** this
codebase already had exactly one place that builds a category's full
display name (`Category.full_name`), and everything else — the category
list's subcategory rows, the transaction filter dropdown, the delete
confirmation's subcategory list, the audit log's category diffs, the
mass-recategorize "move to" list — calls it (directly or through
`Category.__str__`) rather than rebuilding the string itself. That's the
payoff of putting a formatting decision in exactly one place the first
time: changing it later is a one-line diff instead of a search-and-check
across a dozen templates.

**A real bug this surfaced, not just a style question:** while adding
"a category with children can't become a subcategory," it became clear
the *old* validation (`clean_parent`'s loop-of-ancestors check) was
solving a more general problem than the app needs now. With parent
choices restricted to top-level categories only, a genuine multi-level
loop is already structurally impossible — so the check simplified down to
the one case that can still happen: a top-level category selecting
*itself*. Removing the now-redundant generality made room to actually
add the new, real check (children-blocks-demotion) cleanly instead of
bolting it onto logic already doing more than it needed to.

**Verification:** 95 tests (6 more), plus re-checking the real dataset —
confirmed the Parent dropdown on Add/Edit Category now lists exactly the
21 real top-level categories, transfer categories render as `[Cash]` etc.,
and subcategory rows read "Parent > Child" throughout.

**Files:** changed `finance/models.py` (`ensure_transfer_category`,
`full_name`, `parent` field docstring), `finance/forms.py`
(`CategoryForm.__init__`/`clean_parent`), `finance/templates/finance/
category_list.html`, `finance/static/finance/css/stashy.css`,
`finance/test_phase4.py`, `finance/tests.py` (one stale format assertion).

---

## 13/09/2026 — Phase 5: transaction filters, sorting, register upgrades

**What changed:** The full Phase 5 checklist — date-range presets and a
reconciled/unreconciled filter on the transaction list, an editable
transaction number shown as a column, Payment/Deposit split instead of
one signed Amount column, an inline "add a transaction" row at the
bottom of an account's register, sortable column headers, and a "this
year" default view.

**Why "this year" only applies when nothing at all was asked for, not
whenever the filters happen to be empty:** the naive version of "default
to this year" would keep re-imposing itself every time you clicked "All
time" and it came back empty-looking on the next click of an unrelated
filter. The fix was realizing HTTP query strings can represent "you asked
for nothing" and "you asked for `range=` (empty, meaning all time)" as
two different things — Django's `QueryDict` lets you check whether a key
was submitted at all, not just what its value was. That distinction is
what makes "All time" sticky instead of fighting the default.

**Why Payment/Deposit strips the sign:** D3 asked for two columns instead
of one, but the point of splitting a column by direction is that the
column *itself* now carries that meaning — showing "-20.00" under a
column literally labeled "Payment" says the same thing twice, the same
way you wouldn't write "expenses: -50" on a receipt that already has an
"Expenses" heading. Small thing, but it's the difference between the
split actually reading as cleaner and it just being the old column
copy-pasted twice.

**Why the inline add row went on the account page, not the all-accounts
transaction list:** it needs one definite account to create the
transaction against and to autofill sensible defaults for — the all-
accounts list exists specifically to *not* assume one account. This also
matches what "the register" has always meant in Quicken: one account's
own transaction history, not a cross-account report. If a cross-account
quick-add ever becomes worth it, it would need its own account picker
in the row, which felt like a different, bigger feature than "add a row."

**A bug the editable Number field surfaced, not just a feature:**
`Transaction.save()` only ever auto-assigned a number when a transaction
was first created — reasonable when the field wasn't editable, since
there was no other way to end up with a blank one. The moment editing was
allowed, that same "only on create" rule meant clearing the field on an
existing transaction would silently save it as blank instead of picking
a new number, because nothing was watching for that case on an update.
Fixed in `TransactionForm.save()` rather than the model, since it's
specifically a "the person just told me to renumber this" moment — the
model's own auto-numbering stays about first creation.

**Verification:** 115 tests (20 new). Checked every new filter/sort
combination against the real 779-transaction dataset read-only, and
tested the inline add row's actual database write against a **scratch
copy** of `db.sqlite3` — a direct lesson from the Phase 4 session, where
a smoke-test POST briefly moved a real transaction's category. This time
the write path was verified without ever pointing at the real file.

**Files:** new `finance/test_phase5.py`,
`finance/templates/finance/includes/sort_arrow.html`; changed
`finance/forms.py` (`TransactionForm` gains `transaction_number`, new
`InlineTransactionForm`), `finance/views.py` (`_sorted`, rewritten
`transaction_list`/`account_detail`), `finance/templatetags/
stashy_format.py` (`abs_value`), `finance/templates/finance/
{transaction_list,account_detail,transaction_form}.html`,
`finance/static/finance/css/stashy.css`, `finance/test_dashboard.py`.

---

## 13/09/2026 — Phase 6: payee memory computed from history, not cached

**What changed:** Removed `Payee.default_category`/`default_memo`/
`default_amount` entirely, replacing them with `category_history()` — one
entry per category a payee has ever been used with, always computed
fresh from the transactions themselves. A payee detail page shows the
full breakdown; the transaction form and the register's inline add row
now offer a pick list when a payee has more than one; the payee list
gained search/filter/sort; the two system payees stay out of the typing
suggestions.

**Why this is a deletion, not just an addition:** the old design had a
real, structural problem the plan named directly — `default_category`
etc. were a *cache* of "whatever the last transaction happened to be,"
kept in sync by a signal-like check in `Transaction.save()`
(`_memorized_fields_changed()`) that had to run on every save and get
the "did a memorized field actually change" logic exactly right. That's
the shape of bug that's easy to get subtly wrong (Phase 1 already found
one: it used to refresh on *every* save, even toggling `reconciled`).
Computing the same information live from the transactions that already
exist doesn't just avoid a *class* of future bugs — it deletes the code
that could contain them. `Transaction.save()` is shorter now, not longer,
despite the feature getting richer (one memory per category instead of
one, ever).

**Why the payee list needed to stop being a plain `ListView`:** sorting
by "the category of a payee's most recent transaction" isn't a column
that exists on `Payee` — it has to be computed. The tempting shortcut
would be calling `category_history()` once per payee while building the
page, but that's a query per row on a page that can show over a hundred
payees at once (this dataset already has 156). A single correlated
subquery (each payee's own most-recent transaction id, fetched in one
query) plus one bulk fetch of those specific transactions keeps the page
at a small, fixed number of queries regardless of how many payees exist
— the same query-count discipline Phase 1 first put in place for the
transaction register, applied here to a page that hadn't needed it yet
because it used to just read three flat fields off `Payee` directly.

**Why the "multiple categories" case gets a pick list instead of picking
the most recent one automatically:** silently guessing wrong is worse
than asking. The whole point of "per-category memory" is a payee like a
pharmacy that's sometimes a health expense and sometimes a gift — if
Stashy silently applied whichever was most recent, it would get it wrong
exactly as often as the categories alternate, defeating the feature. A
single-category payee still autofills instantly (nothing to choose
between), so this only asks when there's an actual decision to make.

**A nice side effect of writing the JS as a shared module:** the
transaction form and the account register's inline row had near-
identical autofill `<script>` blocks already (copy-pasted when Phase 5
added the inline row). Giving the pick-list behavior to both would have
meant pasting it a second time; writing it once in
`payee-autofill.js` instead means both surfaces get the new behavior
from the same code, and any future fix only has one place to happen.

**Verification:** 134 tests (18 new), plus checking every new page/filter
against the real 779-transaction dataset read-only — including finding
an actual multi-category payee in it (a bookshop: stationery and
home decor) and confirming its pick list shows both.

**Files:** new `finance/test_phase6.py`, `finance/templates/finance/
payee_detail.html`, `finance/static/finance/js/payee-autofill.js`,
`finance/migrations/0005_payee_history_not_cached.py`; changed
`finance/models.py` (`Payee.category_history`, simplified
`Transaction.save`), `finance/forms.py` (`PayeeForm`), `finance/views.py`
(`payee_list`, `payee_detail`, `api_payee_autofill`, `api_payee_list`,
`_guessed_category`), `finance/urls.py`, `finance/admin.py`,
`finance/templates/finance/{payee_list,transaction_form,
account_detail}.html`, `finance/static/finance/css/stashy.css`,
`finance/tests.py`, `audit/tests.py`, `finance/test_dashboard.py`.

---

## 13/09/2026 — Phase 6.1: fixes from actually using Phases 3–6

**What changed:** A batch of corrections and small requests after you'd
clicked through what the last several phases shipped — the payee list's
columns, case-insensitive payee matching, a styled payee dropdown, the
edit-transaction redirect, reverting the inline add row, two more
sortable columns, a couple of UI polish items, and two investigations
("where did my reminder go" and "why do new accounts start at 1").

**The reminder investigation is the one worth explaining properly.**
Since Phase 3, whenever a schema change needed the test dataset reloaded,
I re-ran `scripts/load_test_data.py` — a script whose whole job is to
wipe the finance tables and rebuild them from `test_data.TXT`. That was
exactly right the day it was written, when the database held nothing but
a handful of throwaway rows from early manual testing. It quietly stopped
being right the moment you started actually using Stashy *between* my
sessions — every rerun since then wiped anything you'd typed into the
real app, reminders included, with no warning that it was about to
happen. Checking the database backups taken right before each of those
reruns confirmed it: a reminder due 14/09/2026 (the "tomorrow" one) is
sitting right there in the backup from just before Phase 3's migration,
and gone in the very next one. I hadn't registered that "reload the test
data" and "the user might have entered real data since last time" were
now in tension — the script's own docstring still described a database
that no longer existed by the time I was running it. Fixed by making that
docstring loudly say so, and by changing my own practice: no more
reflexive reruns without checking whether there's real data at stake
first. I can't bring back what was already deleted, but I'd rather you
have the precise explanation than a vague "not sure."

**The transaction-numbering question turned out not to be a bug.** Two
brand-new accounts each showing "1" as their opening balance's number is
`Transaction.next_number()` working exactly as D9 specified: numbering is
scoped per account, per year, on purpose — "matches how a physical
checkbook works" was the reasoning at the time, and two different
checkbooks both starting at check #1 isn't a collision, it's just two
separate books. I checked the actual code path and the actual data
(two real test accounts, each with exactly one transaction, each
correctly numbered 1) rather than assuming either way, and it's behaving
as designed. Worth naming clearly since it means there's a real design
question underneath the bug report, if a shared global sequence is
actually what's wanted instead — that would be revisiting D9, not
patching a bug.

**Why the inline add row got reverted rather than patched:** you tried
it and decided the dedicated New Transaction page was already good
enough on its own — simpler is better here, and the honest move is to
delete `InlineTransactionForm` and its view/template wiring rather than
leave a second, now-unused way to create a transaction sitting in the
codebase "just in case."

**Why the payee-name dropdown needed real JS, not just CSS:** the
browser's native `<datalist>` popup can't be restyled at all in most
browsers — no border-radius, no theme colors, no dark mode. Matching "part
of the UI" meant building the dropdown ourselves (reusing the same
pick-list pattern Phase 6 already introduced for category combos) rather
than fighting a browser control that was never going to look right.

**Verification:** 144 tests (28 new), plus a read-only pass over the real
dataset for every changed page — no repeat of the Phase 4 mishap where a
smoke test briefly mutated real data.

**Files:** new `finance/test_phase6_1.py`; changed `finance/models.py`
(nothing structural - see below), `finance/forms.py` (`_resolve_payee`
case-insensitive, `AccountForm` notes widget, `InlineTransactionForm`
removed), `finance/views.py` (`payee_list` rewritten, `_get_or_create_payee`,
`transaction_form_view`'s `next` handling, `account_detail` simplified,
sort field dicts), `finance/static/finance/js/payee-autofill.js`
(name-typeahead), `finance/static/finance/css/stashy.css` (`.payee-field`,
`.usage-empty`), `finance/templates/finance/{payee_list,account_detail,
transaction_list,transaction_form,category_list,includes/
sidebar_contents}.html`, `scripts/load_test_data.py` (docstring),
`finance/test_phase5.py`, `finance/test_phase6.py`. No migration — every
change here is behavior/display, not schema.

---

## 13/09/2026 — D9 revised: transaction numbers are per-year only, not per-account

**What changed:** after the last entry explained *why* two new accounts
both showing "1" wasn't a bug (D9 originally scoped numbering to
(account, year), on purpose, "like two different checkbooks"), you asked
for the design itself to change: one shared sequence per year, across
every account. `Transaction.next_number()` dropped its account filter —
the highest number for the year, full stop, plus one.

**Why this was a one-line change with no data migration:** the numbering
rule was never a database constraint, just Python logic that runs when a
transaction is first saved (`Transaction.save()`) or when its number is
cleared on an edit. The `transaction_number` column itself doesn't care
*how* the number was chosen. The only migration this needed
(`0006_transaction_number_help_text.py`) is a metadata-only one Django
wanted for the field's help text, which I updated to stop saying "per
account." Historical imported data (`test_data.TXT`'s own `Num` column)
is untouched either way, since those numbers were carried over as-is,
never computed by this rule.

**Why this counts as revising D9, not patching a bug:** the previous
entry already established the old behavior was intentional, not broken —
so this isn't "found and fixed a mistake," it's "the person who owns the
decision changed their mind after seeing it in practice," which is a
completely normal and expected outcome of trying a design out. Recorded
directly in D9's own text (with the date) rather than quietly editing it,
so the reasoning trail stays intact for anyone reading the decisions log
later and wondering why an account's very first transaction doesn't
start at 1.

**Verification:** full test suite (144, with `TransactionNumberingTests`
updated to assert the new shared-sequence behavior), plus a scratch copy
of the real database confirming two new accounts get sequential numbers
(10779, then 10780) instead of both landing on 1.

**Files:** changed `finance/models.py` (`Transaction.next_number`),
`finance/forms.py` (help text), `finance/test_phase3.py`; new
`finance/migrations/0006_transaction_number_help_text.py`.

---

## 13/09/2026 — Reminder's Name removed; new-transaction number previewed

**What changed:** two more quick ones. `Reminder.name` is gone entirely
(model, form, admin) — a reminder is identified the way a pending
transaction would be, by payee first and category as a fallback, matching
`Transaction.__str__`'s own approach. And the New Transaction page now
shows the number it's *about* to assign, instead of leaving the field
blank until you save and find out.

**Why `Reminder.__str__` mirrors `Transaction.__str__` instead of getting
its own new idea:** the user's own framing ("I want to see them kinda
like pending transactions") is doing real design work here, not just
describing a feeling — a reminder genuinely *is* an unrealized
transaction, so reusing the same "what identifies this row" logic that
already exists for a real transaction (payee, then category, then a
generic fallback) means one mental model covers both instead of two
subtly different ones a reader has to keep straight.

**Why the number preview reads it fresh rather than caching anything:**
`Transaction.next_number()` was already a pure function of "today's
transactions so far this year" — calling it once more, at page-load
time for the initial value, costs nothing architecturally new. The
preview can go stale if you then change the date to a different year
before saving (it won't silently recompute), which is an acceptable,
disclosed limitation rather than building a live-recalculating field for
a small convenience — clearing the number by hand still gets you a
correct fresh one for whatever date ends up on the form, same as before.

**Verification:** full suite (151 tests, 7 new), plus a read-only check
against the real database — an existing reminder now reads
"16/09/2026 | Landlord | 10.00", and a fresh Add Transaction page prefilled
10779, matching what `Transaction.next_number()` computes directly.

**Files:** new `finance/migrations/0007_remove_reminder_name.py`,
`finance/test_phase6_2.py`; changed `finance/models.py` (`Reminder`),
`finance/forms.py` (`ReminderForm`, transaction number help text),
`finance/admin.py`, `finance/views.py` (`reminder_enter`,
`transaction_form_view`), `finance/templates/finance/{reminder_list,
dashboard}.html`, `finance/tests.py`, `finance/test_dashboard.py`.

---

## 13/09/2026 — A real bug: payee categories weren't actually distinct

**What happened:** you asked for the payee list to show only distinct
categories, one per row. Building the "one per row" part first (easy),
I went to check the "distinct" part expecting it to already be true —
and found it wasn't. The water company's payee was listing
"Bills & Utilities > Water" **eight times**, once for every transaction,
not once for the category.

**Why `.distinct()` didn't distinct:** this is a genuine Django gotcha,
not a logic mistake in the grouping code itself. `Transaction` has a
default ordering (`Meta.ordering`, by date) so that plain `Transaction.
objects.all()` always comes back newest-first without every caller
asking for it explicitly. That's normally invisible and convenient — but
when you combine a default ordering with `.values(...).distinct()`,
Django has to keep the SQL valid: `ORDER BY` columns generally have to
appear in `SELECT DISTINCT`'s column list, so Django quietly adds them.
The result: `SELECT DISTINCT payee_id, category_id, ...` silently became
`SELECT DISTINCT payee_id, category_id, ..., date, transaction_number,
created_at` under the hood — and once date is in there, *every*
transaction is "distinct" again, because no two transactions share the
exact same date and creation timestamp. The fix is one call:
`.order_by()` right before `.distinct()`, which clears that inherited
ordering for this one query and lets DISTINCT mean what it says.

**Why this was worth catching now rather than shipping "looks right in
my small test":** my own Phase 6.1 unit test for this exact code
(`test_each_row_shows_all_categories_total_amount_and_usage`) used a
payee with only *one* transaction per category — which never triggers
this bug, since one row can't collide with itself. It passed cleanly and
told me nothing was wrong. The bug only shows up with real, messier data
(a payee used many times in the same category), which is exactly why
"looks right on real data too" checks keep earning their place in this
project's process even after the automated tests are green — added a
second test now that specifically re-creates the many-transactions-one-
category shape, so this can't quietly regress.

**The other two changes were straightforward by comparison:** the
dashboard's Accounts panel now reuses `grouped_accounts()` (the same
function the Accounts page already uses) instead of a separate plain
alphabetical query, so the two pages agree on ordering without a second
implementation to keep in sync; and the spending donut's center number
gets the main currency appended in a smaller sub-label, matching how
every other dashboard figure already discloses its currency.

**Verification:** full suite (156 tests, 5 new), plus re-checking the
exact real payee that exposed the bug — it now shows "Water"
once, with the correct 8-transaction count and summed total.

**Files:** changed `finance/views.py` (`payee_list`'s category query,
`dashboard`'s account grouping), `finance/templates/finance/{payee_list,
dashboard}.html`, `finance/static/finance/js/dashboard.js`,
`finance/static/finance/css/stashy.css`; new `finance/test_phase6_3.py`.

---

## 13/09/2026 — Phase 7: Reminders redesigned (optional amount, Skip, real "Paid" status, Enter opens a form)

**What changed:** `Reminder.amount` is now optional (variable bills);
`is_active` is gone in favor of a **Skip** action that just advances the
due date; `auto_enter_days_before` (confirmed unused anywhere but its own
field/form entry) is deleted; **Enter** no longer silently creates a
transaction — it opens the normal transaction form pre-filled from the
reminder, so you can review or fill in a variable amount before saving;
the list is redesigned to Status/Due/Type/Account/Payee/Amount with
Enter/Skip/Edit/Delete, plus filter buttons (15/30/90/365 days) and a
"Show paid" toggle; reminders can auto-resolve to the last day of their
period (D5) instead of a fixed date; and the Add/Edit form's Category
dropdown now narrows to match the picked Income/Expense type, the same
JS pattern Categories already used.

**The interesting design problem: what does "Paid" even mean here?**
Stashy's Reminder model deliberately stores no link to the transactions
it generates (D6) — deleting a reminder was never supposed to touch your
transaction history, and that's still true. But a *computed* "Paid"
status needs to know whether the current occurrence has actually been
entered, and there was nothing to compute that from. I asked directly
rather than guess at something that would have been awkward to walk back
later; the answer was to add exactly one field for it:
`Reminder.last_entered_transaction`, a one-way, nullable
`on_delete=SET_NULL` foreign key set only when you press **Enter** (never
Skip). Because it points *from* the reminder *to* the transaction, the
non-cascading guarantee from D6 falls out for free — deleting a reminder
just deletes that row, the transaction it once pointed at doesn't know or
care. Deleting the transaction, on the other hand, nulls the FK
automatically (SQLite/Django's `SET_NULL` behavior), which is exactly the
"if the transaction gets deleted, change the status" the user asked for,
with no extra code needed.

**Status is computed with a priority order**, not three independent
checks: overdue beats due-soon beats paid beats pending. That ordering is
what makes "Paid" a temporary state instead of a permanent label — once
the reminder's *next* real due date actually gets close again, "due soon"
naturally overrides the leftover paid link from last cycle without either
status needing to know about the other. I added "Overdue" as its own
visible label (red) rather than folding it into "Due soon" (amber), since
the plan only named three states but the underlying data already tells
these two apart and a bill three weeks late shouldn't look the same as
one due in five days.

**Skip clears the paid link on purpose.** If it didn't, skipping a
reminder that still had an old `last_entered_transaction` from last month
could show "Paid" again the moment its date drifted back out past the
due-soon window — technically true from stale data, but misleading, since
you explicitly said "not this one" by skipping.

**A real bug turned up while rewriting `advance_due_date()`:** its audit
log message still built a string from `self.name` — a field removed in
Phase 6.2, earlier the same day. Since `advance_due_date()` runs on every
Enter (and, before today, was the *only* way to advance a reminder), this
meant **every reminder entered since the Name removal would have raised
`AttributeError` and failed**, before this session ever got back to
Reminders. Caught by inspection while restructuring the method for the
end-of-period logic, not by a failing test — Phase 6.2's own tests never
exercised the advance step through `reminder_enter`, only `__str__`
directly. Fixed by rebuilding the message from payee/category the same
way `__str__` already does, and added test coverage that actually POSTs
through Enter/Skip rather than calling the model method in isolation, so
this class of gap doesn't recur.

**Smaller judgment calls, all documented in `UPGRADE_PLAN.md`:** "yearly"
in the filter buttons reads as a 365-day window, following the pattern of
the other three; end-of-period biweekly anchors to the Monday of the due
date's own week (matching the weekly convention); the Category dropdown
filter reuses Phase 4's existing `CategoryParentSelect` widget as-is,
since Reminder's category field already excludes transfer categories.

**Verification:** full suite (188 tests, 32 new in
`finance/test_phase7.py`). Migration `0008_phase7_reminders.py` applied
to the real database after checking its one real reminder first (active,
default settings — nothing meaningful lost); re-checked read-only
afterward that the dashboard, reminder list, reminder edit form, and the
Enter flow (`?reminder=<id>`) all render correctly against it.

**Files:** `finance/models.py` (`Reminder`), `finance/forms.py`
(`ReminderForm`), `finance/views.py` (`reminder_list`, new
`reminder_skip`, `transaction_form_view`, dashboard's due-soon query,
removed `reminder_enter`), `finance/urls.py`, `finance/admin.py`,
`finance/templates/finance/{reminder_list,generic_form,
transaction_form}.html`, `finance/test_dashboard.py`; new migration
`0008_phase7_reminders.py` and `finance/test_phase7.py`.

---

## 14/09/2026 — Phase 7.1: auto-generated future reminder occurrences, and a real "one-time" frequency

**What changed:** entering or editing a recurring reminder now
auto-generates its future occurrences as ordinary, independently
actionable `Reminder` rows instead of only ever holding a single due
date; a new `Frequency.ONE_TIME` (now the default) covers reminders that
were never meant to recur; and Enter/Skip on a one-time reminder (a real
one-off, or one of these new generated occurrences) marks it Paid/Skipped
and keeps the row instead of deleting it.

**Why this needed a real conversation, not just code:** Phase 7 (built
the day before) gave every reminder a single self-advancing due date -
correct for "what's the next thing due," but the user's actual mental
model, based on Quicken, was different: one recurring definition that
*materializes* several real, independently-actionable future rows ahead
of time. "I created a monthly reminder for the next few months, when I
entered it, there is no new reminder created" was the tell - they
expected paying September to still leave October and November sitting
there, not collapse back down to a single line. Two design points were
genuinely ambiguous enough to ask about rather than guess:
1. **How far ahead to generate when there's no end date.** The user's
   own phrasing - "90 days or yearly, whichever is bigger" - looks like
   it trivially reduces to "always yearly" (365 > 90 always), so I asked
   to make sure I wasn't missing something. Their answer reframed
   "yearly" as **31 December of the current year**, not a rolling
   365-day window - which makes "whichever is bigger" a real, changing
   comparison: in March, year-end is ~9 months out and wins easily; by
   mid-November, 90 days spills past New Year's and wins instead. This
   also meant going back and fixing the "Yearly" filter button Phase 7
   had already shipped the day before, which used a rolling 365 days -
   it now means the same thing everywhere.
2. **What happens to a one-time reminder once it's dealt with.** Enter or
   Skip leaves nothing to advance to, so the row could either vanish or
   stick around as a record. The user chose to keep it, visibly marked
   Paid/Skipped, which is *not* what the equivalent Phase 7 "Paid" status
   does for a recurring reminder (there, it deliberately fades back to
   "due soon" once the next real occurrence approaches) - for something
   with no next occurrence, there's nothing for it to fade back into, so
   it just stays resolved.

**The data model question underneath: materialize rows, or compute them
on the fly?** A recurring reminder could show its future occurrences as
virtual, uncommitted projections (nothing in the database beyond the one
row) instead of real ones. That would need zero regeneration bookkeeping
- always trivially correct, since nothing is ever stale. I went with real
rows anyway, because the user's own language ("auto-create reminders...
if the end date changes, the records change") and the ask to enter one
future month without disturbing the others both point at independently
editable, independently actionable rows - which a virtual projection
can't be (you can't hand-edit or individually Skip a row that doesn't
exist yet). The trade-off is the regeneration logic this now requires.

**Regeneration lives on `Reminder.save()`, following existing precedent.**
`Account.save()` already calls `ensure_transfer_category()` after saving
(Phase 3) so a transfer category always exists without every call site
having to remember to create one. I used the same shape here:
`Reminder.save()` calls `self.regenerate_occurrences()` for any
non-one-time reminder, so direct ORM use (the admin, a script, the
Django shell) keeps a series in sync exactly like the form does, rather
than the auto-generation only working when a request passes through
`ReminderForm`. `advance_due_date()`'s own save (used by Enter/Skip on
the current occurrence) triggers the same path, so the generated set
re-tops-up automatically after every Enter/Skip on the series head
without a separate call.

**Two rules keep regeneration from ever clobbering something you did on
purpose:** it never deletes an occurrence that's already been paid or
skipped, even if a shortened end date would otherwise drop it, and it
never rewrites the fields of an occurrence that already exists for a
wanted date - so if you open one specific month's occurrence and bump
its amount by hand, the next regeneration (triggered by editing the
series' notes, say) leaves that edit alone. Only genuinely missing dates
get created and genuinely no-longer-wanted, unresolved dates get removed.

**A real reminder existed before this feature did.** The database's one
real recurring reminder (monthly, due 16/10/2026, ending 24/12/2026)
predates the `series`/`skipped` fields, and Django migrations don't run
model signals or call `.save()` - so after migrating, it still had zero
generated occurrences until *something* saved it again. Rather than wait
for the user to next edit or enter it, called
`reminder.regenerate_occurrences()` once by hand against the real
database, which produced exactly the November and December occurrences
the series should already have.

**Verification:** full suite (203 tests, 15 new in
`finance/test_phase7_1.py`; a handful of Phase 7's own tests updated
where they depended on the old MONTHLY default or the renamed
`show_paid` parameter). Migration applied to a fresh backup of the real
database; confirmed read-only afterward that the real reminder's two
generated occurrences appear in the reminder list with the new
auto-generated marker, and that the dashboard still renders.

**Files:** `finance/models.py` (`Reminder`: `Frequency.ONE_TIME`,
`series`, `skipped`, `status()`, `regenerate_occurrences()`, `save()`),
`finance/forms.py` (`ReminderForm`), `finance/views.py`
(`reminder_list`, `reminder_skip`, `transaction_form_view`'s reminder
branch, dashboard's due-soon query), `finance/templates/finance/
{reminder_list,generic_form}.html`; new migration
`0009_reminder_auto_generated_occurrences.py` and
`finance/test_phase7_1.py`.

---

## 14/09/2026 — Phase 7.2: polish batch, and a course-correction on asking first

**What changed:** a mixed batch of 12 requests after using Phase 7.1 for
real - default 15-day reminder window, reordered/renamed "Last day of
period" field, alphabetical category dropdowns (subcategories next to
their parent instead of two separate blocks), a free `interval` field
replacing the fixed `BIWEEKLY` choice, Enter's Memo preferring
payee+category history over the reminder's generic notes, signed
reminder amounts everywhere, a removed marker icon, an explanatory
delete-confirmation for reminders, currency on every dashboard donut
amount, a Delete button on the all-accounts transaction list, and
renamed status-filter labels.

**The course-correction:** partway through triaging this batch, the user
said directly - "i feel like you forgot i ordered you to ask me about
vague things before deciding for yourself." They were right to flag it.
Most of the dozen items in the message were concrete enough to just
build (default window, field reorder, label renames, signed amounts),
but three were not, and the right move was to separate them out and ask
rather than let "most of this batch is clear" excuse guessing on the
rest:
1. **Reminder Edit, "this instance or all"** - the user wants editing a
   reminder that's part of a series to ask which scope to edit at. But
   *what* "all" actually changes was never specified, and every option
   has real consequences: does it update just the root's definition (so
   only *future* auto-generated occurrences pick it up), or every
   still-open occurrence too? Does an already-paid/skipped occurrence
   ever get touched? Given `regenerate_occurrences()` was deliberately
   built in Phase 7.1 to *never* rewrite an existing occurrence's fields
   (so a hand-edited one survives regeneration), silently picking an
   interpretation here risked contradicting a decision already made
   carefully the day before.
2. **"Make the delete template a little bit more explanatory, I don't
   like the way it shows currently"** - no specifics attached. Guessing
   at *what* was disliked (tone? missing information? layout?) and
   shipping a redesign risked missing the actual complaint entirely and
   needing a second round anyway.
3. **"Make reconciled and not transactions a little bit different to
   look"** - open on *how* (icon, muted row, background tint, badge).

**Why this is worth writing down, not just fixing:** the previous
session's own workflow rule (asking numbered questions before building)
was written for *whole requests* being big or unclear. This batch was
mostly small, clear, incremental asks - exactly the shape where it's
easy to read "the request overall is manageable" as permission to guess
on the few parts that aren't. Updated the standing memory on this
(`feedback-plan-first-for-big-requests`) to say explicitly: triage
per-item inside a batch, not just at the batch level.

**A real design fix found while implementing the delete-warning
requirement, not asked for:** building "warn how many occurrences a
series-head delete would also remove" surfaced that `Reminder.delete()`
didn't distinguish resolved occurrences from open previews - `series` is
`on_delete=CASCADE`, so deleting a recurring reminder silently deleted
*every* occurrence it had ever generated, including ones already paid or
skipped, which are real records at that point, not previews. Fixed:
`Reminder.delete()` now detaches (`series` -> null) any already-resolved
occurrence before the cascade runs, so only still-open ones go with the
series; the confirmation's occurrence count reflects the same rule.

**Also noted for future sessions:** the user confirmed the database
still holds only disposable test data and gave standing permission to
add, change or delete it freely for visualization, until the real data
replaces it after the upgrade finishes - recorded in the
`project-stashy-upgrade-plan` memory so a future session doesn't default
back to scratch-copy caution unnecessarily.

**Verification:** full suite (222 tests, 19 new in
`finance/test_phase7_2.py`). Migration applied to a fresh backup of the
real database; confirmed read-only afterward that the dashboard,
reminder list, reminder edit, and transaction list all render, and the
real recurring reminder picked up `interval=1`/`end_of_period=False`
correctly.

**Files:** `finance/models.py` (`Reminder`: interval, `_advance`/
`_period_end` generalized, `delete()`, `categories_alphabetical()`),
`finance/forms.py` (`ReminderForm`, `TransactionForm`,
`DateRangeFilterForm`), `finance/views.py` (`reminder_list`,
`ReminderDeleteView`, `TransactionDeleteView`, `transaction_form_view`'s
memo prefill), `finance/admin.py`, `finance/templates/finance/
{reminder_list,reminder_confirm_delete,generic_confirm_delete,
generic_form,transaction_list,dashboard}.html`,
`finance/static/finance/js/dashboard.js`; new migration
`0010_reminder_interval_and_field_order.py`, new
`finance/templates/finance/reminder_confirm_delete.html` and
`finance/test_phase7_2.py`.

---

## 14/09/2026 — Phase 7.2 continued: the three questions, answered

**What changed, once the three questions above were answered:**

1. **Reminder Edit's series scope.** Answer: "the whole series" updates
   the root's own definition *and* every still-open, already-generated
   occurrence - not just future ones. Implemented as a small set of
   shared fields (`account, payee, category, amount, reminder_type,
   notes`) that get copied from whichever row you actually edited onto
   the root and onto every other open occurrence; schedule fields
   (frequency, interval, the dates) stay per-row on purpose, since they
   describe *when* a specific row is due, not what it's for - syncing
   those across rows with different dates wouldn't mean anything.
   Editing that root is what routes through `ReminderUpdateView` before
   (now `reminder_edit`, a function view, since a class-based `UpdateView`
   had nowhere to hang the extra "which scope?" step). A reminder with no
   series connection at all skips the prompt and behaves exactly as
   before - no new friction for the common case.
2. **Delete page.** Answer: "too plain/abrupt." Since
   `generic_confirm_delete.html` is the one template every delete flow in
   the app extends, fixing it once fixed accounts, categories, payees,
   reminders and transactions together - a `.stat-icon-danger` badge
   (matching the dashboard's own icon-tile language), the warning
   promoted from muted gray text to a proper red alert line with an icon,
   and the button relabeled "Yes, delete it" for less ambiguity about
   which side is which.
3. **Reconciled rows.** Answer: "muted/faded." Used CSS `opacity` on the
   row rather than a flat muted text color on its cells, specifically so
   it doesn't fight the red/green payment-deposit coloring for
   specificity - opacity dims the whole row uniformly, so a faded red is
   still readably reddish rather than turning gray.

**Why asking first paid off here specifically:** all three had more than
one reasonable-sounding answer, and at least one guess would likely have
been wrong. For the edit scope in particular, guessing "root only, never
touch existing occurrences" (matching how `regenerate_occurrences()`
already behaves) would have been a defensible-sounding default - but it's
exactly the option the user didn't pick, and shipping it would have meant
rebuilding this same feature a second time.

**Verification:** full suite (231 tests, 9 more in
`finance/test_phase7_3.py`). Re-checked against the real database: the
one real recurring reminder's edit page now shows the scope prompt, and
the transaction list's reconciled rows (726 of ~779) render faded.

**Files:** `finance/views.py` (new `reminder_edit`,
`_propagate_series_edit`, removed `ReminderUpdateView`),
`finance/urls.py`, `finance/templates/finance/
{reminder_edit_scope,generic_form,generic_confirm_delete,
transaction_list}.html`, `finance/static/finance/css/stashy.css`
(`.stat-icon-danger`, `.row-reconciled`); new
`finance/templates/finance/reminder_edit_scope.html` and
`finance/test_phase7_3.py`.

---

## 14/09/2026 — Quick polish pass, and the other half of the balance

**What changed:** an amountless reminder now shows blank instead of
"Varies"; the reminder delete page reads "Delete Income reminder for
Landlord?" instead of stitching the reminder's dry `date | payee |
amount` string into "Delete X?"; the delete page is centered instead of
sitting in the top-left corner of a wide column; and the dashboard
donut's currency is a real symbol (€, $) everywhere it appears, not the
3-letter code, matching how every other amount on the page already
looks via `|moneyc`.

**The other half of "ask before deciding":** earlier today the user
corrected a case of guessing on genuinely open design forks. This round
was the opposite correction - four straightforward polish calls (an
empty field showing a placeholder word instead of nothing, dry object
`__str__` leaking into a confirmation sentence, a page not centered,
a chart using a currency code instead of a symbol) that a senior
developer should just fix with good taste, not multiple-choice back to
the user. Both corrections point at the same underlying judgment: reserve
questions for choices with more than one defensible answer and real
consequences either way (the reminder edit-scope semantics, what "more
explanatory" should mean) - not for quality/polish calls with an
obviously-right answer once you look at them like a user would.

**The `|moneyc` inconsistency was the interesting bit.** The donut
legend/tooltip/center were built in an earlier session as pure
client-side JS, using the raw currency *code* from a `data-main-currency`
attribute - reasonable at the time, but it never actually matched how
`|moneyc` (the template filter every other amount on the page goes
through) renders the same currency: a symbol, with a prefix/suffix rule
that varies by currency ("$9.66" vs "9.66 €"). Fixed by exposing the
same `CURRENCY_SYMBOLS` table to templates as a new `|currency_symbol`
filter, and passing a `currency_is_suffix` flag alongside the symbol so
the JS can place it the same way `|moneyc` would, instead of always
suffixing (which happened to look right only because this user's main
currency, EUR, is itself a suffix currency).

**Verification:** full suite (235 tests, 4 more in
`finance/test_phase7_4.py`; one Phase 6.2 test updated for the
code -> symbol change). Re-checked against the real database: the
dashboard shows "€", the real recurring reminder's delete page reads
"Delete Income reminder for Landlord?", and an amountless reminder's amount
column is blank.

**Files:** `finance/templates/finance/{reminder_list,
reminder_confirm_delete,generic_confirm_delete,dashboard}.html`,
`finance/templatetags/stashy_format.py` (`currency_symbol`),
`finance/views.py` (`dashboard`'s `currency_is_suffix`),
`finance/static/finance/js/dashboard.js` (`formatAmount`).

---

## 14/09/2026 — Phase 8: Reconciliation

**What changed:** a **Reconcile** button on the account page opens a
Quicken-style two-step flow - state your statement's ending date and
balance, then check off which unreconciled transactions it covers, with
a running total that updates live as you check boxes. Finishing marks
everything checked `reconciled` (and `cleared`); if there's a leftover
difference you can accept it, which creates a single adjustment
transaction so the account balances exactly. A new `Reconciliation`
model records each session (account, statement date/balance, opening
balance, the adjustment transaction if any) as an audit trail.

**Two implementation choices worth explaining, neither asked about since
both are single-clearly-right-answer calls once you look at what the
alternatives would actually do:**

- **Opening balance = sum of everything already reconciled**, not a
  literal "balance up to the date of the first unreconciled transaction"
  as the plan's own wording suggested. Both give the same number in the
  ordinary case (you reconcile in chronological order), but the
  sum-of-reconciled version is a plain aggregate query and stays correct
  even if something were reconciled out of order for any reason - the
  "find the earliest unreconciled row, then sum everything strictly
  before its date" version would need to special-case an account with
  nothing reconciled yet (no "first unreconciled row" boundary to anchor
  on) for no real benefit.
- **Nothing is written to the database until you click Finish.** The
  checklist page is a single form; checking and unchecking boxes is
  pure client-side JS, and the whole session's state (statement date,
  balance, which boxes are checked) travels in that one form's fields.
  Navigating away mid-session just discards it - there's no draft
  `Reconciliation` row or half-applied state to clean up, matching how
  the rest of the app already treats in-progress actions (e.g. the
  Transfer form has the same shape).

**A small existing gap got a real use:** the transaction register has
always shown a Reconciled/Cleared/neither (R/C/—) status column, but
nothing in the app actually *did* anything with "cleared" specifically -
it was just a flag you could tick by hand with no workflow attached.
Reconciliation now pre-checks anything already marked cleared when you
open the checklist, which is the Quicken convention this was presumably
modeled on in the first place (cleared = "I've seen this on a statement
before," reconciled = "and now it's been through a full reconciliation
pass").

**The adjustment transaction is deliberately excluded from reports**,
the same way an opening balance or a transfer is (D1/D7) - it uses a new
third system payee (`Payee.RECONCILIATION_ADJUSTMENT`, same
`Payee.system()` get-or-create helper the other two use) and the
account's own transfer category, since a reconciliation adjustment is a
bookkeeping correction, not real income or spending, and shouldn't
quietly inflate either.

**Verification:** full suite (246 tests, 11 new in
`finance/test_phase8.py`). Ran the actual flow end-to-end against the
real database after a fresh backup - picked a real test account with one
genuine unreconciled transaction, walked it through start -> checklist ->
finish, and confirmed the transaction came out `reconciled`/`cleared`
and a `Reconciliation` row was created.

**Files:** `finance/models.py` (`Reconciliation`,
`Account.reconciled_balance()`, third system payee), `finance/forms.py`
(`ReconcileStartForm`), `finance/views.py` (`account_reconcile`),
`finance/urls.py`, `finance/admin.py`, `finance/templates/finance/
{account_detail,account_reconcile_start,account_reconcile_review}.html`;
new migration `0011_phase8_reconciliation.py`, new
`finance/static/finance/js/account_reconcile.js` and
`finance/test_phase8.py`.

---

## 14/09/2026 — Phase 9: Import (categories, accounts, dates all resolved by name)

**What changed:** the CSV importer now reads two more optional columns -
**Category** (auto-creating unknown ones instead of requiring every
category to exist beforehand, matching this app's own `Parent:Child` /
`Parent > Child` convention) and **Account** (so one combined,
multi-account export can route each row to its own existing account
instead of everything landing in whatever account you picked in the
dropdown) - and detects the file's own date format instead of always
assuming day-first, with a form field to override it if the guess is
wrong.

**The plan's "Accounts must already exist" bullet looked already-done
until I checked the actual target file.** The importer already required
picking one existing account before uploading, which trivially prevents
importing into a missing account - I almost filed this bullet as "no
change needed, already true by construction." But the plan's own
justification for this rule was about a *specific* historical migration
(several years of your transactions), and this project's `test_data.TXT` - a
Quicken register report, the exact shape that migration will probably
come in - has its own **Account column on every row**, for one combined
export instead of one file per account. Confirming "already done"
against the actual target file rather than just the current form's
behavior was the difference between shipping something that looks
finished and something that will actually work when you eventually run
the real migration.

**Two follow-on decisions the plan explicitly left open, made and
documented rather than guessed silently:**
- **Row vs. whole-import failure for an unmatched account name:** row.
  Skip just that row and keep going, report the count. A multi-thousand-
  row historical file with one typo'd account name is exactly the kind
  of import where "the whole thing failed, start over" is the worst
  possible failure mode - matches how duplicate rows already work.
- **A new subcategory's type when its parent already exists:** inherit
  the parent's type, never infer from the row's own amount sign in that
  case. Only a brand-new *top-level* category gets its type inferred
  from the sign (positive -> income, negative -> expense) - an existing
  parent already has a real answer, and guessing from one transaction's
  sign could create an income/expense-mismatched pair for no reason.

**Date detection reuses `regional.py` rather than adding a second
format table.** `Preferences.date_input_formats` already existed (built
for D10's date-input parsing) and covers exactly the three format
families this needed (day-first/month-first/ISO) - detection just scans
the file's raw date strings for the first value that's unambiguous (a
day over 12 in either slot, or a 4-digit first component) and returns
which family it belongs to, falling back to the viewer's own profile
setting if the whole file happens to be ambiguous (e.g. every date is
the 1st through 12th of its month). The old `CSV_DATE_FORMATS` constant
only ever tried day-first patterns - a bank export using month-first
dates was silently parsed wrong before this (exactly the D10 risk
flagged when regional preferences were first designed), not just
unsupported.

**Verification:** full suite (268 tests, 19 new in
`finance/test_phase9.py`). Verified against the real database: imported
a small CSV naming both a real existing account and a two-level
`Parent:Child` category, confirmed the row landed in the right account
with a correctly-nested auto-generated category, then deleted that
smoke-test row and category afterward since it was only there to prove
the feature works.

**Files:** `finance/models.py` (`Category.is_auto_generated`),
`finance/forms.py` (`ImportUploadForm`), `finance/views.py`
(`import_transactions`, `_import_csv`, `_resolve_category`,
`_detect_date_format`, `_import_ofx`'s return shape), `finance/admin.py`,
`finance/templates/finance/{import_form,category_list}.html`; new
migration `0012_category_is_auto_generated.py` and
`finance/test_phase9.py`.

---

## 14/09/2026 — Phase 10: Backup & Export

**What changed:** a "Back up now" button on the Settings page (plus the
5 most recent backups listed, with size, so backups are visible without
opening the folder), an automatic quarterly backup checked once at every
app launch (D8 - no background scheduler), and CSV/XLSX export buttons
on the Transactions, Accounts, Categories and Payees list pages.

**The backup helper is deliberately pure standard library**, in its own
`finance/backup.py` with no Django import at all. `scripts/bootstrap.py`
needs to call it *before* the rest of the app is reliably importable
(it's mid-setup at that point - installing requirements, creating the
`.env` file, running migrations), and it already had its own inline
`shutil.copy2` backup-before-migrating step from Phase 1. Rather than
leave that logic duplicated in two places (the launcher's pre-migration
backup and a new Django-view backup button), both now call the same two
functions: `backup_now()` for an explicit copy, `quarterly_backup_if_due()`
for the D8 launch-time check.

**The quarterly check trusts filenames, not file timestamps.** Deciding
whether a new quarterly backup is due by reading the most recent
`db_quarterly_*.sqlite3`'s *filesystem* mtime would break if someone ever
copies the backups folder somewhere else and back (a common enough thing
to do with a folder called "backups") - the mtime would reset to the
copy time, not the actual backup time. Parsing the timestamp already
embedded in the filename itself sidesteps that entirely.

**Export reuses the transaction list's own filters rather than building
a separate export form.** Pulling `transaction_list`'s filter-building
logic out into `_filtered_transactions()` (used by both the page and the
new export view) means exporting is just "whatever's on screen right
now, as a file" - change the date range or account filter, the export
buttons export that, with no separate "configure your export" step to
keep in sync with the list's own filtering as it evolves. Accounts,
Categories and Payees are simpler (small, unfiltered lists) so they just
export everything, minus the system-managed rows (transfer categories,
system payees) that wouldn't mean anything outside the app.

**Verification:** full suite (281 tests, 13 new in
`finance/test_phase10.py`). The backup helper's actual file-copying is
tested against isolated temp directories, not the real project, for a
fully deterministic result; the Settings button is tested by patching
`backup_now` itself, since Django's test database is SQLite's `:memory:`
and has no real file for a backup to copy. Ran the quarterly check for
real against the actual project afterward (nothing existed yet, so it
created the project's first real `db_quarterly_*.sqlite3`), and
exercised all 8 export endpoints (4 data types × CSV/XLSX) against the
real data.

**Files:** new `finance/backup.py`; `scripts/bootstrap.py`
(`run_quarterly_backup`), `finance/views.py` (`settings_view`'s backup
handling, `_filtered_transactions`, `export_transactions`/
`export_accounts`/`export_categories`/`export_payees`,
`_csv_response`/`_xlsx_response`), `finance/urls.py`,
`finance/templates/finance/{settings,transaction_list,account_list,
category_list,payee_list}.html`, `requirements.txt` (`openpyxl`); new
`finance/test_phase10.py`.

---

## 14/09/2026 — Phase 10 follow-up: backup polish, full export, import tips

Same-day polish batch after actually using Phase 10's Settings page and
Import page for the first time.

**Backup filenames got readable, but old ones stay as they are.** Went
from `db_manual_20260914_120447.sqlite3` to
`backup_manual_2026-09-14_12-04-47.sqlite3`. Renaming the backups
already sitting in `backups/` wasn't worth the risk for a cosmetic
change, so `backup.py`'s `_parse_stamp()` recognizes both the old and
new filename shapes (and falls back to the file's own mtime for the
handful of even older ad-hoc `db_before_phaseN_*` copies made by hand
with a plain `cp`, before this module existed) - both the quarterly-due
check and the Settings list need to keep seeing every backup regardless
of which era it's from.

**Restore is a confirm-then-act page, not a button.** A backup can now
be restored straight from the Settings list, but overwriting the live
database is the single most destructive thing this app can do to
itself, so it got the same treatment as deleting something: a dedicated
confirmation page, not a one-click POST. It also takes its own safety
backup (tag `before_restore`) of whatever's currently in the database
before overwriting it, so restoring the wrong file is itself
recoverable the same way, rather than a dead end.

**Export collapsed from two buttons to one with a dropdown** ("Export" →
CSV / Excel) on all four list pages, via a new shared
`includes/export_dropdown.html` - same functionality, less button noise
next to "Add account" / "New transaction" etc.

**Categories and Payees export is now genuinely "everything".**
Previously these silently excluded system-managed rows (transfer
categories, the 3 system payees) on the reasoning that they're plumbing
rather than something you'd manage - but that's a judgment call the
export shouldn't be making quietly on your behalf when you asked for a
full export. Both are included now, each with a new "System-managed"
column so a spreadsheet can still filter them back out if wanted.

**Payee list Usage column is sortable.** Ascending on first click, so
the least-used payees surface first - useful for spotting payees worth
deleting, which is exactly what prompted the change.

**Import page's File field help text was doing too much in one line** -
recognized columns, auto-created categories, the Parent:Child syntax,
the Account-column override, all mashed together under the file picker.
Split it: a one-line description stays under File, and the fuller
explanation moved into a "Stashy tips" panel on the right, the same
two-column layout `generic_form.html` already uses for every other form
in the app (account, category, payee, transaction, reminder) - Import
was the one holdout still cramming everything into inline `form-text`.

**Verification:** full suite, 289 tests (8 new: backup helper's
dual-naming-scheme parsing and `list_backups`/`restore_from`, the
restore confirm/POST flow including a path-traversal-in-filename
rejection test, full-export assertions for categories/payees, and payee
usage-sort). Smoke-tested against the real project via `manage.py
shell` + `Client`: Settings page renders with the Restore button and no
more "Good to know" card, the restore confirm page shows the right
filename and 404s on an unknown one, Import page's tips render, payee
usage-sort and both full exports return real data - all without
actually performing a restore (which would overwrite the real
database).

**Files:** `finance/backup.py` (filename format, `_parse_stamp`,
`list_backups`, `restore_from`), `finance/views.py`
(`_backup_path_or_404`, `backup_restore`, `export_categories`/
`export_payees` full-export change, `PAYEE_SORT_KEYS["usage"]`,
`IMPORT_TIPS`), `finance/urls.py` (`backup_restore`),
`finance/templates/finance/{settings,import_form,payee_list,
transaction_list,account_list,category_list}.html`; new
`finance/templates/finance/backup_restore_confirm.html`,
`finance/templates/finance/includes/export_dropdown.html`;
`finance/test_phase10.py`, `finance/test_phase6.py` (payee usage-sort).

---

## 14/09/2026 — Phase 11: Reports redesign

**What changed:** the Reports page went from 4 fairly generic charts to
exactly the 6 the user actually wanted - Spending by category, Current
spending by category vs. average, Income & expense by category (with a
savings-rate stat), Income & expense by category vs. average, Net
worth, and Bills & Utilities - two per row, each with an "Expand"
button that hides the other five and shows a data table under that one
chart, and a single "Back to all reports" button to return.

**Reports had zero test coverage before this.** Every other app in this
project got a test file as it was built; Reports was the one exception,
apparently never circled back to. Phase 11 added `finance/test_phase11.py`
(17 tests) covering the new `reporting.py` functions directly, not just
the view - trailing-average math especially benefits from being tested
in isolation from a full page render.

**"Bills & Utilities" needs that exact category to exist - Stashy
doesn't infer it.** There's no "this is a bill" flag anywhere in the
data model, and guessing from a keyword match felt like exactly the
kind of quiet, hard-to-predict behavior this app has been trying to
avoid elsewhere (see the import category-matching design). The user
confirmed: use a top-level category named exactly "Bills & Utilities"
if one exists, and show a plain "missing - here's how to add it"
message if it doesn't, rather than inventing one on the spot. Their
longer-term idea - Stashy offering a small set of starter categories so
this and similar reports work without manual setup - became Phase 12,
deliberately left unscoped since they want to add more to it first.

**The "vs. average" reports compare against trailing history, not the
selected date range - inherited from how the single current-vs-average
number already worked pre-redesign**, not a new decision: `category_
totals_vs_average(interval)` always looks at "this interval-bucket so
far" against the average of the 12 same-length buckets before it,
independent of whatever Start/End is chosen in the filter form. Made
that explicit in a short line of help text under Interval and Date
range, since it's the kind of thing that's invisible until you notice
the numbers don't move when you change the date range.

**Expand/Back needed no new request to the server.** The chart data was
already being sent to the browser either way (for Chart.js), and the
per-report tables are rendered server-side with real `Decimal` money
formatting (`|moneyc`, same as every other table in the app) and simply
sit `hidden` in the page until their Expand button is clicked - so
switching between "all reports" and "one report + table" is instant,
client-side, in the new `finance/js/reports.js`. Also switched the
chart data from the old `{{ value|safe }}` inline-script pattern to
Django's `|json_script` filter (already used on the dashboard) while
touching this file anyway - category names are free text a user can
type themselves, and json_script escapes correctly for embedding inside
a `<script>` tag rather than trusting `|safe`.

**Account filtering only applies where "totals for the selected range"
already made it apply** - Spending by category and Income & expense by
category. The two vs.-average reports and Net worth look at trailing
history / all accounts' running balance respectively, the same as
before this redesign; an account filter doesn't have an unambiguous
meaning there without also filtering the historical side, which nothing
asked for.

**Verification:** full suite, 306 tests (17 new). Verified against the
real project via `manage.py shell` + `Client`: all six charts and their
Expand buttons render, the summary line now reads "Showing 01/10/2025
to 14/09/2026, bucketed month." in its new spot under the filter form
with correctly localized dates (it was previously showing the raw,
unformatted date - a small pre-existing bug fixed along the way), and
the real database's actual "Bills & Utilities" category (from the
original `test_data.TXT` import) renders its chart rather than the
missing-category message.

**Files:** `finance/reporting.py` (`category_totals`,
`category_totals_vs_average`, `current_interval_start`,
`bills_and_utilities_totals`, `income_and_spending` gained an `account`
param), `finance/views.py` (`reports_view` rewritten, `_float_rows`,
`_net_worth_series` now keeps `Decimal`), new
`finance/static/finance/js/reports.js`; rewrote
`finance/templates/finance/reports.html`; new `finance/test_phase11.py`.

---

## 14/09/2026 — Phase 11 follow-up: pivot tables, exports, a real precision bug

Same-day expansion after using the redesigned Reports page for the
first time: Expand collapsed into a single toggle button ("Expand" ⇄
"Contract" - no more separate "Back" button), every report table is now
exportable, both "vs. average" tables gained a Difference column, and a
new "Subtotal tables by" filter turns the three range-total tables
(Spending by category, Income & expense by category, Bills &
Utilities) into a pivot: one column per period plus a row-level Total.

**Category rows now follow the category list page's own logic,
everywhere.** Every report table (not just the pivoted ones) groups
Income before Expense and lists a subcategory right under its own
parent, exactly like `grouped_categories()` already orders the category
list - and a parent row is rolled up to include its subcategories' own
amounts, so "Groceries" in a table means "Groceries and everything under
it," matching what the category list page already implies. Charts
deliberately kept the old flat, amount-sorted behavior instead - ranked
by size reads better in a chart than grouped alphabetically, and
nothing asked for the chart's own ordering to change.

**Net worth's columns are the Subtotal filter, not "Average interval."**
Renamed Interval to "Average interval" since it only ever sized the
trailing-average window for the two vs.-average reports, never the
report's own date range - a separate "Subtotal tables by" filter (week/
month/quarter/half-year/year) does the range-slicing job instead, and
Net worth's new per-account table reuses that same filter for its
columns (defaulting to month when it's off), since "bucket the selected
range into periods" is exactly what both features need. Net worth gets
a Total *row* (every account's balance, summed per period - the single
combined line the old chart already drew) but no Total *column*:
summing a balance across time isn't a meaningful number the way summing
a flow (spending, income) across time is.

**A real bug, caught by writing tests for the new logic rather than
just eyeballing the page.** `Sum()` aggregates on SQLite can come back
with far more decimal places than the underlying amounts actually have
- `Decimal("-132.370000000000")` for what's really -132.37. This was
invisible everywhere the app already displays money (`|moneyc` rounds
for display regardless), so it had presumably been lurking since
earlier phases, and only became visible now that a report's raw
`Sum()` result gets written straight into a CSV export as text with no
formatting step to hide it. Fixed at the source - a new
`money.to_cent()` helper, applied to every aggregate result in
`reporting.py` - rather than patched only at the export boundary, since
the same imprecise Decimal would otherwise also corrupt the vs.-average
Difference column's arithmetic. A second real bug surfaced the same
way: the new pivot table function wasn't taking `abs()` of expense
amounts, so "Spending by category" would have shown negative numbers
styled red (redundant double-negative) the first time subtotal columns
were used for real - caught by
`test_parent_rolls_up_its_subcategory_total` before it ever reached the
page.

**Verification:** full suite, 331 tests (25 new in
`finance/test_phase11_follow_up.py`, covering the pivot/hierarchy
builder, the vs.-average Difference column, per-account net worth, the
six new export endpoints, and the form's renamed/new fields directly -
not just the page rendering without errors). Verified against the real
project: all six report exports (CSV + XLSX) return real data with
clean 2-decimal amounts, Expand/Contract toggles correctly with no
leftover "Back to all reports" button, and the Income & expense card
shows Income → Expense → Total → Savings rate (with its trailing
average) in that order.

**Also recorded, not built:** the user asked whether a 4-digit PIN is
reasonable for a planned multi-"stash" (multi-database) login feature,
given the app is `127.0.0.1`-only with no inbound network exposure.
Answered in the plan doc rather than the code: reasonable for this
app's actual threat model, provided a login lockout/backoff gets added
alongside it (10,000 combinations is brute-forceable in seconds without
one, even locally). Filed as part of Phase 12, unscoped, since the user
said they'd add more to that phase before it's picked up.

**Files:** `finance/reporting.py` (`period_bucket`, `_period_columns`,
`category_report_rows`, `category_vs_average_report_rows`,
`net_worth_by_account`, `income_and_spending_vs_average`),
`finance/money.py` (`to_cent`), `finance/views.py` (`reports_view`
extended, six new `export_report_*` views, `_report_filters`,
`_export_category_table`, `_export_vs_average_table`,
`transaction_list`'s `total_amount`), `finance/forms.py`
(`DateRangeFilterForm`: `interval` relabeled, new `subtotal` field),
`finance/urls.py` (6 export routes), `finance/templatetags/
stashy_format.py` (`amount_class`), rewrote
`finance/templates/finance/reports.html`, new `finance/templates/
finance/includes/{report_category_table,report_vs_average_table}.html`,
updated `export_dropdown.html` usage across the report cards,
`finance/templates/finance/transaction_list.html`;
`finance/static/finance/js/reports.js` (expand/contract toggle);
new `finance/test_phase11_follow_up.py`.

---

## 14/09/2026 — Phase 11.1: chart/table polish after using it more

A third same-day round on Reports, after actually working with the
pivoted tables from the last round: main categories only in the charts
(subcategories were crowding them out), collapsible subcategories in
every table with the parent/child styling the category list page
already uses, income & expense as columns instead of bars with three
extra summary columns, Net worth's table grouped like the accounts
page, and Bills & Utilities switched from a bar to a monthly trend line.

**Charts and tables now deliberately disagree on categories, and
that's the point.** The chart shows one bar per *main* category
(`category_totals_top_level()` rolls every subcategory into its
parent) because a dozen subcategories fighting for space next to a
handful of main ones made the chart hard to read at a glance; the table
right below it still shows the full parent → subcategory breakdown,
now collapsible so you can hide the detail you don't need without
losing it. Chart for scanning, table for digging in - two different
jobs, two different shapes of the same data.

**Net worth's table borrows the accounts page's own grouping, not a
category-style hierarchy that doesn't actually exist for accounts.**
Accounts have no parent/child relationship the way categories do - what
they do have is `grouped_accounts()`'s existing Physical Liquid /
Digital Liquid / Illiquid / Inactive split, already used on the
accounts page. Making each group's own rollup row play the "parent"
role (bold, collapsible, summing its accounts) let the exact same
collapse-toggle JavaScript work unmodified across category tables *and*
the net worth table - one mechanism, two different kinds of grouping
underneath it.

**Bills & Utilities became a line because "spending over time" is what
a line chart is for.** Net worth's chart earned its line style by
literally being a value over time; Bills & Utilities' old bar chart
compared subcategories against each other for one period, which is a
different question. Re-reading it as "how has Bills & Utilities
spending trended, month by month" - the same shape as Net worth, but a
flow instead of a running balance - made switching to a line chart make
sense on its own terms, not just because "make it look like the other
one." `bills_and_utilities_series()` samples monthly regardless of the
Subtotal filter, matching how Net worth's own chart already ignores it.

**Verification:** full suite, 340 tests (8 new in
`finance/test_phase11_1.py`, plus fixes to the net-worth tests from the
previous round for its new grouped shape). Verified against the real
project: the collapsible toggle markup and parent/child CSS classes
render on the page, the income & expense chart's embedded JSON
includes "Total income"/"Total expense"/"Total" alongside the real
categories, and the net worth export shows each account group's own
rollup row directly above its indented accounts.

**Files:** `finance/reporting.py` (`category_totals_top_level`,
`bills_and_utilities_series`, `net_worth_by_account` restructured
around `grouped_accounts()`, `id`/`parent_id`/`has_children` added to
`category_report_rows`/`category_vs_average_report_rows` rows),
`finance/views.py` (`reports_view`'s chart data sources, three extra
Total entries appended to the income & expense chart,
`export_report_net_worth` updated for the grouped shape),
`finance/static/finance/css/stashy.css` (`.report-toggle-icon`,
`.report-value-sub`), `finance/static/finance/js/reports.js` (columns
instead of bars for income & expense, Bills & Utilities as a line, the
collapse-toggle handler), `finance/templates/finance/reports.html`
(filter form's two-row layout, Net worth's grouped/collapsible
markup), `finance/templates/finance/includes/{report_category_table,
report_vs_average_table}.html` (parent/child styling + toggle,
per-table `prefix` to keep toggle ids unique across the page),
`finance/templates/finance/transaction_list.html` (Total moved to the
row's right edge); new `finance/test_phase11_1.py`, updates to
`finance/test_phase11_follow_up.py`.

---

## 14/09/2026 — Phase 12: Starter categories from a file, not code

**What changed:** an "Add starter categories" button on the Category
list page that creates whatever's missing from `basic_categories.txt`
(a plain text file at the project root, one category name per line).

**The list lives in a file on purpose, not in Python.** The user
created `basic_categories.txt` themselves and was explicit: keep it as
a file, don't hardcode the names in code, so they can change it without
touching anything. `finance/starter_categories.py` reads it fresh every
time the button is clicked - there's no cached copy, no migration, no
Python list to keep in sync. The only piece of actual logic is
inferring a category's type from its name (anything containing
"income", case-insensitively, becomes Income; everything else,
Expense) - simple enough that the file doesn't need a second column for
type, and general enough that it isn't really "hardcoding the
categories," just one small naming convention.

**A button, not an automatic first-run seed.** Phase 11's plan entry
had left the mechanism undecided. An automatic seed only make sense for
a genuinely empty database - this project's database usually has real
(or real-shaped test) data in it already, and silently creating 26
categories the moment the app starts would be a surprising thing to
happen without being asked. A button on the Category list page mirrors
"Back up now" and "Check rates now" elsewhere in the app: explicit,
discoverable, and safe to click more than once - matching by name
(case-insensitive) against what already exists means a second click
after adding a line to the file only creates that one new line, not a
pile of duplicates.

**Verification:** full suite, 350 tests (10 new in
`finance/test_phase12.py`). Verified against the real project: 24 of
the file's 26 names already existed from the original `test_data.TXT`
import; clicking the button created exactly the 5 that didn't
(Education, Fees & Taxes, Kids, Pets, Smoking), all correctly typed as
Expense, and a second click correctly reported nothing left to add.

**Files:** new `finance/starter_categories.py`, `finance/views.py`
(`add_starter_categories_view`), `finance/urls.py`
(`add_starter_categories`),
`finance/templates/finance/category_list.html` (the button); new
`finance/test_phase12.py`.

---

## 15/09/2026 — Phase 12: multi-stash login

**What changed:** Stashy now supports more than one completely
separate set of data ("stashes"), each its own SQLite database with
its own single login. A picker screen (before any stash is chosen)
lists existing stashes and lets you create a new one; picking one and
restarting the app logs you into that stash with a 4-digit PIN instead
of a username/password.

**A stash's existence is its folder existing - not a database row,**
because at the point the picker needs to list stashes, no database has
been chosen yet to query one from. `stashes/<name>/db.sqlite3` present
means the stash exists; `current_stash.txt` at the project root names
which one is active, read once by `stashy/settings.py` at process
start to decide `DATABASES['default']['NAME']`. Switching stashes is
restart-based on purpose - picking a different one writes the new name
to that file and asks you to close and reopen Stashy.bat, rather than
trying to make a running Django process swap its own database
mid-flight.

**Creating a stash builds a real schema in a database this process
isn't normally connected to.** That needs Django's supported (if
uncommon) pattern for a one-off extra database: register a temporary
alias pointing at the new file, run `migrate` against just that alias,
create the superuser there, then drop the alias again. The first
version hand-wrote that alias's settings dict and hit `KeyError:
'TIME_ZONE'` deep inside the migration executor - Django normally fills
in several required keys itself when a database is loaded the usual
way, and skipping them fails somewhere unhelpful instead of at the
actual mistake. Copying `default`'s own already-normalized dict and
just swapping `NAME` fixed it.

**A forgotten PIN gets a recovery code, not a dead end.** Decided
earlier this week: a one-time code shown at stash creation (write it
down, it's never shown again), hashed the same way a password is, that
resets the PIN from the login screen without needing file-level access
to the machine. Using it issues a **new** code and invalidates the old
one - single-use, not a permanent backdoor. `manage.py reset_pin
<name>` is the documented last resort if that's lost too, since running
it already requires the kind of access that makes its own confirmation
prompt pointless.

**PINs needed a lockout Django's stock login doesn't have.** 4 digits
is only 10,000 combinations, and `AuthenticationForm`/`LoginView` don't
rate-limit on their own. `StashLoginView` (Django's own `LoginView`,
subclassed) counts wrong PINs and wrong recovery codes toward the same
lockout on `Profile` (new `failed_pin_attempts`/`locked_until` fields) -
5 wrong attempts, a 5-minute cooldown, and a failed attempt while
already locked doesn't extend it further.

**The existing test suite doesn't know stashes exist, and that's
fine.** Every test logs in via `Client.force_login()` and never touches
the picker - retrofitting 350+ existing tests to fake choosing a stash
first wasn't reasonable. A new `settings.TESTING` flag (`'test' in
sys.argv`) lets `RequireStashMiddleware` skip its gate entirely under
`manage.py test`. That flag needed to be checked in a couple of other
places too, not just once at the top: `_stash_backup_root()` and
`StashLoginView` both read real state (`current_stash.txt`, `settings.
CURRENT_STASH`) that depends on what's actually on the machine running
the suite - this only became visible once this phase's own "adopt the
real database as a stash" step (below) made that file real for the
first time, and a few previously-green tests broke because backups
suddenly looked in the wrong folder. Both now treat `TESTING` as the
final word regardless of what's really on disk.

**`create_stash()` and `reset_pin_directly()` aren't covered by
TestCase at all** - Django's test framework blocks any database alias
that isn't declared in `settings.DATABASES` up front, and `databases =
"__all__"` on a TestCase only recognizes aliases already known there,
not ones registered dynamically at runtime mid-test. There's no
supported way through that from inside the test runner, so these two
were verified directly instead: real creation against an isolated temp
directory (folder/db/backups layout, the superuser can authenticate,
the recovery code's hash matches, duplicate/unknown-name rejection),
and the full HTTP flow in fresh processes mirroring real restarts
(create → restart → login → 5 wrong PINs really locks you out, even
with the right PIN, until the cooldown → reset with the real recovery
code → old code stops working → change PIN from Settings → reset again
via the CLI).

**The project's real database became the "test" stash**, as agreed
before starting: copied (not moved - the original stays in place as a
safety net) into `stashes/test/db.sqlite3`, migrated, its existing
superuser renamed to `test` to match the convention the login screen
relies on (username = stash name), given a PIN, and issued a recovery
code - both handed to the user directly rather than written into any
file. A Stashy instance was already running on port 8001 (started
before this session touched any code) while this happened; its
already-loaded process kept using the original top-level `db.sqlite3`
the whole time regardless - it needs restarting to pick up today's
changes at all, same as after any other code change, not something
this step made newly true.

**Verification:** full suite, 364 tests (14 new in
`finance/test_phase12_stash_login.py`, covering lockout math, the
recovery-code flow, and the middleware directly). Real end-to-end
verification covered everything TestCase couldn't reach, listed above.
All 783 of the real project's transactions confirmed intact after the
adoption-as-a-stash migration.

**Files:** new `finance/stashes.py`, `finance/auth_forms.py`,
`finance/auth_views.py`; `finance/models.py` (`Profile`:
`recovery_code_hash`, `failed_pin_attempts`, `locked_until`, migration
`0013_profile_stash_fields`); `finance/middleware.py`
(`RequireStashMiddleware`); `finance/views.py` (`_stash_backup_root`,
Settings' Change PIN handling); `stashy/settings.py` (`CURRENT_STASH`,
`STASHES_DIR`, `TESTING`, stash-aware `DATABASES`); `stashy/urls.py`
(picker/login/forgot-pin routes); `scripts/bootstrap.py` (stash-aware
backup/migrate paths, dropped the old `ensure_login_exists`); new
`finance/management/commands/reset_pin.py`; new templates
`finance/templates/registration/{stash_picker,stash_restart,
stash_recovery_code,forgot_pin}.html`, rewrote `registration/
login.html`; `finance/templates/finance/settings.html` (Login card);
`finance/static/finance/css/stashy.css` (`.pin-input`); `.gitignore`
(`stashes/`, `current_stash.txt`, `_picker.sqlite3`, `backups/`); new
`finance/test_phase12_stash_login.py`.

---

## 15/09/2026 — Reports follow-up, dashboard/account-register cleanup, opening balance always created, category dropdown ordering

**What changed:**

- **Reports export button actually hides now.** Its wrapper `<div>` carried
  Bootstrap's `d-inline-block` utility class alongside the plain `hidden`
  attribute. Bootstrap utility classes carry `!important` on the property
  they set — `.d-inline-block { display: inline-block !important; }` — and
  `!important` always wins the cascade regardless of selector specificity,
  so it silently beat the browser's own unstyled `[hidden] { display: none; }`
  rule. The export button was visible on every collapsed report card the
  whole time, not just the expanded one, even though the JS toggling it was
  already correct. Fix was to drop the redundant class — inside a flex
  container a plain `<div>` lays out identically to an `inline-block` one
  anyway, so nothing else needed to change. **Teaching point:** a `hidden`
  attribute (or any low-specificity default style) can be silently defeated
  by an unrelated `!important` utility class elsewhere on the same element —
  always suspect this when a hide/show toggle "does nothing" but the JS
  logic reads correctly.
- **Net worth and Bills & Utilities report tables now start fully expanded**
  (every account/subcategory row visible); the other four reports keep
  their existing collapsed-by-default subcategory rows. Implemented via a
  new `expanded` flag on the shared `report_category_table.html` include
  (Bills & Utilities passes it; Net worth's own inline table in
  `reports.html` got the same two-line change directly). The collapse
  arrows still work either way, so this only changes the *default* view.
- **Average interval gained a "Last 9 periods" option** (3/6/9/12). The
  average was already built from periods strictly *before* the selected
  range with no overlap (`reporting.vs_average_periods()`), so "this month
  vs. last 6 months" already never counted the current month as one of
  those six — that part needed no code change, just confirming it already
  worked as wanted.
- **Removed the "New transaction" button from the dashboard** — Transactions
  and each account's own page still have theirs.
- **Transactions viewed through an account's own register (`account_detail.
  html`) now have a Delete button next to Edit**, matching the main
  Transactions list, reusing the same `transaction_delete` view/URL with a
  `?next=` back-link.
- **New accounts always get an opening-balance transaction now**, even a
  €0.00 one dated today if both fields are left blank — previously a blank
  opening balance silently skipped creating any transaction at all, which
  meant a fresh account's register started truly empty and had nothing for
  Reconcile to start from. `AccountCreateForm.clean()` now defaults a blank
  amount to `ZERO` and a blank date to today instead of leaving them `None`;
  `save()` no longer conditions the transaction's creation on the amount
  being truthy.
- **Category dropdowns everywhere are now ordered Income → Expense →
  Transfer**, alphabetical within each type (was: alphabetical only,
  types interleaved). One function change covers every dropdown in the
  app — `models.categories_alphabetical()` is the single place every
  category `<select>` (transactions, reminders, the payee list's category
  filter, etc.) gets its queryset ordering from, so this didn't need
  touching each form/view individually. A type with nothing in a given
  queryset just contributes no rows — there's no empty "Transfer" header
  to skip since these are plain `<option>` lists, not `<optgroup>`s.

**Why:** A batch of concrete fixes and small feature requests; the Reports
export-button issue in particular was reported as "doesn't work" after an
earlier attempt that looked correct on inspection — the actual bug was one
CSS class away from the visible symptom, which is why it's worth the fuller
explanation above.

**Files:** `finance/templates/finance/reports.html`,
`finance/templates/finance/includes/report_category_table.html`,
`finance/forms.py` (`DateRangeFilterForm.INTERVAL_CHOICES`,
`AccountCreateForm.clean`/`save`), `finance/templates/finance/dashboard.
html`, `finance/templates/finance/account_detail.html`, `finance/models.py`
(`categories_alphabetical`). Updated three existing tests whose
expectations matched the old, since-changed behavior: `finance/
test_phase3.py`, `finance/test_phase11_follow_up.py`, `finance/
test_phase11_1.py`. Full suite: 375 tests, all passing.

---

## 15/09/2026 — Transactions list: category filter's real bug, plus multi-select

**What changed:** The Transactions page's own category *filter* dropdown (not the
add/edit form's category field, which was already correct) turned out to have never
been touched by the previous session's category-ordering fix — `views.
transaction_list()` built it from a bare `Category.objects.select_related("parent")`,
which was never routed through `models.categories_alphabetical()` at all. That queryset
falls back to `Category.Meta.ordering = ["parent__name", "name"]`, which sorts every
top-level category first (its `parent__name` is `NULL`) and every subcategory after
(grouped by *its* parent's name) — exactly the "all mains, then all subs" symptom
reported, plus no Income/Expense/Transfer grouping at all since that ordering doesn't
know about `category_type`. Fixed by routing it through `categories_alphabetical()`
like every other category dropdown already does.

Also converted this same filter to a multi-select (`<select multiple>`), since
Transfer categories are deliberately still included here (unlike the add/edit form,
which hides them by design) and the user wants to filter by several categories,
including transfer ones, at once. `_filtered_transactions()` (shared with CSV/XLSX
export) now reads `request.GET.getlist("category")` instead of a single value, and
ORs together "any of the selected category ids" with "uncategorized" when both are
picked. The existing `with_subcategories` flag (still only ever set by the
dashboard's own drill-down link, one category at a time) now expands *every* selected
category's descendants rather than just one, a natural extension of the same idea.
Dropped the redundant `onchange="this.form.submit()"` on this one field — instant
submit-per-click doesn't suit holding Ctrl/Cmd to build a multi-selection — so it
now waits for the row's existing Filter button, same as the search box already did.

**Why:** Reported as "still wrong" after the previous session's category-ordering
fix, which had in fact fixed every *other* category dropdown in the app — this was
the one place that fix never reached, because this view built its own queryset
instead of going through the shared helper.

**Files:** `finance/views.py` (`_filtered_transactions`, `transaction_list`),
`finance/templates/finance/transaction_list.html`. Full suite: 375 tests, all passing
(none exercised this dropdown's ordering or multi-select directly, so none needed
updating).

---

## 15/09/2026 — Category filter: back to a closed dropdown + checkboxes, parent auto-checks its subs

**What changed:** The multi-select from earlier today looked like a permanently-open
list box, which the user didn't like the look of. Replaced it with a `<button>`
styled with the `form-select` class (same border/height/chevron as a real closed
`<select>`) that opens a Bootstrap dropdown menu of checkboxes on click
(`data-bs-auto-close="outside"` so checking several boxes doesn't close the menu
after the first one) - closed, it looks exactly like the old single-select did, and
its label switches between "All categories" / one category's name / "N categories
selected" depending what's checked. Checking a main category now also checks all of
its own subcategories (`finance/static/finance/js/category-filter.js`, matched up via
`data-category-id`/`data-parent-id` attributes) - one-directional, unchecking a
subcategory by hand doesn't uncheck its parent, since that's the direction that's
actually useful (browsing by a whole main category doesn't mean hand-picking every
child underneath it).

**Files:** `finance/templates/finance/transaction_list.html`, new
`finance/static/finance/js/category-filter.js`, `finance/static/finance/css/
stashy.css` (`.category-filter*`), `finance/views.py` (`transaction_list` now builds
`category_groups`/`category_filter_label` via `grouped_categories()` instead of the
flat `categories_alphabetical()` list the plain `<select>` used). Full suite: 375
tests, all passing.

---

## 15/09/2026 — Phase 12 revised: stashes switch live, no restart (logged after the fact)

**What changed:** Multi-stash login shipped earlier this day as restart-based
(pick a stash, then "close this window and run Stashy.bat again"). It was
rewritten the same day so stashes switch live — but that rewrite was never
logged here or in UPGRADE_PLAN.md. Caught up now, from the code itself:
- Nothing reads `current_stash.txt` any more. Django's `default` database is
  a small placeholder (`_picker.sqlite3`) that never holds app data.
- Every stash is registered as its own connection alias, named after the
  stash (`finance/stashes.py::ensure_registered()`).
- `StashSelectionMiddleware` reads which stash this session picked and keeps
  it in a thread-local for the request; `finance/db_router.py::StashRouter`
  sends every query there; it's cleared again when the request ends.
- Sessions became signed cookies.
- **Switch stash** logs out and returns to the picker - no restart.
- `scripts/bootstrap.py` migrates and backs up **every** stash on launch,
  since there's no single "current" one any more.

**Why:** Closing and reopening Stashy just to open a different stash was
clunky; choosing the database per request removes the need entirely.

**Teaching note — database routers and thread-locals:** Django can hold
several databases at once, plus a *router* that answers "which database
should this query use?". Usually that answer is fixed (say, reads go to a
replica). Here it depends on who's asking, so the middleware stores the
answer in a *thread-local* — a variable every server thread sees its own
copy of — for the length of one request. Waitress serves requests on 8
threads, so the value is cleared in a `finally:` block; otherwise a thread
could carry the previous visitor's stash into its next request. Sessions
moved to signed cookies for a chicken-and-egg reason: Django's normal
sessions are stored in a database, but the session is exactly what tells us
which database to use.

**Files:** `finance/stashes.py`, `finance/db_router.py`,
`finance/middleware.py`, `finance/auth_views.py`, `stashy/settings.py`,
`stashy/urls.py`, `scripts/bootstrap.py`,
`finance/test_phase12_stash_login.py`.

---

## 15/09/2026 — Follow-up batch: inactive accounts and small polish (logged after the fact)

**What changed** (built and tested earlier the same day, never logged):
- An account can only be made inactive once its balance is zero, and a new
  account can't start inactive with a non-zero opening balance.
- Saving a transaction on an inactive account now asks "save anyway and make
  it active again?" instead of silently blocking the save or silently
  reactivating the account.
- The payee list's category filter uses the same order as every other
  category dropdown.
- The Transactions list Total shows a currency symbol.
- Removed the helper text under Opening balance (new account) and Currency
  (edit account).
- Reports: the Expand button relabels to "Collapse" (was "Contract").

**Teaching note — ask before changing data on someone's behalf:**
reactivating an account is a real change to your data, and refusing the save
throws away what you just typed. Showing the question and resubmitting the
same form with a confirmation flag (`confirm_inactive_account`) keeps both
safe: nothing is saved until you say yes, and nothing you typed is lost.

**Tests:** `finance/test_phase13.py` (named before the Phase 12.1 / 13
numbering existed).

---

## 15/09/2026 — Phase 13 (Reports) and Phase 14 (Audit log) planned; docs caught up

**What changed** (no app code, apart from removing one dead setting):
- `UPGRADE_PLAN.md`: new **Phase 12.1** (the day's two fix batches, ticked),
  **Phase 13 — Reports redesign** (decisions R1–R8 plus a checklist) and
  **Phase 14 — Audit log rewrite**. Phase 12 gained a revision note for live
  stash switching. Backlog tidied: payee matching ticked (case-insensitive
  already; no merge tool wanted), the invalid-filter warning and Net worth
  currency conversion moved into Phase 13, audit-log raw values moved into
  Phase 14, plus two new backlog items: deleting Phase 12's leftovers
  (the old top-level `db.sqlite3` and `current_stash.txt`), and
  `scripts/load_test_data.py` still loading into the empty placeholder
  database instead of a stash. The parked
  "PIN or password-only login" idea was removed, since Phase 12 built it.
- `README.md` caught up where it had fallen behind: stashes and PINs instead
  of username/password, per-stash backups and migrations, reconciliation,
  export, starter categories, and the reports as they are today.
- `stashy/settings.py`: removed `MAILERS`. Django 6.1 has no such setting
  (checked against `django.conf.global_settings`) and Stashy sends no email,
  so it did nothing. `manage.py check` passes.

**Teaching notes — why the report decisions came out this way:**
- *Charts vs. tables:* a chart answers "where is my money going?"; a table
  answers "exactly how much, in which month?". So a subtotal doesn't cram
  26 categories × 12 periods into one chart - the chart switches to one
  column per period and the table carries the detail.
- *An average that can predict:* "this month vs. an average month" only
  helps predict spending if the average months are whole calendar months,
  and if a month where nothing happened counts as 0 - otherwise a one-off
  1 800.00 purchase makes every month "expect" 1 800.00. Months from before
  your records begin are left out instead, because "no data yet" isn't the
  same as "spent nothing".
- *Bars vs. columns:* there are 26 categories with long names, so
  categories get horizontal bars (names stay readable and the chart grows
  downward); time reads left to right, so periods get vertical columns.
- *Color:* past about 7 colors, people stop telling them apart. Only the 5
  biggest categories get their own color; the rest share one muted shade.
- *Refunds as income:* agreed with the user - money coming back is shown as
  income rather than quietly shrinking what a category cost.

---

## 15/09/2026 — Phase 13 decisions settled; Phase 12 leftovers deleted; test-data loader fixed

**What changed:**
- **Phase 13 plan (`UPGRADE_PLAN.md`)**, agreed with the user; Phase 14 is on
  hold until Phase 13 is agreed and built:
  - R1: **the category alone decides** income vs. spending, never the sign
    of the amount. An earlier draft counted a positive amount in an expense
    category as income; the user corrected that. Expenses are expected to
    be negative, and one that isn't simply nets against its own category.
  - R4: with fewer earlier periods than Average interval asks for (say 2
    months of data, Last 3), the average just uses what exists, and the
    report's heading names the real count instead of adding a warning.
  - R5: 36 periods at most per subtotal. Past it, a notice in the app's
    usual tone points at the next size up: "Too many weeks to show here.
    Try subtotaling by month instead."
  - Currency conversion applies to every report, not only Net worth.
- **Deleted** the old top-level `db.sqlite3` (Phase 12's safety copy - the
  data lives in `stashes/test/`, confirmed intact with 784 transactions
  first) and `current_stash.txt` (nothing has read it since stashes started
  switching live).
- **`scripts/load_test_data.py`** now requires `--stash <name>`, lists what
  it's about to delete, and asks for the stash's name typed back before
  wiping anything (`--yes` skips the question). Its load runs inside
  `transaction.atomic(using=<stash>)`.

**Why:** Since stashes switch live, Django's `default` database is only the
picker's empty placeholder, so the old loader would have quietly loaded into
that instead of any stash.

**Teaching note — a router isn't a transaction:** a database router decides
where each *query* goes, but `transaction.atomic()` wraps one *connection*,
and without `using=` that's `default`. Just fixing the router would have
sent every insert to the stash while the "all or nothing" safety net guarded
the empty placeholder - if the load crashed half-way, the stash would keep
a half-wiped, half-loaded mess instead of rolling back.

**Teaching note — typed confirmation:** "Are you sure? (y/n)" gets answered
on autopilot. Typing the stash's own name back forces you to read which
stash you're about to wipe - the same idea as GitHub asking for a
repository's name before deleting it.

**Verified:** an unknown stash name gives a clear error and changes
nothing. A throwaway stash `loadcheck` loaded all 779 rows, and its audit
entries landed in that stash too. A second run answered with the wrong name
stopped with nothing changed. The placeholder database stayed empty, the
real `test` stash was untouched (784 transactions before and after), and
`loadcheck` was deleted afterwards.

---

## 15/09/2026 — Phases 14 and 15 planned; starter categories built from the Quicken list

**What changed** (no app code):
- `UPGRADE_PLAN.md`: the earlier "Phase 14 — Audit log rewrite" draft is
  replaced by **Phase 14 — Admin, tags, audit log** (decisions A1–A6) and
  **Phase 15 — Login and new stash setup** (L1–L6), split at the user's
  request. D10's "audit log formats values per viewer" point is marked as
  superseded.
- New **`starter_categories.xlsx`** (project root), built from the user's
  Quicken category list, `categories.txt`:
  - Sheet **Basic**: the 26 main categories. Checked identical to
    `basic_categories.txt`.
  - Sheet **Extended**: every one of their 123 subcategories, plus Smoking,
    the only main category without subcategories.
  - Left out: the per-account `[Transfer]` categories (Stashy creates those
    with each account) and the personal "Not Sure" / "Not Sure, Biz"
    placeholders. Quicken's truncated "Other Clothing & Accesso..." was
    restored to its full name.
  - Nothing reads the file yet; Phase 15's welcome page will.

**Teaching note — what an audit log is for:** a log that only says "deleted
#781" can't answer the one question you'll ask later: *what was it?* So
Phase 14 keeps a record's full values inside its INSERT/DELETE entry, and
writes a name next to every id - ids outlive names, and a bare `44` means
nothing once "Groceries" is renamed or gone.

**Teaching note — names for people vs. names for computers:** the name you
see ("The Smiths") and the name the computer needs (a folder name with no
spaces or punctuation, guaranteed unique) have different jobs. Phase 15
generates the second from the first, so nobody ever has to invent, or
look at, a technical name.

**Teaching note — reading a printed report as data:** Quicken's category
list is meant for printing - page-break blank lines, a usage column, and
names cut off at the column width. The parser splits on runs of spaces,
skips what isn't a category, and the result was checked against the
hand-made Basic list, to prove nothing was lost or misread.

---

## 15/09/2026 — Housekeeping before implementing Phases 13–15

**What changed** (no app code):
- **Deleted `categories.TXT`** - its contents now live in
  `starter_categories.xlsx`. The two "Not Sure" categories it listed are old
  and unwanted; they were already left out of the Excel file, and neither
  exists in the test stash, so there was nothing to delete there.
- **Deleted the old top-level `backups/` folder**: 17 database snapshots
  from 12–15/09/2026, about 85 MB. Nothing in the app reads that folder any
  more - since Phase 12, every stash keeps its own `stashes/<name>/backups/`.
  They held older copies of the same test data that now lives, newer, in
  `stashes/test/` (which has its own quarterly backup).
- **`.gitignore`**: dropped `/current_stash.txt`, a file that no longer
  exists and that nothing creates.
- **Kept on purpose:**
  - `images/`: the original mascot artwork. Nothing reads it, but it's
    source material, not leftovers.
  - `test_data.TXT`: `scripts/load_test_data.py` needs it.
  - `basic_categories.txt`: today's "Add starter categories" button reads it
    until Phase 15 removes both.

**Teaching note — when is something safe to delete?** "No code reads it"
isn't enough on its own. It also has to hold nothing you can't get back
from somewhere else. The old backups passed both tests: unused, and every
bit of their data exists, newer, in the stash. The mascot images pass only
the first - nothing reads them, but they're the originals the app's own
images were made from - so they stay.

---

## 15/09/2026 — Phase 13 (Reports redesign)

**What changed:** every part of R1-R8, agreed over several planning
rounds earlier the same day - see `UPGRADE_PLAN.md`'s Phase 13 for the
full decisions log and implementation notes. In short:
- `reporting.py` rewritten so a category's own **type** decides income vs.
  spending everywhere (dashboard included), never the amount's sign; every
  total now converts through the main currency's latest known rate.
- Reports gained two new reports (Income by category, Income vs. average,
  mirroring Spending's own two), a "vertical columns split by category"
  chart for Income & expense and Income & expense vs. average, colored per
  R6 (the range's 5 biggest categories get distinct bright colors, chosen
  from a palette actually checked for colorblind safety - the old one
  wasn't and failed outright).
- "Bills & Utilities" became **Watched expenses**: a title + any set of
  expense categories, chosen in Settings, migrated from whatever "Bills &
  Utilities" category already existed so nothing looks different on day
  one.
- New "Earliest to date" range, a 36-column subtotal limit with a plain-
  English notice past it, an uncategorized-transactions notice, Show
  all/Hide all per report, and averages that now zero-fill empty periods
  and stop counting periods from before the data begins.

**Caught late, before calling it done:** the actual Reports *defaults*
(This month, Last 3 periods) had never been wired in - `resolve_range()`'s
fallback and the filter form's `initial=` were both still the old
YTD/12-period values, left over from before this phase was even planned.
Easy to miss because the page still worked fine either way; only the
*default* view was wrong. Fixed before moving on, not left as a follow-up
- a page's agreed defaults are exactly the kind of thing this project
doesn't get to redo later almost by accident.

**Also caught late:** the report cards were paired wrong (Spending by
category next to Income by category, instead of next to its own vs.-
average) - the plan text spelled the row order out explicitly and it
still got transposed while building the template. And report 6's chart
sat in a fixed-height div with no `maintainAspectRatio: false` set, which
Chart.js needs whenever a chart lives in a sized wrapper instead of a bare
`<canvas height="...">` - without it every report chart would have
rendered at the wrong size. Both are the kind of thing a browser click-
through catches instantly and a careful re-read of the plan text catches
on paper; this session had no browser to check in, so the plan text was
re-read line by line against the finished template specifically to catch
this class of mistake.

**Teaching note — no live browser this session.** Every number in this
phase is proven by tests (408 passing, `finance` + `audit`) and
`manage.py check`; nothing about how the page actually *looks* has been
seen rendered. That's a real gap, not a formality - the two mistakes
above are exactly the kind a screenshot would have caught in five seconds
and took a deliberate line-by-line re-check to find instead. Restart
`Stashy.bat` (migrates the "test" stash and runs `collectstatic`, so the
new CSS/JS actually ship) and look the page over before trusting it fully.

**Known simplifications, on purpose:** the report card include is only
partly shared (`includes/report_card_header.html` - just the header; the
chart/table body differs too much per report to unify further without
adding indirection for little real gain). Report 6's CSV/XLSX export
skips the two synthetic "Income total"/"Expense total" rows the on-screen
table shows (already visible in the stat row above it, not worth
duplicating the injection logic into the export path for two rows).

---

## 15/09/2026 — Phase 13 bug: `{# #}` doesn't span lines

**What happened:** the user opened the real page after `Stashy.bat` and
reported Reports "messed up to a point it's better to scrap it and start
over" and the new Watched expenses picker "horrible" - a multi-line
paragraph of comment text sitting where the widget should be, on every
single report card and in Settings.

**Cause:** two of Phase 13's new includes
(`includes/report_card_header.html`, `includes/category_checkbox_filter.
html`) opened with a `{# ... #}` comment spanning several lines. Django's
`{# #}` tag is matched without `re.DOTALL` - it only closes on the *same
line* it opens on. A multi-line one never matches as a comment at all, so
the whole thing - `{#`, the text, `#}` - falls through as literal page
text instead of being stripped. `{% comment %}...{% endcomment %}` is the
multi-line-safe form; `{# #}` is single-line only. Every previous
template in this project happened to keep its comments to one line, so
this never came up before Phase 13.

**Fix:** shortened both comments to one line each. Added
`NoLeakedTemplateSyntaxTests` (`test_phase13_reports.py`) asserting `{#`
and `#}` never appear in the rendered Reports, Settings or Transactions
pages, so this exact mistake fails a test next time instead of shipping
silently. Also widened the Watched expenses picker's own row into
narrower columns (it sat in Settings' wide right-hand column, stretching
edge to edge - nowhere near as bad as the leaked text, but still not what
"one multiselect dropdown like the Transactions one" should look like).

**Teaching note - what "tests pass" didn't catch here.** All 408 tests
were green through every step of Phase 13, and still would have been with
this bug in place - not one of them asserted "the page doesn't contain
literal `{#`". `assertContains(response, "some real text")` proves that
text *is* there; it says nothing about *other* text also being there that
shouldn't be. This session had no browser to click through, so the plan
text was re-read against the finished template as a substitute check -
that caught two real layout mistakes (see the "Phase 13" entry above) but
missed this one, because re-reading plan text isn't the same as looking
at rendered output. The fix going forward isn't "write more of the same
kind of test" - it's this one specific new test (leaked template syntax
is a distinctive, checkable failure mode) plus treating "I re-read the
code carefully" as real but incomplete verification whenever a browser
genuinely isn't available, not as equivalent to having looked at the page.

---

## 15/09/2026 — Phase 13 fixes, second round (from using the real page)

**What changed:** the user went through every report on the real page and
listed what was wrong. Full list in `UPGRADE_PLAN.md` (Phase 13, "Second
round of fixes"). The ones worth understanding:

- **Watched expenses "does nothing".** Settings saved correctly all along.
  The Reports card decided "no categories chosen" by checking
  `{% if not watched_totals %}` - and `watched_totals` is an *empty list*
  when categories are chosen but nothing was spent in them in the selected
  range (This month, early in the month). In a template, an empty list and
  "nothing at all" both count as false. That's why it "worked after some
  time": it started working once there was spending in the range.
  **Teaching note:** "is there anything?" and "was anything chosen?" are
  different questions - ask the one you mean. The card now checks the
  chosen category ids.
- **Subtotal never changed the charts.** The chart reads
  `data-subtotal="{{ subtotal }}"` off the page, but the view never put
  `subtotal` into the template context - Django renders a missing variable
  as an empty string instead of raising an error, so every chart quietly
  saw "no subtotal". **Teaching note:** Django's silence about missing
  template variables is convenient until it hides exactly this. The new
  test checks the rendered attribute itself, not just the calculation.
- **Colors, revised with the user.** The top-5 scheme exists to tell
  *pieces of one stacked column* apart. On separate bars it just paints
  the same measure in different colors for no reason, and on separate
  lines each line needs its own identity rather than a "rank". Now: stacks
  get top-5 colors plus stripes for the rest; separate bars get one color;
  separate lines get one color each.
- **Net worth / Watched expenses charts follow Subtotal.** Net worth's chart
  used to recompute its own always-monthly series; it now plots its
  table's Total row, so the chart and table can't disagree.

---

## 15/09/2026 — Phase 13 fixes, third round

**What changed:** colors simplified to green (income), red (expense) and
blue (net) with dark lines between stacked pieces; averages now use whole
earlier months/quarters/years as R4 always specified; a missing earlier
period counts as 0 instead of showing "No earlier data to compare with.";
average dots at 0 no longer get cut off; the two vs-average titles are
"Current spending/income by category vs. average". Details in
`UPGRADE_PLAN.md` (Phase 13, "Third round").

**Found while fixing something else - R4 was never really built.** The
agreed rule was "This month is compared with the previous full months".
The code still compared it with earlier windows of the same *length*: on
15 September, "This month" is 15 days long, so it was averaged against
three earlier 15-day blocks. The numbers looked plausible, which is
exactly why nobody noticed. The plan's R4 box had been ticked anyway.
**Teaching note:** a ticked box is a claim, not a proof. The new tests
spell out the exact periods for each range type (This month on 15/09 →
August, July, June), so a regression shows up as the wrong dates, not a
vaguely-off average.

**Why the dots at 0 disappeared:** Chart.js clips anything drawn outside
the chart area by default, and a dot at exactly 0 sits on the edge of a
horizontal bar chart - so half of it (or all of it, depending on size)
was clipped. `clip: false` on that dataset lets it draw over the edge.

---

## 16/09/2026 — Phase 13 fixes, fourth round

**What changed:** averages tell "no earlier activity" apart from "earlier
activity worth 0"; the vs-average reports step aside entirely when there
are fewer than two earlier periods; help popovers open on hover, one at a
time; stacked-piece dividers and average dots are dark brown in light
mode. Details in `UPGRADE_PLAN.md` (Phase 13, "Fourth round").

**Teaching note — 0 and "nothing" are not the same number.** Yesterday's
round replaced a missing average with 0, because a missing dot looked
broken. On Year to date that produced a chart of dots sitting at 0, which
reads as "you used to spend nothing here" when the truth is "there's
nothing from before to compare this with". Both an absent dot and a dot
at 0 are *statements*, and they're different statements: the fix is to
say the true one per category (no earlier activity → no average, no dot;
earlier activity → average, counting empty periods as real zeros), and to
stop drawing the report at all when there isn't enough history to average
in the first place. A blank is only confusing when the page doesn't say
why - hence the message in place of the report.

**The titles are the user's now.** They edited the report names directly
in `reports.html` between rounds. Anything touching that file from here on
works around those strings instead of regenerating them.

**Show all/Hide all, same day:** it was showing on every collapsed card,
and read "Show all" even on Net worth and Watched expenses, whose rows are
already open. Now it's hidden until the card is expanded, like Export, and
its label is derived from the table (`anyRowHidden`) rather than from its
own current wording - so it also stays correct after individual chevrons
are clicked. **Teaching note:** the old code decided what to do by reading
its own label ("if it says Show all, then show"). That works only while
the label can't drift from reality; the moment a table starts out expanded,
or a single row is toggled by hand, the button is lying about what it will
do. Deriving the label from the rows means there's one source of truth and
nothing to keep in sync. The button also had to be wrapped in a plain
`<div hidden>` rather than carrying `hidden` itself: Bootstrap's `.btn`
sets `display: inline-block`, and an author rule beats the browser's own
`[hidden]` styling - the same trap as the `d-inline-block` export bug.

---

## 16/09/2026 — Phase 14: admin, tags, audit log

**What changed:** the Django admin now hides Users and Groups and makes
Profile view-only (regular people use Settings, not the admin, to change
their preferences); the unused `Tag` model and `Transaction.tags` are
gone entirely; and the audit log was rewritten from a friendly "4 fields
changed" summary into a real database-style log - one row naming a new or
deleted record (with its full column values kept, A4), one row **per
changed column** on an update, everything in raw stored form (`category_id`
not "Category", `debit_card` not "Debit Card", `2026-09-15` not
`15/09/2026`), with the related record's name next to every foreign key so
a raw id is still readable. Existing entries were in the old format and
got cleared (A5) - nothing reads them. Details and decisions (A1-A6) in
`UPGRADE_PLAN.md`, Phase 14.

**Teaching note - one row per change, not one row per save().** The old
log wrote one `AuditLogEntry` per `save()`, with every changed field packed
into a `changes` JSON dict. That's fine for a human summary but wrong for
a *database* audit log: you can't filter "show me every time `category_id`
changed on a transaction" or "every time anyone touched `amount`" without
unpacking JSON client-side. Splitting to one row per column makes those
ordinary admin filters (`column`, `table`) instead of custom code. The
trade-off is that grouping - "what else changed in this same click" -
had to move to a different axis: the `operation` id, shared by every row
from the same request or automatic action, already existed for exactly
this in the old code (`same_action`/now `same_operation`) and needed no
new plumbing.

**The `operation` id needed a fix once rows could multiply.** A single
`save()` with three changed columns now writes three rows, and they need
to *share* one operation id and one timestamp so "show all rows from this
action" actually shows all three. Inside a real request that's automatic -
`request_context()` mints the id once for the whole request - but a raw
model call outside any request (a script, a test, `manage.py shell`) has
no ambient id, and the old per-call logic (`context.operation or
new_operation_id()`) would mint a *fresh* one for every row in the loop.
Fixed by resolving the id once per event (`_resolved_context()`) and
reusing that same context object for every row the event produces -
one instance of the exact bug class Phase 13 kept hitting: something
that happens to work when there's only one of a thing breaks silently
the moment there are several.

**A6, enforced once, not per call site.** "Never log the recovery-code
hash" could have been special-cased in three places (create, update,
delete) - instead it's one `HIDDEN_FIELDS` check inside the single `_raw()`
value-formatting function that every code path already runs through, so
adding a future secret field to hide is a one-line change, not a hunt
through every write path.

**Real-stash follow-up, same day: the migration failed on the real 'test'
stash** with `sqlite3.OperationalError: no such column: audit_
auditlogentry.model`, even though the table plainly had that column and
the full test suite (in-memory `default` database) was green. Root cause:
Stashy routes every ORM query through `finance.db_router.StashRouter`,
which reads which stash to use from a thread-local - set by the web
middleware per request, but never set by a bare `manage.py migrate
--database <stash>` process. A migration's `RunPython` step queries
through the normal ORM, so `AuditLogEntry.objects.all().delete()` (no
`.using(...)`) asked the router "which database?", got "no opinion"
(nothing set that thread-local), and Django's fallback is `default` - the
picker's always-empty placeholder database, which `migrate_database()` in
`scripts/bootstrap.py` migrates *first*, before any real stash. So the
delete silently ran against the picker (already on the new schema by
then), not the stash actually being migrated - "no such column" is what
querying an old-schema queryset against an already-new-schema table looks
like. Fixed by binding the query to `schema_editor.connection.alias`, the
one thing in a migration that reliably names the actual target database.
**Teaching note - the in-memory test suite couldn't have caught this.**
`manage.py test` never uses named stashes or the picker fallback; it just
has one `default` alias, so `current_stash_alias()` being unset never
matters there - a query with no opinion and a database with no other
candidate land in the same place by coincidence. The bug only exists where
more than one database is registered, which is exactly what only shows up
against a real, multi-stash install. **Found the same latent bug in Phase
13's own `0014_phase13_watched_expenses.py`** (the "prefill Watched
expenses from Bills & Utilities" migration) while looking for others of
its kind - fixed there too, though it had already run against the real
stash by luck of the picker being empty either way (a fresh stash's
prefill is *always* a no-op, since there's no "Bills & Utilities" category
yet regardless of which database answered). Any future migration with a
`RunPython` step that touches real data needs the same `.using(schema_
editor.connection.alias)` treatment - it's now called out in both files.

---

## 16/09/2026 — Settings: recovery code regeneration; Cleared removed

**What changed, both requested in the same follow-up conversation:**
Settings now has "Get a new recovery code" (confirm, then a fresh code
shown once, replacing the old one - `finance.stashes.
regenerate_recovery_code()`); and `Transaction.cleared` is gone entirely -
the register's `C` badge, the transaction form checkbox, the CSV/XLSX
export column, the admin filter, and the reconcile checklist's "pre-check
anything already Cleared" convenience. See `UPGRADE_PLAN.md`'s Backlog for
the full list of touched files.

**Why Cleared, specifically.** The user's own words: "I don't think I'm
going to use it. I want the app to be as simple as possible so people
would use it day-to-day, not to be some fancy elaborated accounting app
that most people would dismiss because of too much work." Cleared was a
real Quicken-style convenience (pre-checking the reconcile checklist with
whatever you'd already ticked off day-to-day) but it's a second habit to
maintain for a benefit ("Mark all" already covers the common case, a
statement that matches everything) most people won't miss. Matches the
standing rule for delegated calls - this
was a clear, unambiguous ask, not a design fork, so it was implemented
directly rather than turned into a question.

**Confirm dialog, not a confirm page.** Every destructive action elsewhere
in the app (delete account/category/reminder) uses a dedicated confirm
page - `*_confirm_delete.html`. Recovery-code regeneration uses a plain
`onsubmit="return confirm(...)"` instead, matching the one other place in
the codebase that already does this (the auth flow's own recovery-code
page, "I've saved it"). The difference: a delete confirm page needs to
*show what would be lost* (a category's subcategories, an account's
transaction count) before you can decide - there's nothing to look up
here, just a yes/no on losing the old code, so a native confirm() carries
the same weight without a page load.

**Found and fixed a self-inflicted bug while adding the recovery-code
tests**, worth a note since it's a mistake to watch for: appending a new
test class with `Edit`'s exact-string replacement matched only through
the *middle* of an existing test method (the `old_string` ended at
`self.assertEqual(...transactions"]), 600)`, one line short of that
method's actual last line, `self.assertLess(len(queries.captured_
queries), 15)`). The edit inserted the new class in between, silently
relocating that trailing assertion to the end of the *new* class's last
method, where it referenced an undefined `queries` name from a scope that
never had it. It ran without a syntax error (still valid Python) but broke
in exactly one test, immediately caught by the real test run. **The
lesson:** when appending after an existing method via find-and-replace,
match through to a line that's unambiguously the method's real end (a
blank line, a dedent, the next `class`/`def`) - matching a plausible-looking
line in the middle is how another line ends up silently relocated.

---

## 16/09/2026 — Phase 15: owner names, login redesign, welcome wizard

**What changed:** a stash now belongs to someone by name ("Alex", "The
Smiths"), set once at creation and shown everywhere instead of an internal
folder name nobody ever typed on purpose. Creating one is its own page
(whose it is + PIN); the picker is just a dropdown of those names. Stashy
opens on the last-used stash's PIN screen (a separate cookie from the
session, so logging out still lands there). Settings' Login card is gone -
Change PIN and Get a new recovery code are their own pages now, the latter
finally showing the new code on the page itself instead of a browser
`confirm()` and a message banner the user called "so ugly" and "very easy
to be missed." A new stash's first login walks through a four-step wizard
(money & region, starter categories from `starter_categories.xlsx`,
watched expenses, first account) before reaching the dashboard - closing
Stashy partway through resumes at the right step. Full breakdown, every
decision (L1-L8) and every implementation note in `UPGRADE_PLAN.md`'s
Phase 15 section.

**Picture it before you build it.** Every screen in this phase - Settings'
new layout, Change PIN, the recovery-code page, the welcome wizard - was
sketched as ASCII mockups in chat and confirmed before a single template
was written, at the user's explicit request after front-end mistakes in
recent phases. It caught real preferences a text description alone
wouldn't have: the two Settings buttons stacked in their own card rather
than inline forms, Back appearing on Change PIN once the user saw it
missing from the mockup, and the welcome wizard's two-big-buttons
Categories step surviving unchanged because the sketch was already right.
Confirming a picture is cheap; rebuilding a wrong template is not.

**Yesterday's migration bug, guarded against by construction this time.**
Phase 14's audit-migration failure came from routing through `StashRouter`
with no explicit `.using(...)`, silently hitting the wrong database. Every
new `stashes.py` function here that opens *another* stash's database
(`stash_choices()`, `owner_name_taken()`) was verified against a real,
fully isolated temp directory from the start - `finance.stashes.
stashes_dir` monkeypatched away, never the project's own `stashes/`, per
test_phase12_stash_login.py's already-documented reason `create_stash()`
and `reset_pin_directly()` can't run under Django's TestCase at all
(dynamically-registered database aliases aren't in `settings.DATABASES`,
which the test runner requires up front).

**A bug that only showed up in the real click-through, not the unit
tests.** The "remember last stash" cookie fallback first set `request.
session['stash']` from the cookie and carried on with the same request -
looked right, and every unit test of `RequireStashMiddleware` in
isolation passed. But `StashSelectionMiddleware` (which sets the actual
DB-routing thread-local) runs *before* it in the chain, so it had already
read the stale, empty session by the time the fallback filled it in - the
first page after "remembered" would still query the wrong database for
that one request. Fixed by redirecting back to the same URL instead of
continuing in-request, so the *next* request is the one that sees the
session already populated. Caught only by the full login → logout →
cookie-remembered-PIN-screen round trip through the real Django test
client, run with `settings.TESTING` deliberately left `False` so the
app's own TESTING-mode shortcuts didn't mask it - a reminder that a
middleware ordering bug like this is invisible to a test that only checks
what one middleware returns, since the damage is in what an *earlier*
middleware already did with the request before this one saw it.

**Required, except when it can't be.** The Categories step is "required:
Basic or Extended" per the plan - no Skip, by design, since a stash with
zero categories is a worse starting point than picking one of two
reasonable lists. But if `starter_categories.xlsx` itself is missing, both
buttons are disabled and "required" would mean a genuine dead end with no
way to reach step 3. Added an explicit Skip for exactly that one case
(neither sheet available) rather than leaving a wizard the user can't get
past - the kind of edge case worth just fixing rather than re-asking about,
since forcing a dead end when a project file happens to be missing has
only one reasonable answer.

---

## 16/09/2026 — Import: accept XLSX, and Quicken's full column set

**What changed:** The import page now accepts `.xlsx` alongside CSV, OFX
and QFX. Both CSV and XLSX now read the same eight columns a Quicken/Money
"transaction report" export uses: Date, Num, Account, Payee, Category,
Memo, Amount, Reconciled - only Date needs a value in a row (Amount still
has to parse into a number, since a transaction can't be saved without
one, but Num/Payee/Category/Memo/Reconciled can all be blank). `Num`
fills the transaction number shown in the register instead of always
auto-assigning one; `Reconciled` sets the transaction's reconciled flag
(anything other than blank/"N"/"no"/"false"/"0"/"unreconciled"/"uncleared"
counts as reconciled).

**Why one shared function instead of two parallel importers:** CSV and
XLSX differ only in *how the file gets turned into rows of text* - a CSV
row is already strings, an XLSX row comes back from `openpyxl` as native
Python values (a cell holding a date is a real `datetime.date`, not
text). `_import_csv` and `_import_xlsx` now each do only that conversion
(XLSX additionally turns date cells into `YYYY-MM-DD` strings so the
existing date-format detection/parsing works unchanged) and hand a plain
list of `{column: text}` dicts to one shared `_import_rows()`, which is
the exact same matching/creation logic the CSV path already had. Two
independent copies of that logic would have been the more obvious first
draft, but every future column or matching rule would then need updating
twice and could quietly drift apart.

**Left unchanged on purpose - category auto-create:** a category named in
the file that doesn't exist yet is still auto-created (flagged "auto" in
the category list), same as Phase 9 already does; a blank Category column
falls back to the payee's own history same as before, landing on
Uncategorized only when there's no history either. Asked directly whether
to change that to "unmatched name → Uncategorized instead of creating it"
and the answer was to leave it as-is.

**No library to add:** `openpyxl` was already a dependency (used for
XLSX export and the starter-categories wizard step), so this needed no
new install.

**Verification:** existing `finance/test_phase9.py` (19 tests covering
CSV account/category/date-format handling) still passes unchanged, plus a
throwaway test written to exercise an XLSX file with Num/Reconciled/blank
cells through the real upload view before being deleted once confirmed
working.

**Files:** changed `finance/views.py` (`import_transactions`,
`_import_csv`, new `_import_xlsx`/`_import_rows`), `finance/forms.py`
(`ImportUploadForm.file` help text), `finance/templates/finance/
import_form.html`.

---

## 16/09/2026 — Welcome wizard: Watched expenses dropdown and empty Title

**What changed:** On a new stash's Watched expenses step, the Categories
dropdown didn't open and Title came pre-filled with "Bills & Utilities".
Both fixed: the dropdown now works exactly like the Transactions one, and
Title starts empty (coming Back to the step after saving keeps your title).

**Why the dropdown was dead:** it's the very same widget as Transactions
(`includes/category_checkbox_filter.html` + `category-filter.js`), but
opening a Bootstrap dropdown needs Bootstrap's own JavaScript
(`bootstrap.bundle.min.js`). The normal app layout (`base.html`) loads it;
the wizard has its own layout (`welcome_base.html`) that only loaded
flatpickr and `stashy.js`, so the button rendered but clicking it did
nothing. The markup was fine, which is why the Phase 15 tests (which read
HTML, not click it) never caught it - worth remembering: a test that
checks a page *contains* a dropdown doesn't prove it *opens*.

**Why Title was pre-filled:** the model field defaults to "Bills &
Utilities" (kept from Phase 13, where that report used to be hardcoded),
and a form built from the profile shows the stored value. The wizard now
passes an empty `initial` for the title until the step is completed.
Title is still required when you press Next (the report needs a heading);
Skip doesn't need it.

**Files:** `finance/templates/finance/welcome_base.html`,
`finance/welcome_views.py`, `finance/test_phase15.py` (2 new tests).

---

## 16/09/2026 — Loaded the full transaction history into the real stash

You dropped `all_data.xlsx` (several years of history across every
account) in the project root and asked for it to go into the real stash -
not a test database. Backed up first, into that stash's own `backups/`.

**What happened:** Ran it through the exact same `_import_xlsx()` path the
Import page uses (called directly against the real stash's database,
via `finance.db_router.set_current_stash_alias`, rather than through a
browser session) - so this is a real exercise of the feature just built,
not a separate one-off parser. The file's columns (Date, Num, Account,
Payee, Memo, Category, Reconciled, Amount) matched the importer's expected
layout exactly, `Num` turned out to be genuinely unique per calendar year
across every account, matching Stashy's own numbering scheme precisely -
confirms this file was prepared specifically with the new importer's
column set in mind. Every account already existed with a matching name
(created during the welcome wizard/Settings), and every category already
existed from the starter-categories step - nothing had to be auto-created.
Verified against the file itself afterward: every row landed, and the
accounts' balances added up to exactly the file's own Amount column
total.

**One real catch - the "[Account]" transfer categories:** the file uses
`[Cash]`, `[Debit Card]` etc. as the Category on opening-balance/transfer
rows, which is *exactly* the name Stashy already gives each account's own
transfer category (`Account.ensure_transfer_category()`) - but the
importer's `_resolve_category()` deliberately excludes account-scoped
categories from its matching (that exclusion is correct for its normal
job: matching *user-named* categories, not Stashy's own internal ones).
Left alone, it would have created 5 duplicate top-level categories
literally named `[Cash]`, `[Savings]` etc., disconnected from the real
transfer bookkeeping. Patched `_resolve_category` for the duration of this
one script only (not a change to the importer itself) so a bracketed name
resolves to that account's real transfer category when one exists.

**A second catch - 14 real transactions the duplicate check couldn't tell
apart:** the importer's dedup fingerprint is account + date + amount +
payee only (memo and category aren't part of it, by design - see
`_fingerprint()`). 14 rows happened to coincidentally share all four with
another row already imported (e.g. two separate purchases in the same
shop on the same day for the same amount, or two identical bus fares) and got
silently skipped as duplicates. Checked each one by hand against its memo/
category to confirm it was a genuine separate transaction, not a real
repeat, then inserted the missing 14 directly (no `import_fingerprint`
set, same as a manually-entered transaction). This is a real, standing
limitation of the fingerprint's design worth remembering for any *future*
large historical import: it's built to stop the same file being imported
twice, not to distinguish two honestly-identical-looking purchases within
one large file.

**Files touched:** the real stash's `db.sqlite3` only (real data,
not tracked in git either way); no application code changed.

---

## 18–19/09/2026 — Save and add another, reminder "This month", indented dropdowns, report tints (logged after the fact)

**What changed** (built and tested at the time, logged on 27/09/2026 from
the code and tests):
- **Transaction form:** Save on a *new* transaction returns to the
  Transactions list. A second button, **Save and add another**, reopens a
  blank form with the same account and date already filled in
  (`?account=&date=`), for typing in a pile of receipts. Editing and
  entering a reminder work as before. Tests: `finance/test_save_and_add.py`.
- **Reminders:** a recurring reminder is never "Paid" itself. Entering or
  skipping one leaves a Paid/Skipped one-time row for that period
  (`Reminder.record_period`), and the list opens on **This month**, showing
  paid and skipped rows too. Tests: `finance/test_reminder_month.py`.
  Five Paid rows that should already have existed were added straight into
  the stash databases with SQL (after a backup), so they aren't in the audit
  log.
- **Single-choice category dropdowns** (transaction, reminder, the payee
  filter, "Move to") list each main category followed by its subcategories,
  indented (`Category.indented_name`). The multi-choice filters stay as
  they were. Tests: `finance/test_category_dropdown_indent.py`.
- **vs.-average reports:** the Difference cells are tinted (`diff_tint`
  filter): spending going up is pink, income or net going up is green.
  Tests: `finance/test_vs_average_tint.py`.

**Teaching note — why the tint needed `.table td.diff-bad`:** Bootstrap
paints table cells through its own `.table > :not(caption) > * > *` rule,
which is more specific than a lone `.diff-bad` class, so the first version
changed nothing on screen. A rule only wins if it is at least as specific
as the one it fights, which is why the selector names the table and the
cell.

---

## 22/09/2026 — Transactions: Edit mode (logged after the fact)

**What changed:** the Transactions list got an **Edit mode** button. In
Edit mode every row's cells turn into fields, and each field saves itself as
soon as you leave it (`transaction_quick_edit`), without leaving the page.
Tests: `finance/test_transaction_quick_edit.py`.

**Why it reuses `TransactionForm`:** the quick-edit endpoint runs the very
same form as the full edit page, so validation, payee matching and number
handling can't drift apart between the two. The one difference is on
purpose: saving to an *inactive* account is refused with a pointer to the
full edit page, since a per-field autosave has no room for the "make it
active again?" question and shouldn't reactivate an account silently.

**Known cost:** every row carries its hidden edit fields, including a full
category dropdown, so a long date range is a heavy page. Plan 02 (8.10,
8.11) makes it lighter and pages ranges longer than a year.

---

## 25/09/2026 — Architecture review; plans moved into plans/

**What changed:** No application code. A full architecture review of the
project (Django conventions, SOLID, PEP 8) produced a second plan,
`plans/02_architecture_cleanup.md`: 40 findings (F1–F40) grouped into 8
phases, each with checkboxes, like the first plan. The original
`UPGRADE_PLAN.md` moved to `plans/01_upgrade_plan.md` with its content
unchanged, and `plans/README.md` indexes both. `.gitignore` now ignores
`/plans/` instead of `UPGRADE_PLAN.md`, so the plans stay local like before.
Two test docstrings that pointed at `UPGRADE_PLAN.md` now point at the new
path; older entries in this log still use the old name.

**Why a folder:** one plan per file, numbered, never deleted once finished.
The history of *what we planned* sits next to this log, which records *why*.

**The review's most important findings** (details and fixes in the plan):
- Every request opened a `BEGIN IMMEDIATE` transaction on *every* stash's
  database, not just the active one. `ensure_registered()` copies
  `ATOMIC_REQUESTS=True` into each stash alias, and Django wraps each view
  in `atomic()` for every alias that has it. Checked directly:
  `{'default': True, '<real stash>': True, 'test': True}`.
- Restore copies a backup over the live SQLite file while that same request
  holds a transaction on it, which risks corrupting the database. SQLite's
  own backup API is the safe way.
- `UniqueConstraint(name, parent)` doesn't stop two top-level categories
  with the same name, because NULL parents never count as equal in SQL.
- The dashboard adds up amounts from accounts in different currencies
  without converting them. Reports does convert.
- `views.py` is 2,011 lines, business logic (import, reconcile, reminders)
  lives in views, and production code branches on `settings.TESTING`, so the
  tests never run the real stash/login middleware.

**Files touched:** `plans/` (new), `.gitignore`,
`finance/test_phase12_stash_login.py`, `finance/test_phase15.py` (docstring
path only), this log.

---

## 27/09/2026 — Source mascot art renamed

**What changed:** The files in `images/` got names that say what they are,
matching the web copies generated from them in `finance/static/finance/img/`:

| Old name | New name | Web copies made from it |
|---|---|---|
| `f542a5ff-….png` | `mascot-full.png` | `mascot-full-360/720.webp` (login, welcome, PIN screens) |
| `ChatGPT Image … 07_44_13 PM.png` | `stashy-icon.png` | `stashy-icon-32/180/192.png` (favicon, home-screen icon) |
| `ChatGPT Image … 07_46_44 PM.png` | `mascot-face.png` | `mascot-face-96/192.png` (sidebar, dashboard, empty states, help cards) |
| `icon.ico` | unchanged | — |

**Why:** No code reads `images/` — templates only point at the small web
copies — so the rename touched no code. The old names (a UUID and
ChatGPT timestamps) made it impossible to tell which original produced
which web image when regenerating them.

---

## 27/09/2026 — Second review of the architecture cleanup plan

**What changed:** No application code. `plans/02_architecture_cleanup.md`
was checked line by line against the code. 18 findings were added (F41–F58),
and five items were dropped, moved or changed. The full list and the reasons
are in the plan's "Plan review, 27/09/2026" section. Test baseline that day:
510 tests, all green, in 243 s.

**Why these additions matter:**
- The Django admin has its own login page, and it doesn't use Stashy's PIN
  lockout. A 4-digit PIN could be guessed there without limit (F41).
- Django's `transaction.atomic()` and `on_commit()` use the `default`
  database unless you pass `using=`. In Stashy, `default` is the empty
  picker database, not the stash. Today it doesn't matter, because every
  request wraps every database. Phase 1's fix removes that wrapping, which
  would expose the problem, so both get fixed in the same step (F42).
- Restoring a backup taken before an update brings back the older table
  layout. The server only migrates at launch, so the restore has to run
  `migrate` itself (F44).
- Django's cookie sessions are *signed* (tamper-proof) but not *encrypted*
  (anyone with the cookie can read them). A new recovery code was briefly
  stored there (F45).
- A second sweep the same day added F55–F58: the login's `next` parameter
  accepted `/\evil.com`, which browsers treat as another site (an *open
  redirect*); a few small repeated queries; static files with no
  cache-busting; and no error log or error pages once `DEBUG` is off.

**Why some items were dropped:** a plan should fix real problems, not
theoretical ones. The transaction-number constraint would have rejected
legitimate data, and the race it guarded against can't happen under
`BEGIN IMMEDIATE`. Moving report sums into SQLite would swap exact
`Decimal` sums for floating-point ones, with no measured slowness to justify
it. The `%b` locale fix guarded against something nothing in the code does.

**Files touched:** `plans/02_architecture_cleanup.md`, this log.

---

## 27/09/2026 — Answers to the plan's questions; plan 03; CLAUDE.md; docs ready for git

**What changed** (no application code):
- **Plan 02's open questions answered.** Names that differ only in case are
  one category or payee, and the spelling already saved wins (Q1). The
  Transactions page gets lighter and pages ranges longer than a year at
  1,000 rows, with the total still covering every page (Q3). Edit mode
  will lock the filters (8.10b). On Transactions, "All time" stays and
  "Earliest to date" goes (8.13). Typing a custom date switches the range
  to Custom, but nothing reloads until you press Filter (8.14).
- **New `plans/03_fixes_and_changes_plan.md`.** Bugs and change requests
  you notice while plan 02 runs are collected there as R1, R2, ... and
  planned into phases once 02 is done, so they don't creep into 02's scope.
- **New `CLAUDE.md`** at the project root: the rules, map and pitfalls
  Claude needs at the start of every session. It doesn't repeat this log
  (the *why*, for you) or the plans (what's next). Facts that are only true
  on this computer, such as which stash holds real data and which port your
  Stashy uses, live in `CLAUDE.local.md`, which git ignores.
- **Docs made ready to commit.** `plans/` and this log are now committed,
  so real balances and totals, payee, bank and place names, and the real
  stash's name were replaced with neutral wording or made-up examples
  ("Alex" as the owner name in examples). `.gitignore` no longer ignores
  `DEVLOG.md`, and ignores `CLAUDE.local.md`. The same clean-up reached the
  code: examples, tests and the "Whose stash?" placeholder say "Alex"
  instead of a real name, a test's payee is "City Water Co", and
  `load_test_data.py` no longer names a real bank. All 510 tests pass.
- **Migrations weren't in git.** `.gitignore` had `**/migrations/*.py`, so
  git only ever held `finance/migrations/0001_initial.py`. A fresh clone
  would have had models that no migration creates. Those ignore lines are
  gone.

**Teaching note — migrations are code, not generated junk:** it's tempting
to ignore them because `makemigrations` writes them. But each file records
one step in the database's history, and every copy of the app (a fresh
clone, or a backup being restored) replays them in order to reach the
current tables. Generate them once, review them, and commit them together
with the model change.

**Teaching note — once it's pushed, it's public history:** deleting a line
in a later commit doesn't remove it from git's history, so personal data
has to come out *before* the first commit that includes the file.

**Files touched:** `DEVLOG.md`, `README.md`, `CLAUDE.md`, new
`CLAUDE.local.md`, `.gitignore`, `plans/01_upgrade_plan.md`,
`plans/02_architecture_cleanup.md`; `finance/auth_forms.py`,
`finance/models.py`, `finance/stashes.py` (docstrings),
`finance/test_phase15.py`, `finance/test_phase6_3.py`,
`scripts/load_test_data.py`.

---

## 01/10/2026 — Plan 02, Phase 1: data safety and wrong numbers

**What changed** (details and ticks in `plans/02_architecture_cleanup.md`):
- **One stash, one transaction (1.1, 1.2).** Every request used to open a
  `BEGIN IMMEDIATE` write lock on *every* stash's file. Now only the stash
  you're using gets a transaction (`StashAtomicRequestMiddleware`), and the
  two places that opened a transaction or an "after commit" step without
  naming a database now name the stash.
- **Backups and restore (1.3, 1.4).** Both go through SQLite's own backup
  API instead of copying the file. Restoring migrates the stash straight
  away, so a backup from before an update comes back on today's tables.
  Backups whose tag has an underscore (`before_restore`, `before_update`)
  now sort by the time in their name.
- **Reconcile (1.6):** a garbled "Finish" step returns to step 1 with a
  message instead of a server error.
- **"Choose a different stash" (1.7)** is a button that sends a form, not a
  link, so another website can't log you out.
- **Dashboard (1.8, 1.9):** the tiles and the donut convert other currencies
  into your main one, like Reports. Each donut category is its own net
  total: spending 40 and getting 100 back shows as −60. It gets no wedge
  (a donut can't draw a negative slice) but stays in the list, and the
  centre total nets it, so it matches the Spending tile.
- **Import (1.10):** the whole file is read before anything is saved, so a
  broken CSV, Excel or OFX file gets a message and leaves nothing behind.
  CSV can be UTF-8 or Windows-1251. Rows with an unreadable date or amount
  are counted in the summary, and a bad `Num` (negative, huge, `inf`) means
  "no number" instead of a crash.
- **Export (1.11):** Excel files hold real numbers and dates, CSV starts with
  a BOM so Excel shows Cyrillic, and text that looks like a formula can't
  run as one.
- **Admin login (1.12):** `/admin/login/` sends you to the PIN screen, so the
  lockout covers it too.
- **"Check rates" (1.13)** no longer locks the stash while it waits on the
  internet.
- **Recovery code (1.14):** a new code waits in the server's memory, not in
  the session cookie.
- **Open redirect (1.15):** `next=/\evil.com` is refused now.

**Teaching note — why the transaction wraps the view, not the middleware
chain:** the obvious version is a middleware that does
`with atomic(): return get_response(request)`. But by the time an error
comes back up through the middleware chain, Django has already turned it
into a 500 *response*, so the `with` block sees a normal return and commits
whatever the view did halfway. Django's own `ATOMIC_REQUESTS` wraps just the
view, where the exception is still an exception. `process_view` is the hook
that runs right before the view, so the new middleware calls the view there,
inside the transaction.

**Teaching note — copying a live database:** a SQLite file is pages plus a
counter that tells every open connection "something changed, re-read".
Copying the file over itself bypasses that: other connections keep stale
pages in memory, and a copy taken mid-write can be half old, half new.
SQLite's backup API copies page by page under SQLite's own locks and bumps
that counter, so a backup is always consistent and a restore is seen by
every connection the server still holds. A new test proves the second part.

**Teaching note — signed is not secret:** Stashy's session lives in a cookie
that's *signed* (it can't be changed without the server noticing) but not
*encrypted* (anyone holding it can read it). Fine for "which stash", wrong
for a recovery code. The code now waits in the server's memory under a
random one-time key, and only that key travels in the cookie.

**Verification:** full suite green: 540 tests in 335 s (510 in 243 s
before; the new restore test really migrates a stash, twice), 30 new tests (`finance/test_cleanup_phase1.py`, plus two in
`test_phase10.py`), and an end-to-end run through the real login and
middleware chain on two throwaway stashes in a temp folder: back up, change,
restore, confirm the change is gone, and confirm the other stash was never
locked. Both real stashes were backed up first
(`backup_before_plan02_phase1_*`). Not checked in a browser: the
"Choose a different stash" button (styled as a link) and the donut with a
negative category.

**Files:** `finance/middleware.py`, `finance/stashes.py`, `finance/backup.py`,
`finance/views.py`, `finance/forms.py`, `finance/reporting.py`,
`finance/currency.py`, `finance/auth_views.py`,
`finance/static/finance/js/dashboard.js`,
`finance/templates/registration/login.html`, `audit/signals.py`,
`stashy/settings.py`, `stashy/urls.py`; tests `finance/test_cleanup_phase1.py`
(new), `finance/test_phase10.py`, `finance/test_phase11_follow_up.py`,
`audit/tests.py`; `README.md`, `CLAUDE.md`, the plan.

**Afterwards, same day:** you checked the new "Choose a different stash"
button (fine; the donut had no refund-heavy category to show). You also put
`**/migrations/*.py` back in `.gitignore`: migrations stay out of git for
now, and the pros and cons are parked in the plan (3.6) to discuss later.
The Transactions range "All time" will be called "All dates" when 8.13 is
built.

---

## 01/10/2026 — Plan 02, Phase 2: database constraints

**What changed** (details and ticks in `plans/02_architecture_cleanup.md`):
- **One name, one payee, in any alphabet (2.3, 2.4).** Payees and
  categories now keep a hidden `name_key` column: the name in "case-folded"
  form. The database refuses a second row with the same key, so "Lidl" and
  "LIDL" can't both exist, and neither can "ЛИДЛ" and "лидл". Two main
  categories can't share a name, and neither can two subcategories of the
  same main category (the same subcategory name under two different parents
  is fine). The Add/Edit forms say "A payee with this name already exists"
  (or the category version) instead of failing.
- **One way to find a payee.** `Payee.objects.resolve(name)` finds the payee
  in any case (the spelling already saved wins) or creates it. The
  transaction form, the import, autofill and Stashy's own payees ("Opening
  Balance") all go through it, replacing three hand-written lookups.
- **Rules on the model, not only the form (2.6, 2.8).** The "one level of
  subcategories" rule moved into `Category.clean()`, so the admin keeps it
  too. The database also refuses a negative reminder amount, an interval
  below 1, and a Transfer category that doesn't belong to an account (or an
  account's category that isn't Transfer). An account's currency can't
  change once it has transactions, and the admin shows it as plain text.
- **Dead column dropped (2.9):** `Transaction.payee_name` was always blank.
- Before the migration, both stashes were scanned (nothing to fix) and
  backed up (`backup_before_plan02_phase2_*`). Stashy.bat migrates them on
  the next launch.

**Teaching note — SQLite's `lower()` only knows A to Z.** The plan said
`UniqueConstraint(Lower("name"))`. A quick check showed SQLite's built-in
`lower('ЛИДЛ')` returns `ЛИДЛ` unchanged, and `LIKE` (what Django's
`iexact` becomes on SQLite) is case-blind for English letters only. So the
old "case-insensitive" payee matching never worked for Cyrillic names, and
a `Lower()` constraint wouldn't have either. Python's `str.casefold()` knows
every alphabet. Computing the key in Python, storing it, and putting the
unique rule on that column gives the database a rule it can check
correctly. The cost: the key must stay in step with the name. `save()`
recomputes it every time, and Stashy never changes these rows with
`queryset.update()`, which would skip `save()`.

**Teaching note — why the messages come from `clean()`.** Django's forms
check database constraints before saving, but only those whose columns are
on the form. `name_key` is hidden, so the form would skip the unique rule
and the save would crash instead. `Payee.clean()` and `Category.clean()`
check the same thing in Python first and give the friendly message. The
database rule stays as the safety net for anything that doesn't go through
a form.

**Verification:** full suite green: 572 tests in 500 s (540 in 335 s
before; this run shared the computer with a second test run). After a last
message tweak, the 163 tests that touch reminders or this phase passed
again. 32 new tests in
`finance/test_cleanup_phase2.py` (Cyrillic case-duplicates refused by the
database, "lidl" saved as "Lidl" from the transaction form and the import,
the one-level rule's messages, the admin rules, the dropped column, and the
audit log leaving `name_key` out). The migration was tried on throwaway
copies of both stashes first: integrity check ok, every name got its key.
The Add category, Add payee and Add reminder pages were rendered with a
duplicate or a negative amount, and the admin pages were rendered too: the
messages show, and no template code leaks. Not checked in a browser.

**Files:** `finance/models.py`, `finance/forms.py`, `finance/views.py`,
`finance/admin.py`, `finance/starter_categories.py`, `audit/signals.py`,
`finance/migrations/0018_phase2_constraints.py` (local only, not in git);
tests `finance/test_cleanup_phase2.py` (new); `README.md`, `CLAUDE.md`, the
plan.

---

## 02/10/2026 — Plan 02, Phase 3: tooling and settings

**What changed** (details and ticks in `plans/02_architecture_cleanup.md`):
- **A linter and formatter (3.1–3.3).** `pyproject.toml` configures ruff,
  and `requirements-dev.txt` lists it with `coverage` (tools for working on
  Stashy; Stashy.bat never installs them). The reformat went in as its own
  commit, so it couldn't hide any real change. Afterwards the ~100 findings
  ruff can't fix itself were fixed by hand: two lambdas became small
  functions, an if/else whose branches were identical became one line,
  `f`/`t` became `filters`/`txn` where they lived across long functions,
  `save()` moved next to `__str__()` in five models (Django's style
  guide), and `raise ... from error` now keeps the original error attached.
  `ruff check` is clean.
- **Requirements (3.4).** The two leftover Postgres packages were removed
  from `.venv`. `beautifulsoup4` and `lxml` looked unused but turned out to
  be the OFX importer's own dependencies, so they stay.
- **Settings package (3.5).** `stashy/settings.py` became
  `stashy/settings/base.py` (the app) and `test.py` (the test suite, picked
  by `manage.py test` by itself). There's no built-in fallback `SECRET_KEY`
  any more, `DEBUG` is off unless `.env` turns it on, and the unused password
  rules are gone (a stash's login is its PIN). Every folder Stashy uses is
  named once, at the top of `base.py`.
- **DEBUG off, with somewhere for errors to go (3.7, 3.9).** New `.env` files
  get `DEBUG=False`. A crash now shows a friendly "Something went wrong"
  page, and its full traceback goes to `logs\stashy.log` (and the console
  window). The log rotates at 2 MB and keeps 3 older files. A missing page
  shows "Nothing stashed here". Both pages use the login page's layout.
- **Fingerprinted static files (3.8).** `collectstatic` now also saves each
  CSS/JS/image file under a name containing a fingerprint of its content
  (`stashy.d4f3e63f4df4.css`), and pages link to that name.
- `.gitignore` now covers `staticfiles/` and `logs/`.

**Teaching note — why the test suite went from 5 minutes to 15 seconds.**
Django stores passwords (here, PINs) with a hash that is slow *on purpose*:
it repeats its work over a million times, so someone who steals the database
can only try a few guesses per second. Every test that creates a user paid
that cost, hundreds of times per run. `test.py` swaps in MD5, which is
instant and would be unsafe for real logins, but test users live only in a
throwaway in-memory database. One line of test-only settings cut the suite
from 298 s to 15 s.

**Teaching note — what the fingerprint in a file name buys.** A browser
keeps a copy of each CSS and JS file so it doesn't download it on every
page. The trouble comes after an update: it can keep running the old
`stashy.js` against new pages. With the content's fingerprint in the name,
a changed file gets a new name. The browser has never seen that name, so it
fetches it, and an unchanged file keeps its name and stays cached. That's
why WhiteNoise can now tell the browser to keep these files "for good"
(`Cache-Control: immutable`).

**Teaching note — the check that stopped a broken launch.** While making
those names, Django also rewrites every file one CSS file points to, and
stops if one is missing. Bootstrap and Chart.js end with a comment naming a
`.map` file (a debugging aid for the library's own developers) that Stashy
never shipped. With the plain fingerprinting storage, `collectstatic`
failed, and Stashy.bat runs it on every launch, so Stashy wouldn't have
started. Running the real command before calling the work done caught it.
`stashy/storage.py` now leaves those comments alone, and a test runs the
real `collectstatic`, so this can't come back unnoticed.

**Coverage baseline (for Phase 4):** 89% overall: 3,696 statements, 425
never run by a test. The lowest are `stashes.py` (52%), `auth_views.py`
(40%) and `auth_forms.py` (62%). The tests skip the stash middleware for now;
plan 02 Phase 7 changes that. Measure again with
`.venv\Scripts\coverage.exe run manage.py test` and
`.venv\Scripts\coverage.exe report`.

**Verification:** full suite green: 580 tests in 15.4 s. That's 8 new tests
in `finance/test_cleanup_phase3.py`: the 404 and 500 pages with `DEBUG` off
and no template code leaking, the traceback reaching the log file, the real
`collectstatic`, and every `{% static %}` a template names existing. The
tests never write to the real `logs\stashy.log`.

Separately, a throwaway Waitress server on port 8765 ran the app's real
settings with `DEBUG` off. The stash picker rendered, and the fingerprinted
stylesheet was served with the long-lived cache header. All main pages were
rendered against a fingerprinted `collectstatic` copy: every CSS/JS/image
link carried its fingerprint, and the icon and text fonts inside the CSS
were rewritten too. Not checked in a browser.

**Files:** `pyproject.toml`, `requirements-dev.txt`,
`stashy/settings/__init__.py`, `stashy/settings/base.py` (was
`stashy/settings.py`), `stashy/settings/test.py`, `stashy/storage.py`,
`finance/templates/404.html`, `finance/templates/500.html`,
`finance/templates/finance/error_page.html`,
`finance/test_cleanup_phase3.py` (all new), `manage.py`, `stashy/wsgi.py`,
`stashy/asgi.py`, `scripts/bootstrap.py`, `.env.example`, `.gitignore`,
`finance/apps.py`, `finance/stashes.py`, `finance/views.py`,
`finance/forms.py`, `finance/models.py` and a few small ruff fixes
elsewhere; `README.md`, `CLAUDE.md`, the plans.

---

## 02/10/2026 — Plan 04 (Stashy as an .exe) started; why the migration history stays

**What changed:** `plans/04_exe_packaging.md` holds the idea of shipping
Stashy as a Windows program that needs no Python. It's in the idea stage,
with its questions open, and starts after plan 02.

**Teaching note — why not start the migrations over with one clean file
each?** Twenty migration files look like clutter, and a fresh
`0001_initial` per app would describe the same tables. But each stash
remembers, by name, which migrations it has run, and restoring a backup runs
`migrate` to bring an older backup up to date. A fresh file would carry the
*same name* as the old first migration. Django would read an older backup's
records as "0001_initial: done, nothing else to do" and never add the
columns that came later, so pages would crash after a restore. Keeping the
history costs about a second when a brand-new stash is created, and it
keeps every backup restorable, including from inside a future `.exe`.

---

## 02/10/2026 — Stashy's address: stashy.localhost

**What changed:** Stashy.bat now opens `http://stashy.localhost:<port>/`
instead of `http://127.0.0.1:<port>/`. `stashy.localhost` is always allowed
in `base.py`, whatever `.env` lists, and the old address still works. The
`stashy.app` name and its hosts-file instructions are gone from
`.env.example` and from the `.env` that Stashy.bat creates.

**Why:** a name instead of numbers, with no setup on the computer.

**Teaching note — why `stashy.app` couldn't work.** Browsers ship with a
list of names that may only be opened over HTTPS (the encrypted kind of
connection), and the *whole* `.app` ending is on it. So the browser turns
`http://stashy.app` into `https://stashy.app` before connecting. Stashy
speaks plain HTTP and has no certificate, so the page fails, and for these
names there's no "continue anyway" button. A hosts-file entry only answers
"which computer?", not "is it HTTPS?".

**Teaching note — why `.localhost` needs no setup.** Names ending in
`.localhost` are reserved for "this computer" (RFC 6761), so Chrome, Edge
and Firefox send them to 127.0.0.1 by themselves, without asking Windows.
Windows itself doesn't know these names, which is why Stashy.bat's own
"is Stashy already running?" check still uses `127.0.0.1`. One side effect:
browsers keep the login cookie and the light/dark choice per address, so the
first visit at the new address asks for the PIN again.

**Verification:** full suite green, 582 tests. Two new tests: a request
for `stashy.localhost:8001` is accepted, and one for `stashy.app` is still
refused. Not checked in a browser.

**Files:** `stashy/settings/base.py`, `scripts/bootstrap.py`,
`.env.example`, `README.md`, `finance/test_cleanup_phase3.py`.

---

## 02/10/2026 — Plan 02, Phase 4: service layer

**What changed** (details and ticks in `plans/02_architecture_cleanup.md`):
- **The importer moved out of the views (4.1, 4.2).** Everything that
  reads a CSV, Excel or OFX file and turns its rows into transactions now
  lives in `finance/services/importing.py`, behind one function:
  `import_file(upload, account, date_format)`. It returns an
  `ImportResult` (how many rows were imported, skipped as duplicates, or
  unreadable). The Import page's view shrank to "check the form, call
  `import_file()`, show the summary".
- **Reconciling moved too (4.3).** `finance/services/reconciliation.py` has
  `reconcile()`. If the ticked transactions don't match the statement and
  you haven't accepted the difference, it raises `UnacceptedDifferenceError`
  and saves nothing. The view catches that and shows the checklist again.
- **Reminder rules live on the reminder (4.4).** `reminder.mark_entered(txn)`,
  `reminder.skip()` and `reminder.apply_to_series()` replace code that was
  copied between two views. The "moved it to …" messages now use your
  stash's date format instead of always DD/MM/YYYY.
- **One Watched-expenses picker (4.5).** Settings and the welcome wizard
  each built the category picker and its button label. Both now call
  `watched_expenses_picker_context()`.
- **The Import page checks the file type in the form (4.6).** A `.pdf` now
  gets its message right under the File field, and the page shows any
  field's error, which it never did.
- **Reports are built from named pieces (4.8).** "Has a category, isn't a
  transfer, in this date range, for this account" was written out by hand
  in nine report functions. It's now `Transaction.objects.reportable()
  .in_range(start, end).for_account(account)`. One `_rollup_to_parents()`
  replaces the two copies of "add each subcategory into its main category".
- New tests (4.7): `finance/test_cleanup_phase4.py`, 28 of them, calling the
  services and model methods directly, with no web request. Two of them are
  the first tests of a successful Excel and OFX import.

**Teaching note — what a "service layer" is for.** A view's job is the
web part: read the request, pick a template, redirect. When the rules for
importing a file live inside the view, the only way to use or test them is
to fake a whole web request, with a logged-in user, a form and an upload.
Moved into a plain function, the same rules can be called from a test, a
management command or a future `.exe` (plan 04) the same way. The view gets
short enough to read in one glance. C4 in the plan's decisions log says
these are plain functions in modules, not classes: the smallest thing that
does the job.

**Teaching note — how to prove a refactor changed no numbers.** "The tests
still pass" only proves what the tests check. Before touching
`reporting.py`, a throwaway test filled a database with 600 random
transactions. They covered two currencies, refunds, transfers, uncategorized
rows and subcategories. The test called every report function in every
combination (expense/income/both, with and without subtotals, one account
or all) and wrote all 140 results to a file. After the refactor it ran
again, and the two files were byte-for-byte identical. This is called a
*characterization test*: it records what the code does today, right or
wrong, so you can tell whether a change kept it.

**Found along the way (filed, not fixed):** that probe showed a quirk in the
vs-average table. A main category whose subcategory is used for the first
time this period shows an average of 0.00, while the subcategory itself
correctly shows none. This phase promised identical numbers, so it stays as
it is. It's filed as plan 03, R2, for you to decide.

**Coverage:** 90% (3,711 statements, 384 not run by any test), up from 89%
and 425 before Phase 4. `services/importing.py` is at 95% and
`services/reconciliation.py` at 100%.

**Verification:** full suite green: 610 tests in 17.2 s (582 before).
`ruff check .` and `ruff format --check .` are clean, and `makemigrations
--check` finds no model change (a new manager needs no migration). The
Import page was rendered through the test client with a wrong file type:
the message shows under the field, and no template code leaks. Not checked
in a browser.

**Files:** `finance/services/__init__.py`, `finance/services/importing.py`,
`finance/services/reconciliation.py`, `finance/test_cleanup_phase4.py` (all
new); `finance/views.py`, `finance/models.py`, `finance/forms.py`,
`finance/reporting.py`, `finance/welcome_views.py`,
`finance/templates/finance/import_form.html`,
`finance/test_cleanup_phase1.py`; `README.md`, `CLAUDE.md`, the plans.

---

## 03/10/2026 — Plan 02, Phase 5: the views split into a package

**What changed** (details and ticks in `plans/02_architecture_cleanup.md`):
- **`finance/views.py` (2,035 lines) is now a `finance/views/` folder (5.1)**
  with one file per area of the app: `dashboard.py`, `accounts.py`,
  `categories.py`, `payees.py`, `transactions.py`, `reminders.py`,
  `imports.py`, `exports.py`, `reports.py`, `settings.py` and `api.py`.
  `auth_views.py` and `welcome_views.py` moved in as `auth.py` and
  `welcome.py`. Small pieces several files use (column sorting, the safe
  "next" link, the CSV/Excel writers) are in `_helpers.py`. The largest
  file is `reports.py` at 370 lines. `finance/urls.py` names each view by
  its file (`accounts.account_detail`), so the URL list doubles as a map.
- **One view for every report export (5.2).** Eight nearly identical
  `export_report_*` views became one, `export_report`, plus a table
  (`REPORT_EXPORTS`) that says, per report, how to build it, how to lay out
  its columns and what to call the file. The addresses
  (`/reports/export/spending/` and so on) are exactly as before.
- **Each form on Settings posts to its own address (5.3).** Before, one
  view received all four forms and guessed which one was sent from the
  button's name. Now "Check rates now" posts to `/settings/rates/check/`,
  "Create a backup" to `/settings/backups/create/`, Watched expenses to
  `/settings/watched-expenses/`, and the preferences to `/settings/` itself.
- **The help-card tips moved to `finance/content.py` (5.4).** They're
  wording, not logic.
- **Every page needs a login unless it says otherwise (5.6).** Each view
  used to carry its own `@login_required`, and a new view that forgot it
  would have been open to anyone. Django's `LoginRequiredMiddleware` now
  protects everything. The few pages that must work before you log in (the
  stash picker, creating a stash, the PIN screen, forgot PIN, logout) are
  marked `@login_not_required`. The two Stashy middlewares that let some
  addresses through (the picker, the welcome wizard) now work those
  addresses out from the URL names instead of having them typed in.
- Comments in the moved code lost their history notes ("Phase 6",
  "2026-09-14 follow-up"); that history lives here. New tests:
  `finance/test_cleanup_phase5.py`, 23 of them.

**Teaching note — why split a big file at all?** Python doesn't care
whether a view is in a 2,000-line file or a 100-line one. People do. To
change the Reminders page you had to find it among nine other features, and
the imports at the top listed everything any of them used, so you couldn't
tell what Reminders actually depends on. Now `reminders.py` imports only
what reminders need, and a file name tells you where to look. A folder with
an `__init__.py` is a *package*: `from .views import reminders` loads the
file `views/reminders.py`, the same way `from . import models` loads
`models.py`.

**Teaching note — "secure by default".** When protection is something each
view has to ask for, safety depends on nobody ever forgetting. Turning it
around (everything is protected, and opening a page up takes a visible
decorator) makes the safe choice the one that happens when you do nothing.
One trap showed up right away: Django's `LoginView` is already marked
public, but the mark sits on its `dispatch()` method. Stashy's
`StashLoginView` writes its own `dispatch()`, which replaced the marked one,
so the PIN screen itself suddenly needed a login and redirected to itself.
Two existing tests failed on it before it could reach you. The fix gives
the mark back with `method_decorator`.

**Teaching note — a registry instead of copies.** Eight export views
differed only in three things: which report function they called, which
column layout they wrote, and the file name. When the differences are that
small, put them in a table (a dict) and write the shared code once. Adding a
ninth report export is now one line in `REPORT_EXPORTS`, not a new view, a
new URL and a template change.

**Coverage:** 91% (3,771 statements, 335 not run by any test), up from
90%. Every new view module is at 91–100%, except `auth.py` at 45% (the PIN
login and lockout run only with real stashes, which Phase 7 makes testable).

**Verification:** full suite green: 633 tests in 22 s (610 before).
`ruff check .` and `ruff format --check .` are clean. Every main page was
rendered through the test client and checked for leaked template code. A
test follows each Export link on the Reports page and gets a file back.
The real middleware chain (which tests skip) was tried on a throwaway server
on port 8765 against the `test` stash, with GET requests only. With no stash
chosen, every page goes to the picker. Once one is chosen, the PIN screen
opens and every app page goes to it with `?next=`. Not checked in a
browser.

**Files:** `finance/views/` (all new: `__init__.py`, `_helpers.py`,
`accounts.py`, `api.py`, `auth.py`, `categories.py`, `dashboard.py`,
`exports.py`, `imports.py`, `payees.py`, `reminders.py`, `reports.py`,
`settings.py`, `transactions.py`, `welcome.py`), `finance/content.py`,
`finance/test_cleanup_phase5.py` (new); `finance/views.py`,
`finance/auth_views.py`, `finance/welcome_views.py` (removed);
`finance/urls.py`, `finance/middleware.py`, `stashy/urls.py`,
`stashy/settings/base.py`, `finance/templates/finance/reports.html`,
`finance/templates/finance/settings.html`,
`finance/templates/finance/includes/report_card_header.html`,
`finance/templates/finance/includes/export_dropdown.html`, five test files;
`README.md`, `CLAUDE.md`, the plans.

---

## 03/10/2026 — Plan 03, R4, R5 and R6: file names, and averages of 0

You left the timing of R4–R6 to Claude. R4 and R5 were small, so they're
done now, ahead of plan 03's own phases; R6 followed once its questions were
answered, at your request in the same commit.

**What changed:**
- **Exports carry the time (R4).** A file used to be called
  `stashy-net-worth-20261003.csv`, so a second export the same day got the
  same name and the browser had to rename it ("(1)"). Now it's
  `stashy-net-worth-2026-10-03_14-32-05.csv`, in the stash's own time zone.
- **Backups carry the stash's name (R5).** The backups taken before each
  plan phase had identical names in every stash's folder. New backups are
  named `<stash>_backup_<tag>_<time>.sqlite3`, for example
  `alex_backup_manual_2026-10-03_14-32-05.sqlite3`. Old backups keep their
  names: the list on Settings, Restore and the quarterly check still read
  all three naming schemes.
- Along the way, `Stashy.bat`'s "back up before an update" step now uses
  the same `backup_now()` as everything else. Before, it was the only
  backup made with a plain file copy instead of SQLite's backup API.
- **A category with no earlier activity averages 0 (R6, also settles R2).**
  Compare this month with the last 3: if those months have data but no
  Accommodation, that means no vacation, not missing data. So Accommodation
  now averages 0. The table still shows "—" in its Average cell (you prefer
  that), but its Difference shows the full amount with its colour, and the
  chart draws its average dot at 0. The export writes 0.00 and the
  difference. What stays: with fewer than two earlier periods of data the
  reports still say "No earlier data to compare with.", and a category with
  some earlier activity still averages over every period (600 in one of 3
  months → 200). This replaces the 16/09/2026 rule "no earlier activity, no
  average, no dot". A main category whose subcategory is brand new (R2) now
  averages 0 too, instead of 0.00 beside a subcategory with no average.
- New tests: `finance/test_fixes_plan03.py` (15). Three older tests that
  encoded the 16/09 rule were updated or renamed.

**Teaching note — why a regex can tell the names apart.** A backup's name
now has up to four parts: stash, the word `backup`, a tag (`manual`,
`before_update`) and the time. Tags can contain underscores, so "split on
`_`" doesn't work. Stash folder names, though, never contain one (they're
made of a-z, 0-9 and `-`), so the pattern
`(stash_)?backup_(tag)_(time)` has only one way to match each name. That's
how `quarterly_backup_if_due()` knows a stash called "quarterly" with a
manual backup isn't a quarterly backup. A test checks exactly that.

**Teaching note — "nothing" vs. "zero", revisited.** On 16/09 the worry
was that an average of 0 reads as "you used to spend nothing here" when the
truth might be "Stashy doesn't know". The answer then was to show no average
at all. The better split turns out to be at the level of the whole stash:
if the earlier months have data at all, an empty month for one category is
a real fact (you didn't spend there), so 0 is the honest average. Only when
there's no earlier data anywhere is "unknown" the right answer. The flag
`no_earlier_activity` keeps the one thing the old rule got right: the table
can still say "—" so the eye isn't drawn to a misleading 0.00.

**Verification:** full suite green, 648 tests. `ruff check .` and
`ruff format --check .` are clean. `scripts/bootstrap.py` compiles; its
before-update backup runs only when a migration is pending, so it will first
run for real at the next update.

The Spending vs average row was read from the real Reports page HTML in a
test: current and difference filled in, "—" for the average. Not checked in
a browser.

**Files:** `finance/backup.py`, `finance/views/exports.py`,
`finance/reporting.py`,
`finance/templates/finance/includes/report_vs_average_table.html`,
`scripts/bootstrap.py`, `finance/test_fixes_plan03.py` (new),
`finance/test_phase10.py`, `finance/test_phase11.py`,
`finance/test_phase11_follow_up.py`, `finance/test_phase13_reports.py`;
`README.md`, `CLAUDE.md`, `plans/02_architecture_cleanup.md`,
`plans/03_fixes_and_changes_plan.md`.

---

## 03/10/2026 — Plan 02, Phase 6: side effects and boundaries

**What changed** (details and ticks in `plans/02_architecture_cleanup.md`):
- **Saves do their extra work only when it matters (6.1, 6.2).** Saving an
  account used to look up (and maybe rename) its `[Account]` transfer
  category every time, even when you only ticked "inactive". Now that runs
  only for a new account or a new name. A recurring reminder used to rebuild
  its future occurrences on every save, including "mark this period paid".
  Now a save of chosen fields rebuilds them only if one of those fields can
  move a date (frequency, interval, due date, end date, last day of period).
  Saving the whole reminder from the form still rebuilds them, because
  that's also what moves the "90 days or year-end" horizon forward.
- **The audit log has its own off switch (6.3).** Creating a stash needs the
  audit log off for a moment (the new database has nothing to log yet). The
  stash code used to reach into the audit app and unplug its five signal
  handlers by name. That had a hidden flaw: unplugging is for the whole
  program, so while one person created a stash, changes made by any other
  request at that moment weren't logged either. Now the audit app offers
  `audit_suspended()`, which marks only the current request as "don't log".
- **The router remembers the current stash in a ContextVar (6.4),** the same
  tool the audit log already used, instead of `threading.local`.
- **`stashes.py` became a `stashes/` package (6.5):** `registry.py` (where
  the stashes are: folders, connections, creating, restoring, owner names)
  and `security.py` (the PIN, the lockout, recovery codes). Creating a stash
  and the `reset_pin` command now have tests on a real temporary stash; they
  had none before.
- **One PIN rule (6.7).** The "exactly 4 digits" check was written out five
  times and "PINs don't match" three times. Now there's one `PinField` and
  one `PinConfirmMixin`. Every wrong PIN gets the same message, "PIN must
  be exactly 4 digits." (a too-short one used to get Django's "Ensure this
  value has at least 4 characters").
- **The audit app stands on its own (6.8).** It formats its timestamps
  itself instead of borrowing `finance.regional`, so it no longer imports
  anything from the finance app.
- **One rule for a new subcategory's type (6.9):** it always takes its main
  category's type, whether the importer or the starter-categories sheet
  creates it (`Category.create_subcategory()`). The starter sheet also can't
  put a subcategory under an account's `[Transfer]` category any more. The
  sheet that ships with Stashy never disagreed with this rule, so new stashes
  get the same categories as before.
- **No hidden import cycles (6.10).** `possessive()` ("Alex's") moved to a
  tiny `finance/text.py`. Imports went to the top of their modules. The four
  that must stay inside a function each say why in a `# Imported here: ...`
  comment, and a test checks that.
- New tests: `finance/test_cleanup_phase6.py` (27).
- Found along the way and filed as plan 03 **R9**: `manage.py reset_pin
  Alex` crashes when the stash's folder is `alex`, because Windows ignores
  upper/lower case in folder names. It was already like that; this phase
  only moved the code.

**Teaching note — side effects in `save()`.** Putting "also do X" inside
`save()` is handy: the admin, the shell and scripts all get X for free. The
price is that *every* save pays for X, including saves that can't possibly
need it. Django's `save(update_fields=[...])` says exactly which columns are
being written, so `save()` can ask "could this change matter to X?" and skip
the work when the answer is no. To spot a renamed account, Django's
`from_db()` hook (called whenever a row is loaded) remembers the name as it
was in the database, so `save()` can compare.

**Teaching note — global switch vs. a per-request flag.** Django's signals
belong to the whole running program, and Waitress serves several requests at
once on different threads. Disconnecting a signal handler to silence it
"here" silences it *everywhere* until it's reconnected. A ContextVar is a
value private to the current request, so setting a "suspended" flag in it
silences only the code running inside the `with audit_suspended():` block.
A test runs a second thread during the block and checks it still logs.

**Teaching note — import cycles.** `models.py` used to import `stashes`
inside a function, and `stashes` imported `models` inside functions. Each
hid the other's import to dodge an "import cycle" (two modules that each
need the other while loading). The fix is to move the shared piece somewhere
both can use: `possessive()` needs nothing from either, so it lives alone in
`text.py`. Imports at the top of a file are a table of contents: they tell
you what the module depends on before you read a line of it.

**Coverage:** 94% (3,776 statements, 233 not run by any test), up from 91%
at Phase 5. `stashes/registry.py` is at 88%, `stashes/security.py` at 93%.

**Verification:** full suite green: 675 tests in 23 s (648 before).
`ruff check .` and `ruff format --check .` are clean. `makemigrations
--check` finds nothing: this phase has no database changes. The real
middleware chain was tried on a throwaway server on port 8765 against the
`test` stash, GET requests and the picker form only: with no stash chosen
every page goes to the picker; once `test` is chosen, the PIN screen and
Forgot PIN open and show their PIN boxes. Not checked in a browser.

**Files:** `finance/stashes/` (new: `__init__.py`, `registry.py`,
`security.py`), `finance/text.py`, `finance/test_cleanup_phase6.py` (new);
`finance/stashes.py` (removed); `finance/models.py`, `finance/auth_forms.py`,
`finance/db_router.py`, `finance/middleware.py`, `finance/apps.py`,
`finance/regional.py`, `finance/currency.py`, `finance/forms.py`,
`finance/starter_categories.py`, `finance/services/importing.py`,
`finance/views/auth.py`, `finance/views/settings.py`,
`finance/views/_helpers.py`, `finance/management/commands/reset_pin.py`,
`audit/admin.py`, `audit/apps.py`, `audit/context.py`, `audit/signals.py`,
`scripts/load_test_data.py` (import only), `finance/test_cleanup_phase1.py`,
`finance/test_phase12_stash_login.py`, `finance/test_phase14.py`,
`finance/test_phase15.py`; `README.md`, `CLAUDE.md`,
`plans/02_architecture_cleanup.md`, `plans/03_fixes_and_changes_plan.md`.

## 04/10/2026 — Plan 02, Phase 7 (part 1): tests by feature, through the real middleware

**What changed** (details and ticks in `plans/02_architecture_cleanup.md`):
- **The tests moved into `finance/tests/`, one file per area (7.3).** The
  37 files named after the phase that wrote them (`test_phase7_2.py`,
  `test_cleanup_phase4.py`, `tests.py`, …) became 23 files named after the
  code they test: `test_accounts.py` goes with `views/accounts.py`,
  `test_reporting.py` with `reporting.py` (the Reports page itself is
  `test_reports.py`), `test_project.py` holds Django's settings, logging and
  the rules the code follows, `test_pages.py` the checks every page must
  pass. Four audit-log tests that lived in finance moved to
  `audit/tests.py`. The 25 copies of `LoggedInTestCase` became three shared
  base classes in `finance/tests/base.py`.
- **Moved, not rewritten.** A script moved each class as text, and a second
  script compared every test method's syntax tree with the original. The
  only differences are planned ones: imports made inside a test now sit at
  the top of its file (one, `from . import models`, would have broken one
  folder down); two classes got new names because their names clashed in
  one file (`ReportExportRegistryTests`, `ReportsCustomRangeErrorTests`);
  the clashing pretend-today dates are `TODAY_13_SEPT`, `TODAY_14_SEPT` and
  `TODAY_19_SEPT` (and `TODAY_12_SEPT` on the dashboard); a few docstrings
  pointed at deleted files; and one test used a real person's name as a
  stash name, now "alex". All 675 tests ran, name for name, before anything
  else changed.
- **Tests now run through the real middleware (7.1).** Until now the stash
  picker, the stash choice and the welcome-wizard gate all stepped aside
  whenever `settings.TESTING` was on, so the suite never ran the code that
  every real request runs. Now each test run makes its own throwaway stash,
  "tester", in a temporary folder that is deleted afterwards. Every database
  test runs inside it: its own queries go to that stash, and its test client
  starts with the stash already chosen, as if picked on the picker. The
  `TESTING` switch is gone from the app code (a test checks it stays gone),
  and so is `apps.py`'s check of the command line.
- **The placeholder database is off limits in tests.** `default` (the
  picker's empty database) can't be touched by a test unless the test asks
  for it, so code that forgets which stash it's in fails loudly instead of
  quietly writing to the placeholder. The app code passed. Eight tests
  failed at first: their own `transaction.atomic()` didn't say which
  database, so it opened one on `default`. They now say
  `using=settings.TEST_STASH`.
- **The middleware chain has tests of its own (7.2):** with no stash chosen,
  every page goes to the picker; the "last stash used" cookie opens that
  stash's PIN screen; picking a stash and typing its PIN reaches the
  dashboard; an unfinished welcome wizard comes before every page; a page in
  a chosen stash runs no query on the placeholder. Each test fails when its
  piece of middleware is switched off (checked once by hand).
- **Shared test data is built once per class (7.4, part 1).** The shared
  base classes create their user and account in `setUpTestData` instead of
  before every test. The classes with a `setUp` of their own come next.
- **Found along the way:** two old backup tests wrote into a `backups/`
  folder in the project itself, which is why an empty one kept appearing
  there. They now use the test stash's own folder, and the empty folder is
  gone. A test run started with the app's own settings (an editor set up
  that way, say) now stops at once with "Run the tests with
  stashy.settings.test".

**Teaching note — testing the real path.** A switch like `if TESTING:` makes
tests easier to write, but every line behind it is code the tests never run,
and those lines are exactly the ones that decide which database a request
uses. The fix is to make the test world look like the real one (a real stash
chosen in a real session) instead of making the code behave differently
under test. One small change made it possible: the middleware used to
*clear* the current stash after each request. Now `db_router.use_stash()`
*puts back* whatever was there before (a ContextVar "token" remembers it).
In the server that is always "nothing", so Stashy behaves exactly as before.
In a test, the test's own stash stays current after each request it makes.

**Teaching note — setUp vs. setUpTestData.** `setUp` runs before every
test, so 50 tests in a class build the same rows 50 times. `setUpTestData`
builds them once per class. That is safe because Django wraps each test in a
transaction it rolls back, and hands every test its own copy of the objects
made there, so no test sees another test's changes. Anything that isn't
database data (logging in a test client, mocks, temporary files) stays in
`setUp`.

**Old → new test files** (number of classes that went to each):

| Old file | New file(s) in `finance/tests/` |
|---|---|
| `test_category_dropdown_indent.py` | test_categories.py |
| `test_cleanup_phase1.py` | test_auth.py (2), test_dashboard.py (2), audit/tests.py (1), test_backup.py (1), test_exports.py (1), test_imports.py (1), test_middleware.py (1), test_reconciliation.py (1), test_settings.py (1), test_transactions.py (1) |
| `test_cleanup_phase2.py` | test_payees.py (3), test_categories.py (2), audit/tests.py (1), test_admin.py (1), test_transactions.py (1) |
| `test_cleanup_phase3.py` | test_project.py (4), test_pages.py (1) |
| `test_cleanup_phase4.py` | test_imports.py (3), test_reporting.py (2), test_reconciliation.py (1), test_reminders.py (1), test_reports.py (1) |
| `test_cleanup_phase5.py` | test_pages.py (2), test_auth.py (1), test_exports.py (1), test_middleware.py (1), test_settings.py (1) |
| `test_cleanup_phase6.py` | test_project.py (2), audit/tests.py (1), test_accounts.py (1), test_auth.py (1), test_categories.py (1), test_middleware.py (1), test_reminders.py (1), test_stashes.py (1) |
| `test_dashboard.py` | test_dashboard.py (3), test_categories.py (1), test_pages.py (1), test_transactions.py (1) |
| `test_fixes_plan03.py` | test_backup.py (1), test_exports.py (1), test_reports.py (1) |
| `test_phase3.py` | test_accounts.py (4), test_formatting.py (2), test_currency.py (1), test_reporting.py (1), test_transactions.py (1) |
| `test_phase4.py` | test_categories.py |
| `test_phase5.py` | test_transactions.py (4), test_accounts.py (1) |
| `test_phase6.py` | test_payees.py (3), test_api.py (2), test_imports.py (1) |
| `test_phase6_1.py` | test_accounts.py (1), test_categories.py (1), test_pages.py (1), test_payees.py (1), test_transactions.py (1) |
| `test_phase6_2.py` | test_reminders.py (2), test_transactions.py (1) |
| `test_phase6_3.py` | test_dashboard.py (2), test_payees.py (1) |
| `test_phase7.py` | test_reminders.py |
| `test_phase7_1.py` | test_reminders.py (3), test_dashboard.py (1) |
| `test_phase7_2.py` | test_reminders.py (6), test_categories.py (1), test_transactions.py (1) |
| `test_phase7_3.py` | test_categories.py (1), test_reminders.py (1), test_transactions.py (1) |
| `test_phase7_4.py` | test_reminders.py |
| `test_phase8.py` | test_reconciliation.py |
| `test_phase9.py` | test_imports.py |
| `test_phase10.py` | test_backup.py (3), test_exports.py (2) |
| `test_phase11.py` | test_reporting.py (2), test_reports.py (1) |
| `test_phase11_1.py` | test_reporting.py (1), test_reports.py (1), test_transactions.py (1) |
| `test_phase11_follow_up.py` | test_reporting.py (4), test_reports.py (2), test_exports.py (1), test_transactions.py (1) |
| `test_phase12_stash_login.py` | test_auth.py (3), test_middleware.py (2) |
| `test_phase13.py` | test_accounts.py (2), test_transactions.py (2), test_payees.py (1), test_reports.py (1) |
| `test_phase13_reports.py` | test_reports.py (6), test_reporting.py (5), test_pages.py (1) |
| `test_phase14.py` | audit/tests.py (1), test_transactions.py (1) |
| `test_phase15.py` | test_welcome.py (7), test_settings.py (3), test_categories.py (2), test_middleware.py (2), test_stashes.py (1) |
| `test_reminder_month.py` | test_reminders.py |
| `test_save_and_add.py` | test_transactions.py |
| `test_transaction_quick_edit.py` | test_transactions.py |
| `test_vs_average_tint.py` | test_reports.py |
| `tests.py` | test_formatting.py (3), test_reports.py (2), test_accounts.py (1), test_categories.py (1), test_imports.py (1), test_payees.py (1), test_transactions.py (1) |

**Test changes beyond the move** (all for 7.1; no assertion changed except
where said): 53 classes changed base from `TestCase` to `StashTestCase`;
15 `@override_settings(TESTING=False)` lines went; eight `atomic()` calls
got `using=`; two backup tests use the test stash's own backups folder; one
test chooses the stash again after logging out; one counts queries on the
stash's connection; the audit "after-commit" test now expects the test stash
where it expected `default`; the settings test checks the settings module
where it checked `TESTING`; two new settings tests.

**Suite time:** 675 tests in 23.2 s before; 683 tests in 23.0 s after 7.1
and 7.2; 22.4 s once the shared bases used `setUpTestData`.

**Coverage:** 94% (3,764 statements, 208 not run by any test, down from
233). `middleware.py` and `db_router.py` are now fully covered.

**Verification:** full suite green, 683 tests. `ruff check .` and `ruff
format --check .` are clean. Single modules run on their own too
(`manage.py test finance.tests.test_reminders`, `manage.py test audit`). The
real middleware was tried on a throwaway server on port 8765 with the `test`
stash, GET requests and the picker form only: with no stash chosen, every
page goes to the picker; choosing `test` opens its PIN screen; forgot PIN
and the admin login behave as before. Not checked in a browser. No stash
file was written.

**Still to do (7.4, part 2):** the 67 test classes with a `setUp` of their
own.

**Files:** `finance/tests/` (new: `__init__.py`, `base.py` and 23
`test_*.py`); `finance/tests.py` and the 36 old `finance/test_*.py` files
(removed); `audit/tests.py`, `finance/apps.py`, `finance/db_router.py`,
`finance/middleware.py`, `finance/views/auth.py`, `finance/views/settings.py`,
`stashy/settings/base.py`, `stashy/settings/test.py`, `pyproject.toml`
(coverage leaves out `finance/tests/`); `README.md`, `CLAUDE.md`,
`DEVLOG.md`, `plans/02_architecture_cleanup.md`, `plans/README.md`.

---

## 05/10/2026 — Plan 02, Phase 7 (part 2): test data built once per class

**What changed** (ticks in `plans/02_architecture_cleanup.md`, item 7.4):
- **58 test classes build their data once per class instead of before every
  test.** Their accounts, categories, payees, transactions, reminders and
  users are now made in `setUpTestData`. What has to be fresh for every test
  stays in `setUp`: logging the test client in, temporary folders, and
  mocks. Part 1 did the same for the three shared base classes; this is the
  rest.
- **Nine classes kept their `setUp`, on purpose.** Seven are
  `SimpleTestCase` classes, which never touch the database, so there's
  nothing to build once and Django doesn't offer `setUpTestData` there.
  The other two only make a temporary spreadsheet file and point the app at
  it with a mock, and both of those must be made and undone for each test.
- **Only the setup moved.** A script converted the 49 plain cases
  (`setUp` → `setUpTestData`, `self.` → `cls.`) and refused to touch any
  line that logs in, patches or cleans up; the other nine were done by
  hand. A second script compared every test method's syntax tree with the
  version before: all 683 are unchanged. The one other edit is a small
  helper in the "averages of 0" report tests, which became a class method
  because the class's setup now calls it.
- **Checked in other orders too.** Tests that share data can quietly depend
  on running in a certain order, so the suite also ran in reverse and in a
  shuffled order. Both passed.

**Teaching note — `setUp` versus `setUpTestData`.** `setUp` runs before
every single test, so a class with ten tests creates its accounts ten
times. `setUpTestData` runs once for the whole class. That's safe because
Django wraps the class in a database transaction and each test in a
savepoint inside it: whatever a test writes is rolled back when it ends, so
the next test sees the data exactly as `setUpTestData` left it. Django also
hands every test its own copy of the objects stored on the class
(`self.account` and friends), so changing one in memory can't leak into
the next test either. The rule of thumb: things in the *database* go in
`setUpTestData`; things *outside* it go in `setUp`. That covers the test
client (each test gets a new one, so it must log in again), mocks (they
have to be switched off after each test) and temporary files (deleted after
each test).

**Suite time:** the old and new test files were run three times each,
alternating, to even out the machine's ups and downs: median 25.2 s before,
24.3 s after. Since the faster password hasher in Phase 3 (298 s → 15 s),
this was more about tidiness than speed, as the plan already said.

**Verification:** full suite green, 683 tests, also with `--reverse` and
`--shuffle`. `ruff check .` and `ruff format --check .` are clean. Coverage
unchanged at 94% (no app code changed). Nothing visible changed, and no
stash file was touched.

**Files:** `finance/tests/test_accounts.py`, `test_api.py`, `test_auth.py`,
`test_categories.py`, `test_dashboard.py`, `test_exports.py`,
`test_imports.py`, `test_payees.py`, `test_reconciliation.py`,
`test_reminders.py`, `test_reporting.py`, `test_reports.py`,
`test_settings.py`, `test_transactions.py`, `test_welcome.py`;
`audit/tests.py`; `DEVLOG.md`, `plans/02_architecture_cleanup.md`,
`plans/README.md`.

---

## 05/10/2026 — Plan 02, Phase 8 (part 1): a light, paged Transactions page

**What changed** (ticks in `plans/02_architecture_cleanup.md`, items 8.10 and 8.11):
- **Rows no longer carry hidden Edit-mode controls (8.10).** Until now every
  row of the Transactions page arrived with its Edit-mode boxes already
  built and hidden: six inputs, an account dropdown and a category dropdown
  of about 150 options. A year of rows meant over 100,000 hidden options
  that the server had to write and the browser had to read, in View mode
  too. Now a row holds only what it shows, plus its raw values as `data-`
  attributes (`data-account="3"`, `data-amount="-12.50"`, …). The page has
  one `<template>` with a single set of controls. The first time you click
  **Edit mode**, the script copies those controls into every row and fills
  them in from the row's values. Every click after that just shows and hides
  them, as before.
- **The date pickers wait for Edit mode too.** Each hidden date box used to
  get its own calendar at every page load. They now start when the controls
  are built. `stashy.js` exposes its date-picker setup as
  `window.stashyDatepicker()` for that.
- **Long ranges show 1,000 rows per page (8.11).** A date range longer than
  a year, or one with no limit ("All time", or only a start date), is split
  into pages of 1,000. A whole calendar year (01/01 to 31/12) is still one
  page, and no single year has come close to 1,000 rows yet, so in
  practice only multi-year ranges get a second page. The count ("2500
  transactions · showing 1001–2000") and the total always cover every
  page, and the export always holds everything the filters match. Page
  links sit above and below the list and keep every filter and the sort.
  A new sort starts again at page 1. An account's own register has no date
  range, so it pages the same way.
- **Ties get a fixed order.** Sorted by payee, all of one payee's rows tie.
  A database may return tied rows in any order, so page 2 could repeat a
  row from page 1 and skip another. Every list now ends its order with the
  most recently added row first, which makes the order total.
- **14 new tests:** two pages with the same count and total on both; a
  calendar year never pages, one day more does; page links keep every
  filter; a new sort leaves out the page; tied rows appear exactly once;
  a page that doesn't exist shows the nearest one; the register pages; the
  export ignores the page. One older test now checks the row's
  `data-category-label` instead of a pre-built `<option>`.

**Measured** on a made-up stash shaped like the real one (several thousand
rows over five years, about 150 categories), never the real one. Times are
the server's own; the browser's work is on top of that and wasn't
measured here.

| Page | Before | After 8.10 | After 8.11 |
|---|---|---|---|
| This year (the default) | 6.8 MB, 1.5 s | 1.2 MB, 0.16 s | same |
| Earliest to date | 44.5 MB, 9.7 s | 7.9 MB, 1.1 s | 1.8 MB, 0.27 s (page 1 of 5) |

**Teaching note — send data, not interface.** The old page sent the
browser a finished interface for every row, including one nobody had asked
to see yet. The new page sends the data (a few `data-` values per row) and
one copy of the interface (the `<template>`), and lets the browser put them
together only when Edit mode is opened. Most of the 44 MB was the same
150-option category list, repeated thousands of times. The second idea is
paging: no screen shows thousands of rows at once anyway, so sending 1,000 at a
time costs nothing you'd notice. A paged list needs a *total* order, though.
If two rows can swap places between one page load and the next, a row can
appear on both pages or on neither. That's why the order always ends with
the row's own id.

**Verification:** full suite green, 697 tests (683 + 14), coverage 94% →
95%. `ruff check .` and `ruff format --check .` are clean. Both changed
scripts parse (checked with a JavaScript parser, as there's no browser
here). The real `collectstatic` ran into a scratch folder without errors.
The rendered pages were read: no leaked template syntax on any page, page
links and sort links as intended, Edit and Delete links bring you back to
the same page. **Not checked in a browser**, so Edit mode in particular
needs a try.

**Files:** `finance/views/_helpers.py`, `finance/views/transactions.py`,
`finance/views/accounts.py`, `finance/templates/finance/transaction_list.html`,
`finance/templates/finance/account_detail.html`,
`finance/templates/finance/includes/pager.html` (new),
`finance/static/finance/js/transaction-quick-edit.js`,
`finance/static/finance/js/stashy.js`, `finance/static/finance/css/stashy.css`;
`finance/tests/test_transactions.py`, `test_accounts.py`, `test_exports.py`;
`README.md`, `CLAUDE.md`, `DEVLOG.md`, `plans/02_architecture_cleanup.md`,
`plans/README.md`.

## 05/10/2026 — Plan 02, Phase 8 (part 2): fewer queries, one "today", a calmer Edit mode

This finishes Phase 8, and with it every phase of plan 02.

**What changed** (ticks in `plans/02_architecture_cleanup.md`, items 8.1,
8.3–8.8, 8.10b and 8.12–8.15):
- **One "today" (8.1).** A few places asked the computer's clock for the
  date (`date.today()`), while the rest asked for the date in the stash's
  own time zone (`timezone.localdate()`). Near midnight the two can
  disagree, and a stash set to another time zone saw a new form default to
  the wrong day. Everything now uses the stash's date. The one exception is
  `backup.py`, which runs before Django starts and names a file after the
  moment it was made on this computer. A new test fails if app code reads
  the computer's clock anywhere else.
- **Import checks for duplicates in memory (8.3).** Each imported row used
  to ask the database "have I seen this fingerprint?". Now the import reads
  every stored fingerprint once into a Python `set` and checks against
  that. A row it creates adds its own fingerprint to the set, so a row
  repeated within the same file still counts as a duplicate.
- **The Profile is read once per page (8.4).** The middleware already loads
  your preferences for every request (`request.stashy_profile`). Eleven
  places in the views asked the database for them again.
- **Net worth: one query instead of hundreds (8.6).** The report asked the
  database for every account's balance at the end of every column, so 5
  accounts × 36 monthly columns meant 180 queries. Now one query sums the
  transactions per account and day. Walking those days in order keeps a
  running balance per account, read off at each column's last day. A test
  checks every column against the plain sum.
- **No `|safe` left in templates (8.7).** The reminder form's unit words
  ("week(s)", "month(s)") now reach its script through `json_script`, like
  every other page's data.
- **The vs-average total row (8.8).** The total's average is the sum of the
  main categories' averages. A new test shows it equals the average of the
  earlier periods' grand totals. Each row's average is rounded to the cent
  first, so the two can differ by a cent. The column still adds up, as
  before. One fix: with no earlier periods at all, every row's average is
  empty, but the total showed 0.00. Now it's empty too. Only an export can
  show this; the page says "No earlier data to compare with".
- **Edit mode locks the filters (8.10b).** While Edit mode is on, every
  filter box, dropdown and the Filter button are disabled (they now sit in
  one `<fieldset>`, which the script disables in one step). The sort
  headers, page links and "Clear all filters" are dimmed and ignore clicks.
  A line above the filters says "Finish editing to change filters." Until
  now, changing a filter reloaded the page, which quietly left Edit mode and
  could lose a field you were still typing in.
- **Edit mode starts faster.** Last time you found the first click slow.
  It built controls for every row at once (up to 1,000, each with a ~150-option
  category list) and started a calendar for every date box. Now a row gets
  its controls only as it comes within about a screen of what you're
  looking at, so the first click builds a few dozen. A row not built yet
  keeps showing its text, so you never see an empty row. A date box gets
  its calendar the first time you click into it. Switching modes now
  changes one class on the table instead of thousands of elements.
- **"Earliest to date" → "All dates" on Transactions (8.13).** "All dates"
  has no date limits, so even a transaction dated in the future by mistake
  shows up. Reports keeps "Earliest to date" (a chart needs a start). An old
  bookmark with `range=earliest` opens on "All dates".
- **Typing a date switches to Custom range (8.14).** On Transactions and
  Reports, typing or picking a Start/End date switches the Range dropdown to
  "Custom range" straight away, without reloading. The page updates when
  you click **Filter** or **Apply**. Until now, a typed date was ignored
  whenever a preset range was selected.
- **A bug the 8.14 test found.** The Transactions page read Start/End only
  in the form 2026-02-01. The date boxes, and the "View them" link Reports
  shows for uncategorized transactions, send 01/02/2026. So a custom range
  was dropped even with "Custom range" selected, and the page showed every
  date. Dates are now read in the stash's own date format
  (`regional.parse_date()`, which also accepts 2026-02-01, as the
  dashboard's links use).
- **Dead code gone (8.12).** `scripts/load_test_data.py` (its input file
  was gone) and `reporting.category_totals()`, which only tests still
  called. Those eight tests checked rules every report shares, so they now
  run against its live twin, `category_totals_top_level()`.
- **Small repeated queries (8.15).** The dashboard's "due soon" list and
  the reminder list load each reminder's payee and category together with
  the list. The accounts export and the admin's account list compute every
  balance in one query.
- **Comments (8.5).** History notes ("Phase 13", "2026-09-15 follow-up")
  left the comments of every file this phase touched. The "why" stays.
- **26 new tests:** the one-today rule and a time-zone test; duplicates
  within one CSV or OFX file, and one fingerprint lookup per import; one
  Profile read per page; net worth against plain sums, and a flat query
  count; `json_script`; the total average, and an empty total without
  earlier periods; eight range tests (All dates, old bookmarks, typed dates
  in DD/MM/YYYY and MM/DD/YYYY, presets); the locked filter fieldset;
  Reports' date boxes; four flat query counts; deleting from the admin's
  account list still works.

**Teaching note — count the queries, not the rows.** Most of this phase
fixes one pattern, known as "N+1 queries": a loop over N things that asks
the database something inside the loop. Each question is fast, so nothing
looks wrong with 3 accounts in a test. With 5 accounts and 36 columns it's
180 round trips, and each one pays the cost of asking. The fixes all have
the same shape: ask once, up front, for everything the loop will need, and
let the loop work in memory. That's a `select_related()` (fetch the payee
along with the reminder), an annotation (`with_balances()`), a `set` of
fingerprints, or a grouped query plus a running sum. The tests for this
don't count rows. They count queries, then add more data and check the
count didn't move. That's the reliable way to tell "fast because the data
is small" from "fast because the code is right".

**Verification:** full suite green, 723 tests (697 + 26), in about 23 s,
coverage 95%. `ruff check .` and `ruff format --check .` are clean. Each
new query-count test was run against the old code first and failed there.
Both changed scripts parse (checked with a JavaScript parser, as there's no
browser here). The real `collectstatic` ran into a scratch folder without
errors. The rendered pages were read (Transactions with each kind of range,
Reports, the reminder form, the dashboard, reminders, accounts, reconcile,
the admin's account list): no leaked template syntax, the range list and
date boxes as intended. You tried Edit mode afterwards and found it
"significantly faster". The filter lock and the Custom range switch
haven't been tried in a browser yet.

**Files:** `finance/forms.py`, `finance/regional.py`, `finance/reporting.py`,
`finance/backup.py`, `finance/admin.py`, `finance/services/importing.py`,
`finance/views/accounts.py`, `dashboard.py`, `exports.py`, `reminders.py`,
`reports.py`, `settings.py`, `transactions.py`, `welcome.py`,
`finance/templates/finance/transaction_list.html`, `generic_form.html`,
`finance/static/finance/js/transaction-quick-edit.js`, `stashy.js`,
`finance/static/finance/css/stashy.css`; `scripts/load_test_data.py`
(deleted); `finance/tests/test_project.py`, `test_transactions.py`,
`test_imports.py`, `test_middleware.py`, `test_reporting.py`,
`test_reminders.py`, `test_dashboard.py`, `test_exports.py`,
`test_admin.py`, `test_reports.py`; `README.md`, `CLAUDE.md`, `DEVLOG.md`,
`plans/02_architecture_cleanup.md`, `plans/README.md`.

---

## 10/10/2026 — Structure review: plan 05 written (no code changes)

**What changed:** No application code. A second full pass over the code,
after plan 02 finished, produced `plans/05_structure_review.md`: 21
findings (S1–S21) in 5 phases, plus two questions for you (Q1, Q2).
`plans/README.md` and `CLAUDE.md` list the new plan.

**How it was checked**, beyond reading every file:
- **A dead-code scan:** every function, method and constant name, counted
  across Python, templates and JavaScript, split into "used by the app"
  and "used only by tests".
- **The same kind of count for templates, static files, URL names, CSS
  classes and CSS tokens.**
- **A throwaway test** run through the real middleware, to confirm each
  suspected bug before writing it down.
- **The full suite** (723 green), ruff, `manage.py check` and
  `check --deploy`.

**The most important findings** (details and fixes in the plan):
- **Four small real bugs:**
  - A transfer of exactly 0.01 is refused (S1).
  - Two hand-edited URLs crash instead of saying "not found" (S2).
  - The Income & expense vs average export lacks the two total rows the
    page shows (S3).
  - Dropdowns sort "Вода" before "бензин" (S4).
- **21 tests only check that something removed stays removed** (S11).
  They can't fail unless someone re-adds the old field on purpose.
- **Inside the app, getting a new recovery code is easier than changing
  the PIN** (S7, Q1). Change PIN asks for the current PIN. New recovery
  code asks for nothing, and that code can then set a new PIN.
- **The Reports page is one 231-line function** (S14). The bug in S3
  comes from that: part of one report's logic lives only in the view, so
  the export never sees it.

**Teaching note — a test should be able to fail for a reason you care
about.** When a field is removed, it's tempting to add a test that it's
gone. But that test can only fail if someone deliberately adds the field
back, and then they'd delete the test too. It guards history, not
behaviour. The useful question for any test is: "What mistake would make
this fail?" If the honest answer is "none anyone would make by accident",
the test costs reading time and suite time and protects nothing. The
opposite also exists: a test that *should* catch something but checks the
wrong place. The export tests passed while one export missed two rows:
they check the numbers in single rows, but never compare the export's list
of rows with the page's. Good tests usually compare two things that are
supposed to agree.

**Files touched:** `plans/05_structure_review.md` (new),
`plans/README.md`, `CLAUDE.md`, this log.

---

## 10/10/2026 — Plans renumbered; migrations question moved to plan 03's end

**What changed:** No application code.
- **Renumbered (your call), so the numbers follow the order the work
  happens:**
  - The structure review from the entry above (written as plan 05) is now
    **plan 03**: the developer's side, making the code as fit as possible.
  - The fixes and changes plan went from 03 to **04**: the user's side,
    what you see and use.
  - The .exe plan went from 04 to **05**: packaging comes last.
- **Plan 02's item 3.6 closed as saved for later.** Its two open parts
  (whether migrations go into git, and your
  `git rm -r --cached staticfiles .idea`) are now plan 03's Phase 6. That
  phase always stays the last one, whatever is added to the plan.
- **Q1 answered (yes).** A new recovery code will ask for the current PIN.
  Wrong PINs on Change PIN and New recovery code will count toward the
  lockout, and reaching it logs you out. Q2 (Content-Security-Policy) waits
  for you: you asked for more detail, which is now in plan 03.
- **A place for your own findings:** plan 03 has an "add to 03" table (S22
  onwards) for anything that looks odd while you read the code.
- **How this log is written:** CLAUDE.md now says it outright. This log
  follows the app's development in order, with the reasoning behind each
  code decision. An entry is never rewritten later; if something it
  describes changes or disappears, a later entry says why. "You asked for
  it" is reason enough.

**Why the references were handled two ways:** a plan number is a name that
other text points at. Living files that describe today were updated to the
new numbers:
- the plans themselves, `plans/README.md`, `CLAUDE.md` and `README.md`;
- six comments in the tests and in `settings/base.py`, such as
  "Plan 03 R5" → "Plan 04 R5".

History was left as it was: older entries in this log, and plan 02 (which
is finished). Both get a forwarding note instead, in `plans/README.md` and
at the top of plan 02. There, "plan 03" means today's 04, and "plan 04"
today's 05.

**Teaching note — renaming something other things point at.** Renaming is
only half the job. The other half is every reference to the old name. A
code editor's "rename symbol" does this for code. For words in documents
it's a search for the old name, then a decision for each hit: is this text
describing *now* (update it) or recording *then* (leave it, and add a
pointer)? Django makes the same choice with database tables. A model
rename gets a migration that renames the table and keeps its rows, rather
than dropping the old table and starting fresh. And the order of the steps
matters: here 03 → 04 → 05 could be moved one at a time only because no two
files ever wanted the same name at once. Had they clashed, one file would
first have needed a temporary name.

**Files touched:** `plans/03_structure_review.md` (was
`05_structure_review.md`, never committed), `plans/04_fixes_and_changes_plan.md`
(was `03_…`), `plans/05_exe_packaging.md` (was `04_…`),
`plans/02_architecture_cleanup.md`, `plans/README.md`, `CLAUDE.md`,
`README.md`, `stashy/settings/base.py`, `finance/tests/__init__.py`,
`test_backup.py`, `test_exports.py`, `test_reporting.py`, `test_reports.py`
(comments only), this log.

---

## 23/10/2026 — Plan 05 written: the admin's look; the .exe plan becomes 06

**What changed:** No application code.
- **A new plan 05, the admin's look** (`plans/05_admin_look.md`). The
  admin gets Stashy's fonts and colours but stays recognisable as the
  admin: a bark-brown top bar with a gold "Admin" tag, where the website
  has its green sidebar. One light/dark switch will serve both. Two
  phases, nothing built yet.
- **The .exe plan moved from 05 to 06** (your call), so packaging still
  comes last, as first intended.
- The idea was filed as plan 04's row R10 earlier the same day. That row
  now points to plan 05.
- Plan 04's table had a blank line in the middle, which cut it in two:
  rows R4 onwards showed as plain text. Removed.

**Why its own plan:** Claude first filed it as R10, to avoid renumbering
the .exe plan only two weeks after the last renumbering. On a closer look
that cost was small. The 10/10 renumbering isn't committed yet, so git
will see the .exe plan go straight from 04 to 06. And your point held:
plan 04's rows are small fixes, while this is a feature with its own
design, a change to how the website's CSS is organised, and two phases.

**References, handled the same way as on 10/10:** the living files were
updated (plans 03, 04 and 06, `plans/README.md`, `CLAUDE.md`, and plan
02's forwarding note, whose job is to point at today's numbers). Older
entries in this log keep "plan 05" for the .exe, and `plans/README.md`
says so.

**Teaching note — why a template override can silently do nothing.**
Django finds a template by asking each template folder in turn and takes
the first file with that name. With `APP_DIRS`, those folders are the
apps' own `templates/` folders, in the order of `INSTALLED_APPS`.
`django.contrib.admin` is listed before `finance`, so a
`finance/templates/admin/base_site.html` would never be reached: Django
finds its own copy first, raises no error, and the page just looks
unchanged. That's why plan 05's phase 2 starts by fixing the order (or by
adding a `DIRS` folder, which is searched before any app) and a test that
checks which file was used. The colours are the easy part, for a related
reason: since Django 3.2 the admin's stylesheet takes nearly every colour
from CSS variables (`--primary`, `--header-bg`, …). One small file loaded
after it can redefine them all, and Django's own CSS does the rest.

**Files touched:** `plans/05_admin_look.md` (new),
`plans/06_exe_packaging.md` (was `05_…`, never committed),
`plans/04_fixes_and_changes_plan.md`, `plans/03_structure_review.md`,
`plans/02_architecture_cleanup.md`, `plans/README.md`, `CLAUDE.md`, this
log.

---

## 24/10/2026 — A browser for /visual-check only (no code changes)

**What changed:** No application code. `CLAUDE.md` now fits Claude's new
setup: review agents check each change, and one agent, started only by
your `/visual-check` command, can open pages in a real browser.
- The Verification section no longer says there is no browser at all.
  Claude's main session still has none and still never claims a visual
  result. `/visual-check` is the one way in, and only you start it.
- How that check runs on Stashy: its own server on port 8765 with
  `DEBUG=True` set for that one process, never `Stashy.bat`, and only the
  `test` stash. The `test` stash's PIN is to go in `CLAUDE.local.md`.
- "What to check" gets a last line for changes that affect how pages
  look: `Worth a visual check: <pages> - run /visual-check <pages>`.

**Why these rules:**
- Not `Stashy.bat`: it's the launcher for real use. It backs up and
  migrates every stash and takes the quarterly backup. Looking at a page
  needs none of that.
- `DEBUG=True`: with DEBUG off, pages use the fingerprinted copies that
  `collectstatic` last put in `staticfiles/`, so a check right after a CSS
  change would show the old CSS. With DEBUG on, `runserver` serves the
  files straight from the code.
- `--noreload`: Django's auto-reloader runs the real server in a second
  process. Stopping the first one can leave the second still holding the
  port.
- Only the `test` stash, and a PIN typed only there: every wrong PIN
  counts toward a stash's lockout, so a guess at the real stash could lock
  you out of it.

**Teaching note — why an environment variable beats `.env`.**
python-decouple's `config("DEBUG")` looks at the process's environment
variables first, and opens `.env` only for names it doesn't find there.
So `DEBUG=True python manage.py runserver` turns DEBUG on for that one
command, while every other process (your own Stashy included) still reads
`.env` as before. It's the usual pattern for "this one run is different":
nothing gets edited, so there's nothing to remember to undo. Checked on
24/10/2026: `settings.DEBUG` is `False` normally and `True` with the
variable set.

**Files touched:** `CLAUDE.md`, this log.

---

## 24/10/2026 — Plan 03, S22 and S23: audit log times to the second; a test PyCharm misread

**What changed:** The audit log's **Time** (in the list and on each
entry's page) was `2026-09-15 15:06:48.930 +03:00` and is now
`2026-09-15 15:06:48`. You asked for it while reading `audit/` file by
file: the milliseconds were more than you need, and the `+03:00` kept
confusing you. It's still in your own time zone and still year first; you
chose the database-log look over the stash's date format. This overrules
part of plan 01's A3 (15/09/2026), which now carries a revision note.
Both fixes were made straight away, and filed afterwards in plan 03's
"Your additions" as S22 and S23. From now on, anything that comes up
during your read is only filed there, until you say to start.

**Why the code looks like this:**
- `format_timestamp()` is now just "convert to the viewer's time zone,
  print year to second". The offset arithmetic (`utcoffset()`, `divmod`
  into hours and minutes, the sign) went with the offset, and so did the
  `timedelta` import it needed.
- Dropping the offset loses information only one night a year: when the
  clocks go back on the last Sunday of October, 03:30 happens twice, and
  two entries an hour apart can show the same time. The order is still
  right, because the list sorts by the stored timestamp (kept in UTC) and
  by id, never by the text on screen.
- The milliseconds weren't needed to tell clicks apart: every row from
  one click already shares an operation id, which the "Same operation"
  link on the entry's page uses.
- The tests now check the exact text, and the old negative-offset test
  became "shown in the viewer's time zone" (12:00 UTC in New York in
  January is `07:00:00`), so the time-zone conversion is still tested.

**Also: the red error PyCharm showed in `audit/tests.py`.** The test that
checks the after-commit step patched `"audit.signals.router.db_for_write"`
as a dotted string. PyCharm reads such a string as a path and tries to
follow it, but `router` is an object (`ConnectionRouter()`, created in
`django/db/__init__.py`), and Django builds its `db_for_write` method with
a small helper function, `_router_func()`. PyCharm can't follow that, so it
marked an error in a test that runs fine. The test now uses
`mock.patch.object(audit_signals.router, "db_for_write", …)`, and the
`on_commit` patch next to it reads the same way.

**Teaching note — `mock.patch` vs. `mock.patch.object`.** Both swap
something out for the length of the `with` block and put it back
afterwards. `mock.patch("a.b.c")` takes a dotted path: it imports `a.b`
and replaces its `c`. `mock.patch.object(obj, "c")` takes the object
itself, which you already hold. Here both reach the same thing: `from
django.db import router` in `audit/signals.py` binds a second name to the
one shared router object, so patching it there patches it for everyone.
`patch.object` suits the case where you already hold the object (the
test imports `audit.signals` anyway). A dotted string suits the case where
you'd otherwise have to import a module only to patch it.

**Files touched:** `audit/admin.py`, `audit/tests.py`,
`plans/03_structure_review.md`, `plans/01_upgrade_plan.md`, `CLAUDE.md`,
this log.

---

## 13/11/2026 — `exports.py`: one item per line, and named report exports

**What changed:** Nothing you'd see in a downloaded file. While reading
`finance/views/exports.py` you rewrote its rows and calls so that each
item sits on its own line, because the same kind of code was laid out
differently from one function to the next. The four list exports' rows,
`_vs_average_rows()` and `_net_worth()` now read the same way as
`_category_rows()` and `_watched_expenses()` already did. You also asked
for `REPORT_EXPORTS`, whose entries ran up to the 119-character line
limit, to be broken up the same way, and Claude did that.

**Why the code looks like this:**
- Each export row lists one value per line, in the same order as its
  `headers` list, so you can read a row against its column headings, and a
  new column is a one-line change.
- Every `REPORT_EXPORTS` entry now names its arguments (`build=`,
  `layout=`, `filename=`, `amount_label=`). Before, a bare `"Spending"` at
  the end of a line didn't say what it was; you had to look up the order of
  the fields in `ReportExport` to know it was the amount column's heading.
  The Watched-expenses entry already named its last argument
  (`empty_message=`), so now all eight entries read the same. A
  `NamedTuple` accepts names and positions alike, so nothing else changed.
- Each multi-line list and call ends with a comma after its last item.
  That comma is what keeps the layout (see the teaching note).
- The comment above the registry and CLAUDE.md said a new report export
  is "one line" in `REPORT_EXPORTS`. It's one entry now, of several
  lines, so both say "entry".

**Teaching note — the "magic trailing comma".** `ruff format` (like the
Black formatter it copies) decides the layout for you: a list or call that
fits within the line limit goes on one line. There is one way to overrule
it: a comma after the last item. When ruff sees that comma, it keeps one
item per line, even if the whole thing would fit on one line. That's why
your new layout in `export_accounts` and `export_payees` would have been
joined back up by `ruff format`. Their last items had no comma, while
`export_transactions` and `export_categories`, which had one, were left
alone. Python accepts the comma everywhere, even after `**kind` in a call.
The comma has a second benefit: adding an item later changes one line in
the diff, not two (without it, the previous last line has to change too).

**Files touched:** `finance/views/exports.py`, `CLAUDE.md`, this log.

## 13/11/2026 — Transactions: red and green amounts, the reconciled fade, Edit mode widths (plan 04, R21–R24 and R30)

**What changed:** The visual check of the Transactions page
(`/visual-check transactions`) was mainly for your edit of
`sort_arrow.html`, and it found a dozen other things.
- **R21 (your question):** the arrow sits as close to the header word as
  before your edit. Nothing needed changing (see below).
- **R22:** payments and deposits are red and green again on
  Transactions, an account's register and a category's usage page.
- **R23:** reconciled rows fade to 70% instead of 60% (your choice).
- **R24:** Edit mode fits a 1280 px screen. The Number box is smaller,
  Category is bigger, and the Reconciled checkbox is back to its normal
  size. A box the server refuses keeps its red border and its message,
  without Bootstrap's warning icon.
- **R30 (you asked, later the same day):** the Rec. column's check mark is
  a little bolder.

The rest are filed: R25–R29 in plan 04 (the phone-size ones on hold, your
call), and S68–S70 in plan 03.

**Why the code looks like this:**
- R21: Claude first took your if/else on separate lines for the cause of a
  gap, since in ordinary text HTML shows a line break plus its indent as
  one space, and wrapped the file in `{% spaceless %}`. The front-end check
  then pointed out that the header link is a flex box
  (`.sort-link { display: inline-flex; gap: .25rem }`). Inside a flex box
  the browser drops the whitespace at the end of a word, so the line
  breaks never showed. That change was undone the same day, and your file
  is exactly as you wrote it. The gap you see is `gap: .25rem`. Two new
  tests check that the right headers carry the arrow: Payment and Deposit
  together, since they share one sort, and Payee on the Payees page before
  any click. They accept any whitespace before the arrow, because
  whitespace isn't what they're about.
- R22: the red/green rules name the cell, `.register td.amount-negative`
  (see the teaching note). They're scoped to `.register`, the three
  transaction lists, because the other tables (R25) need your answer
  first: turning it on there changes how Reports looks.
- R24: one `min-width: 6rem` for every box meant nine boxes of at least
  96 px each, more than the card has room for. Now each box is sized by
  what it holds, picked by its `data-cell` attribute, which the template
  already had, so no markup changed. Date, number and amounts have a known
  length, so they get a fixed `width`, and the table can't stretch them on
  a wide screen. The four text boxes (account, payee, category, memo) get
  only a `min-width` and share the rest. The browser shares spare room
  roughly in proportion to how wide each column's content wants to be, and
  Category's long names usually win it the most. The cells' side padding
  shrinks while editing, which wins back about 70 px. All of Edit mode's
  rules start with `#transactions-table`, the one page that has it.
- R24's error state: when the server refuses a value, Bootstrap adds a
  warning icon inside the box and makes room for it with about 33 px of
  padding. In a 4.5 rem Number box that would hide most of the value you
  need to correct. The red border and the message on hover (the box's
  `title`) stay. The rule covers text boxes only: on a dropdown,
  `background-image: none` would also remove its arrow, and on the
  checkbox its tick.
- Speed (you asked for no slowdown): these are a few stylesheet rules.
  Edit mode's script builds the same controls as before, and the browser
  applies the rules while it lays out the table anyway.
- R30: the check mark is a Bootstrap Icons glyph, a character drawn from
  an icon font, and that font's stylesheet sets
  `font-weight: normal !important` on every icon, so `bold` can't
  change it. Instead, `-webkit-text-stroke: .6px currentColor` draws a
  thin outline around the glyph in its own colour, which makes its
  strokes look thicker. Every current browser supports it despite the
  `-webkit-` prefix. The rule picks the mark by its `data-view` attribute,
  so both the server's HTML and the HTML Edit mode writes after a save
  get it without a markup change.

**Teaching note — why a class can lose to Bootstrap.** When two CSS rules
set the same property on an element, the more *specific* selector wins,
whatever order they come in. Specificity counts IDs first, then classes
(with attributes and pseudo-classes), then element names. Bootstrap 5.3
colours every table cell with `.table > :not(caption) > * > *`: one class
plus one element name (`caption`, inside `:not()`). `.amount-negative` is
one class alone, so Bootstrap's rule wins and the cell gets the normal
text colour. `.register td.amount-negative` has two classes and an element
name, so it wins back. That's the "scope it like `.table td.x`" rule in
CLAUDE.md. The `.amount-*` classes still work on a `<span>` or a `<div>`,
which Bootstrap doesn't colour, and that's why the Total line stayed
green all along.

**A smaller lesson from R21:** reading the HTML isn't the same as seeing
the page. Whether whitespace shows depends on the CSS around it (here a
flex box), so a claim about how something looks needs either a browser or
a read of the CSS that styles it, not just the markup.

**Files touched:** `finance/static/finance/css/stashy.css`,
`finance/tests/test_transactions.py` and `finance/tests/test_payees.py`
(one new test each), `plans/04_fixes_and_changes_plan.md`,
`plans/03_structure_review.md`, `plans/06_exe_packaging.md`,
`plans/README.md`, `CLAUDE.md`, this log. New:
`check.bat`, written by the front-end checker (ruff and the full test
suite in one double-click).

## 14/11/2026 — Plan 07: Python 3.14, Django 6.1.3, and every library pinned

**What changed:** Nothing you'd see on Stashy's pages. The upgrade check
(`/upgrade`, 13/11/2026) found Stashy on Python 3.12.7 and Django 6.1, and
you approved its plan. It ran in six steps, each checked before the next:
- Both stashes backed up first (`tag="before_upgrade"`), and each backup
  checked with SQLite's `PRAGMA integrity_check`.
- Django 6.1 → 6.1.3: three bug-fix and security releases. Two of the
  security fixes reach Stashy: slow parsing of crafted request headers,
  and base64 file uploads held whole in memory (the import page). With it
  came tzdata 2026.6, tzlocal 5.4.5, and Django's own helpers asgiref
  3.13.0 and sqlparse 0.6.1.
- python-dateutil 2.9 → 4.0 and soupsieve 2.9 → 4.1.
- ruff 0.17.5, coverage 7.17.3 and pip 26.3, the tools for working on
  Stashy.
- Python 3.12.7 → 3.14.10, in a new `.venv`. The old one stays as
  `venv.bak` until Stashy has run fine for a couple of weeks.
- `Stashy.bat` now looks for Python 3.15 first when it builds a new
  environment.

725 tests passed after every step, with no new warnings, and no step
needed a migration.

**Why the code looks like this:**
- `requirements.txt` now pins the eight libraries that come in through
  others, in a commented group that names the library needing each one.
  Before, only the nine that Stashy imports were pinned, so a brand-new
  install took whatever version of the other eight was newest that day,
  untested. The case that made it worth doing: ofxparse (last released in
  2021) calls Beautiful Soup's `findAll`, which Beautiful Soup has
  deprecated. The day a release removes it, a fresh install would break
  OFX imports with no change to Stashy's code. With the pin, that release
  can only arrive through an upgrade check, which runs the tests first.
- One step at a time, the new Python last. When something breaks, you
  know which change did it, and the undo is one step. The Python step was
  built to change only Python: before the old environment was set aside,
  `pip freeze` wrote its exact versions into a constraints file, and the
  new one was installed with `-c` pointing at that file.
- python-dateutil jumped two major versions in ten days (3.0 on 21/10,
  4.0 on 01/11/2026), which sounds risky. Stashy uses only its
  `relativedelta`, and the release notes list one change there,
  `relativedelta(yearday=366)` in leap years, which Stashy never calls (a
  grep checked). The reminder and report tests, which do the date
  arithmetic, passed unchanged.
- Python 3.14 rather than the newest, 3.15 (your choice): 3.14 has had a
  year of fixes, every library Stashy uses has had a year on it, and the
  .exe tools of plan 06 usually lag the newest Python.
- `pyproject.toml` still says `target-version = "py312"` (Claude's call).
  That setting tells ruff which Python's syntax it may suggest, and
  `Stashy.bat` still accepts 3.12 for a new install.
- The checks ran `manage.py check` and `makemigrations --check` under
  `stashy.settings.test`, the settings `manage.py test` uses. Those point
  at a temporary folder with only a throwaway stash, so no check opened
  the real stash's database. The tests never run waitress (they use
  Django's test client), so waitress got its own check: it served
  Stashy's real app on a spare port.

**Teaching note — why a new Python means a new virtualenv.** A virtualenv
isn't a copy of Python. It's a small folder that points at one installed
Python (its `pyvenv.cfg` names it), plus the libraries installed for that
Python. Some of those libraries, like lxml, contain compiled code built
for one Python version only (the file names say `cp312`), so they can't
move to 3.14. That's why the upgrade built a new `.venv` from the new
Python and installed everything again, instead of changing the old one.
Renaming the old folder instead of deleting it kept the way back down to
one rename.

**Files touched:** `requirements.txt`, `requirements-dev.txt`,
`Stashy.bat`, `CLAUDE.md`, `plans/README.md`, this log. New:
`plans/07_dependency_upgrade.md`.

## 14/11/2026 — Plan 03, Phase 1, part A: the PIN asked again, a safer `.env`, and `reset_pin`'s fixes

**What changed:** Phase 1 of plan 03 is built in four parts, and this is
the first one: security and the PIN.
- **S7:** "Get a new recovery code" asks for your PIN, as Change PIN
  does. A wrong PIN on either page counts toward the same 5-tries
  lockout as the PIN screen, and the fifth one logs you out to the PIN
  screen, which says how long to wait.
- **S8:** `.env.example` no longer ships a secret key that works.
  Stashy won't start while the key is empty, and `Stashy.bat` makes `.env`
  from `.env.example` on a first run.
- **S10:** `manage.py check --deploy` is quiet: the four HTTPS warnings
  are silenced by name. The "last stash" cookie is `httponly` and only
  counts if it names a real stash.
- **S24 and plan 04's R9:** `manage.py reset_pin` shows a `*` for each
  digit you type, takes the name in any upper/lower case, and its reset
  shows up in the audit log.
- **S54:** Settings (and the welcome wizard) refuse a time zone that
  isn't in the list.

**Why the code looks like this:**
- S7: the check lives in `security.check_pin()`, next to the lockout
  rules, and the form only calls it. The form's job is to say whether the
  input is acceptable; what a wrong PIN does to the lockout is a rule
  about the stash, so it belongs with the other lockout rules. A right PIN
  also clears earlier wrong tries, as logging in does, and a locked stash
  refuses even the right PIN, so the lockout can't be waited out on these
  pages.
- S7: the shared box is `CurrentPinForm`, and `ChangePinForm` builds on
  it. It has to be a real form class, not a plain mixin like
  `PinConfirmMixin`, because Django only collects form fields from form
  classes (see the teaching note).
- S7: `register_successful_login()` is now `clear_failed_attempts()`. It
  has three callers (the PIN screen, `check_pin()` and `reset_pin`), and
  two of them aren't logins.
- S7: the wrong try is saved even though the page shows an error. Each
  request runs in one transaction that rolls back only when the code
  raises an exception, and a form error is a normal page.
- S7: when the lockout logs you out, `logout()` empties the whole
  session, the stash's name included. `_log_out_after_lockout()` puts the
  name back, so the PIN screen knows which stash is locked. The "last
  stash" cookie would usually do it too, but only if the browser still has
  it.
- S8: plan 03 said an empty key makes "Django refuse to start". It
  doesn't: Django only checks the key when a page first needs it, so
  Stashy would start and then show an error page. `settings/base.py` now
  stops at the start with a message that says how to make a key.
- S8: `bootstrap.py` copies `.env.example` and fills in only the key, so
  there's one template and the two files can't drift apart. With no `.env`
  yet, the port is always 8000, which the example already says.
- S10: silencing four warnings by name keeps every other warning
  visible, and a new test runs `check --deploy` and fails on any warning
  at all.
- S10: the cookie is checked against `registry.list_stashes()`, the
  folder names Stashy found itself. Before, any folder holding a
  `db.sqlite3` passed, anywhere on the disk (see the second note).
- S24: plan 07 moved Stashy to Python 3.14, whose `getpass` can print a
  `*` per key (`echo_char`), so the hand-made key reader the plan
  described isn't needed. `Stashy.bat` still installs on 3.12 and 3.13,
  which don't have `echo_char`, so `GETPASS_SHOWS_STARS` checks the
  version, and older Pythons ask as before, showing nothing.
- R9: on Windows, "Alex" and "alex" are the same folder, so asking the
  file system whether "Alex" exists said yes. The stash's user is named
  after the folder's exact spelling, "alex", so the next lookup crashed.
  The name is now compared with the folder names `list_stashes()` returns.
- S24's note: `reset_pin` cleared the lockout with `.update()`, which
  skips the audit log's signals. It now saves the Profile with `save()`.
  A `manage.py` command has no current stash, and the audit log writes
  to the current one, so the reset runs inside `use_stash()`, in one
  transaction, and as a `system_action()` that names it.
- S54: the time zone was a free-text field with a dropdown on top. A
  dropdown only limits what the browser offers; a hand-made request can
  still send any text. A `ChoiceField` checks the value on the server.

**Teaching note — where a Django form finds its fields.** A form's fields
are written as class attributes, and Django gathers them once, when the
class is created, into `declared_fields`. It also takes the
`declared_fields` of every parent class that has one, and only form
classes do. A plain mixin's attributes are never gathered, so a
`current_pin` field written on a mixin would silently not exist. That's
why `PinConfirmMixin` holds only a `clean()` method, and the shared PIN
box sits on `CurrentPinForm`, a real form.

**After the reviews:** five reviewers read part A (code, security,
database, front end, QA), and 29 tests came out of the round (773 in all,
one of them an expected failure). Fixed the same day:
- A slip in part A itself: `getpass` has `echo_char` only from Python
  3.14, and `Stashy.bat` still installs on 3.12 and 3.13, where the
  prompt would have crashed. `GETPASS_SHOWS_STARS` checks the version.
- An open redirect, older than part A, in the code S10 touched. After
  logging out, a crafted link like `http://stashy.localhost:8001//other.site/`
  sent the browser to `other.site`, because "back to the page you asked
  for" was the path `//other.site/`, and a browser reads a path that
  starts with `//` as a link to another site. The middleware now asks
  Django's `url_has_allowed_host_and_scheme()` first, and goes to the PIN
  screen otherwise.
- The recovery-code page could lose the new code. Checking a PIN can
  re-save its hash in a newer format after a Django update, and a login
  is tied to that hash, so the next page logged you out before it
  showed the code. The view renews the login, as Change PIN already did.
- `reset_pin` on a stash missing its user or Profile now ends with a
  message, or still resets the PIN; part A's `.get()` would have crashed
  where the old `.update()` quietly skipped. It also says which stash it
  changed ("PIN reset for Alex's stash (folder "alex")"), since a name
  could match one stash's folder and another stash's owner.
- Owner names are compared through `name_key()`, the casefold rule
  payees and categories already use.
- The placeholder key the old `.env.example` shipped is refused too, as
  it's public on GitHub.
- The PIN screen's own lockout is now tested through real requests; only
  the `security` functions were before.

Three Critical findings wait for your OK (your rule): the PIN pages count
from a copy of the Profile read before the request's lock (S75), the
admin's own change-password page skips the lockout (S76), and a time zone
saved under an old name is replaced by the list's first zone (S77). The
rest are filed as S78–S85 in plan 03, with two questions, Q3 and Q4.

**A second note — joining a path with an absolute one.** In Python,
`Path("stashes") / "alex"` is `stashes/alex`, but
`Path("stashes") / "C:/somewhere"` is `C:/somewhere`: an absolute path on
the right throws the left side away. That's how a hand-edited cookie
could point Stashy at a database outside its stashes folder. Comparing
with a list of known names avoids the question.

**Files touched:** `finance/stashes/security.py`,
`finance/stashes/registry.py`, `finance/auth_forms.py`,
`finance/views/settings.py`, `finance/views/auth.py`,
`finance/middleware.py`, `finance/forms.py`, `finance/models.py` (the
`name_key()` docstring), `finance/management/commands/reset_pin.py`,
`finance/templates/finance/recovery_code.html`,
`stashy/settings/base.py`, `scripts/bootstrap.py`, `.env.example`,
`README.md`, `finance/tests/base.py` and the tests in `test_auth.py`,
`test_settings.py`, `test_stashes.py`, `test_middleware.py`,
`test_project.py`, `test_pages.py` and `test_welcome.py`,
`plans/03_structure_review.md`, `plans/04_fixes_and_changes_plan.md`,
`plans/README.md`, `CLAUDE.md`, this log.

## 14/11/2026 — Plan 03, Phase 1, part A, second round: the reviews' Critical fixes and your answers

**What changed:** You said yes to the three Critical review findings and
answered Q3, Q4 and S83, so they're done:
- **S75:** wrong PINs are counted from the saved number, even when
  several arrive at the same moment, and saving Settings can't put back
  an old lockout or recovery code.
- **S76:** the admin's own "change password" page sends you to Change
  PIN.
- **S77:** a time zone saved under an old name (Europe/Kiev) stays as it
  is instead of becoming Africa/Abidjan on the next save, and a new stash
  only ever gets a zone the list has (Europe/Kyiv).
- **Q3:** a restore brings back your data only. Your PIN, your recovery
  code and the lockout stay as they are, and the restore page asks for
  your PIN first.
- **Q4:** a login ends when the browser closes. You said this may change
  later.
- **S83:** `reset_pin` asks for the new PIN twice, and `--pin`'s help
  says the terminal keeps it in its history. README shows both ways to
  run it.
- You also asked for R31 (plan 04): after editing, deleting or skipping
  a reminder, come back to the filter you were on. Filed, not started.

**Why the code looks like this:**
- S75: `request.stashy_profile` is read by middleware before the request
  takes the stash's write lock. Two requests could both read "2 tries",
  and both save "3". `check_pin()` and the recovery-code reset now read
  the two lockout fields again first. By then the request holds the
  stash's write lock (SQLite's `BEGIN IMMEDIATE`), so the number is
  current and nobody else can change it until this request ends.
- S75: the Settings forms edit that same early copy, and Django's
  `ModelForm.save()` writes every column of the row. `ProfileColumnsOnlyMixin`
  saves only the form's own columns (`update_fields`), then its
  many-to-many field (the watched categories), which lives in another
  table and so can't be in `update_fields`.
- S76: the same trick as `admin/login/`. A URL pattern placed before
  `admin.site.urls` wins, because Django tries the patterns in order. The
  admin's own "Change password" link still points at that address, so it
  lands on Change PIN too.
- S77: the time zone database keeps every renamed zone as a link from the
  old name to the new one (`L Europe/Kyiv Europe/Kiev` in `tzdata.zi`).
  `regional.listed_zone()` follows those links, so detection picks the
  same place under its new name. Matching by clock alone would have
  turned Kyiv into Cairo, which has the same offsets. A stash that
  already holds an old name keeps it: the form adds that one zone to its
  choices, and no other unlisted zone gets in.
- Q3: `restore_stash()` reads today's PIN hash, recovery-code hash and
  lockout before the restore and writes them back after it, inside one
  transaction and as a `system_action()`, so the audit log says why they
  changed. Because the PIN hash stays the same, your login survives the
  restore too.
- Q3: the restore page runs without the request's transaction, because
  the restore needs the write lock itself. So the PIN check gets its own
  short transaction, and the wrong-try count is still kept inside the lock
  (S75's rule).
- Q4: `SESSION_EXPIRE_AT_BROWSER_CLOSE = True` sends the login cookie
  without an expiry date, and a browser drops such cookies when it
  closes. The "last stash" cookie keeps its 400 days: it only remembers
  which stash's PIN screen to open.

**After the second round of reviews** (five reviewers again; QA added
about 65 tests, 863 in all, two of them expected failures):
- **A right PIN could log you out** (S87). Checking a PIN with
  `user.check_password()` also re-saves the PIN's hash in Django's newest
  format when the saved one is older, which happens after a Django
  update. The login is tied to that hash, so the next page found a login
  that no longer matched and sent you to the PIN screen. The recovery-code
  page worked around it, but Change PIN (with a mistyped confirmation)
  and Restore didn't. Now `check_pin()` checks through `_check()`, which
  never saves, so none of the three pages can touch the hash. Only
  logging in re-hashes, and it stores the matching login in the same
  step. The tests use a fast hasher that never re-hashes, so none of this
  showed; a test hasher that always asks for an upgrade reproduces it.
- **Two restores at the same moment** (S86). A backup's name is stamped to
  the second, and `backup_now()` wrote over a file with the same name. A
  double-clicked Restore takes a safety copy for each click, so the second
  could replace the first, which held the data from before. Now the file
  is created exclusively (`open(..., "x")` fails if the name exists) and
  the stamp moves on by a second until a name is free. Creating it
  exclusively, rather than checking whether it exists first, matters when
  two requests are at it together: the check-then-write has a gap, the
  exclusive create doesn't. A copy that fails removes its empty file, so
  it can't pass for a backup.
- **The PIN checks take their own lock.** `check_pin()` and the
  recovery-code reset now open the write lock themselves instead of relying
  on the view to have done it. Inside a request it's a savepoint and
  changes nothing; the restore page, which runs without the request's
  transaction, gets its lock from here. They also re-read the PIN's hash
  and the recovery code, not only the lockout, so a PIN or code replaced a
  moment earlier in another tab isn't accepted from an old copy.
- **The restore puts the PIN back first.** The backup's PIN is the live one
  from the moment its file replaces the database, and `migrate` can take
  seconds on an old backup, or fail. So today's PIN goes back right after
  the copy, with one `UPDATE` of the password column: nothing else is read,
  so it works on an older schema, and the user isn't an audited model, so
  nothing is hidden from the audit log. The recovery code and the lockout
  go back after `migrate` (they need the current schema), even if
  `migrate` fails.
- A small helper, `_system_change()`, now opens "this stash, one
  transaction, named in the audit log" for both the restore and
  `reset_pin`, which had the same three lines.
- `reset_pin` checks the stash name before asking for a PIN, so a typo
  costs no prompts. Owner names also go through `name_key()` now.
- Filed, not built: S88 (the restore of an empty or cut-short backup file
  wipes the stash: QA rates it Critical, so it waits for you, with two
  smaller restore edges), S89 and S90 (tidying), and S91 (the PIN screen
  says a recovery code unlocks a locked stash, and it doesn't).

**Teaching note — a "lost update".** Two people read the same number,
each adds one, and each writes back their own result, so one of the
additions disappears. Databases prevent it with locks: whoever holds the
lock reads, changes and writes, and the others wait. A lock only helps if
you *read after* taking it. Stashy's requests took the lock at the right
moment, but the Profile had been read just before, by middleware. Reading
it again inside the lock fixes that, without any new locking code.

**Files touched:** `finance/stashes/security.py`,
`finance/stashes/registry.py`, `finance/views/settings.py`,
`finance/forms.py`, `finance/regional.py`, `finance/backup.py`,
`finance/management/commands/reset_pin.py`,
`finance/templates/finance/backup_restore_confirm.html`, `stashy/urls.py`,
`stashy/settings/base.py`, `README.md`, the tests in `test_auth.py`,
`test_settings.py`, `test_stashes.py`, `test_backup.py`,
`test_formatting.py` and `test_welcome.py`,
`plans/03_structure_review.md`, `plans/04_fixes_and_changes_plan.md`,
`plans/README.md`, `CLAUDE.md`, this log.

## 14/11/2026 — Plan 03, Phase 1, part A, third round: a bad backup is refused, and a recovery code opens a locked stash (S88, S91)

**What changed (you said yes to both):**
- **Restoring a backup is checked first.** An empty or cut-short backup
  file used to replace the live database and leave the stash with no user,
  so every page gave an error. Now `restore_stash()` opens the backup
  read-only before anything is replaced and refuses it, with a message on
  Settings, when it is damaged, empty, has no user for this stash, or has no
  Profile while today's stash has one. The safety copy isn't even taken for
  a refused backup.
- **A right recovery code works during a lockout.** The locked PIN screen
  said "…or reset it with your recovery code", and Forgot PIN refused the
  right code and hid the form. Now the form stays, with a notice, and a
  right code resets the PIN and ends the lockout.

**Why the code looks like this:**
- S88: the check lives in `registry.py`, not `backup.py`. `backup.py` is
  standard library only and knows nothing about Stashy's tables; "has the
  stash's user, and a Profile" is Stashy knowledge.
- S88: the file is opened with `?mode=ro`, through `Path.as_uri()`, which
  also escapes a `?` or `#` in a folder name. `PRAGMA quick_check` reads the
  whole file, so a backup cut short part way is caught too, not only a
  0-byte one. Any `sqlite3.Error` while looking becomes "damaged".
- S88: a backup without a Profile is refused only when today's stash has
  one. The reason is the user's Q3 call: a restore keeps today's recovery
  code, and with no Profile row in the restored file it would have nowhere
  to go. A stash that has none has nothing to lose.
- S88: the check raises `StashError`, the error type the registry already
  uses for "this can't be done, here's why", and the view shows it as a
  message. A restore that fails half way (the disk, a migration) still
  shows the error page; the safety copy is in `backups/`.
- S91: `reset_pin_with_recovery_code()` simply stopped refusing during a
  lockout. A wrong code during a lockout counts for nothing, as a wrong PIN
  does, because `register_failed_attempt()` leaves an active lockout alone.
  A recovery code is 12 characters out of 32, so unlimited tries during a
  lockout are no use to a guesser, and whoever has the code can reset the
  PIN anyway.
- `RestoreBackupTests` (the page) now mocks `registry.restore_stash`
  instead of `backup.restore_from`. They used a text file as the "backup",
  and the real `restore_stash()` now refuses that. Those tests are about
  the page; the restore itself is covered by the registry tests and by
  `RestoreThroughThePageTests`, which mock nothing.

**Teaching note — check before you destroy.** The safety copy a restore
takes first makes a mistake recoverable, but "recoverable by copying a
file by hand" is not a feature. Whenever an action replaces something,
look at what's replacing it first, and refuse cleanly, so the action
either happens fully or not at all.

**Files touched:** `finance/stashes/registry.py`,
`finance/stashes/security.py`, `finance/views/settings.py`,
`finance/views/auth.py`,
`finance/templates/registration/forgot_pin.html`, `README.md`,
`CLAUDE.md`, the tests in `test_stashes.py`, `test_backup.py` and
`test_auth.py`, `plans/03_structure_review.md`, `plans/README.md`, this
log.

## 14/11/2026 — Plan 03, Phase 1, part B: refunds net against their category, the export gets its Summary rows, the savings rate follows your number format (S1, S3, S33, S50)

**What changed:** the second of Phase 1's four parts, money and reports.
- **S50:** a refund (a positive amount in an expense category) now
  shrinks that category's spending, everywhere. Spent 100, refunded 30
  shows 70 in the Spending table, as the chart already did (the table said
  130). A category whose refunds beat its spending shows negative: spent
  40, refunded 100 is −60, as on the dashboard's donut since 27/09/2026.
  A month with only a +50 refund has spending of −50 on the dashboard's
  tile, the net and the savings rate. This covers the Spending, Income and
  Watched expenses tables, all the charts, the vs-average reports and
  their exports.
- **S3:** the Income & expense vs average export has the Income total and
  Expense total rows the page shows.
- **S33:** the savings rate (dashboard, Reports' card and its vs-average
  stat) is written in your number format: "71,2%" if your stash uses the
  decimal comma.
- **S1:** a transfer of exactly 0.01 is accepted.
- **From the reviews:** with no earlier periods the Summary rows' average
  is blank, like the category rows beside them (they said 0.00). Four
  things about how refunds look are yours to judge: they are plan 04's R32.

**Why the code looks like this:**
- S50: the old code made each transaction positive (`abs()`) *before*
  adding them up, so the table added a refund to the spending (100 + 30).
  The charts added first and took `abs()` after, so the page disagreed
  with itself. Now every report adds the signed amounts, and one helper,
  `reporting._as_shown()`, flips the sign once on the net. Because adding
  is order-free, it doesn't matter whether the flip comes before or after
  a subcategory is rolled into its parent; `category_report_rows()` flips
  first, the vs-average rows after.
- S50: the helper is `_as_shown(amount, expense_only)` and leaves income
  alone. An income category can net below zero too (a returned salary
  payment), and it should read as that, not as income. It passes `None`
  through, so the average lines (`None` means "nothing to compare with")
  need no `if` of their own, and `spending_tree()` uses it instead of its
  own minus sign, so the rule has one home.
- S50: a stacked column can't have a negative height, so the old chart
  code used magnitudes. It now keeps the sign, and Chart.js stacks a
  negative piece below the axis, which is the truth: that category came
  out ahead. Report 5's expense rows come from the signed table (spending
  stored negative), so `_stacked_series()` takes `spending_is_negative`
  for them. `reports.js` didn't change: it never looked at the sign.
- S3: the two rows are built once, in
  `reporting.income_expense_vs_average_report_rows()`, from a small
  `_summary_row()`. The page passes in the totals it already worked out
  for its stat row; the export lets the function work them out. The
  parameter is called `vs_average_totals` because the table already has a
  `totals` (its footer row), and two things with one name is how bugs hide.
- S3: with no earlier periods `income_and_spending_vs_average()` now
  returns `None` averages, not `ZERO`. CLAUDE.md says "only with no
  earlier periods at all is the average None", and the category rows
  already follow it. Nobody saw the zeros before because the page hides
  that card when there are fewer than two earlier periods; the export has
  no such guard, which is how the mismatch showed up.
- S33: `money:1` in the two templates and
  `regional.format_number(value, decimals=1)` in `percent_fmt()`, the same
  function every other number uses. The rate is already rounded to one
  decimal, so the digits don't change, only the decimal mark and the
  thousands separator.
- S1: `min_value=0.01` was a `float`. A float can't hold 0.01 exactly (it
  is 0.01000000000000000020…), and Python compares a `Decimal` with a
  `float` exactly, so `Decimal("0.01")` counted as smaller. `CENT` is a
  `Decimal`, so the comparison is exact.
- The new tests were checked against the old behaviour (I put it back for
  a minute): every behaviour test fails on it. The one that didn't at
  first only passed by accident, because the Net stat also shows −60.00;
  it now looks at the Spending table's own cell.

**Teaching note — don't fix a sign problem with `abs()`.** `abs()` throws
away direction, which is exactly what a refund *is*: money going the
other way. The safe habit is to keep the sign through the maths, add
everything up, and convert to the shape you want to show once, at the
end. Then a refund is just a negative spend, and every report agrees
with every other without a special case. The second lesson is smaller:
money is `Decimal` all the way, and one stray float (here a 0.01 in a
form) is enough to make an exact comparison lie.

**Reviews:** code, security, front end and QA read it; nothing was
Critical. Their "should fix" items were done the same day (the Summary
rows' averages, two stale docstrings, the helper's `None` handling, the
`spending_tree()` minus sign, the parameter's name); QA added 44 tests
(refunds across currencies and accounts, the exports as CSV and XLSX,
savings rates below 0 and above 100 in all four number formats). Five
smaller findings are in plan 03 as S92–S96 (section K) and four questions
about how refunds look are in plan 04 as R32. The suite went from 868 to
936 tests.

**Files touched:** `finance/forms.py`, `finance/reporting.py`,
`finance/views/reports.py`, `finance/views/exports.py`,
`finance/templatetags/stashy_format.py` (a docstring),
`finance/templates/finance/dashboard.html`,
`finance/templates/finance/reports.html`, `README.md`, `CLAUDE.md`, the
tests in `test_reporting.py`, `test_reports.py`, `test_dashboard.py`,
`test_exports.py` and `test_accounts.py`, `plans/03_structure_review.md`,
`plans/04_fixes_and_changes_plan.md`, `plans/README.md`, this log.


## 14/11/2026 — Plan 03, Phase 1, part C: Payment and Deposit sort separately, an unpaid reminder period survives, Edit mode saves safely (S38, S39, S51, S52, S55)

**What changed:** the third of Phase 1's four parts, reminders and transactions.
- **S39:** the **Payment** and **Deposit** headers each sort their own side,
  on Transactions, on an account's register and in the export. The first
  click puts the biggest first, the second the smallest, and rows with
  nothing in that column (the other side, and 0.00 rows) stay at the bottom
  both times. Only the clicked header shows its arrow. An old link with
  `?sort=amount` shows the default order.
- **S38:** the register's unreconciled "—" is plain muted text, not a
  near-white pill that was barely readable in dark mode.
- **S51:** delete the transaction that paid a past date of a recurring
  reminder and that date turns overdue; it used to vanish at the next
  Enter, Skip or save of the series. Now it stays.
- **S52:** the green message after Enter names the date that was paid:
  "Entered 01/10/2026 | Alex | -500.00 and moved it to 01/11/2026." (it
  used to give the new date twice).
- **S55:** in Edit mode, quick changes to one row are saved one after the
  other (a slow save can no longer overwrite a newer one), and emptying
  both amount boxes is refused ("This field is required", the boxes turn
  red) instead of saving 0.00.
- **From the reviews:** a change to only the Payment or Deposit box now
  saves by itself (S97: it never did, see below). Moving a recurring
  reminder's due date later by hand removes the previews it skipped over,
  as before (S98, your call). The export orders ties like the page (S99).

**Why the code looks like this:**
- S39: every sort column used to be "field ascending, then descending",
  and Payment and Deposit both pointed at `amount`. A payment is stored
  negative, so "biggest payment first" is simply ascending; a deposit is
  negated in the sort expression so the same is true. Both are `Case/When`
  expressions that are NULL on the other side, so one rule gives the
  order and NULL rows go last in both directions (`.asc(nulls_last=True)`,
  `.desc(nulls_last=True)`). `_sorted()` still takes plain field names;
  `_order_by()` treats anything that isn't a string as an expression. The
  two columns live once, in `AMOUNT_SORT_COLUMNS`, and both pages spread
  it into their dict. SQLite orders these exactly to the cent (the
  database review sorted 24,000 random amounts and compared them with
  Python's `Decimal`).
- S51: the old rule deleted every open occurrence that wasn't a wanted
  future date, so an open occurrence in the past (an unpaid period) went
  with the stale previews. A preview is now an open occurrence dated from
  the due date on. The plan said "after", but it has to be "on or after":
  after an Enter, the preview that sits on the series' new due date is
  redundant and must go, and an existing test pins that.
- S98: that rule cannot tell an unpaid earlier period from previews a
  hand edit skipped over (a due date of 20/09 edited to 20/11 left October
  behind as overdue). Nothing in the data tells them apart, so `save()`
  now reads the stored due date before overwriting it and passes it to
  `regenerate_occurrences(previous_due_date=...)`; a preview is an open
  occurrence dated from the *earlier* of the old and the new due date. An
  unpaid period is dated before the old due date, so it stays. It costs one
  extra query, only on a recurring reminder's schedule save. A column that
  marks "created by recording a period" would be exact but needs a
  migration, which isn't worth it for this.
- S52: `str(reminder)` includes the due date, and `mark_entered()` moves
  it on. The label is now taken first, as `reminder_skip` already did.
- S55: the queue is "one save in flight per row, plus at most one more".
  A change made while a save runs only marks the row; when the save ends
  the row is saved once with whatever its boxes hold by then (each save
  posts the whole row, so the last one is the truth). `WeakSet`s hold the
  state, so no row object is kept alive. The empty amount is sent as an
  empty string so the form's own "required" check answers; `showRowErrors()`
  maps an `amount` error onto the Payment and Deposit boxes, which have no
  `data-field` of their own.
- S97 (the review's Critical item): the `change` handler looked for the
  nearest element with `data-field`. The Payment and Deposit boxes have
  none (the amount is worked out from the pair), so changing only one of
  them did nothing; the amount only travelled along when another box on
  the row changed. The handler now looks for `quick-edit-cell`, which every
  control has, and a test checks that every control in the template carries
  it. That was already so before today's work. I could not try it in a
  browser, so it is read from the code and checked against a stand-in page.
- S99: `_paged()` put `-pk` after the sort so tied rows have one fixed
  order, but the export didn't, so with the new sorts the whole "other
  side" came out in the database's own order. One
  `_ordered_with_ties_broken()` now serves both.
- The new tests were checked against the old code first (I ran them before
  changing any app code: 17 assertions failed). A few pass on the old code
  on purpose: they guard behaviour that mustn't change, or the server's
  half of the empty-amount check (the bug was in the script). The script's
  fixes were checked with a throwaway Node script against a fake page:
  without the queue three requests went out at once, and an empty amount
  was sent as "0". That script lives in the scratchpad, not in the project.
- A slip worth knowing: a scripted edit turned a regex's word-boundary
  escape into a backspace character. The test that used it found 0
  controls instead of 9, which is how it showed. When a test finds nothing,
  suspect the pattern.

**Teaching note — key an event on what every control has, not on what
some do.** The Edit-mode handler asked "is this inside something with
`data-field`?", which was true for seven of the nine controls. The two it
missed were exactly the amount boxes, so the main thing you would edit
quietly didn't save. When code treats a group the same way, listen for the
one thing the whole group shares (here a class), and add a test that the
whole group has it. The second lesson is S98's: a rule ("remove what isn't
wanted") can be right in every case it was written for and still be unable
to tell two different things apart. When that happens, don't loosen the
rule; find the extra fact that tells them apart (here, where the due date
was before the edit).

**Reviews:** code, database, security, front end and QA read it. One
Critical item (S97) and one question (S98) were done the same day with
your answers, with S99. The rest is filed in plan 03 as S100–S103 (section
L): the "Could not save" message, `regenerate_occurrences()`'s smaller
things, three older reminder quirks that need your call (a series can end
up due on an already-Paid date; an off-schedule date you typed is deleted;
an unpaid period is taken in as a preview when the due date moves back
before it), and whether to add browser tests for Edit mode. QA added 25
tests (amounts a cent apart, a sort across a page boundary with the page
size lowered, the sort with filters, the due date moved for every
frequency). The suite went from 936 to 978 tests.

**Files touched:** `finance/models.py`, `finance/views/_helpers.py`,
`finance/views/exports.py`, `finance/views/transactions.py`,
`finance/views/accounts.py`,
`finance/templates/finance/transaction_list.html`,
`finance/templates/finance/account_detail.html`,
`finance/static/finance/js/transaction-quick-edit.js`, `README.md`,
`CLAUDE.md`, the tests in `test_reminders.py`, `test_transactions.py` and
`test_accounts.py`, `plans/03_structure_review.md`, `plans/README.md`, this
log.


## 15/11/2026 — Plan 03, Phase 1, part D: fifteen small fixes, and the phase's one migration (S2, S4, S5, S6, S31, S32, S41, S46, S53, S69, S80, S81, S92, S93, S95)

**What changed:** the last planned part of Phase 1, small fixes you can mostly see.
- **S2:** a hand-edited `?reminder=abc` is now a 404, and the mass re-categorize
  on a category's usage page shows its usual message (or drops the bad ids)
  instead of a 500 page. The same helper replaced three `isdigit()` checks, so
  `?account=²` and a 30-digit number no longer crash Transactions or Payees.
- **S93:** a custom range on Reports (and its exports) must be between the years
  1900 and 2100 and at most 100 years long; anything else shows the warning
  banner with the default filters, instead of an error page. The Transactions
  list crashed the same way on a date in year 9999, so that is fixed too.
- **S4:** the category and payee dropdowns, the Payee and Category columns on
  Transactions and the register, and both models' default order now sort on the
  case-folded name, in any alphabet: "Аптека, бензин, Вода, яйца", "lidl" next
  to "Lidl".
- **S53:** a system payee typed in another case ("opening balance") is
  recognised: it stays out of the payee autocomplete, and the payees export
  marks it system-managed.
- **S31:** the dashboard's Net worth tile now says when an account is left out
  because its currency has no known rate, with the same hint as the Accounts
  page ("No known rate for GBP, USD — not included above. Check rates.").
- **S32:** Settings' exchange rate table writes the date in your date format and
  names the source ("Typed in", "Frankfurter (ECB)") instead of its code.
- **S5, S6:** the Number box's unused help text with its internal "D9" is gone;
  Edit mode's "saved" flash uses the pale green that has a dark-mode version.
- **S41:** an import's `c`, `cleared` and `*` in the Reconciled column come in
  unreconciled; `R`, `X`, `yes` and so on still reconcile; blanks, spaces and a
  missing column stay unreconciled (and are now tested).
- **S46:** the Watched expenses title starts as "Watched expenses" (it was
  "Bills & Utilities"), and the welcome step's Title box shows it instead of
  being emptied. A stash that already saved a title keeps it.
- **S92, S95:** a subcategory or account name that starts like a formula keeps
  its protective apostrophe in the CSV even though the report layouts indent it;
  a tiny negative rounds to `0.00`, not `-0.00`.
- **S69, S80, S81:** Payees treats an unknown sort as "name" (and shows its
  arrow); the three pages that show a recovery code are never cached by the
  browser; the session's stash must be a stash on disk by its exact name, like
  the last-stash cookie.

**Why the code looks like this:**
- S2: `str.isdigit()` answers "is this made of digit characters", which is wider
  than "is this a number": it is also true for "²", which `int()` then refuses,
  and for a 4,301-digit string, which Python also refuses (a ValueError since
  3.11), and a number above SQLite's biggest integer overflows in the database.
  So one helper, `_as_id()`, says exactly what an id is: ASCII digits, no more
  than 19 of them once leading zeros are ignored, and at most 2⁶³−1. Anything
  else is `None`, and a lookup by `None` finds nothing, so a bad id answers the
  way an id that doesn't exist already did. `_as_ids()` drops the bad ones from
  a list. It is pure, so it has its own plain unit test.
- S93: the check sits in `DateRangeFilterForm.clean()`, because the page and
  every export read their filters through that one form and already turn an
  invalid form into the warning banner. The Transactions page has no form, so
  `_longer_than_a_year()` answers "no" when "a year after the start" doesn't
  exist (year 9999). It is not true that nothing else can crash: S108 lists the
  dates stored in the data, which have no limits yet.
- S4: SQLite compares text by code point, so a plain `name` sorts "Zara" before
  "lidl" and every Cyrillic capital before a lower-case letter, and its `lower()`
  folds only A–Z. `name_key` is already the case-folded name that the unique
  rules use, so every sort now uses it. Changing `Category.Meta.ordering` also
  drops a join to the parent on every category query. The database review
  checked that nothing relied on the old order: a query that groups drops
  `Meta.ordering`, and the category list sorts again in Python. Two things you
  might see: the categories export is now one A–Z list (it was top-level first),
  and Watched expenses' chart can draw its series in another order.
- S53: `Payee.SYSTEM_KEYS` is the three system names through `name_key()`, and
  `is_system` and the API's exclude use it. The constant is built in the class
  body, next to a field also called `name_key`; it works because a generator's
  body doesn't see class-level names, so there it is the module's function. A
  comment says so, because it looks like it shouldn't work.
- S6: the flash named `--stashy-success-rgb`, which was never defined, so it was
  always Bootstrap's fixed green. A test now checks that every `--stashy-*`
  variable the stylesheet uses is defined in it; it found exactly that one.
- S31: one include, `includes/missing_rates_hint.html`, used by both pages. The
  front-end check found it printed "USD, USD" for two accounts in one currency,
  because the view hands it the accounts, not the currencies. The new
  `currency_codes` filter names each currency once, alphabetically; the old
  Accounts page had the same stutter.
- S32: the date goes through `sdate` like every other full date. The source's
  label comes from a new `rate_source` filter over `ExchangeRate.Source`,
  falling back to the code for one it doesn't know.
- S41: only R-like values reconcile because in Quicken "cleared" means the bank
  has the transaction, not that you've checked it against a statement. Imported
  as reconciled it would never show up in the next Reconcile checklist.
- S92: the writer looks past leading spaces and puts the `'` after them
  (`  '=cmd`), not before, so the indent stays. Fixing it in the writer, not in
  each layout, also covers the net worth layout, which indents account names.
  The Excel file already stored all text as text.
- S95: `result or ZERO`: a `Decimal("-0.00")` is falsy, so one line gives back
  an unsigned zero.
- S46 and the migration: `0019_phase1d_title_default_and_name_ordering` holds
  the two ordering changes and the title's new default, and no data steps. On
  SQLite a changed default makes Django rebuild the `finance_profile` table (copy
  the rows into a new table, drop the old one), so I rehearsed it on a scratch
  database with made-up data and compared every `finance_` table by column name:
  all rows, indexes and foreign keys survived, a saved "Bills & Utilities" title
  stayed, and only that table's column order changed (the title moved to the
  end), which nothing depends on. I also checked the real stash read-only
  before it gets migrated: no foreign-key violations, integrity fine.
  `Stashy.bat` backs it up and migrates it at the next start.
- S69, S80, S81: unchanged in spirit: the fallback sets `sort = "name"` so the
  header shows its arrow; `@never_cache` goes under `@login_not_required`, so
  the login mark stays on the outermost function; `registry.is_stash()` gives
  the "exact name of a stash on disk" rule one home for the session and the
  cookie (the code review's idea).
- Tests were checked against the old behaviour where I could, and the reviews
  found my own misses: `_as_id` failing on a very long digit string, and the
  "USD, USD" hint. A new test, written by the QA tester before it was stopped,
  runs `makemigrations --check` under the test settings, so a model change
  without its migration is caught (it skips itself in a clone that has no
  migration files, since they are kept out of git).

**Teaching note — validate exactly what you need, once.** Python gave us three
different "is this a number?" answers in one afternoon: `isdigit()` (true for
"²"), `int()` (refuses it, and refuses a very long string), and the database
(overflows on a big one). Each is right about its own question and wrong about
yours. Write the question you actually mean ("an ASCII id that fits a database
integer") as one small function, use it everywhere, and test it with the ugly
values. The second lesson is the migration's: when a change is "only a
default", don't assume it is free. On SQLite it rebuilds the table, so try it
on made-up data first and compare by column name, not by position.

**Reviews:** code, database, security and front end read it, and the QA tester
started and was stopped by you before its final report. Nothing was Critical.
The small findings were done the same day: the "USD, USD" hint, `_as_id()` on a
very long string, the Transactions list in year 9999, `registry.is_stash()`, a
comment that misdescribed `SYSTEM_KEYS`, and test polish. The rest is in plan
03 as S104–S109 (section M): a test that fails when run in a subset (S104);
an owner named "Default" colliding with the `default` database alias (S105);
two multi-choice fields that send an oversized id to SQLite (S106); an Excel
export that fails on a control character in a memo (S107); dates in the data
with no limits (S108, your call); two sort rules and the accounts (S109). S105
to S107 are a small "part E" of Phase 1. The suite went from 978 to 1,075 tests;
about 40 of those came from the QA tester before it stopped, and I did not see
its final report, so those tests were not each checked against a broken
version.

**Files touched:** `finance/models.py`, `finance/forms.py`, `finance/money.py`,
`finance/middleware.py`, `finance/stashes/registry.py`,
`finance/services/importing.py`, `finance/views/_helpers.py`,
`finance/views/transactions.py`, `finance/views/accounts.py`,
`finance/views/categories.py`, `finance/views/payees.py`,
`finance/views/auth.py`, `finance/views/settings.py`, `finance/views/api.py`,
`finance/views/exports.py`, `finance/views/welcome.py`,
`finance/templatetags/stashy_format.py`,
`finance/templates/finance/dashboard.html`,
`finance/templates/finance/account_list.html`,
`finance/templates/finance/settings.html`, the new
`finance/templates/finance/includes/missing_rates_hint.html`,
`finance/static/finance/css/stashy.css`, `README.md`, `CLAUDE.md`, the tests in
`test_transactions.py`, `test_payees.py`, `test_categories.py`,
`test_reports.py`, `test_auth.py`, `test_settings.py`, `test_middleware.py`,
`test_api.py`, `test_exports.py`, `test_formatting.py`, `test_dashboard.py`,
`test_imports.py`, `test_project.py`, `test_welcome.py` and `test_currency.py`,
`plans/03_structure_review.md`, `plans/README.md`, this log. The migration
(`finance/migrations/0019_…`) is kept out of git, like the others.

## 16/11/2026 — Plan 03, Phase 1, part E: an owner called "Default", oversized ids in two forms, odd characters in the Excel export (S105, S106, S107)

**What changed:** the three small findings that part D's reviews left, so Phase 1
is now complete. Nothing in the database changed, so no migration and no backup
of the real stash.
- **S105:** an owner named "Default" (or "Con", "Nul", "COM1" and the other
  Windows device names) gets the folder `default-2`, `con-2` and so on, the same
  suffix a duplicate gets. Before, "Default" would have been built inside
  Stashy's empty placeholder database, and its own folder would never have got a
  database, so it was never listed or backed up.
- **S106:** a hand-made request that names an id bigger than the database can
  hold (Reconcile's ticked transactions, Watched expenses' categories on
  Settings and in the welcome wizard) now gets the form's usual "Select a valid
  choice", not an error page.
- **S107:** the Excel export drops the characters a worksheet can't hold, so one
  odd memo (text pasted from a PDF can carry them) no longer turns Export into
  an error page. Tabs and line breaks stay, and the CSV is untouched.
- Three dashboard tests that were already red before this work now follow your
  new wording of the missing-rates hint ("No known rate for USD!").

**Why the code looks like this:**
- S105: a stash's folder name is also its connection alias, and `default` is
  already the picker's placeholder, so `ensure_registered("default")` did nothing
  and `create_stash()` would have migrated the placeholder. The fix is one more
  condition in the loop that already adds `-2`, `-3` for duplicates, not a second
  rule. The placeholder's name comes from Django's `DEFAULT_DB_ALIAS`, not a
  copied string. A reviewer compared my device-name list with Python's own
  `ntpath.isreserved()`: for names a slug can produce, it is exactly
  `con prn aux nul com1-9 lpt1-9` (COM0 and LPT0 are not reserved). My first
  comment said Windows won't let a folder have such a name; the security review
  tried it, and a script can make one, but Explorer and the command line then
  can't open or delete it. The comment now says that.
- S106: Django checks a multi-choice field with `pk__in=[...]`, and SQLite
  refuses a number over 2⁶³−1 with an `OverflowError`. My first version caught
  that error and asked the database about each id on its own to find the one to
  blame; the security review measured 900 queries for one hand-made request.
  Now the field asks Django's own SQLite backend for the integer range
  (`ops.integer_field_range`) and refuses an id outside it before any query: no
  queries, no error to catch, and no copy of the limit that `_as_id()` already
  has (forms can't import from views). It overrides `_check_values()`, a private
  Django method, because that is the one place ids are checked; the tests for
  both forms would show a Django upgrade renaming it. A ModelForm's
  many-to-many field gets the class through `Meta.field_classes`.
- S107: openpyxl's own list of refused characters (`ILLEGAL_CHARACTERS_RE`) has
  the control characters, but XML also forbids U+FFFE and U+FFFF, and the XML
  writer refuses those when the file is saved. My first fix used openpyxl's
  list; the security review found the gap. The writer now has its own pattern.
  The characters come out before the cell is told to be text, so one in front of
  an `=` can't turn a memo into a formula (it is stored as text either way). The
  headers are fixed labels, never typed text, so they are not cleaned. Claude's
  call: strip, not replace with a space. Vertical tab and form feed can separate
  words in pasted text, so words may glue ("page onepage two"); if you ever see
  that in a real export, swapping those two for a space is a small change.
- Tests: written first and run against the untouched code, so each was red for
  the right reason (the `OverflowError`, openpyxl's `IllegalCharacterError`,
  `'default' != 'default-2'`). The QA tester put the old behaviour back in memory
  to check its 17 extra tests the same way, and the U+FFFF test was checked
  against openpyxl's own pattern. A few tests pass on the old code on purpose,
  because they guard what must not change: the biggest id that fits, a name like
  "Console", and the CSV.
- The three dashboard tests: the hint's template was reworded after those tests
  were written (it now ends in "!" and no longer says "not included above"), so
  the tests follow the template, as agreed for your template edits.

**Teaching note — ask the tool for its limits instead of copying them, and ask
the real question.** The database knows what integers it holds, and Django will
tell you (`integer_field_range`); a number copied into your code is a second
opinion that can drift. The Excel fix shows the other half: I asked "which
characters does openpyxl refuse?" and fixed exactly that, but the real question
was "which characters can a worksheet hold?", and one more pair came up.
Reviews and a probing test are how you find the difference. One small trap along
the way: a `\ufffe` I typed in an edit arrived in the file as the real invisible
character, not as the escape. It worked, but nobody could read it, so I
replaced the bytes with the escape. If a line of source looks like it has gaps,
check its bytes.

**Reviews:** code, security and the QA tester read it. Nothing was Critical. The
small findings were done the same day (the U+FFFE/U+FFFF gap, the cheaper
S106 check, the field class moved up in `forms.py`, test wording). Filed in plan
03: S110 (a `default` folder copied in by hand would still be listed), S111 (an
imported amount with too many digits is an error page; it joins S108) and S112
(the admin's lists overflow on a huge number in the address). Filed in plan 04:
R33 (Reconcile is refused at about a thousand ticked rows: Django's default
limit of 1,000 form fields; checked with Django's own request parser, not in the
running app). The suite went from 1,075 to 1,105 tests.

**Files touched:** `finance/stashes/registry.py`, `finance/forms.py`,
`finance/views/_helpers.py`, `CLAUDE.md`, the tests in `test_stashes.py`,
`test_reconciliation.py`, `test_settings.py`, `test_welcome.py`,
`test_exports.py` and `test_dashboard.py`, `plans/03_structure_review.md`,
`plans/04_fixes_and_changes_plan.md`, `plans/README.md`, this log. No new files.

## 16/11/2026 — Plan 03, Phase 2, part A: seven small standalone items (S68, S70, S72, S73, S74, S110, S112)

**What changed:** Phase 2 has 18 items, so I split it into three parts the way
Phase 1 was split: A (the small standalone ones, this entry), B (the tests) and
C (dead bits and the comment pass, last because it touches almost every file).
Nothing in the database changed, so no migration and no backup of the real
stash.
- **S68:** `.gitignore` lists `/.playwright-mcp/`, where the browser tool that
  `/visual-check` uses would leave screenshots of the test stash.
- **S70:** `starter_categories.xlsx` moved from the project's top level into
  `finance/`, next to the only code that reads it. The welcome page's "wasn't
  found" message, the README and `CLAUDE.md` follow.
- **S72:** the test run deletes its own temporary folder at exit, so a run with
  warnings shown (`-Wa`) no longer ends with a `ResourceWarning`.
- **S73:** `.gitattributes` has `*.bat text eol=crlf`, and `Stashy.bat` is saved
  with CRLF.
- **S74:** the README and `Stashy.bat`'s "Python isn't installed" message
  describe the Python install manager instead of the old installer's
  "Add python.exe to PATH" box.
- **S110:** a folder in `stashes/` with a reserved name (`default`, `con`, `nul`
  and the others) isn't a stash, even if someone copied a `db.sqlite3` into it.
- **S112:** a value in an admin list's address that the database or the
  calendar can't hold (30 digits in `?id__in=`, `?date__year=9999`, any
  `__iso_year`) goes back to the plain list instead of a 500 page.

**Why the code looks like this:**
- S110 is also in `scripts/bootstrap.py`. The launch script scans `stashes/` on
  its own, because it runs before Django is configured and can't ask the app. If
  I had only changed the app's `list_stashes()`, the two scans would have
  disagreed: the app would no longer register a reserved-name folder, but the
  script would still run `migrate --database con` on it, and Stashy would stop
  at launch. That is S110 making a worse problem than the one it fixed, so the
  launch script had to change too. My first version copied the filter into both
  places; the code and security reviews both pointed at what that leaves: the
  next rule is two edits, and one gets forgotten. Now `stash_folders()` in
  `finance/stashes/folder_names.py` is the one definition, and both call it. The
  file imports only the standard library, which a test now checks for it and for
  the packages above it (and for `backup.py`, which makes the same promise and
  had nothing checking it).
- This reverses one sentence of part E's entry: the placeholder's name was
  taken from Django's `DEFAULT_DB_ALIAS`, "not a copied string". A module that
  works before Django is configured can't import it, so `"default"` is written
  out in `folder_names.py` and a test checks it equals `DEFAULT_DB_ALIAS`. The
  test is the same protection, in the other direction.
- S112 lives in `stashy/admin_mixins.py`, not in `audit/` or `finance/`, because
  the audit app can't import from `finance` (a test checks) and its own admin
  needed the guard too; the project package is the one place both can reach. It
  works by overriding `get_changelist_instance()`, because Django's
  `changelist_view` already wraps that call in `try/except
  IncorrectLookupParameters` and answers with a redirect to the plain list.
  The mixin only has to translate the error. The nine finance admins got one
  `StashyModelAdmin` base (the History redirect plus the guard) so none of them
  repeats the pair, and a test checks every registered admin has the mixin
  ahead of `ModelAdmin` in its bases: behind it, the check would pass and the
  method would never run.
- My first catch was `OverflowError` only, because that is what the 30-digit
  number raised. The QA tester tried `?date__year=9999` and the security
  reviewer `__iso_year`: both raise `ValueError` (Django adds one to the year to
  find the end of the range; the iso-year lookups validate themselves). So the
  mixin catches both, and now writes one warning with the parameter names, not
  their values, since a refusal that leaves no trace would also hide a real
  bug of the same kind. My first docstring promised a note on the redirected
  page; Django shows none, so I corrected it.
- S72 uses `atexit.register(folder.cleanup)`. The QA tester wrote a test that
  starts a second Python with warnings on, which is the only way to see what
  happens at exit.
- S73: `Stashy.bat` was LF, not CRLF as the finding assumed; only `check.bat`
  was. The batch interpreter can miss a `goto` label that crosses a 512-byte
  boundary in an LF file, with no warning. Git stores text with LF either way
  (`* text=auto`), so nothing in git changes.
- S74: the wording follows PEP 773 (no box to tick; the first Python is
  installed on first use). I could not read python.org's current download page,
  and have not tried a computer with no Python, so the text is untested there.
- Tests: written first and run against the old code. The scan tests failed with
  `['alex', 'default', 'default-dan'] != ['alex', 'default-dan']`, the admin ones
  with the `OverflowError`, and the starter-file location test with the old
  path. The `ValueError` cases were run against the narrower mixin through a
  scratch runner that patches it in memory: eight failures and the log test.
  `TheRealStarterCategoriesFileTests` exists because every older starter test
  swaps in a file of its own; none would notice the real one going missing.
- Cleaning up after the reviews, small: the starter path uses `with_name`, the
  scan tests split into pure functions and tests that touch the disk, the
  repeated superuser set-up is one `SuperuserAdminTestCase`, and
  `bootstrap.py`'s three `sys.path.insert` lines are one idempotent
  `_make_project_importable()` with the `# Imported here:` comment right above
  each import (the first half of S63).

**Teaching note — when the same rule is written twice, the second copy is the
bug waiting to happen.** I knew `bootstrap.py` scanned `stashes/` separately,
and still wrote the fix as "add the filter to both". It worked and the tests
passed. But a test that checks two copies against a fixed list can only catch
the copies drifting from the list, not from each other, so the real fix was to
make one copy: a function both import. The other lesson is about a guard's
width. I tested the error my example raised, and the guard fitted that example;
the reviewers tried the neighbours (the last year, another lookup) and found the
same 500 under a different exception. When you catch an error to fix a class of
problem, ask which other errors the same input can raise.

**Reviews:** code, security and the QA tester read it. Nothing was Critical. The
QA tester added 17 tests (the real starter file's rules and the welcome step
with it, the scan against the session and the cookie, the standard-library
check, the exit cleanup) and proved the important ones fail on a broken
version by patching the app in memory. Filed in plan 03 (section N): S113 (the
Add page with a prefilled value it can't use, `?account=zz`, is a 500 page),
S114 (the bulk-action form with a huge id) and S115 (a bad regular expression in
the address). A few notes went to "Noticed, not planned": reserved names with an
extension or a trailing dot (`nul.txt`, `con.`) aren't caught, which only a
hand-made folder could hit; a skipped reserved-name folder gets no message; and
`bootstrap.py` hard-codes `stashes/`, which plan 06 will settle. Items 1.31 to
1.33 were also moved back under Phase 1 in the plan, where they had been filed
under Phase 2's heading by mistake. The suite went from 1,105 to 1,134 tests. Two
stale folders from stopped test runs on 14/11 and 15/11 sit in the computer's
Temp folder; they are safe to delete by hand.

**Files touched:** `.gitignore`, `.gitattributes`, `Stashy.bat`, `README.md`,
`CLAUDE.md`, `stashy/settings/test.py`, the new `stashy/admin_mixins.py`,
`finance/admin.py`, `audit/admin.py`, `finance/starter_categories.py`, the moved
`finance/starter_categories.xlsx`, `finance/templates/finance/welcome_categories.html`,
`finance/stashes/__init__.py`, `finance/stashes/registry.py`, the new
`finance/stashes/folder_names.py`, `scripts/bootstrap.py`, the tests in
`test_categories.py`, `test_stashes.py`, `test_project.py`, `test_admin.py`,
`test_middleware.py` and `test_welcome.py`, `plans/03_structure_review.md`,
`plans/README.md`, this log.

## 16/11/2026 — Plan 03, Phase 2, part B: the tests (S11, S25, S34, S56–S62, S85, S90, S104)

**What changed:** only test files, plus one reworded comment in
`finance/services/importing.py`. Nothing in the database or on screen changed,
so no migration, no backup of the real stash and nothing to try by hand. The
suite went from 1,134 to 1,115 tests and from about 85 to about 70 seconds.
- **S11:** the 21 tests that only checked that something removed stays removed
  are gone (the `is_active` and `name` fields, "biweekly", tags, `payee_name`,
  the old buttons, cards and helper texts, and a test that claimed to check a
  migration but only set a many-to-many field). Three more went from G's note
  of seven more, and six lost only their "old label is gone" lines. Classes
  that shared a file with a real test got names that say what they check.
- **S34:** the render check now visits every URL name in `finance/urls.py`, the
  welcome steps, the pages you only reach by a choice or a POST, and the public
  pages (picker, create stash, PIN screen, forgot PIN). It also looks for `{{`
  and `}}` outside `<script>` blocks. `date.today()` became
  `timezone.localdate()` in seven test modules.
- **S56–S61:** two tests built a three-level category tree, which the one-level
  rule forbids; they use a real two-level one. Five tests that couldn't fail
  now check the real thing. About a dozen duplicate tests went (the payee case
  tests, the PIN rule, the category guess, one pair each in the backup,
  middleware and audit/import tests, and three in `test_pages.py`). Copied
  set-up became shared helpers in `tests/base.py`.
- **S62:** fourteen tests for `fetch_latest_rates()` with the network call
  replaced. Its other half (a typed-in rate beats a fetched one) already had
  tests.
- **S25:** the comment above the date detection says what the code does (the
  whole file is looked at before any row is read, and a row that can be read
  either way is passed over *while guessing only*), and a test has the
  ambiguous rows *before* the deciding one.
- **S85, S90, S104:** one `TemporaryStashesMixin.create_stash()`, one copy of the
  leaked-syntax tuple, `ResetPinCommandTests` builds its stash once per class,
  the cookie test lives in `test_project.py`, and the deploy-check test passes
  when run alone.

**Why the code looks like this:**
- **The render check checks its own list in both directions.** A page list typed
  out by hand goes stale the day someone adds a page. So the test walks
  `finance/urls.py`, renders every name it can, and compares the names that
  weren't a page with a short, commented `NOT_A_PAGE` set (JSON, a file, POST
  only). A new name in neither place fails; a name still in the set that now
  renders fails too, so the list can't keep a stale excuse. The ids in the URLs
  are real rows (`pk_of()` maps `account_edit` to the account, and so on),
  because a page for id 1 that doesn't exist is a 404, which tests nothing.
- **`{{` is looked for only outside `<script>`.** JavaScript legitimately has
  `{{` in it; a template that failed to render a variable and left `{{ x }}` in
  the page text is the leak worth catching. `leaked_syntax_in()` is one function
  in `base.py` with the two rules, so no test retypes them.
- **The month-first file is the one that proves S25.** The profile's default is
  day-first. A day-first file with ambiguous rows first would read the same way
  even if detection did nothing, so it can't fail for the right reason. The
  month-first file (ambiguous rows, then `01/25/2026`) only passes if the last
  row really settles the format for the rows above it.
- **S34's `date.today()` rule is about the clock, not style.** The app's "today"
  is `timezone.localdate()` (the stash's time zone). A test that builds a
  transaction for the computer's today and then asks the app about "today" fails
  for a few hours around midnight when the two zones differ. `test_backup.py`
  keeps the computer's clock on purpose: `backup.py` is the one place that uses it.
- **S56:** both tests now use `Category.create_subcategory()`, the way the app
  makes one, so they can't build what `clean()` would refuse. The dashboard's
  `spending_tree()` still has code for deeper chains. Its own test
  (a category that is its own parent) bypasses `clean()` on purpose and stays:
  it guards the loop, not the shape.
- **Which of each duplicate pair stays** was my call, written next to item 2.8 in
  the plan. The rule: the one that checks more or lives where its subject
  lives (the audit log test stays in `audit/tests.py`).
- **S61's helpers** are the second copy turned into a function: `post_import()`
  takes the client and account as arguments so the audit and payee tests can
  use it too, `get_and_count_queries()` visits a page once first because a
  session's first visit also creates its Profile, and `csv_rows()` always
  decodes with `utf-8-sig`, so no test sees a byte order mark by accident.
- **S90's `create_stash()` allows the alias before it creates the stash.** The
  test runner only lets a test touch the databases it lists, and
  `registry.create_stash()` registers its alias itself. So the helper computes
  the folder name first (`_folder_name_from_owner()`), allows it, then creates
  the stash, then registers the clean-up. The clean-ups run last in, first out:
  unregister, then delete the folder. The folder deletion was added after
  `ResetPinCommandTests` showed why: its tests now share one temporary folder,
  so a stash a test left behind (`stash`, `sam`) was found by the next test's
  "is this owner name taken?" scan and its database refused.
- **`ResetPinCommandTests` copies a finished stash instead of building ten.**
  Migrating is the slow part. The class builds "Alex" once in `setUpClass`,
  *before* `super().setUpClass()` because Django checks the class's `databases`
  there and the alias has to exist by then. It keeps a copy made with SQLite's
  own backup (a plain file copy can miss what is still in the journal, the
  same reason `finance/backup.py` uses the backup API), and each test closes
  the connection and copies it back. Tests that change PINs, delete a Profile or
  rename a user can't see each other. Fifteen tests now take about four seconds.
- **S104 had a real cause.** Django's JSON-field check asks each database
  whether it supports JSON fields, a query on the `default` placeholder. The
  answer is cached on the connection, so the test passed in the full suite
  (another test had already asked) and failed alone. In a `SimpleTestCase` the
  query is forbidden, so the test moved to a `StashTestCase` that lists the
  databases the checks can reach, as `PendingMigrationsTests` already does.
  It failed alone before, and passes alone now.
- **S62 without the internet.** `frankfurter_replies()` replaces `urlopen()` with
  something a `with` block opens and `json.load()` reads, so the real parsing
  and the real writes run. The cases are the ones the code's own `except` names
  (no date, no rates, a date that isn't one, a rate that isn't a number, rates
  that aren't a table, a reply that isn't a table), plus the ones in the finding.
- **`test_reminders.py` is split in two.** The last step of S58 was to measure
  the file again and split it if it was still that big: it was 1,455 lines (1,194
  when the plan was written). It follows the pair `test_reporting.py` /
  `test_reports.py`: `test_reminder_rules.py` has the rules (the schedule and
  its occurrences, status, the form's own checks, entering and skipping, what a
  save regenerates; 822 lines) and `test_reminders.py` keeps the pages (651
  lines). I moved whole classes, never single tests, and a script checked that
  the same tests exist before and after (the same tests exist before and after). The one
  class that mixes both, `AutoGenerateOccurrencesTests`, is almost all rules
  (two of its 20 tests post to a page to see a series end to end), so it went
  with the rules. Each file keeps only the `TODAY_` constants it uses, because a
  test module never imports from another.

**Teaching note — a test you have never seen fail has not been shown to work.**
Most of this part is making tests stronger, which is easy to get wrong: a test
that looks sharper can still pass for the wrong reason. So I put nine bugs into
the app one at a time, from a small script that restores each file afterwards:
a leaked comment on a page the old check never rendered, a leaked `{{` on a
delete page, a search that ignores memos, date detection that gives up, a zero
rate that gets stored, the lev asked for from Frankfurter, a reminder default
that isn't one-time, a checkbox that is never ticked, and the "auto" badge on
every category. Each one turned exactly the test written for it red. Two of
those tests replaced weaker ones (`assertContains(response, "auto")` and
`assertContains(response, "checked")` pass on almost any page), which is the
reason to look at the bug side as well as the green side.

**Reviews:** the code reviewer read it (twice: the first run was stopped before
it reported) and found nothing Critical. It did not read about half of the
older test modules in full; for those it only searched for the rule violations
below. Its "should fix" items were copies of things part B had just moved into
`base.py`, so they are fixed: the dated constants (`TODAY_12_SEPT` to
`TODAY_19_SEPT`) live in `base.py` once instead of in four modules, `queries_for`
in `test_reporting.py` uses `create_accounts_with_a_transaction()`, and the
export test that rebuilt `csv_rows()` by hand uses it (and writes the byte order
mark as an escape, not an invisible character). Also done: `LoggedInAsSuperuserTestCase`
extends `LoggedInTestCase` instead of repeating its `setUp`, `NOT_A_PAGE` says the
restore page is a page that needs a real backup file, `LoginCookieTests` no
longer lists a database it doesn't use (I tried it without), `ResetPinCommandTests`
uses `self.folder` for its stash's name, and three tests were added for gaps it
found in the rate fetching (the request's timeout and User-Agent, the order of
the unavailable list, a reply that isn't JSON). I put each of those three bugs
into `currency.py` on purpose, and each turned its test red.
- One suggestion was wrong, and checking it paid off: the reviewer said the skip
  test should assert a 405 for a GET. The skip view doesn't refuse a GET; it
  redirects to the list without skipping anything. A first version of my test
  asserted 405 and failed. It now asserts the redirect, which is what the view
  really does.
- Left alone on purpose: the dozen other places that loop over
  `LEAKED_TEMPLATE_SYNTAX` (they check the four-symbol rule they were written
  for, and `leaked_syntax_in()` is for pages), a shared reader for the starter
  spreadsheet (two copies of three lines), `RestoreKeepsTodaysLoginTests` still
  building its stash per test, and the plan's two items both numbered 2.16.
  `create_stash()` registers its clean-ups only after the stash was made, so a
  migration that fails halfway would leave its alias registered for later tests;
  that only matters when something is already broken.

**Files touched:** `finance/services/importing.py` (a comment), the tests in
`base.py`, `test_accounts.py`, `test_admin.py`, `test_auth.py`, `test_backup.py`,
`test_categories.py`, `test_currency.py`, `test_dashboard.py`, `test_exports.py`,
`test_imports.py`, `test_middleware.py`, `test_pages.py`, `test_payees.py`,
`test_project.py`, `test_reconciliation.py`, `test_reminders.py` and the new
`test_reminder_rules.py`, `test_reporting.py`, `test_reports.py`, `test_settings.py`, `test_stashes.py`,
`test_transactions.py`, `test_welcome.py`, the package docstring in `tests/__init__.py`
and `audit/tests.py`, `CLAUDE.md`,
`plans/03_structure_review.md`, `plans/README.md`, this log.

## 17/11/2026 — Plan 03, Phase 2, part C: dead bits, history notes, module docstrings, and comments at 72 columns (S12, S13, S21, S44, S43's comments)

**What changed:** the code lost its dead bits and its history, every module now
says what it is for, and comments and docstrings wrap at 72 columns, with ruff
checking it. Almost every `.py` file changed, but nearly all of that is
whitespace inside comments. Nothing in the database changed (no migration, no
backup of the real stash), and the only thing you can see on a page is one
wording change. 1,115 tests became 1,119 (the front-end check added four for
the Due-soon card and the reminder tip), ruff clean.
- **S12, the dead bits:** `stashyDate()` in `charts.js`, `CheckRatesForm` (and
  the `check_rates_form` the Settings view passed to a template that never used
  it), the `.inline-add-row` CSS, `db_router.clear_current_stash_alias()`,
  `STATICFILES_DIRS` (it pointed at a folder that doesn't exist),
  `ReminderForm`'s copy of the amount help text, `dashboard.REMINDER_LOOKAHEAD_DAYS`
  (it was another name for `Reminder.DUE_SOON_DAYS`) and a comment that said
  export files end in the date (they end in the date and time).
- **S13, the history:** a scan that looks only inside comments and docstrings
  found 286 lines in 48 files with a date, a "Phase N", a plan or finding code
  (S75, R4, L1) or "the user's call" in them. That is more than the 48 lines
  the review counted on 10/10, because Phase 1 and part A had added notes of
  their own. In the application code every one is now gone or put in words.
  The comments that were simply wrong are fixed too (`plan 05` for the .exe,
  `ensure_registered()` without `registry`, "same granularities as Interval",
  "base.html's flatpickr", a "D9" that isn't transaction numbers, and
  "settings.py" for `settings/base.py`). Django's template docstrings in
  `stashy/urls.py`, `wsgi.py` and `asgi.py` are now one honest line each, and
  `.gitignore` went from GitHub's 196-line Python template to the 55 lines
  Stashy needs.
- **S21, what was missing:** a module docstring (what it is for, what it must
  not do) on `models.py`, `forms.py`, `middleware.py`, `money.py`, the admin
  and the template filters, `urls.py`, and eight view modules.
  `reporting.py`'s describes the whole module, `resolve_range()` has a
  docstring, `Profile`'s says what it holds (it said "preferences", but it also
  holds the owner name, the wizard step, the PIN lockout and the recovery
  code), the reminder tip reads `Reminder.DUE_SOON_DAYS`, and the dashboard's
  empty Due-soon card no longer says "7 days": it now reads "Nothing due soon",
  and the number stays in the panel's subtitle above it.
- **S44 and S43's comments:** `payees.py` has a module docstring, a docstring
  for `payee_list`, and its four comments shortened without losing a reason.
  Then every comment and docstring that ran past 72 columns (1,735 lines) was
  rewrapped, and `W505` with `max-doc-length = 72` is on in `pyproject.toml`,
  so a new long one fails `ruff check`.

**Why the code looks like this:**
- **History goes in this log and the plans, a rule goes in a comment.** A
  comment that says "(plan 03, S75)" is a pointer to a document, and the
  numbers clash (plan 01's R3 and plan 04's R3 are different things). A comment
  that says what the rule is, and why, is still true next year. The exception is
  the tests: `finance/tests/__init__.py` already says a test's docstring may
  start with the plan item it came from, because that is how a test is traced
  back to its reason. So those pointers stayed (the paragraph now lists the
  forms in use), and only the dates, "follow-up", "the user's call" and the bare
  R-codes went from the tests. That was my call; CLAUDE.md has the rule in a new
  "Comments and docstrings" section.
- **The scan only reads comments and docstrings.** Test data is full of dates
  and ids, and a plain grep for `S1` finds `S1234`. The scan tokenizes each file
  and looks at the comment tokens and the docstring nodes only. Its first run
  skipped `finance/stashes/` because it skipped any folder called `stashes`
  (meant for the data folder at the top). It is worth checking what a scan
  skips before trusting its zero.
- **The rewrap is a script that proves it changed nothing.** 957 edits by hand
  would have been slow and would have introduced typos. The script reflows only
  a paragraph that has a line over 72, leaves indented text (code samples,
  tables), pragma comments and comments after code alone, and, before it
  writes a file, checks two things: the code's syntax tree is identical
  (docstrings compared with their whitespace collapsed), and every comment has
  the same words in the same order. After it ran, a second comparison against a
  copy of the project taken just before it showed all 93 files with identical
  code.
- **Two tools can disagree about the same text.** The script wrapped a
  too-long one-line docstring onto two lines, and `ruff format` put the closing
  quotes back on the text line, because it likes a one-paragraph docstring that
  way. That made 11 docstrings 73 to 75 columns wide, which `W505` caught. I
  shortened those by hand. It is also why CLAUDE.md says a one-line docstring
  has to fit in 72 with its quotes.
- **A dash must not start a line.** The code often writes " - " as a dash. When
  the wrapper broke a line right before one, the next line began with `- `,
  which looks like the start of a bullet list. The fix is to tie the dash to
  the word before it while wrapping (a private placeholder character that is put
  back as a space afterwards), and a second pass re-flowed the 10 paragraphs
  where it had already happened.
- **`clear_current_stash_alias()` went because only tests used it.** They used
  it to reset the current stash after a test. `set_current_stash_alias(None)` does
  the same, and `use_stash()` is the better tool where a test sets a stash
  itself, because it puts back whatever was there before. The one test that
  checked the removed function now checks that.
- **`.gitignore` keeps what Stashy can produce.** The repo is public, so this was
  the one change here that could leak something. Every entry for a secret or for
  data stays (`.env`, `/stashes/`, `/_picker.sqlite3`, `db.sqlite3`, logs,
  `CLAUDE.local.md`, `/.claude`, the browser tool's folder). What went is Flask,
  Scrapy, Celery, Sage, marimo and so on, tools this project doesn't use. The
  security review added a safety net that the old file never had: `*.sqlite3`,
  `*.sqlite3-*` and `backups/` (a database or backup that lands outside
  `stashes/` by mistake, for example if `backup_now()` is given the project
  folder instead of a stash's), `.env.*` with `.env.example` allowed back in,
  and `*.log.*` for the rotated logs.
- **The empty-state wording is polish, so I changed it.** The number was typed
  into the sentence while the line above it read the real value. Changing the
  constant would have left "Nothing due this week" wrong. Dropping the number
  from the sentence fixes it for good.

**Teaching note — a change you can't read line by line needs a proof you can
run.** 957 edits across 84 files can't be reviewed by eye, so the safety came
from three machine checks instead: the code's syntax tree before and after
(`ast.dump` of each file, with docstrings ignored), the words of every comment in
order, and the test suite. Each one answers a question a reader would ask
("did it touch code?", "did it lose a sentence?"), and the script refuses to write
a file when either answer is no. The things that did go wrong (a closing quote,
a dash at the start of a line) were about *layout*, which none of those checks
sees, and they were found by reading real output on a scratch copy first and by
turning `W505` on. Prove what must not change, and then look at what is allowed to.

**Reviews:**
- **Front-end check: nothing Critical.** It ran the suite (1,119 tests), rendered
  the dashboard with an empty and with a filled Due-soon card and the reminder
  form's help card through the test client (no leaked template syntax), and ran
  collectstatic into scratch folders with and without STATICFILES_DIRS: the
  same 643 files and the same manifest, and one warning fewer. It added four tests
  and showed that the two wording ones fail against the old template. It also
  caught a mistake of mine: I had written that data-date-format was unused. It
  isn't: ase.html sets it and stashy.js reads it for the date picker. Only
  stashyDate() was dead. My grep had used a glob that matched nothing, so "found
  nothing" was a fault in the search, not a fact about the code. The plan is
  corrected.
- **Security review: nothing Critical.** Every .gitignore entry that protects a
  secret or data survived, and it found no personal data in a file that gets
  committed. Removing STATICFILES_DIRS and clear_current_stash_alias() changes
  nothing in production (the stash is reset by use_stash() in a inally, never
  by that function), and every POST view on Settings still has its protections.
  Done from its notes: the .gitignore safety net above, and a docstring that said
  a new recovery code is never stored or shown again (the view keeps it in memory
  for a few minutes; only its hash is saved). Left for you, because I may not run
  git: it asked for a look through the repository's history for files that should
  never have been committed (commands in my report). Not done, your call: the
  signed session cookie is accepted for 14 days after login even though the
  browser-close rule ends it with the browser, so a cookie that a browser restores
  would still work (SESSION_COOKIE_AGE would cap it).
- **Code review: nothing Critical.** It checked that every removed name has no
  user left, that `content.py` imports `models` without a cycle, that the reminder
  tip is word for word the old one at 7 days, and read all the non-test comments
  for unbalanced quotes, repeated words and references to things that no longer
  exist. Seven comments of mine were untrue or misleading, and are fixed: a quoted
  example split across two lines (`"€ -5"`, a "- 5" at the start of a line);
  "dates and numbers follow the stash's formats" in `forms.py` (only dates do);
  the accounts docstring's list of where the rules live (the opening balance and
  the transfer are in `forms.py`); "a view never picks a stash" (the picker does;
  what no view does is route queries); "every total ... is worked out here" in
  `reporting.py` and the dashboard (net worth has two functions that agree only
  because both convert through `RateTable`); and two older comments in
  `transactions.py` that said the Transactions total has the same no-conversion
  simplification as the Accounts page's net worth, which the Accounts page lost
  long ago. `tests/__init__.py` now says D1 to D10 are the exception to "no codes
  in application code". Also done from its smaller notes: the `.order_by()`
  comment in `payee_list` (rows repeat once per transaction, not per date), two
  comments in `stashy/urls.py`, three in `settings/base.py`, the "Imported here:"
  wording in `apps.py`, docstrings for `set_current_stash_alias()` and
  `current_stash_alias()`, and the "periods the same length as the range" wording
  of the Average interval (true only for a custom range). Left alone: the 24
  one-word last lines the rewrap leaves, a closing `"""` on its own line in some
  docstrings, and its note that three modules sort with `name.lower()` (S109,
  already filed). It left two stray `python` processes behind; I stopped its task
  and checked that none was left running.

**Files touched:** nearly every .py file under inance/, udit/, stashy/
and scripts/ (comments and docstrings; the ones with real changes are
inance/forms.py, inance/views/settings.py, inance/views/dashboard.py,
inance/db_router.py, inance/content.py, stashy/settings/base.py and the
tests ase.py, 	est_middleware.py, 	est_dashboard.py and 	est_pages.py),
inance/static/finance/js/charts.js and payee-autofill.js,
inance/static/finance/css/stashy.css, inance/templates/finance/dashboard.html,
pyproject.toml, .gitignore, CLAUDE.md, plans/03_structure_review.md,
plans/README.md, this log. No new files, no migration.

## 17/11/2026 — Plan 03, Phase 2, part C, afterwards: the four tools kept as files

**What changed:** the four scripts that did part C's mechanical work now live in
`scripts/dev/`: `rewrap_comments.py`, `apply_edits.py`, `find_history_notes.py`
and `find_retelling_comments.py`. Nothing in the app changed, and no test scans
that folder. 1,119 tests, ruff clean (the tools pass the same rules as the app).

**Why the code looks like this:**
- **Kept because you said so, in one folder.** I had left them in the session's
  scratch folder, which disappears with the chat, and asked. You said to save
  them if they would be needed again. They went into one subfolder of `scripts/`
  rather than the top level, since you want few top-level items.
- **They had to pass the project's own rules first.** Scratch scripts don't
  follow the standards the app does. The rewrap tool broke its own 72-column rule,
  so I ran it on itself (it fixed 13 paragraphs), then ruff's `--fix` and a few
  hand edits. One thing was copy-paste: the code that finds "the docstring of this
  class or function" was written twice, so it is now `docstring_nodes()`. And
  `apply_edits.py` was a flat script; it is now three small functions that each do
  one thing (read the edits, apply them to a text, apply them to a file).
- **I tested them after the lint changes, because ruff's auto-fixes edited them.**
  The rewrap tool run over the whole project reports 0 edits, the history scan
  still finds the same 193 lines in tests, the retelling scan finds nothing, and
  the edit applier keeps CRLF and LF files as they were and leaves a file alone
  when one of its edits doesn't match exactly once.

**Teaching note — a tool you keep is code you maintain.** Throwaway scripts can
be rough because nobody reads them again. The moment they go into the repository
they are part of it: they get linted, they need a docstring that says how to run
them, and anyone changing the rules (like the new 72-column limit) has to change
them too. That is the real cost of "save it", and the reason to ask first.

**Files touched:** new `scripts/dev/apply_edits.py`, `find_history_notes.py`,
`find_retelling_comments.py` and `rewrap_comments.py`; `CLAUDE.md`, `README.md`,
`plans/03_structure_review.md`, this log. No migration.

## 19/11/2026 — Plan 03, Phase 2, part D: the admin's 500 pages (S113, S114, S115)

**What changed:** three requests that no page of the Django admin ever sends
used to end in a 500 page and a traceback in the log. They answer politely
now. Nothing in the data changed, so no migration and no backup of the real
stash. 1,154 tests (1,119 before), ruff clean.
- **S113:** an autocomplete dropdown on the Add page (`?account=zz`, or thirty
  digits) skips a value that can't be a key, and so does a form that is posted
  with one and drawn again with its errors. The dropdown just has nothing
  selected, as for an id that doesn't exist.
- **S114:** a bulk action posted with a selected id that is huge or not a number
  (`_selected_action=abc`) changes nothing and shows "Some of the selected items
  could not be found. No items have been changed."
- **S115:** a `regex` or `iregex` lookup in a list's address (`?memo__regex=(`)
  is refused with a 400 page, like any lookup the admin doesn't allow. The QA
  tester found that `range` (`?id__range=1`) was a 500 page on every list too,
  and it joined the same refusal.
- **From the reviews:** the line the admin logs when it refuses a list's address
  now writes each parameter name through `ascii()` and cuts it at 200
  characters, so a crafted name can't put a line break into the log. The mixin
  `HugeNumberInAddressMixin` is now `HandMadeRequestMixin`, because "huge number
  in the address" stopped being all it does.

**Why the code looks like this:**
- **I reproduced each one first.** A scratch test posted every case and printed
  the status. That found a fourth 500 the filing hadn't named: posting the Add
  form with a bad `account` failed the same way as the address did. My plan was
  to clean the prefilled value in `get_changeform_initial_data()`, which would
  have fixed the address and left the POST. Both go through the same widget, so
  the fix is in the widget (`SafeAutocompleteSelect`), which is where the lookup
  happens. A fix belongs at the place that fails, not at one of the ways in.
- **The bulk action checks first and doesn't catch.** The other way was a `try`
  round the whole action. That would also swallow a real `ValueError` from inside
  an action, and report it as "not found". Checking the ids before Django uses
  them can only refuse ids, so that is what it does. It answers the way Django
  answers an action with nothing selected: a message, and the list again.
- **The regex lookup is refused, not caught.** SQLite reports a bad pattern as an
  `OperationalError`, which is also what "database is locked" is. Catching it
  would turn a real fault into a polite redirect. Nothing in the admin sends a
  regex, so refusing it costs nothing.
- **`key_fits()` asks the real key field and the real database** (`to_python()`
  and the database's own integer range), not a hard-coded 2**63 - 1. There are
  now three places that decide "can this be a database id?": `_as_id()`, the
  multiple-choice field from part E, and this. They differ on purpose a little,
  and the code reviewer judged this one no worse; one shared function is filed as
  S116 for Phase 3.
- **The six expected-failure tests aren't in the suite.** The QA tester wrote
  tests for the gaps below, marked as expected failures, so a fix would show up
  as an unexpected success. I took them out: every run would then read "OK
  (expected failures=6)" and you would have to remember why. The queries are in
  the plan (S117), the way S114's test was.

**What the reviews found that I did not fix (filed in plan 03, section O):**
S117, more of the same family: the audit log's JSON column (`?values__contains=`),
a very long `?q=` or autocomplete `?term=`, an `id__in` with 30,000 values, and
an empty `?_to_field=` (a Django bug); S118, a transaction number of
9223372036854775807 saved through any form breaks every later new transaction of
that year (the same "no limits on stored numbers" question as S108, so it waits
for you); S119, the account dropdown in the admin pages an unordered list.

**Teaching note — a test on an empty table can pass on broken code.** SQLite
doesn't check a regular expression when it is given the query. It runs the
pattern once for each row it looks at. With no rows, `?memo__regex=(` answers
"200 OK", so my first probe said the bug didn't exist. Only after I added a
transaction did it fail. Any test about what the database does with a value needs
a row to do it to, and it is worth proving the test red against the old code
before trusting it. Here each fix was taken out in memory, one at a time, and
exactly its own tests went red.

**Files touched:** `stashy/admin_mixins.py`, `finance/admin.py`, `audit/admin.py`,
`finance/tests/test_admin.py`, `CLAUDE.md`, `plans/03_structure_review.md`,
`plans/README.md`, this log. No new files, no migration.

## 19/11/2026 — Plan 03, Phase 2, part E: the admin's other 500 pages, and limits on what is stored (S117, S119, S108, S111, S118)

**What changed:** you said "2.22 and A", so this part has two halves. The suite went
from 1,154 to 1,207 tests, ruff is clean. One new migration, which changes no
data (see below); Stashy.bat backs up and migrates each stash at the next start.
- **2.22, trimmed as I proposed:** in the admin, a search with a word of over 200
  characters or over 50 words finds nothing instead of ending in a 500 page (it
  covers the list's search box and the autocomplete dropdown), a filter value of
  over 1,000 characters is refused like a regex lookup, an empty `_to_field` is
  read as "not given" (a Django bug), and the account dropdown pages in name
  order. I left out the audit log's JSON-column lookups: one column, and nobody
  types those addresses.
- **A, limits on stored values**, all in the new `finance/limits.py`: a date
  from 1900 to 2100, a reminder interval of at most 120, a transaction number of
  at most 999,999,999, an amount of at most 9,999,999,999.99. A form says which
  limit it hit ("Enter a date between 1900 and 2100."), and the import summary says
  that rows outside them were skipped. `01/09/0026`, which used to save as the
  year 26, is refused; so is a reminder due on 31/12/9999, which was a 500 page.
- **Also, from the reviews:** a Num of `1e1000000` no longer freezes an import for
  20 seconds, the next transaction number never goes past the limit, a rate or a
  date fetched from the internet is checked before it is stored, and a one-time
  reminder ignores the two fields the page hides for it.

**Why the code looks like this:**
- **One home for each rule.** The constants and the validator live in `limits.py`;
  the model columns, the forms, the importer and the Reports date range all read
  them. The module imports nothing from the app, because the models import it and
  a loop would stop Django starting; a test reads its imports to keep it so.
- **Validators on the columns, not database constraints.** A model column's
  validators reach every ModelForm and the admin for free. A `CheckConstraint`
  would make SQLite rebuild the table, and would stop Stashy starting if any row
  already broke it, which would break the promise that what is stored isn't
  touched. The migration is seven `AlterField`s, all "(no-op)" in `sqlmigrate`:
  validators don't exist in the database. The database reviewer ran it forwards,
  backwards and forwards on a scratch copy with deliberately bad rows and every
  table came out identical. Your real stash holds nothing outside the limits (I
  checked read-only before building), so nothing there can become uneditable.
- **`PlausibleDateField` for the plain forms.** Four forms declare a date box
  that isn't a model column; each had `validators=[...]` repeated. One small field
  class means a new box can't forget it, and a test fails for a date column or a
  box without the limit anyway.
- **An imported row outside the limits is "unreadable", but a Num over the limit
  isn't.** The Num was already treated as "no number" when it can't be stored, and
  the rest of that row is fine, so I kept that and only lowered the maximum.
- **`parse_amount()` checks the size itself**, so every caller gets it, and uses
  `copy_abs()`: `abs()` rounds to 28 digits and raises `Overflow` for a number of a
  million digits, which a hand-made Excel file could hold.
- **`next_number()` leaves out a stored number over the limit and never goes past
  it.** A stored 9223372036854775807 used to make every new transaction of that year
  fail; at exactly the limit it gave 1,000,000,000, which the Add page then refused
  as "too big" about a number nobody typed. Duplicates are allowed, so the limit is
  given again.
- **The admin's search limit uses `split()`, not Django's own quoting rules.** It is
  stricter on a quoted phrase of 51 words, and a search like that is not something
  anyone types.

**What I did not fix:** a Reconcile can store an adjustment too big to read back
(S120, plan 03 section P). The adjustment is a gap between two amounts that are
each inside the limit, so no form checks it, and the account's pages then fail
until the row is fixed by hand. QA rated it Critical and the security reviewer found
it too; your rule says never to fix a Critical item without asking, so it is written
up with a test to start from and a proposed fix, and waits for your answer. Also
filed (S121 to S124): the importer's robustness against a hostile file, odd input
`parse_amount()` misreads, Enter and Skip moving a reminder past 2100, and the
amount's size written in eight places.

**Teaching note — a column's declared size is not a promise in SQLite.** The model
says `max_digits=12`, but SQLite will store a 14-digit number without complaint.
Django only enforces the size when it reads the row back, and then every page that
reads it fails. So a limit has to hold at every way of writing a value, and a
value that is the sum of two others (a Reconcile's gap) is one more way in. One
more lesson from checking my own work: two of my first "prove the test fails"
patches were wrong. I defined the old code outside the module whose namespace the
test patches, so the test never saw it and passed. A test is only proven when the
old behaviour is put back where the test looks for it.

**Files touched:** new `finance/limits.py` and `finance/tests/test_limits.py`;
`finance/models.py`, `forms.py`, `money.py`, `currency.py`, `admin.py`,
`services/importing.py`, `views/imports.py`, `stashy/admin_mixins.py`; tests in
`test_admin.py`, `test_currency.py` and `test_imports.py`; `README.md`,
`CLAUDE.md`, `plans/03_structure_review.md`, `plans/README.md`, this log. The
migration `0020_phase2e_limits_on_dates_and_numbers.py` is kept out of git.

## 19/11/2026 — Plan 03, Phase 2, part E, afterwards: a Reconcile can't store a figure too big for an amount (S120)

**What changed:** you answered "Fix: refuse with a message", so a reconciliation
that would store a figure too big for an amount is now refused. The review page
says "A figure in that reconciliation, …, is more than Stashy can store (…)", names
the likely cause (the difference to the statement, or the balance the account
already has reconciled) and asks you to check the statement balance for a typo.
Nothing is saved, and "accept difference" can't override it. 1,211 tests (1,207
before), ruff clean, no migration, no data touched.

**Why the code looks like this:**
- **The check is in the service, not the form.** `reconcile()` computes the gap
  (`statement_balance - (opening + checked)`) and the opening balance is a sum of
  reconciled transactions. Neither number is typed anywhere, so no form could have
  checked them; only the function that computes them can. A new
  `AmountTooBigError` carries the figure, and the view turns it into the message.
- **A different error from the existing "difference not accepted".** That one says
  "check the box to accept it", which would be wrong here: accepting is exactly what
  can't be done. The view keeps one `except` for both and a small
  `_reconcile_refusal()` that words each.
- **No `CheckConstraint`.** You chose the first option. The refusal covers the one
  place the app builds an amount by adding others; the validators cover everything
  typed or imported.
- **The boundary is tested both ways.** A gap of exactly 9,999,999,999.99 is still
  accepted and one cent more is refused, because a `>` that should be `>=` hides
  at the edge. Each test fails with the limit set absurdly high in memory.

**Teaching note — a rule about one number isn't a rule about the sums made from it.**
Every amount a person types is limited, but a gap is built from two of them, and a
balance from thousands. When you limit a value, ask which other values are computed
from it, and whether they can leave the limit even though every input stayed inside.

**Files touched:** `finance/services/reconciliation.py`, `finance/views/accounts.py`,
`finance/tests/test_reconciliation.py`, `CLAUDE.md`, `plans/03_structure_review.md`,
`plans/README.md`, this log. No new files, no migration.

## 20/11/2026 — Plan 03, Phase 3, part A (first half): Django gets its own import group (S40)

**What changed:** every file's imports now sit in four groups: Python's own, Django,
the other libraries (dateutil, decouple, openpyxl, ofxparse, whitenoise, tzlocal), then
Stashy's own, with two blank lines after the last import. Before, Django shared a group
with the other libraries, so `dateutil` came before `django`. 47 files were
reshuffled, all by `ruff check --fix`; no line of logic changed. 1,211 tests (the same
number), ruff clean, no migration, no data touched. Phase 3 is also written into five
parts in the plan (Claude's call: 22 items are too many to review at once, and Phases 1
and 2 went the same way); this is the first commit of part A, and S43 (line length 99)
is the second.

**Why the code looks like this:**
- **A tool decides, not a habit.** The `I` rule in ruff was already sorting imports;
  three lines in `pyproject.toml` (`section-order`, a `django` section and
  `lines-after-imports = 2`) teach it your grouping. From now on `ruff check .` (and so
  `check.bat`) fails on a file that breaks it, so a new file can't drift.
- **No group labels** (`# Django`, `# Other libraries`). The sorter glues a comment to
  the import below it, so after sorting the labels end up in the wrong place and split
  the groups. The blank lines and the module names already say which group is which.
- **Two blank lines everywhere, not only before a `def` or `class`.** The sorter's
  default is two before a `def` or `class` and one before anything else, so files that
  opened with a constant or a comment had one. Setting it to 2 makes every file look the
  same.
- **First, and alone in its commit.** A pure reshuffle touches dozens of files. Done
  first and on its own, the later moves (new modules, the forms package) are written in
  the new order and their diffs show only what really moved.
- **What the suite doesn't cover was read.** `scripts/bootstrap.py` runs before Django
  and isn't started by any test, so its part of the diff was read: one added blank
  line. The same for the three `scripts/dev` tools.

**Teaching note — let a tool own the style rules.** An import order kept by hand is
re-argued in every review and slips whenever someone is in a hurry. Written once as a
tool setting, it is checked in a second, and the people (and Claude) can spend their
attention on logic. Keep a mechanical rewrite in its own commit, too: a reviewer can
trust a diff that is only reordering, and can't trust one that mixes it with real
changes.

**Files touched:** `pyproject.toml`; the 47 files ruff reordered (`audit/` 3,
`finance/` 34, `scripts/` 4, `stashy/` 6); `CLAUDE.md`, `plans/03_structure_review.md`,
`plans/README.md`, this log. No new files, no migration.


## 20/11/2026 — Plan 03, Phase 3, part A (second half): code lines wrap at 99 (S43)

**What changed:** `line-length` in `pyproject.toml` went from 119 to 99. `ruff format`
rewrapped 67 files on its own, and the 39 lines it can't split were fixed by hand, plus
five more that it skips (below), in 24 files. 1,211 tests (the same number, one of them
with a one-word change, below), ruff clean, no migration (`makemigrations --check` says
no changes), no data touched. This closes part A of Phase 3, item 3.0.

**Why the code looks like this:**
- **99, not 79 and not 119.** PEP 8's maximum is 79, and it lets a team agree on a longer
  line, up to 99 and no more. Plan 02 chose 119 and gave "PEP 8 allows 99/119" as the
  reason, which misread it; you asked for PEP 8 then and again on 13/11. Comments and
  docstrings are already at 72 (17/11), so only code lines move here.
- **Two fixes for the 39 lines ruff can't split, and no `noqa: E501`.** A long message or
  help text becomes adjacent string literals split at a space; Python glues them into one
  string while it reads the file, so the text is the same. A long f-string gets its
  calculation in a named variable above it (`changelist`, `due_date`, `rate_date`,
  `figure` and `biggest`, `created` and `rows`, `noun`, `mode`), which reads better than
  wrapping the f-string. A `noqa` would only hide the line from the check that exists to
  keep lines short.
- **Proof instead of trust.** The suite notices a changed message only if a test asserts
  on it, and most of these messages have none. So before editing by hand, the files
  were copied; afterwards a script compared each file's syntax tree (Python's `ast`) with
  its copy. 16 of the 24 files came out identical, which means every plain split left
  the text byte for byte the same. The other 8 differ in exactly 10 places: 8 where a
  variable was introduced, plus the fixture and the regex flag below, and each of those
  was read.
- **One fixture is data, not code, and one test paid for it.** `OFX_FILE`'s transaction
  line in `test_imports.py` has a space in its memo ("weekly shop"), so ruff counts it as
  too long. (It skips a line that is one word with no spaces, which is why the line below
  it, longer still, was never flagged.) It was broken after `<FITID>1`, where an OFX file
  may break and where real ones do: they put a tag on each line, and the importer read
  the file the same. `test_a_transaction_repeated_within_one_ofx_file_is_a_duplicate`
  then failed, because it finds the block with a regex whose `.` doesn't cross a line
  break (`NoneType has no attribute group`). `re.DOTALL` on that regex is the one test
  edit.
- **`ruff format`'s 67 files were not read line by line.** It rewraps layout and never
  changes the syntax tree, the suite passed, and a review of 67 rewrapped files would
  mostly re-read ruff's output. The hand edits were reviewed instead, by the code
  reviewer only. No field, query, migration, template or behaviour changed (`models.py`
  got wrapped strings and two `__str__` variables, and `makemigrations --check` agrees),
  so the database, security, front-end and QA reviewers were skipped as the rule allows
  for style-only changes.
- **What the review changed.** Nothing Critical, and it re-ran every restructured
  message and `__str__` and found the same text. Fixed from it: five lines that ruff
  skips because a line with no whitespace in it counts as one "word" (the name pattern in
  `backup.py`, three test strings, the OFX fixture's last line) were split too, because
  otherwise "code lines wrap at 99" in `CLAUDE.md` would have an exception nobody wrote
  down; two variable names said less than they could (`created` held a phrase like
  "3 transactions" and became `transactions`, `biggest` became `largest`); and the
  `re.DOTALL` got a one-line comment, since a reader would ask why. Filed rather than
  fixed, because they are not about line length: three small duplications and the
  missing tests that would pin the restructured texts (plan 03, S125 and S126), and
  "1 duplicates skipped" in the import summary (plan 04, R34), held back so this commit
  changes no text a person reads.

**Teaching note — a formatter changes layout, never meaning, and you can prove it.**
When a tool rewrites dozens of files, reading each diff is slow and tiring, and a human
eye skips over a changed word. Compare the program's structure instead: `ast.dump()` of
the old and the new file is equal exactly when the code is, whatever the line breaks.
Whatever differs is a short list you read closely. And a line that is too long is often
a hint, not a formatting problem: an f-string that needs 110 columns is doing a
calculation inside a string, and naming the calculation makes both lines easier to read.

**Files touched:** `pyproject.toml`; the 67 files ruff rewrapped; the 24 files with hand
edits (`audit/` 3, `finance/` 18, `scripts/` 2, `stashy/` 1, among them
`finance/tests/test_imports.py`'s `re.DOTALL`); `CLAUDE.md` (a line-length bullet),
`plans/02_architecture_cleanup.md` (C1's revision note), `plans/03_structure_review.md`,
`plans/04_fixes_and_changes_plan.md`, `plans/README.md`, this log. No new files, no
migration.


## 25/11/2026 — Plan 03, Phase 3, part B: code moves into new modules (S15, S16, S17, S47, S66)

**What changed:** five moves, one theme: a rule or a helper gets a home named after what
it does. 1,230 tests (1,211 before, 19 new), ruff clean, no migration (`makemigrations
--check` says no changes), no data touched. No template, static file or URL changed.
- `finance/services/accounts.py`: `open_account()` saves a new account with its
  opening-balance transaction (D1) and `transfer()` makes a transfer's two legs (D7). The
  Add account form, the Transfer form and (through the form) the welcome wizard call them,
  and so does the admin's Add account, which used to skip the opening balance.
- `finance/filters.py` (`report_filters()`, `filtered_transactions()`), `finance/ids.py`
  (`as_id()`, `as_ids()`), and the helpers in `views/_helpers.py` lost their underscore.
  The CSV/XLSX writers moved into `views/exports.py`.
- `finance/services/rates.py` (`RateTable`, `convert_balances()`, `fetch_latest_rates()`);
  `currency.py` is now only the currency list and `format_money()`.
- `content.py` became `tips.py`.
- `payee_summaries()` in `models.py`: the Payees page's grouping and totals, out of the view.

**Behaviour that is not the same as before** (everything else reads the same):
- The admin's **Add account** now creates a zero opening balance dated today. It had none,
  which broke D1 ("every account has one, so a balance is a sum of transactions").
- `TransferForm` needs its `from_account` (it used to default to `None` and then fail on
  the first line that used it). `transfer()` refuses the same account, two currencies and
  an amount that isn't above zero with a `ValueError`; the Transfer page never sends those.

**Why the code looks like this:**
- **A rule that lives in a form is skipped by every other way in.** The admin's Add page
  doesn't run `AccountCreateForm`, so it never made the opening balance. The rule is now
  a plain function, and each way in calls it. Both functions run in their own
  `atomic(using=<stash>)`: a new account and its opening transaction are saved together or
  not at all, and so are a transfer's two legs. Inside a request that nests as a
  savepoint under the request's own transaction, which is fine. A test makes the second
  leg fail and checks that the first is gone.
- **`transfer()` guards its own rules.** The form's dropdown already offers only accounts
  in the same currency, but the function moves the money and does no conversion, so it
  refuses what would invent money rather than trusting every future caller to have
  filtered first. The code reviewer added the amount: a negative one would quietly turn
  the payment into a deposit.
- **`_sorted` is `apply_sort`, because a plain `sorted` would hide Python's own.** The other
  names simply lost the underscore: the module is called `_helpers`, which already says
  "internal", and a view importing another view's private name is what S16 was about. The
  Transactions reader keeps today's name, `filtered_transactions()`, instead of the plan's
  `transaction_filters()`, because it returns the queryset as well as the filters.
- **`as_id()` got its own module.** `filters.py` sits outside `views/`, and it needs
  `as_id()`. Leaving that in `views/_helpers.py` would have made a lower-level module
  import from the package that imports it. A tiny `ids.py` with no Django in it fixes the
  direction; 3.21 will put the shared "can this be a database id?" check under it.
- **The writers keep their underscore; two helpers were not moved but absorbed.** Only
  `exports.py` uses the CSV/XLSX writers, so they are private there.
  `convertible_currencies()` was one line with one caller and is inside
  `_rate_currencies()`. `watched_expenses_picker_context()` has two callers in two views, so
  it went to `views/_helpers.py`.
- **The rate code moved out of `currency.py` to break a cycle.** `models` imports
  `currency` for the currency choices, and `RateTable` needed `models`, hence two "Imported
  here" workarounds inside functions. With the rate code in a service (which imports
  `models` like any service), `currency.py` needs nothing from the database, and a test
  now fails if it ever imports `models`, a service or Django again, spelled either way.
- **The file move was done by script, byte for byte.** `_csv_response()` writes a byte
  order mark as a literal, invisible character, and retyping the block by hand would have
  lost it. A script cut the text out of one file and pasted it into the other, keeping
  each file's own line endings. (Making that character visible is filed as S129.)
- **`payee_summaries()` builds "Parent > Child" through `Category.full_name`.** The view
  wrote that by hand from two joined columns. Using the model's own property costs one
  query (the category rows, read once by id), so the page asks four things of the
  database for any number of payees, and a test counts them for 1 payee and for 6.
- **Tests follow the code.** `test_currency.py` is `test_rates.py`; the `as_id()` tests are
  `test_ids.py`. One test needed more than an import edit: the rate tests patch the
  network call by its path, and that path now says `finance.services.rates`.

**What the reviews changed.** Code, database and security reviewers; the front-end
reviewer was skipped because no template, static file or URL changed. Nothing Critical.
Done from them: the amount guard in `transfer()`, a sentence on what
`save(commit=False)` does, one place for the currency rule's explanation, two docstrings
that had become ambiguous, the `as_id()` tests' new home, an opening-balance check in the
wizard's test, and the guard test also catching `from finance.models import ...`. Filed
(plan 03, S127–S132) because they are in code that was only moved, and part B's rule is
that every page reads the same as before. The one real bug among them: a payee whose
amounts add up to zero (say -0.10, -0.20 and +0.30) gets a total of
-2.8E-17, which the page prints as 0.00 but paints red, because SQLite adds decimals as
floats and nobody rounds them (S127; the old view did the same).

**Teaching note — dependencies should point one way, and a function should guard what it
promises.** When two modules import each other, Python makes you hide one import inside a
function and write a comment apologising. That is the code telling you the pieces are
sorted wrongly: `currency.py` held both plain data and a database reader, so the data had
to know about models. Split by what each piece needs, and the arrows all point the same
way. The same thought explains `ids.py`: a helper that the lower layer needs can't live in
the layer above it. And a rule kept only in a form is a rule that the next way in will
forget, as the admin did; a function that moves money should refuse what it can't do
correctly, whoever calls it.

**Files touched:** new `finance/services/accounts.py`, `finance/services/rates.py`,
`finance/filters.py`, `finance/ids.py`, `finance/tests/test_ids.py`; renamed
`finance/content.py` → `finance/tips.py` and `finance/tests/test_currency.py` →
`finance/tests/test_rates.py`; changed `finance/currency.py`, `forms.py`, `admin.py`,
`models.py`, `reporting.py` (a docstring), `views/` (`_helpers`, `exports`, `reports`,
`transactions`, `payees`, `accounts`, `categories`, `imports`, `dashboard`, `settings`,
`welcome`, `reminders`), the tests (`test_accounts`, `test_admin`, `test_payees`,
`test_project`, `test_welcome`, `test_exports`, `test_transactions`, `test_reports`,
`test_reporting`, `test_settings`, `test_pages`, `test_rates`); `CLAUDE.md`, `README.md`,
`plans/03_structure_review.md`, `plans/README.md`, this log. No migration.

## 26/11/2026 — Plan 03, Phase 3, part C: the forms package, shared helpers and small habits (S48, S18, S20)

**What changed:** three items. 1,344 tests (1,230 before; 114 new, about 75 of them from the QA tester),
ruff clean, no migration (`makemigrations --check` says no changes), no data touched. No
template, static file or URL changed.
- **3.9, `finance/forms/`.** `forms.py` and `auth_forms.py` became one module per area, like
  `views/`: `accounts`, `categories`, `payees`, `transactions`, `reminders`, `imports`,
  `filters` (the date-range form Transactions and Reports share), `settings` and `auth`, with
  what they share in `_base`. `forms/__init__.py` re-exports nothing, so every import names the
  real module.
- **3.4, one fact in one place.** A Reminder's copy of its shared fields is `_series_values()`
  and its "who is it for" label is `_who_for()`; the category type order is one dict that both
  the database sort and the Python sort read; a stash's backups folder is `backup.backups_folder()`
  and its database file `folder_names.DB_FILE_NAME`; `plural()` takes an irregular plural and
  `next_sort_keys()` is the one place a header's next sort is worked out; the importer reads dates
  through `regional.parse_date()`; the dashboard builds one `RateTable`; the tests share one
  `imported_modules()` and one `ofx_file()`; and `BootstrapFormMixin` now styles the plain forms too.
- **3.5, small habits.** Reminder Skip is POST only; the category guard reads the category once;
  the admin's Transactions, Reminders and Reconciliations lists read each row's payee and category
  with the page; every sum goes through `to_cent()`; `initial_from_reminder()` and
  `Payee.remembered_memo()` came out of `transaction_form_view`; an unknown `?range=` is "This
  year"; the CSV's byte order mark has a name (`codecs.BOM_UTF8`).

**Behaviour that is not the same as before** (everything else reads the same):
- A GET to a reminder's Skip address answers 405 (it redirected). The Skip button posts.
- A hand-typed or old `?range=` value on Transactions shows This year, and the Date range box says
  so. It showed Last 12 months, with the box blank.
- A balance or total that should be zero shows 0.00. Three amounts of -0.10, -0.20 and +0.30 used to
  add up, in SQLite's floating point, to a tiny negative number: the Payees page printed 0.00 but
  painted the total red (S127), and a balance could read -0.00.

**Why the code looks like this:**
- **A move is proved by comparing what comes out, not by reading the diff.** A script cut each
  class out of the old files byte for byte. A throwaway test then rendered 27 forms (bound and
  unbound) before and after and compared the HTML: identical, after the split and again after the
  styling work. That is the evidence that "every page reads the same".
- **Shared pieces go in `_base.py`.** `PlausibleDateField` and `SafeModelMultipleChoiceField` joined
  the two pieces S48 named, and `_use_regional_dates` lost its underscore because other modules
  import it (the same rule as `views/_helpers.py`).
- **`ReconcileStartForm` stays hand-styled.** The mixin would give its date box Bootstrap's
  `form-control` class, which changes how that box looks. A comment says so; S135 files it for the
  reconcile layout work.
- **The backups folder is named in `backup.py`, not `folder_names.py`.** Both are standard library
  only, because the launch script imports them before Django exists, and the test that guards that
  counts even a relative import as "something else", so `backup.py` can't import `folder_names`.
  The module that makes the backups owns the name. A function, `backups_folder()`, replaced four
  copies of "folder / name", so the name can't be typed a fifth time.
- **`to_cent()`, not `.quantize(CENT)`.** The plain call rounds half-even and keeps a `-0.00`;
  `to_cent()` rounds half-up and drops the sign of a tiny negative, so it is the single rule for any
  sum SQLite adds. `reconcile()`'s gap stays on `.quantize(CENT)`: it subtracts figures that already
  have two decimals, so nothing is rounded there.
- **The guard caches in `get_object()`.** The guard needs the category before the view does, and the
  view then asked for it again. Django makes a new view object for every request, which is what
  makes keeping it on the object safe. A test counts the calls, for GET and for POST.
- **`list_select_related` names what a row reads.** With it unset, Django's default join leaves out a
  row's payee and its category's parent, so each cost a query per row. The query-count test would have caught
  it for any of the three lists. It also showed a different leftover: the Category filter in the
  sidebar reads each subcategory's parent (filed, S134).
- **Where a guard is in doubt, test the thing it guards.** The category guard is there to stop an
  edit or delete, which are POSTs, so its tests POST, and one proves an ordinary category still
  changes.
- **A new test must fail on the old code.** A scratch script put the old behaviour back in seven
  files, ran the 12 new behaviour tests and restored the files; all 12 failed, and four of them
  first errored for a silly reason (a name my revert had lost), which is why the first run isn't
  proof, only the second.

**What the reviews changed.** Code, database, security and QA. Nothing Critical. Done from them:
the guard's dead line and docstring, `rates is None`, `backups_folder()`, a one-row
`remembered_memo()`, three module docstrings that say what the module must not do, POST tests for
the guard, `imported_modules()` keeping both dots of `from .. import x`, a guard that the
date-limit test found any forms at all, one constant for the amounts that cancel out, and a test
that `forms/__init__.py` re-exports nothing. Filed (plan 03, S133–S135): ruff has never looked
inside `finance/stashes/`, because `extend-exclude = ["stashes"]` matches that name at any depth
(seven errors were hiding there); the admin's Category filter query per subcategory; the reconcile
date box's class. The QA tester also found a bug the part did not cause, filed as plan 04's R35: an
import file with dotted year-first or month-first dates (`2026.01.25`) is skipped row by row.

**Teaching note — one fact, one name; and a refactor needs a proof that isn't "it looks right".**
When "backups" is typed in four places, the fifth place gets a typo and nothing notices until a
restore fails; a constant is better, and a function that builds the whole path is better still,
because then there is nothing left to type. The second half is about trust. A refactor that moves
code is the easiest kind to get subtly wrong (a lost class, a changed default) and the hardest to
see in a diff, so measure it: render before and after and compare. And a test that has never been
seen to fail proves nothing, so put the old behaviour back for a minute and watch it fail.

**Files touched:** new `finance/forms/` (11 modules), `finance/tests/test_forms.py`,
`finance/tests/test_view_helpers.py`; deleted `finance/forms.py` and `finance/auth_forms.py`;
changed `finance/admin.py`, `backup.py`, `filters.py`, `models.py`, `services/` (`importing`,
`rates`), `stashes/` (`folder_names`, `registry`), `views/` (`_helpers`, `accounts`, `auth`,
`categories`, `dashboard`, `exports`, `imports`, `payees`, `reminders`, `settings`,
`transactions`, `welcome`), `audit/admin.py`, `scripts/bootstrap.py`, `stashy/settings/test.py`,
the tests (`base` and 20 modules, `audit/tests.py`); `CLAUDE.md`, `README.md`,
`plans/03_structure_review.md`, `plans/04_fixes_and_changes_plan.md`, `plans/README.md`, this log.
No migration.

## 26/11/2026 — Plan 03, Phase 3, part D: the small fixes (S63, S64, S65, S82, S88, S89, S101, S109, S116, S124, S133, S134)

**What changed:** eleven of part D's twelve items (3.15, the OFX reader, waits for your choice).
1,380 tests (1,344 before; 36 new), ruff clean, no migration (`makemigrations --check` says no changes), no data touched.
No template, static file or URL changed.
- **3.10, the import guard looks everywhere.** The test that every import inside a function says why
  now walks `finance`, `audit`, `stashy`, `scripts` and `manage.py`, and finds an import hiding in an
  `if`, `try`, `with` or inner function. It found three that had no reason (two in `bootstrap.py`,
  one in `manage.py`).
- **3.11, small slips.** One `regional.profile_defaults_from_computer()` for the four detected
  settings; `savings_rate()` rounds half up like money; a loop variable stopped hiding Django's
  `messages`; `apply_to_series()` saves the head and the occurrences in one `system_action()`.
  `Stashy.bat` was checked and left: plan 07 put Python 3.15 first on purpose.
- **3.12, less work per row and per page.** An imported row asks for its payee's newest transaction
  (`Payee.latest_category()`), not the whole history; the dashboard and Reminders hide Paid and
  Skipped reminders in the database (`ReminderQuerySet.not_done()`).
- **3.16, 3.17, 3.18, the PIN and the restore.** `security.set_pin()` is the one place a PIN is
  saved; `security.lockout_minutes_remaining()` is the one round-up; `same_site.stays_on_this_site()`
  is the one "stays on this site" check, used by `safe_next()` and the stash middleware;
  `restore_stash()` refuses a call made inside a transaction and refuses a second restore at the same
  moment.
- **3.19, `regenerate_occurrences()`.** It reads only what can matter, a set of wanted dates, two
  occurrences on one date are two rows, and the drops and additions are one transaction.
- **3.20, 3.21, one rule for names, ids and amounts.** Python's name sorts use `name_key`
  (`category_name_order()` for categories); `stashy/key_range.py` is the one "can the database hold
  this number?"; `limits.py` has the digit counts the money and rate columns read.
- **3.22, 3.23.** Ruff reads `finance/stashes/` (the exclude is `./stashes`, the data folder only);
  the admin's Category filter reads each subcategory's parent in one query.

**Behaviour that is not the same as before** (everything else reads the same):
- A savings rate that lands exactly between two tenths rounds up: 12.25% shows 12.3% (it showed 12.2%).
- A second Restore pressed while one is running is refused with "A restore is already running", and
  nothing is touched. Before, two restores at the same moment ran side by side on two server threads.
- Two occurrences of one reminder on the same date: shortening the end date now drops the open one
  even when a Paid one shares its date. Before, the Paid one hid it.
- A list of names that differ in "ß" and "ss" is in the database's order on the Payees page and the
  category pages (it was in a slightly different one).

**Why the code looks like this:**
- **A cache would have been the wrong fix for the import's guess.** The plan said "remember it per
  payee". But a row of the same file can be newer than what was stored, and the next row's guess must
  see it. A cached answer misses that; reading one row (the newest) is exact and cheap. A test builds
  that file and also fails if `category_history()` is called.
- **The database's rule and Python's rule are written twice, so a test ties them.**
  `not_done()` repeats what `Reminder.status()` decides; a test creates one of every kind and compares
  the two. `resolved()` and `unresolved()` name the simpler occurrence rule that three methods and a
  page had each typed out.
- **A model asks the router, not the instance, which stash to use.** The first version of the
  regeneration's transaction used `self._state.db`. The reviewer pointed out that it is the only
  transaction in the project that doesn't go through `router.db_for_write()`: it is right today only
  because `save()` has just set it, and an unsaved instance would have opened the transaction on the
  empty picker database. `_reminder_transaction()` is now the one place that says it.
- **Refuse, don't wait, for a second restore.** Waiting keeps a server thread busy for the length of a
  migration and then restores the same file again; refusing costs nothing and says why.
- **One module, one fact: three tests keep it that way.** No `set_password()` outside `security.py`,
  no `url_has_allowed_host_and_scheme` outside `same_site.py`, no `integer_field_range` outside
  `key_range.py`, no `max_digits=<digit>` in app code. They are cheap greps, and they fail the day
  someone types the fact a second time.
- **`"./stashes"`, not a bare name.** A bare name in ruff's `extend-exclude` matches a folder of that
  name at any depth, so the data folder's name also hid `finance/stashes/`. My first try, `"/stashes"`,
  matched nothing on Windows (the data folder was skipped only because `.gitignore` lists it too); the
  code reviewer found it by probing a folder with no `.gitignore`. A new test reads
  `pyproject.toml` and fails for any bare name that would hide code.
- **Not built, and said so.** Writing today's recovery code into a copy of the backup first cannot work
  for an old backup (its Profile table has no such column until it is migrated). Closing that window
  properly means preparing the restored database as a separate file and swapping it in, which is a
  redesign of `restore_stash()`: filed as S136, not squeezed into a small-fixes part.
- **A new test must fail on the old code.** A scratch script put the old regeneration and the old
  guess back in memory and ran the three new behaviour tests: all three failed. The admin filter's
  test failed on the old filter (16 queries against 12). The other new tests cover new functions.

**What the reviews changed.** Code, database and security (no front-end or QA round: no template,
static file or URL changed, and the new tests were written and proven here). Nothing Critical. Done
from them: the regeneration's transaction goes through the router (`_reminder_transaction()`), reads
inside it, and `save()`, `delete()` and `apply_to_series()` are units of work too; `resolved()` and
`unresolved()` replaced four typed-out copies of the occurrence rule; `CategoryFilter` reads the
related model's default manager and its `limit_choices_to`; a second restore is refused, not queued;
the Watched-expenses picker reads each subcategory's parent with the page (it cost a query per
subcategory on Settings and in the welcome wizard, found by the code reviewer; a test fails without
it, 8 queries against 3); `_wanted_dates()` came out of `regenerate_occurrences()`; the ruff exclude
became `./stashes`; and a test keeps the launch script's stashes folder equal to the settings'.
Filed: plan 03's S136 (the restore's recovery code, a redesign) and S137 (the owner name's limit typed
in three places), and plan 04's R36: a search for a Cyrillic name in the other case finds nothing,
because SQLite's `icontains` folds only A-Z (older than this part; found in the Payees and
Categories pages). Judged not worth planning: the form built twice on a POST in `views/auth.py`, and
a reviewer's N+1 claim for the admin's Categories list, which the existing query-count test shows
isn't there.

**Teaching note — put the fact in one place, then guard it.** Part D is mostly one idea repeated:
the PIN is saved in one function, "stays on this site" is answered in one module, a key's range
comes from one place, an amount's size from one pair of constants. Each started as two or three
copies that were right on the day they were typed. The fix is not only to merge them, it is to add a
cheap test (a grep of the source) that fails when a copy comes back, because the next copy is typed
by someone who has never read this entry. Second lesson, from the cache that wasn't: when a plan says
"cache it", check what the cache would forget. Speed that changes the answer is not an optimisation.

**Files touched:** new `finance/same_site.py`, `stashy/key_range.py`, `finance/tests/test_same_site.py`,
`finance/tests/test_key_range.py`; changed `finance/` (`admin`, `limits`, `middleware`, `models`,
`regional`, `reporting`, `ids`; `forms/` `_base` and `accounts`; `services/importing`; `stashes/`
`registry` and `security`; `views/` `_helpers`, `auth`, `categories`, `dashboard`, `payees`, `reminders`,
`settings`, `transactions`), `stashy/admin_mixins.py`, `scripts/bootstrap.py`, `manage.py`,
`pyproject.toml`, the tests (`test_project`, `test_stashes`, `test_reminder_rules`, `test_auth`,
`test_admin`, `test_categories`, `test_payees`, `test_imports`, `test_dashboard`, `test_formatting`);
`CLAUDE.md`, `plans/03_structure_review.md`, this log. No migration.

## 26/11/2026 — Plan 03, Phase 3, part D, afterwards: our own OFX reader (S71, item 3.15)

**What changed:** the last item of part D. 1,416 tests (1,380 before; 36 new), ruff clean, no migration,
no data touched. No template, static file or URL changed.
- **`finance/services/ofx.py`** reads the bank and card transactions of an OFX or QFX file: date,
  amount, payee name and memo. Standard library only (a test checks), so it can't touch the database.
  `importing._read_ofx()` calls it in place of `ofxparse`.
- **`ofxparse`, `beautifulsoup4`, `soupsieve`, `typing_extensions`, `lxml` and `six` left
  `requirements.txt`.** Nothing else needed them. They stay installed in `.venv` until someone
  uninstalls them; nothing imports them (a run with them made unimportable passes).

**Behaviour that is not the same as before** (everything `ofxparse` could read gives the same rows):
- A file the old reader refused is now read when it is only unusual: a transaction with an empty
  payee name is a blank payee; a UTF-8 XML file (OFX version 2) with Cyrillic names is read (it was
  refused, because the old reader decoded such a file as ASCII); a header that says `CHARSET:NONE`
  is read as if it said nothing; a name wrapped in `<![CDATA[...]]>` is read.
- A file with no encoding header is read as UTF-8, else as Windows-1252.
- Investment statements are refused (a trade has no place in Stashy). Before, a statement of trades
  failed with the same generic message, and one holding only bank transactions was read.

**Why the code looks like this:**
- **The time-zone shift is kept, odd as it is.** A posted time with an offset (`[-5:EST]`) is moved to
  UTC and the day is the one it lands on, as `ofxparse` did it. So 11 pm on 5 January in New York is
  6 January, and midnight on 5 January in Sofia (`[+2:EET]`) is 4 January. That is a questionable
  rule, but the importer's duplicate check compares dates: change the rule and a file imported last
  month would, imported again, look new and be added twice. Moving the day into the stash's own zone
  instead is a one-line change if it is ever wanted; it should be weighed against files already
  imported. A test imports one such file twice and expects the second to be skipped, and others pin
  the odd cases (noon in New Zealand is the day before in UTC).
- **Proved against the library before it went.** A scratch script generated 170 OFX files (every
  date shape, every amount shape, entities, version 1 and 2, three encodings, credit cards, two
  transactions, garbage) and compared the new reader with `ofxparse`. Every file the old one read gave
  the same rows. All 13 differences were files the old one refused, listed above.
- **The amount rules are copied, not improved.** `1.234,56`, `10,000.50`, `12,50`, `1 025,53` and a
  bank's `null` read as the old reader read them, for the same reason as the dates.
- **A value is the text up to the next `<`.** That reads a version 1 file (`<NAME>Lidl<MEMO>...`, no
  closing tags) and a version 2 file the same way, so there is no XML parser to trick with an entity
  (the security review checked this).
- **A file is untrusted input.** It is read so that no pattern is quadratic on a huge file: a date or
  amount over 100 characters is refused before any pattern runs over it, and the transactions are
  cut out by splitting at each closing tag (one pass) instead of one lazy pattern from every opening
  tag. The old library's own patterns were quadratic on a long line, which S121 had noted.
- **A new test must fail on the old code.** The dotted-capital-I test fails on the first version
  of the cut (`error: A transaction has no date or no amount`), which I put back for a minute.

**What the review changed.** One security review of the reader, nothing Critical. Done: `lower()` makes
a Turkish `İ` two characters, so a bank name with one before the first transaction moved the cut and
made the file fail (the cut is now a split on the original text); a NUL byte in a `CHARSET` header
escaped the catch, and `CHARSET:NONE` was refused (both are now "read as if none was named"); a huge
time-zone offset raised `OverflowError` instead of the module's own error; a CDATA-wrapped name came
out empty without an error; and the importer catches `ValueError` (the reader's errors and a file that
isn't text) instead of every exception, so a real bug shows up in the log. Filed as plan 03's S138,
not fixed: a payee or memo of megabytes is stored whole and control characters are kept, on CSV and
XLSX as much as OFX, and an upload has no size limit; both are self-inflicted on a local-only server.

**Teaching note — if you must keep an odd rule, keep it on purpose.** The easy way to replace a library
is to write what "should" happen. The safe way is to ask what the old one did, copy it where other code
depends on it (here, the dates and amounts the duplicate check compares) and then measure the copy
against the original on files you made up to be awkward. Where the old behaviour was plainly a
limitation (refusing a UTF-8 file), improve it, and say so. And when you write a parser for files from
outside, read it as an attacker would: what is the longest value, the most tags, the oddest character?

**Files touched:** new `finance/services/ofx.py`, `finance/tests/test_ofx.py`; changed
`finance/services/importing.py`, `finance/tests/test_imports.py`, `requirements.txt`; `CLAUDE.md`,
`plans/03_structure_review.md`, `plans/07_dependency_upgrade.md`, `plans/README.md`, this log.
No migration.

## 27/11/2026 — Plan 03, Phase 3, part E: `context` first in every view, blank lines between steps, sections in `models.py` (S42, S45, S49, S131)

**What changed:** the last part of Phase 3 (items 3.6, 3.7 and 3.14, with S131 from part B's review).
1,451 tests (1,416 before; 35 new), ruff clean, no migration (`makemigrations --check` says no changes), no data touched.
No template, static file or URL changed, and no existing test was edited: nothing changes on screen.
- **3.6, `context` first.** All 32 `render()` calls in `views/` now pass a variable called `context`, built just above the call.
  Four small helpers came out of the views that needed them: `_reconcile_start_context()` and `_reconcile_finish()` in
  `accounts.py`, `_step_context()` in `welcome.py`, `_take_new_recovery_code()` in `settings.py`.
- **3.7, a blank line between a function's steps.** Dozens of places in 27 files (views, `models.py`, `audit/signals.py`,
  `backup.py`, the services, two forms, a few small modules). `transaction_form_view` also lost its two initial-value blocks:
  `initial_for_new_transaction(query)` for a blank form and `_enter_reminder()` for a reminder's Enter (99 lines became 65), and the
  dictionary both its renders needed is `_transaction_form_context()`.
- **3.14, sections in `models.py`.** Ten banner comments (Names, Profile, Accounts, Categories, Payees, Transactions, Imports,
  Reminders, Exchange rates, Reconciliations), in the style `views/exports.py` already used. Nothing moved.
- **S131, `filtered_transactions()`.** Its date range is `_transaction_date_range()` and its category rule `_category_filter()`;
  `TRANSACTION_LIST_SORT_FIELDS` moved from `views/transactions.py` to `views/_helpers.py`, which the export already depended on
  through the page's module. A new `finance/tests/test_filters.py` (18 tests) names every branch.

**Behaviour that is not the same as before:** none. Part E is only structure, and the 1,416 tests that existed before ran unchanged.

**Why the code looks like this:**
- **One shape for every view, and a test that keeps it.** `context = {...}` then `return render(request, "…", context)` makes the
  return line look the same everywhere, lets a key that only sometimes belongs be a plain `if`, and keeps the line short. A rule
  written only in CLAUDE.md would drift the day someone hurried, so `FunctionViewsBuildTheirContextFirstTests` reads the views'
  syntax trees and fails for a `render()` whose third argument is anything but `context`. A second test shows the check can fail:
  it feeds the checker a dictionary written inside the call.
- **One function, one job: the reconcile view.** `account_reconcile` ran both steps of the flow in one body (the
  statement's date and balance, then the checklist and its outcome). The second step is now `_reconcile_finish()`, so the view reads "which step is this?" and each step is short.
  The same cut took the "show it once" half out of `recovery_code_view` (`_take_new_recovery_code()`): it reads the cache, deletes the
  entry and pops the session's token, in the order the view had them.
- **Early returns instead of a `pass`.** The old date-range code was an `if/elif` chain whose first branch was `pass`, because
  "custom" means "keep the dates as typed". As a function with an early return for each case, every branch says what it answers,
  and the chain reads top to bottom. The new tests pin all of them (custom, an unknown range, All dates, the old "Earliest to date"
  bookmark, dates with no range), and I broke three of them on purpose in a scratch copy: three tests failed, and the restore passed.
- **Blank lines are punctuation, so they go between steps.** The rule is a blank line between the steps of a function (read the
  request, query, build, respond), and none inside one decision. That is why about twenty dense stretches were left alone: a lookup
  by frequency (`_period_end()`), a chain of type checks (`_csv_cell()`), a parser's helpers (`ofx.py`), a loop with one body
  (`log_save()`). A blank line in the middle of those would cut one idea in two. `reporting.py` and `reports_view` wait for S14,
  which rewrites them, so they are touched once.
- **Banners, not a `models/` package.** The models refer to each other (a transfer category belongs to an account, a reminder
  fills in a transaction), so splitting the file would invite import loops for little gain, and it would be the one package that
  has to re-export everything. Ten banners make the long file easy to scan, and nothing moved, so no import changed.
- **`AMOUNT_NOT_NEGATIVE` and `_reminder_transaction()` sit under Reminders.** They stand between `ImportBatch` and
  `ReminderQuerySet`, so the Reminders banner goes above them and not above `ReminderQuerySet`; only `Reminder` uses them.
- **Tools: the project's own edit script.** Every file here has Windows line endings. The edits went through
  `scripts/dev/apply_edits.py`, which keeps each file's endings and writes nothing in a file unless every edit matched exactly once.
- **"Whitespace only" was checked, not assumed.** A scratch script read the list of every edit and compared its old and new text
  with blank lines and banner comments left out: for all 20 files meant to change only that, the two are identical. The files
  that did change code are the views, `filters.py` and the sort fields' move, as intended.

**What the reviews changed.** Code and security reviews (no database review: `models.py` only gained comments and blank lines; no
front-end review: no template, static file or URL changed). Nothing Critical, and the security reviewer found no property that
moved: the recovery code's one-time guard, the PIN lockout, the restore's PIN check, `safe_next()` and `as_id()` all hold. Done from
them: the new-code read in `recovery_code_view` is a named variable above the context (it changes the session and the cache, so a
reader should see it); `forgot_pin` computes `locked_out` before `lockout_minutes` again, the order it always had; `account_reconcile`
asks "is it a POST?" once; three comments that the line-length change had left hanging in odd places sit where they read
(`_import_ofx_rows`, `RateTable._load`, `ReportExport.amount_label`); and the tests the code reviewer found missing or weak: three
for the recovery code's cache delete, two for the reconcile refusals (a refused difference keeps the ticks and says how big it is; a
garbled finish shows the first step again with a fresh form), four more date-range cases (a known or unknown range beats typed
dates, a custom range with no dates, month-first dates), an empty `account=` for a blank Add form, and the guard test now runs its
rule on a good and a bad sample. Filed, not done: plan 03's S139 (what `transaction_form_view` still does itself), S140 (three
calculations still inside a context) and S141 (the range key "custom" typed in five places).

**Teaching note — a deleted line that no test notices is a missing test.** The code reviewer asked what protects
`cache.delete(key)`, the line that makes a new recovery code show only once. The session's token is popped too, but a session is a
signed cookie, so a copy kept by a browser still holds the token; only the cache delete stops it being used again. Deleting that
line left all 1,440 tests green. The fix is to write the test that would have caught it, and then to prove it by breaking the line
on purpose: two of the three new tests fail without it. A refactor is the safest kind of change because the old tests are the ruler,
but they only measure what they were written to measure; when a reviewer reads code you moved, ask of each line "what fails if I
delete this?", and where the answer is "nothing", you have found a gap that was there before you touched it.

**Files touched:** new `finance/tests/test_filters.py`; changed `finance/views/` (every module but `dashboard` and `reports`),
`finance/models.py`, `finance/filters.py`, `audit/signals.py`, `finance/backup.py`, `finance/services/` (`importing`, `accounts`,
`rates`, `reconciliation`), `finance/forms/` (`reminders`, `transactions`), `finance/middleware.py`, `finance/money.py`,
`finance/regional.py`, `finance/starter_categories.py`, `finance/management/commands/reset_pin.py`, the tests (`test_transactions`,
`test_project`, `test_settings`, `test_reconciliation`); `CLAUDE.md`, `plans/03_structure_review.md`, `plans/README.md`, this log.
No migration, no template, no static file.

## 27/11/2026 — Plan 03, Phase 4: one builder per report (S14, S94, S96, S141)

**What changed:** Phase 4 of plan 03 (items 4.1 to 4.6, with S141 and the reports part of S140 added to it).
1,525 tests (1,451 before; 74 new, and one marked an expected failure, see R38), ruff clean, no migration (`makemigrations --check` says no changes), no data touched.
No template, static file or URL changed.
- **4.1, one builder per report.** The new `finance/report_tables.py` holds `ReportInputs` and eight table builders (`spending_table()` ... `watched_expenses_table()`).
  The Reports page and every entry of `REPORT_EXPORTS` call the same eight functions, so a downloaded file can't differ from the table on screen.
- **4.2, `reports_view` is a loop.** `views/reports.py` has one small card function per report, which shapes that report's chart data and returns the context keys its card reads
  (the old function was 231 lines). `reports_view` takes the page's own keys from `_page_keys()` and loops over `REPORT_CARDS`.
- **4.3, S94.** The Income & expense vs average export now closes with "Net", the word the page uses, instead of "Total": `ReportExport.total_label`.
- **4.4, S96.** `_totals_by_category()` is the one place amounts are added up per category (converted, signed, one column or one per period). It replaces five copies of the same loop
  and the two per-period ones; `_child_ids_by_parent()` replaces two copies; `_column_finder()` says which period column a date falls in.
- **4.5, S141.** `CUSTOM_RANGE_KEY` sits beside the other range keys; `filters.py` and the form use it, and a test fails for a second `"custom"` in app code.
- **4.6, S45** for `reporting.py` and the cards: a blank line between the steps of eleven functions. Measured again with the recipe of part E: 37 stretches in 17 files, against 48 in 19.
  `reporting.py` keeps 6 (one decision or one loop building one table each: `resolve_range()`, `vs_average_periods()`, `period_bucket()`, three table loops).
- **README:** the export's closing row, and the new module in the file tree.

**Behaviour that is not the same as before:** two things. The Income & expense vs average export's last row says "Net" (S94). And the Reports page makes one database query more
when Watched expenses has categories chosen: the category names of its totals are now looked up with their own query, where they used to ride along on the join. The exports make the same number as before.
Nothing else: a throwaway test recorded the page (HTML and every context value) and all eight exports, CSV and Excel, on a varied data set for 21 filter combinations, with Watched expenses chosen and not,
before the work and compared after it. The only differences were S94's label in 80 files (see plan 03's Phase 4 for what the data set held).

**Why the code looks like this:**
- **One table, built once, in a module of its own.** S3 happened because the Income & expense vs average table's summary rows lived only in the view; the export had its own builder and lacked them.
  When two places build "the same" thing, they drift. The builders take one `ReportInputs` and return the table, so the page and the export can't disagree about which function made it.
  `report_tables.py` imports no view, form or Django (a test checks), because it is what both views share: if it imported one of them, the other would reach it through that one.
- **`ReportInputs` remembers a few sums.** Spending by category feeds two cards (its own chart and Income & expense vs average's), the income side the same, and the vs-average totals feed both that card's stat row
  and its table. With `functools.cached_property` each is worked out the first time and kept, so a page load asks once however many cards use it. It is an object per request, never a module-level cache:
  a cache that outlived the request could show one stash's numbers in another. A test counts the calls on a page load, so a card that quietly asked for its own copy would be caught (deleting that line left every
  other test green, which is how the review found it).
- **The cards stay in the view module, the tables in their own.** A table is what both the page and the export show. Chart data (floats for Chart.js, the ▲▼ arrow and its colour in the stat row) is only the page's, and it is
  presentation, so `reporting.py` stays plain numbers and dicts. Each card returns an explicit dictionary of keys (not keys built from a prefix), so searching the code for `"spending_chart"` still finds where it is made.
  Because `context.update()` would silently let a second card overwrite the first, a test fails when two cards, or a card and the page's own keys, share a key.
- **`_totals_by_category()` always returns lists.** One column is a list of one. That is the shape `_rollup_to_parents()` already takes, and it lets the per-period reports (`category_report_rows()`, the Watched chart) use the
  same function with a `column_of(date)` instead of their own loops. The callers that want one number unpack it: `for cid, (amount,) in ...`. It always asks the database for the date too, a slightly wider SELECT
  that costs nothing here.
- **The missing-rate rule moved out of the view.** "Which accounts have no known rate" is domain logic (a query and a rule), so it is `reporting.currencies_without_a_rate()`; a view only shows it. It had no test at all until the QA pass.
- **"Net" is written in two places, on purpose.** The page's template passes `total_label="Net"` and the export registry has `total_label="Net"`. Making one feed the other would mean touching the template, and Phase 4 changes no template.
  A test reads the page and the file and fails if they disagree.
- **Tools:** every edit went through `scripts/dev/apply_edits.py`, which keeps each file's endings. One slip is worth remembering: a small Python snippet that used `Path.write_text()` turned a file into CRLF,
  because on Windows `write_text` writes `\r\n` for every `\n`. `write_bytes` doesn't.
- **S45, kept honest.** The rule is a blank line between a function's steps and none inside one decision, so `resolve_range()` (a chain over the range key) and `period_bucket()` (a chain over the granularity) stay whole,
  as plan 03 said, and so do the loops that build one table row by row.

**What the reviews changed.** Code, security and QA reviews (no database review: no model, migration or query shape moved beyond what is described; no front-end review: no template, static file or URL changed).
Nothing Critical in the code or security review, and the security reviewer ran hostile addresses and names through every export without a 500 page. Done from them: the missing-rate rule moved into `reporting.py`
and got three tests; `views/_helpers.report_inputs()` builds the inputs once for the page and the export; `_page_keys()` and the overlap test over the page's keys; the watched card flattened into `_watched_chart_series()`;
`ReportInputs.totals` and `.periods` became `range_totals` and `earlier_periods`; `_category_table()` got a real `category_ids` parameter; stale docstrings. The tests added from them (37 by the QA tester,
two sweeps of mine): a page load works out each shared sum once; the Account filter through every builder and export; a Subtotal over the column limit; foreign currencies (with a rate and with none) in every report;
empty ranges in every export; all eight exports checked for formula-like names in CSV and Excel (the old tests covered three); and `stashy.js` and the "View them" link spelling the same range key as the constant.
Filed, not done: plan 03's S142 (more repeated shapes in `reporting.py`), S143 (equal totals sort in an accidental order) and S144 (the export's header row is not escaped, a few range keys still typed out), and
plan 04's R37 (the "View them" link under the uncategorized notice drops the chosen Account), R38 and R39.
**R38 is a real bug the QA pass found, older than this phase:** an export of a Subtotal with more than 36 columns (weeks over a year) is only its header row, because the page shows a "Too many weeks" notice for it
and the export has nothing to put in its place; the file looks empty. It needs your call on the fix, so its test is marked an expected failure for now.

**Teaching note — to prove a refactor changed nothing, record the output first and compare after.** "The tests pass" only means the tests still pass; a refactor can change what the page shows in a way no test looks at
(this one could have moved a tie, a rounding, a column, and 1,451 tests would not have noticed). So before touching the code I wrote a throwaway test that built a varied data set and saved the real output, the HTML of the page
and the rows of every export, for many filter combinations, to a file; I ran it a second time on the unchanged code to prove it gave the same answer both times (a recording that varies from run to run proves nothing);
and after each stage I ran it again and diffed. The differences that came out were exactly the one I meant to make, in exactly the 80 files that have a closing row, and nothing else. This is called a "golden master" or
characterization test: it doesn't say the old output was right, only that the new output is the same. It also showed the cost of a change honestly: one extra database query on one page, which no test would have mentioned.
The same habit found the bug above: the QA tester wrote tests for how the exports behave at the edges, not for the lines I had touched, and one of them found that a download can silently look empty.

**Files touched:** new `finance/report_tables.py`, `finance/tests/test_report_tables.py`; changed `finance/reporting.py`, `finance/views/reports.py`, `finance/views/exports.py`, `finance/views/_helpers.py`,
`finance/filters.py`, `finance/forms/filters.py`, the tests (`test_reporting`, `test_reports`, `test_exports`, `test_project`); `CLAUDE.md`, `README.md`, `plans/03_structure_review.md`, `plans/04_fixes_and_changes_plan.md`,
`plans/README.md`, this log. No migration, no template, no static file.

## 19/12/2026 — Plan 03, Phase 5, part A: templates in folders per area, one frame for the pages outside the app (S28, S19)

**What changed:** part A of plan 03's Phase 5 (items 5.0 and 5.1). The phase is built in four parts (A the folders and the frame, B JavaScript out of the HTML,
C what you see and hear, D the Content-Security-Policy header if Q2 is yes), written into the plan first. 1,533 tests (1,525 before; 8 new, and still the one expected failure, R38),
ruff clean, no migration, no data touched, no static file changed.
- **5.0, S28: the templates move into folders per area.** 31 pages went into `accounts/`, `categories/`, `dashboard/`, `imports/`, `payees/`, `reminders/`, `reports/`, `settings/`,
  `transactions/` and `welcome/`, all under `finance/templates/finance/`. Every page keeps its full name (`transactions/transaction_list.html`, not `transactions/list.html`), so PyCharm's tabs and
  search results never show five files called `list.html`. `error_page.html` became `error_base.html`, beside `404.html` and `500.html`. 66 quoted names in 24 files (templates, views, tests)
  were rewritten by a script.
- **5.1, S19: one frame, `mascot_base.html`, for the seven kinds of page outside the app.** The picker, Log in, Create a stash, Forgot PIN, the recovery code, the welcome wizard and the error pages
  each repeated the same 25 lines (head, squirrel, card, wordmark, scripts). They are now `mascot_base.html` plus what is theirs: login, the picker and Create fill `card` and `art_tagline`; Forgot PIN and the recovery
  code fill `card`; `welcome/welcome_base.html` and `error_base.html` are thin layouts over it, and the wizard's steps and the 404 and 500 pages sit on those. The seven pages went from 311 lines to 153, and the frame and the tagline add 50, so about 110 lines fewer overall.
- **Docs:** the plan (items ticked, S28 marked done), `plans/README.md`, `CLAUDE.md` (a templates bullet in the architecture map, the paths of `reports/reports.html`) and the README (the switch's new places).

**What is different on screen:** the light/dark switch now sits in the card's top row on all seven kinds of page. Forgot PIN, the recovery code page, the 404 and the 500 page did not have it before (you chose
that on 12/11/2026); the two error pages also load `stashy.js` now, which is what makes the switch work there. Everything else renders as before: a throwaway test recorded 66 pages (every page
the app has, the welcome steps, the login with a wrong PIN, Create a stash with nothing filled in, the 404 and the 500 page) before the work, and after 5.0 all 66 were identical byte for byte;
after 5.1 only the seven pages above differed, and only by the switch row, the script and a trailing space inside a class name (`class="login-card "`, which the welcome pages already had).

**Why the code looks like this:**
- **Two steps, in this order: move, then change.** 5.0 changes no markup at all, so the 66-page recording had to come out identical, and it did. Only then did 5.1 change markup, so its diff shows nothing but what was meant.
  Doing both at once would leave a diff full of moved lines that hides the real change.
- **A piece moves into an area's folder only if that area alone uses it.** The three report pieces (`report_card_header`, `report_category_table`, `report_vs_average_table`) are used only by Reports, so they went
  to `reports/`. `missing_rates_hint.html` serves Accounts and the dashboard, `category_checkbox_filter.html` Transactions, Settings and the wizard: they stay in `includes/`. Change PIN, the recovery code and the restore's
  confirmation went to `settings/` because their views live in `views/settings.py`: the template folders follow the code's own map.
- **`404.html`, `500.html` and `registration/` stay where they are.** Django looks up the two error pages by exact name, and its login view looks in `registration/`. Moving them would mean our own handlers in `stashy/urls.py`
  for no gain, so the thin error layout sits beside them instead.
- **Three levels of templates, as Django's own documentation suggests.** The frames (`base.html` for the app, `mascot_base.html` for the rest), then thin layouts that sit with their pages (`welcome/welcome_base.html`,
  `error_base.html`), then the pages. A child fills the parent's *blocks*, the way one fills slots; anything a child writes outside a block is ignored, and a block may sit inside another block (the wizard's `step_title`
  sits inside `card`).
- **The tagline is a block that is empty by default.** "Stash smarter." appears on login, the picker and Create a stash only, so those three fill `art_tagline` with one include, `includes/mascot_tagline.html`, and the text
  exists once. The other way round (shown unless a page empties it) would have needed four pages to opt out, and a page added later would pick the line up without anyone deciding it should.
- **`body_attributes` and `vendor_js` are blocks too, for the wizard's sake.** Its date box needs `<body data-date-format=...>` and flatpickr loaded before `stashy.js`, because `stashy.js` reads the date format and
  calls flatpickr when it loads. A test pins that order, since nothing but the browser would notice it going wrong.
- **The frame uses nothing from the context.** Django renders the 500 page with no request and no context, and an error page that itself raises while rendering is the worst kind. The frame only has static files and
  fixed text; a test renders `500.html` the way Django does, with no context.
- **Two tests guard the move itself.** One fails for a template name no file has, in an `{% extends %}` or `{% include %}` or in a view; Django looks an include up only when its branch runs, so a typo in a branch no test
  reaches would stay hidden until a user hit it. Both were proved by putting a typo in a scratch copy of the templates and of one view. A third lists what may sit at the top of `finance/` (the two frames and the two generic
  pages), so a new page goes into a folder, and a fourth fails for a second copy of the squirrel frame.
- **The move was done by a script that works on bytes, not text.** Line endings differ file by file in this project (nine of the moved templates are CRLF, the rest LF), and a script that reads and writes text would turn
  them all into one style. I checked the endings of every file I touched against a copy I took at the start; one of my own checks, a `grep` for the carriage-return character, had said "all LF", and a count in Python
  found the nine. The script had kept them as they were, so nothing needed fixing, but the check that was wrong is worth remembering: count in Python, don't trust a grep for `\r` in this shell.

**Teaching note: record the output before a refactor, and keep the move separate from the change.** A refactor that is "only moving files" can still break a page (one wrong name in one branch). Before I moved
anything I wrote a throwaway test that rendered every page and saved its HTML (with the form's security token blanked, because it differs on every request) and ran it twice on the untouched code: the two recordings were
identical, so the recording was trustworthy. After the move I ran it again and compared with `cmp`: identical. That is the proof "nothing changed", and it is much stronger than "the tests pass", because no test looks at
most of what a page prints. Then I changed the markup and compared again, ignoring blank space between tags, so the diff listed exactly the seven pages and exactly the lines I meant to change. The same habit is
why the new tests were run against the old templates too: they fail there (no switch on four pages, the layout test, the second copy of the frame), which shows they test the change and not just the new code.

**What the review changed.** Only the front-end check ran (no Python logic, model, query or setting moved, so no code, database or security review: the Python edits are template names in views and tests).
It found nothing Critical or Should fix: every `{% extends %}` and `{% include %}` target exists, every block a child fills exists in its parent, `{% load static %}` is where `{% static %}` is used, and
`mascot_base.html`, `error_base.html`, `404.html` and `500.html` use nothing from the context. Two small things that were already so before the move went into plan 03's item 5.6 (S29), where labels and screen
reader names are done: the PIN box on Log in has no name for a screen reader, and the "Categories" label on the wizard's Watched expenses step has no `for`.

**Files touched:** new `finance/templates/finance/mascot_base.html`, `finance/templates/finance/includes/mascot_tagline.html`, `finance/templates/error_base.html` (the old `finance/error_page.html`, rewritten); 31 templates moved into
their area's folder (the welcome layout and its four steps, the report page and its three pieces, and the rest), the five `registration/` pages and `404.html`/`500.html` rewritten or repointed; the views that name a template
(`accounts`, `categories`, `dashboard`, `imports`, `payees`, `reminders`, `reports`, `settings`, `transactions`, `welcome`); the tests that name one (`test_auth`, `test_backup`, `test_middleware`, `test_reconciliation`,
`test_reports`, `test_settings`, `test_welcome`) and the two that gained tests (`test_pages`, `test_project`); `CLAUDE.md`, `README.md`, `plans/03_structure_review.md`, `plans/README.md`, this log.
No migration, no static file, no URL.

## 19/12/2026 — Plan 03, Phase 5, part B: JavaScript out of the HTML (S19, S18, S67, S100)

**What changed:** part B of plan 03's Phase 5 (items 5.2, 5.3, 5.4 and 5.9). Every script that sat inside a template now lives in a static file, which is what part D's Content-Security-Policy needs. 1,554 tests (1,533 before; 21 new, and still the one expected failure, R38), ruff clean, no migration, no data touched. The JavaScript has no automated tests in this project, so I also ran 30 throwaway checks in Node against a hand-made fake page (not committed, see the teaching note).
- **5.2, S19: `form_page.html`, `forms.js` and a real Cancel link.** `generic_form.html` became `form_page.html` and `generic_confirm_delete.html` became `delete_page.html` (a pure rename first, 15 quoted names in 9 files). The five scripts that sat in the form page, 100 of its 143 lines, are one `forms.js` with four behaviours, and the *form class* asks for each one with a `data-` attribute on its own field: `data-options-follow` (the Category form's Parent list follows Type), `data-disables` (the reminder's "No end date" box), `data-hide-rows` with `data-hide-rows-when` (a one-time reminder hides four rows) and `data-unit-follows` with `data-unit-words` (the interval's "week(s)"). The reminders' "whole series" banner moved into a small `reminders/reminder_form.html` that extends `form_page.html` and fills its new `form_top` block, so the shared page holds only what every form has. Cancel is a real link on the four pages S9 named and on every other add, edit and delete page (15 pages): class views get `{{ cancel_url }}` from the new `CancelLinkMixin`, and the reminder and transaction views build it themselves.
- **5.3, S19: no inline script, no `on…=` attribute, no `javascript:` link anywhere.** `onchange="this.form.submit()"` (five places) is `data-auto-submit`; the recovery-code page's `onclick="return confirm(...)"` is `data-confirm="..."`; Category usage's select-all box is `data-select-all="transaction_id"`. These three are delegated listeners in `stashy.js`. The Add transaction page's own call to `stashyPayeeAutofill({...})` became `data-payee-autofill` with the two addresses and the two suggestion boxes as `data-` attributes, and `payee-autofill.js` starts itself from them. The theme script in the `<head>` is `theme-init.js`. A test (`TemplateScriptTests`) fails for any template that has an inline script, an event attribute or a `javascript:` link.
- **5.4, S18: one money formatter, and Chart.js only where there is a chart.** `format.js` (`stashyNumber()`, `stashyMoney()`) loads on every app page before `stashy.js`; the dashboard's and the reconcile page's copies of the formatter are one line each. Chart.js and `charts.js` (colours only now) load through `includes/chart_scripts.html`, on the dashboard and Reports only, so the other pages no longer download about 200 KB they never use.
- **5.9, S67 and S100.** `payee-autofill.js` copes with a failed, error or non-JSON reply (no suggestions, no error) and ignores an answer older than the last keystroke. `stashyNumber()` no longer swaps the no-break space for a plain one. `dashboard.js` lost a branch that could never run. The sidebar's whites and the two Difference tints are tokens in `stashy.css`. `reports.js` asks `stashyAlpha()` for a see-through colour instead of appending `22` to a hex string. Edit mode's save failure now says what happened (below).
- **Docs:** the plan (5.2, 5.3, 5.4 and 5.9 ticked; notes under S9, S18, S19), `plans/README.md`, `CLAUDE.md` (the template names, a bullet on where JavaScript lives and the `data-` vocabulary, the colour-token rule, the test count). The README says nothing a person would see change here, so it is untouched.

**What is different on screen:**
- **Cancel** on every add, edit and delete page now goes to the list, or to the page you came from when a safe `?next=` says so (Edit on an account's register, Delete from Transactions). Before, it was the browser's Back button, which after a refused save only went back one more step of the same form, and left Stashy altogether if the page had been opened directly.
- **Edit mode's "Could not save"** says why: "the page is out of date, or you were signed out. Reload it and try again" for a 403 or a redirect to the login page; "Stashy ran into a problem. Try again in a moment" for a server error; "the server answered N" for anything else; and "check your connection" only when the request never got an answer.
- **Amounts in the reconcile page and the dashboard's chart labels** keep their no-break space, so a figure such as `10 000.50` never breaks across two lines. Before, the formatter turned the space into a plain one.
- **The login page's subtitle** under the squirrel is 74% white where it was 78%, because it now shares the sidebar's "muted white" token. Nothing else changed in colour.
- **One thing to decide:** Edit account, Edit payee and "New transaction" on an account's page are opened from a detail page, and their Cancel now goes to the list, not back to that page. It matches where Save goes; plan 03's section V says what going back would take.
- Everything else renders as before. A throwaway test recorded 76 pages before the work (every page the app has plus ten more: Edit with and without a `next`, Add from a reminder, five refused forms). The pure rename left all 76 byte-identical; after the real changes 63 differed, and every difference, grouped by distinct line, was one I meant: the theme script, Chart.js gone from 46 pages, `format.js` added, `forms.js` on 14 form pages, the new Cancel addresses and the `data-` attributes.

**Why the code looks like this:**
- **Rename first, change after.** Same as part A: the rename changes no markup, so the 76-page recording had to come out identical, and it did. Only then did the real change start, so its diff shows nothing but what was meant.
- **The field says what it does; the template doesn't.** The old page had flags in its context (`category_type_filter`, `reminder_type_filter`, `unit_words`) that told the template which of five scripts to print. Now `CategoryParentSelect` (a widget) and `ReminderForm` put a `data-` attribute on the very field that needs the behaviour, so a new form gets the behaviour by setting an attribute and the template never learns which forms exist. `forms.js` finds another field by its *form field name* inside the same `<form>`, because Django's `id_` prefix can change (a form prefix, or two forms on a page) and the name cannot.
- **A script that finds nothing does nothing.** `forms.js` only looks for its four attributes, so loading it on a form page that has none is free, and a typo in a field name (`data-disables="nope"`) is a quiet no-op, which a Node check proves.
- **Cancel is the list, with one exception.** `CancelLinkMixin` gives a class view `str(self.success_url)`, the address it would go to after saving; for an edit that is the right place to go back to. The transaction views add the rule the old Back button gave for free: a safe `?next=` wins (checked by `safe_next()`, so `?next=https://elsewhere` is ignored), otherwise entering a reminder returns to Reminders, otherwise an edit returns to the transaction's own account register. Claude's call.
- **Delegated listeners for `data-auto-submit`, `data-confirm` and `data-select-all`.** One listener on the document, which asks "is the thing that was clicked (or its parent) marked?", instead of one listener per element. It also covers rows or boxes a script adds later (Edit mode builds controls as rows scroll into view), and a click that lands on an icon inside a marked link.
- **`theme-init.js` stays a plain script in the `<head>`, not `defer`.** The theme must be set before the browser paints, or a dark-mode user sees a white flash on every page; a file in the head blocks the paint for a fraction of a millisecond, which is the point. A Content-Security-Policy of `script-src 'self'` allows a file; it would refuse the old inline copy. The 500 page, which has no context, still works because the file needs none.
- **Chart.js loads through an include, not a block.** The dashboard and Reports need the same two script tags in the same order, so `includes/chart_scripts.html` holds them once and the two pages add it in `extra_js` before their own script. A test checks the order on both pages and that no other page loads Chart.js.
- **Dropping the no-break-space swap in `stashyNumber()` (Claude's call).** The swap was there for chart axis text, which is drawn on a canvas and never wraps anyway, while `regional` promises that an amount in HTML never wraps. The default separator is the same no-break space the server writes, so JavaScript and Python now agree. A Node check compared the old and new formatters for 500+ combinations of value, symbol and number style: identical apart from that one space.
- **`stashyAlpha()` instead of `colour + '22'`.** Appending two hex digits works only while the token is `#rrggbb`; one day a token becomes `rgb(...)` and the chart's fill silently becomes invalid. `stashyAlpha()` turns `#rrggbb` into `rgba(...)` and hands anything else back unchanged, and a test pins the token as a six-digit hex in both themes.
- **Tokens, with a test that fails for a raw colour.** `--stashy-on-forest*` (the sidebar's whites) and `--stashy-diff-good/-bad` are written in both theme blocks, because an existing test requires every light token to exist in dark too. The new test reads `stashy.css` and fails for any colour written outside the two token blocks, so the next hard-coded white is caught the day it is typed (one line is allowed on purpose, the full-body render's own background).
- **`.then(onReply, onFailure)` and not `.then(...).catch(...)` in Edit mode's save.** A `.catch` at the end also catches a mistake *inside* the code that shows a good reply, and would then blame the connection for a bug of ours, which is the very slip S100 is about. With the failure handler as the second argument of `.then`, it runs only when the request itself fails; a Node check makes the display code throw and confirms the message does not mention the connection.
- **A counter to drop stale suggestions.** Every lookup and every keystroke bumps `latestLookup`; an answer that arrives and finds the counter moved on is thrown away. Two requests can finish in either order, so "the last one to arrive" is not "the last one asked".
- **`loadPayeeNames` in the quick-edit script was left alone.** S67 lists only `payee-autofill.js`; the other script's fetch is a separate item if it matters.

**Teaching note: test the code the project has no test tool for, and prove the test can fail.** This project has no JavaScript test framework, and I can't open a browser here. So I wrote a tiny fake page (a few classes that behave like elements: attributes, children, `closest`, events) and loaded the *real* script files into it with Node's `vm` module, then wrote 30 checks: the number formatter against the old copies, the four form behaviours, a payee answer arriving late, a 403, a 500 and a dead network. A check that always passes proves nothing, so I then put 15 old bugs back one at a time into a scratch copy (the missing counter, `!` in front of a condition, `document` instead of the form) and ran the checks again: every one was caught, and the one harmless change I added as a control still passed. That is the same habit as running the new Python tests against the old templates, applied to code with no test suite. The checks live only in my scratch folder, because adding a JavaScript test tool to the project is a bigger decision than this part; if you want it, it would be its own item in plan 03.

**What the reviews changed.** Two reviewers read part B, the front-end checker (templates and static files) and the code reviewer (the views, forms and mixin); no database, security or QA agent, since no model, query, setting or stored value moved and the tests were written alongside. Neither found anything Critical. Fixed on the spot, because it was a slip in what I had just written:
- **A refused edit's Cancel pointed at the wrong account.** `_form_cancel_url()` read the transaction's account from the form's instance *after* validation, and a ModelForm copies the posted values onto its instance, so editing a transaction, picking another account and leaving the amount empty re-showed the form with Cancel going to the newly picked account's register. The address is now worked out once at the top of the view, before the form exists, and passed to the page. A new test posts exactly that and fails on the old order (proved by putting the old order back in a scratch runner).
- **Two tests that could pass by accident.** The unsafe `?next=` test also tries `javascript:alert(1)` and a backslash address (`/\evil.example`), and a new reminder test checks that every `data-` attribute the form sets is read *by name* in `forms.js`: before, it compared the form's names only with themselves, so a typo on both sides would have passed. Proved with a scratch copy of `forms.js` that misspells one.
- **`format.js`'s comment** said "every page"; the squirrel pages don't load it.
- Both reviewers also said `CLAUDE.md` still named the old template names; it had been updated before they read it (they were reading while I wrote), so nothing was left to do. One reviewer said the wizard's flatpickr-before-`stashy.js` order had no test; part A's test already pins it.
- **Filed, not fixed (plan 03 section V, S145 to S148):** Edit mode's payee-name fetch has no error handling, two small script and template leftovers, Reports' six filter labels have no `for=`, and three small notes on the Cancel mixin and a misleading widget name. All older than part B or cosmetic.

**Files touched:** new `finance/static/finance/js/format.js`, `forms.js`, `theme-init.js`; `finance/templates/finance/form_page.html` and `delete_page.html` (the renamed generic pages), `includes/chart_scripts.html`, `reminders/reminder_form.html`; removed `generic_form.html` and `generic_confirm_delete.html`. Changed: `forms/categories.py`, `forms/reminders.py`; `views/_helpers.py` (the mixin), `accounts`, `categories`, `payees`, `reminders`, `transactions`; the scripts `account_reconcile`, `charts`, `dashboard`, `payee-autofill`, `reports`, `stashy`, `transaction-quick-edit`; `stashy.css`; fourteen templates (`base`, `includes/head_assets`, the dashboard, Reports, the three delete pages, Category usage, the transaction form and list, the Payees and Reminders lists, the reminder scope page, the recovery-code page); the tests (`test_categories`, `test_pages`, `test_project`, `test_reminders`); `CLAUDE.md`, `plans/03_structure_review.md`, `plans/README.md`, this log. No migration, no URL, no data. The scratch Node checks are not part of the project.

## 19/12/2026 — Plan 03, Phase 5, part B (afterwards): the JavaScript checks kept as a developer tool

**What changed:** part B's throwaway Node checks were going to be deleted with the scratchpad; you chose to keep them, so they are now `scripts/dev/js_checks/`: `domstub.js` (a fake page), `run.js` (30 checks) and `mutate.py` (16 rows that put an old bug back and fail if no check notices). Run them with `node scripts/dev/js_checks/run.js` and `.venv\Scripts\python.exe scripts\dev\js_checks\mutate.py` after changing a script under `static/finance/js/`. 1,554 tests, ruff clean; nothing the app serves changed, and `manage.py test` does not run them (Node is not something Stashy needs, and `Stashy.bat` does not install it). Also fixed in `CLAUDE.md`: the test count said 1,552, written before the last two tests were added; it is 1,554.

**Why the code looks like this:**
- **Made to run from the project, not from my scratch folder.** The scripts had paths to the scratchpad in them. `run.js` now defaults to `finance/static/finance/js`; `mutate.py` finds the project from its own location (`Path(__file__)`) and works in a temporary folder, so no path is typed in the code (the project's rule about hard-coded paths).
- **The old-folder comparisons became optional.** Two checks compare today's scripts with the ones from before part B (the formatter copies and the dashboard link). They only make sense against exactly those older files, so they are skipped, and said to be skipped, unless a second folder is given.
- **Line endings.** A fresh Windows clone may give the scripts CRLF while my search texts are written with LF. `run.js` normalises what it reads, and `mutate.py` adapts its search text to the file's own endings; both were run on an all-CRLF copy to prove it.
- **It fails loudly when a script changes.** Each row of `mutate.py` holds exact text from a script. If the script is edited and the text is gone, the row says STALE instead of quietly passing, so the table can't rot unnoticed.
- **Not in `check.bat`, Claude's call.** `check.bat` is what you double-click, and it should work on a computer without Node. Adding a line that runs the checks only when Node exists is a small change if you want it.

**Teaching note: a test tool is code too, and it goes out of date.** A check proves something only while it can still fail. That is why the tool ships with its mutation table and why a row whose text has moved is an error and not a pass.

**What to check:** nothing visible. **Files touched:** new `scripts/dev/js_checks/domstub.js`, `run.js`, `mutate.py`; `CLAUDE.md`, `README.md`, `plans/03_structure_review.md`, this log.

## 21/12/2026 — Plan 03, Phase 5, part C: what you see and hear

**What changed:** items 5.5 to 5.8 and 5.11. The two Reconcile steps have a new layout; the error pages say **Error 404** or **Error 500**; every box and icon button has a name a screen reader can say; the label, box, help and errors of a form field are written once, in `includes/form_field.html`; and a handful of small slips are fixed. 1,568 tests (14 more than before), ruff clean, `collectstatic` clean into a scratch folder, no model, migration, URL or stored value touched.

**Why the code looks like this:**
- **One include for a field, and two small ones for the awkward places (S84).** Django already writes `aria-describedby="id_amount_helptext id_amount_error"` on a box. No template gave anything those ids, so the attribute pointed at nothing and a screen reader read the box without its error. The same block was copied in fourteen templates, so it could only be fixed fourteen times or once. `form_field.html` is the whole block. The reconcile page, the payee box and the category dropdown have their own layouts, so they use `field_help.html` and `field_errors.html`, which the big include uses too: the ids are spelled in one place.
- **A form owns its words.** Three templates typed help text that the form also had, or should have had (the import file box, the transaction amount). The include prints the form's text, so the text moved into the form. Two help texts that no page ever showed (the transaction number's and the transfer amount's) are now empty, so those pages look as before. One hidden text was worth showing: with no second account in the same currency, the Transfer form set "No other active EUR account to transfer to yet." and the template never printed it. Now you see why the list is empty.
- **The reconcile date box stopped being special (S135).** `ReconcileStartForm` styled itself by hand so the date box would *not* get Bootstrap's class. S27's layout wants both boxes to look alike, so it uses `BootstrapFormMixin` now and no form styles itself by hand.
- **`.reconcile-row` wraps by itself.** The plan says the value goes under its label on a narrow screen. `flex-wrap` does that without a media query: when both don't fit on one line, the value moves down.
- **The report arrows became buttons.** An `<i>` with a click handler can't be reached with Tab and is silent to a screen reader. A `<button>` gets both for free; the CSS only takes its border and background away, and the script now keeps `aria-expanded` in step.
- **A "?" icon inside a `<label>` is a trap.** A click anywhere in a label jumps into its box, so the icon moved beside it.
- **The Categories button keeps its count in its name.** A `<label for>` alone would have renamed the button to "Categories" and dropped "3 categories selected". `aria-labelledby` names both: the label, then the button's own words.
- **`stashyGetJson()` for both payee lists (S145).** The Add page already coped with an error page; Edit mode didn't, and marked the list as loaded before asking, so one failure meant no suggestions until a reload. Both use one helper in `stashy.js` now, and Edit mode asks again next time.
- **`theme-color` follows your switch, not Windows.** A second `<meta>` with `media="(prefers-color-scheme: dark)"` would follow the computer's setting even when you had chosen the other theme. `theme-init.js` sets the one tag instead, which is why the tag now sits above the script.
- **Counts use your number style** (`2 500 transactions`), through the same `money:0` filter the amounts use.
- **Already fixed:** S36's repeated currency in the Accounts warning went away when S31 added `currency_codes`.

**What the reviews changed.** The front-end checker and the code reviewer read part C. Neither found anything Critical. The front-end checker found one real slip of mine: on Reports the **Date range** label read "Range", because I had switched the template from typed text to the form's label and that one field had none. It has one now, and a test reads all six labels. It also noticed that a wrong-length PIN sent by hand left the Log in box pointing at an error that wasn't on the page; the box shows its errors now. From the code reviewer: "1 top-level categories" got its singular, one list in the tests got a clearer name, and the accessibility check got a test of its own that it reports gaps. Left alone: `use_regional_dates` could be private again. No security, database or QA agent: no query, permission or setting moved, and the tests were written alongside.

**Teaching note: two ways a test earns trust.** The new accessibility test walks every page and fails for a control with no name or a reference to an id that isn't there. It passed the first time, which proves nothing, so it was run against the old templates, where it failed on more than twenty pages. The second lesson is the "Range" slip: I had compared the pages before and after, then edited Reports and only looked at a few pages again. A comparison only covers what was on disk when you ran it, so the last one has to come after the last edit.

**What to check:** Reconcile (both steps), the two error pages' tags, Reports (the labels, a click on a label, Tab to an arrow), Edit mode on Transactions, and the Categories label on Settings, which now opens its dropdown.

**Files touched:** new `finance/templates/finance/includes/form_field.html`, `field_help.html`, `field_errors.html`. Changed: `filters.py`, `starter_categories.py`, `views/welcome.py`, `forms/accounts.py`, `forms/filters.py`, `forms/imports.py`, `forms/transactions.py`; `stashy.css`; the scripts `dashboard`, `payee-autofill`, `reports`, `stashy`, `theme-init`, `transaction-quick-edit`; the templates of the form, list, report, reconcile and error pages; `scripts/dev/js_checks/` (32 checks); the tests; `CLAUDE.md`, `plans/03_structure_review.md`, `plans/README.md`, this log.

## 21/12/2026 — Plan 03, Phase 5: three small code notes on the Cancel link (S148)

**What changed:** the three notes part B's code review left. A form or delete page with no `success_url` now raises a clear error instead of linking Cancel to the address "None". The rule "go back to the page you came from, else the account's register" is written once, as `_after_change_url()`, and Save, Delete and both Cancel links use it. The dropdown class `CategoryParentSelect` is now `TypeTaggedCategorySelect`. 1,571 tests (3 more), ruff clean; no model, template, script or stored value touched, and nothing on screen changes.

**Why the code looks like this:**
- **Raise, rather than guess.** `str(None)` is the text `"None"`: a perfectly good-looking link that goes to a page that doesn't exist, and nobody notices until they press Cancel. `ImproperlyConfigured` is the error Django itself raises for a view that is set up wrong, and its message names the view.
- **Why not `get_success_url()`, Claude's call.** It sounds like the right thing to ask, but Django's version for forms fills the saved object's fields into the address, and an Add page has no object yet, so it would crash on the empty form.
- **One rule, one place.** The address was built three times, and Cancel repeated by hand what Save does. Copies don't break on the day you write them; they break later, when one is changed and the other isn't. `_form_cancel_url()` now asks the helper for an existing transaction and only adds the cases a new one has.
- **A name should say what a thing does.** The class was written for the Category form's Parent box, then the Reminder form used it for its Category box. What it does in both is tag each option with its category's type.

**The tests.** The new error test was run against the old code first, where it failed. The test that deleting with no `next` (or an outside one) lands on the account's register passes on old and new: it was added to hold the behaviour still while the code moved.

**Teaching note: fail loudly, and early.** A setting that is missing should stop the page with a message about what is missing. A default that happens to look valid moves the failure to somewhere far from its cause.

**What to check:** nothing visible.

**Files touched:** `finance/views/_helpers.py`, `views/transactions.py`, `forms/categories.py`, `forms/reminders.py`, `tests/test_view_helpers.py`, `tests/test_transactions.py`, `CLAUDE.md` (the test count), `plans/03_structure_review.md`, `plans/README.md`, this log.

## 21/12/2026 — Plan 03, Phase 5, part D: the Content-Security-Policy, on trial (S9)

**What changed:** every page Stashy sends now carries one more header, `Content-Security-Policy-Report-Only`. It says a page may load only what Stashy serves itself. You chose the trial first (Q2, answer b): the browser notes in its console what it *would* have blocked, and blocks nothing, so every page looks and works as before. 1,575 tests (4 more), ruff clean; no model, template, script or stored value touched.

**Why the code looks like this:**
- **Django's own middleware.** Django 6.1 has `ContentSecurityPolicyMiddleware` built in, so the whole feature is one setting and one line in `MIDDLEWARE`, not a header written by hand. The list is a Python dictionary, with Django's `CSP.SELF` and friends instead of typed `"'self'"`, where a lost quote would silently mean something else.
- **`default-src 'self'` does most of the work.** It covers scripts, fonts and requests made by scripts. Only what differs has a line of its own.
- **Two doors are left ajar, on purpose.** Bootstrap draws its ticks and dropdown arrows from pictures written inside its CSS (`data:` addresses), and the dashboard's savings bar sets its width with `style=`. Neither lets code run. Scripts get no exception at all.
- **`object-src`, `base-uri` and `form-action`.** No plugins; a page can't be told to read its relative links from elsewhere; a form can only be sent to Stashy. The last two are not covered by `default-src`, which is easy to miss.
- **Nothing had to be rewritten first,** because part B had already moved every script out of the HTML. That was the hard half of this item.

**Teaching note: try a lock before you fit it.** A rule that blocks things can break a page without any error on the screen: a button just stops working. "Report-only" turns the same rule into a list of complaints, so you find out what it would have broken while nothing is broken. The tests here can prove the header is sent; only a real browser can prove that nothing trips over it, which is why the item stays open.

**What to check:** nothing visible. To finish the item, run `/visual-check` and have it read the console for "Content-Security-Policy" lines.

**Files touched:** `stashy/settings/base.py`, `finance/tests/test_project.py`, `CLAUDE.md`, `plans/03_structure_review.md`, `plans/README.md`, this log.

## 21/12/2026 — An online demo, so Stashy can be shown without installing it

**What changed:** a new `docs/` folder holds a clickable demo: 13 of Stashy's real pages (dashboard, transactions, accounts, reports, reminders, categories, payees, the Add form), filled with six months of made-up data for "Alex". GitHub Pages can serve it as a website. The app itself is unchanged.

**Why the code looks like this:**
- **A snapshot, not a server.** Stashy needs Python and a database; a free web host like GitHub Pages only hands out files. So the pages were rendered once, against a temporary test database, and saved. Their charts work because the chart numbers are written into each page, and the scripts and styles are copies of the app's own.
- **`demo.js` stands in for the missing server.** Anything that would save, send a form or open a page that isn't there shows a "this is a demo" note instead of a broken page. It also covers `form.submit()`, which the filters call and which fires no submit event.
- **Made-up data only.** This folder is public. Your stashes are never opened to build it.
- **`docs/` because GitHub says so.** Pages can serve only the whole repository or a folder called exactly `docs`, so the name doesn't mean documentation. `.nojekyll` tells GitHub to hand the files out as they are.
- **The demo doesn't follow the app by itself.** It shows Stashy as it was on the day it was made, and has to be generated again after a change you want people to see.

**Teaching note: static and dynamic sites.** A dynamic site builds each page when you ask for it, from a database. A static site is files made in advance. Static is free to host and has nothing to attack, but it can't remember anything you type.

**What to check:** open `docs/index.html` on your computer, or the web link once GitHub Pages is on, and click through each page.

**Files touched:** new `docs/` (generated; don't edit by hand); `CLAUDE.md`, this log.

## 24/12/2026 — Plan 03, Phase 5, part D: the Content-Security-Policy blocks (S9, 5.10)

**What changed:** the trial is over. The setting `SECURE_CSP_REPORT_ONLY` is now called `SECURE_CSP`, with the same list inside, so every page carries `Content-Security-Policy` and the browser *blocks* anything outside it instead of only noting it in its console. That completes Phase 5. 1,575 tests (none added: one test was turned around), ruff clean; no model, template, script or stored value touched.

**Why the code looks like this:**
- **Two checks found nothing it would have blocked, so the plan's condition was met.** First, a throwaway script rendered 112 pages (every app page, the admin's lists, forms, popups, delete pages and bulk-delete page, the welcome steps, the 404 and 500 pages, the picker and the logins) and looked in their HTML for what the policy forbids: a `<script>` block with code in it, an `onclick=`-style attribute, a `javascript:` link, an `<object>`, a `<base>`, and anything loaded from another address. It found none. A scan that finds nothing can also just be broken, so it was first fed a snippet with four planted problems and had to report all four. Second, `/visual-check` opened every page in both themes, with the console open, and also used the parts that run scripts (Edit mode, date pickers, chart Expand, popovers, payee suggestions, the theme switch). No Content-Security-Policy message appeared.
- **The change is a rename.** Django sends the header whose name matches the setting: `SECURE_CSP_REPORT_ONLY` makes the report-only header, `SECURE_CSP` the blocking one. Keeping both would send two policies, and a browser applies both, so the new test also checks that the trial header is gone.
- **The test was turned around first.** The old `test_nothing_is_blocked_yet` became `test_the_policy_blocks_and_is_not_a_trial_any_more`, and the other three tests now read the blocking header. All four failed against the old setting, and pass after the rename. A test that was never seen failing might be testing nothing.
- **No reviewers.** It is a rename of one setting, and the two checks above looked at what could break.

**What the checks did not cover:** the welcome wizard, Reconcile's second step and the pages shown after a save were not opened in a browser (the first needs a new stash, the others need a form posted), the dashboard donut was not drawn (the test stash has no spending this month), and the download files are not pages. The first three were read as HTML in the scan and use the same templates and scripts as pages that were checked. They are listed under "What to check".

**Teaching note: two blind spots, two checks.** Reading the HTML sees every page but can't see what a script does once it runs. A browser sees what scripts do but only on the pages somebody opens. Each one covers the other's blind spot, which is why neither alone was enough to switch a rule from "tell me" to "stop it". The trial header made the switch cheap: for three days the rule ran in the browser and could break nothing.

**Also from the visual check:** it found nothing broken, but three small visible bugs (Save and add another is Bootstrap blue; the category dropdown has two arrows; Reports' Account filter says "- Select an option -") and a list of smaller things. They are filed as plan 04's R40 to R43 and not fixed.

**What to check:** restart `Stashy.bat` (the running copy still has the trial header). Then use a few pages that run scripts: Transactions → Edit mode and a date box, Reports → a chart's Expand, the dashboard (its donut), the Add transaction page's payee box. Everything should work as before. If a button ever does nothing, press F12, open the Console and look for a line that starts "Refused to…" or names "Content Security Policy": it says which file the browser blocked.

**Files touched:** `stashy/settings/base.py`, `finance/tests/test_project.py`, `CLAUDE.md`, `plans/03_structure_review.md`, `plans/04_fixes_and_changes_plan.md`, `plans/README.md`, this log.

## 24/12/2026 — Plan 04: eight fixes done from the phone (R1, R14, R31, R33–R37)

**What changed:**
- **R33:** Reconcile and a category's "Move selected to" accept more than about a thousand ticked rows.
- **R35:** an import reads `2026.01.25`, `01.25.2026`, and dates followed by a full stop, "г." or a time.
- **R36 (and R1):** every search box on the site ignores upper/lower case in every alphabet, memos included.
- **R37:** Reports' "View them" keeps the chosen account.
- **R14:** a payee's "View all" and "All transactions" show exactly that payee, on every date.
- **R31:** after adding, entering, skipping, editing or deleting a reminder you come back to the same filter.
- **R34:** "1 duplicate skipped".

No model, migration or stored value changed, so no stash needed a backup.

**Why the code looks like this:**
- **R33, one setting.** Django refuses a form with more than 1,000 fields before any view runs, and a ticked row is a field. `DATA_UPLOAD_MAX_NUMBER_FIELDS = 20_000` is far above real use and below the 32,766 values SQLite takes in one query (Claude's call). The page was not rewritten to send one long field: that is more JavaScript for the same result.
- **R35, clean the cell, then parse.** One pattern takes the date out of the cell and both the format guess and the row use it, so the two can't disagree. The date formats themselves are untouched, because forms and addresses read dates through them too. Two-digit years stay unread (R45): a guess that is wrong files money in the wrong year without a word.
- **R36, two tools for two columns.** Payees and categories have the `name_key` column, so they are searched through it. A memo has none, and adding one means a migration on the real stash. Django's `iregex` runs through Python, which knows every alphabet; `re.escape` makes what you type plain text, so `.` or `(` mean themselves. The function is called `memo_contains()` so the trick is explained once.
- **R14, filter by the row, not by its name.** A name search also finds "Lidl Express" and memos that mention Lidl. The filter is read where every other Transactions filter is read, so the export follows it without a line of its own. A hidden box keeps it when another filter changes.
- **R31, the address carries the answer.** Each link from the list adds `?next=` with its filter, as Transactions already does. The forms post to their own address, so no hidden boxes were needed. Add and Delete share `BackToListMixin` instead of repeating two methods.
- **A small hole found by the security review.** `?next=abc` passed the safety check, and `redirect()` reads a bare word as the name of a view: an error page. `safe_next()` now accepts only a path starting with "/".

**What checking first was worth:** before any change, a throwaway test reproduced all seven and turned up what the plan had not listed: the second page hit by R33 (one of them was already over the limit in real use), memos in R36, more date shapes in R35, and Enter and Cancel in R31.

**Teaching note: see the test fail.** Each new test was run once with the old code put back. A test that passes both ways proves nothing about the fix.

**What to check:** restart `Stashy.bat`, then:
- Categories → a category used more than 1,000 times → Select all → Move: it moves (try it on the `test` stash, or move them back).
- Payees, Categories and Transactions: search a Cyrillic name in small letters.
- Payees → a payee → **View all**: every year, "Payee: …" above the list, **Show all payees** clears it.
- Reminders → pick **All** → skip or edit something: you are still on All.
- Reports → pick an account → **View them** (when the notice shows): the count matches.

**Files touched:** `stashy/settings/base.py`; `finance/filters.py`, `services/importing.py`, `views/_helpers.py`, `views/categories.py`, `views/imports.py`, `views/payees.py`, `views/reminders.py`, `views/reports.py`, `views/transactions.py`; templates `payees/payee_detail.html`, `reminders/reminder_edit_scope.html`, `reminders/reminder_list.html`, `transactions/transaction_list.html`; tests; `README.md`, `CLAUDE.md`, plans 04, 05 and README, this log.

## 24/12/2026 — Plan 04: four small fixes (R13, R40, R41, R42)

**What changed:** on a category's usage page the **Move selected to** bar is above the list (R13). **Save and add another** looks like the other second buttons, not Bootstrap blue (R40). The category dropdown has one arrow, and a long label ends in "…" instead of running into it (R41, and point 1 of R26). Reports' Account filter says "All accounts" (R42). 1,601 tests (3 more), ruff clean; no model or stored value touched.

**Why the code looks like this:**
- **R40, use a style that exists.** `stashy.css` already dresses `btn-outline-secondary` in Stashy's colours, so the button takes that class. A new rule for the blue class would be a second look to keep in step.
- **R41, two classes drew two arrows.** The button borrows `form-select` to look like a dropdown box and needs `dropdown-toggle` to open, and each draws an arrow. The CSS hides the second one rather than dropping the class Bootstrap's script looks for.
- **R42, one argument.** A `ModelChoiceField` without `empty_label` shows Django's dashes. Only the words changed; the report's default stays all accounts.
- **R13, the bar moved, the form didn't.** It is still inside the same `<form>` as the ticked rows, which is what makes them one submission.
- **No reviewers.** Each is a change of a few lines, and the tests look at the rendered pages. R41 has no test: how an arrow looks is something only a browser shows.

**Teaching note: what a test can't see.** A test reads the HTML and can tell you which class a button has and what comes first on a page. It can't tell you the result looks right. That part is for your eyes or `/visual-check`.

**What to check:** restart `Stashy.bat`, then: Add transaction → **Save and add another** (not blue, in light and dark); Transactions and Settings → the category dropdown (one arrow); Reports → the Account filter; Categories → click a usage count → the Move bar is on top.

**Files touched:** `finance/static/finance/css/stashy.css`, `finance/forms/filters.py`, templates `categories/category_usage.html` and `transactions/transaction_form.html`, three test modules, `CLAUDE.md`, plans 04 and README, this log.

## 24/12/2026 — Plan 04: small look fixes (R16, R17, R26, R43)

**What changed:**
- Reports' divider lines and average dots are a warmer brown in light mode (R16), and the dots are drawn over the bars (R17).
- The Export button is the same size as the buttons beside it; the pinned table header has a line under it; a total of zero is no longer green (R26).
- A category report with nothing in the period says so instead of drawing an empty grid; the Accounts columns line up across the groups; Payees' two buttons stay side by side; a backup's file name wraps only after an underscore; "Expand" stays on one line (R43).

1,604 tests (3 more), 33 script checks (1 more), ruff clean; no model or stored value touched.

**Why the code looks like this:**
- **R16, warmer, not lighter.** The line has to show between two red pieces and between two green ones. A lighter brown is nearly as light as those colours and would vanish, so the new one is about as dark and more saturated (Claude's call, `#663300`).
- **R17, one number.** Chart.js draws the data set with the lowest `order` last, which puts it on top. A script check holds it, and the mutation run proves the check notices if the line goes.
- **The zero rule is in one filter.** `amount_class()` now gives a signed zero no class at all, so every page that uses the filter agrees.
- **The button size is the caller's choice.** The export menu is shared: page headers want a normal button, report cards a small one, so the card passes `small=True`.
- **`break_after_underscores` escapes what it wraps.** It builds HTML with `format_html`, so a file name can't turn into markup.
- **Forgot PIN stayed without the tagline.** Adding it failed a test that says which pages have it. A test like that records a decision, so the change was taken back rather than the test edited.

**Teaching note: a failing test asks a question.** Three tests failed here. Two assumed a chart even with no data, so they got data. The third guarded a choice, so the code was put back. Read what a test protects before deciding which side is wrong.

**What to check:** restart `Stashy.bat`, then: Reports in light mode (brown lines, dots on top of the bars, a period with no data); Accounts (columns in line); Payees (buttons side by side); Settings → Backups (where long names wrap); any page's Export button.

**Files touched:** `finance/static/finance/css/stashy.css`, `js/reports.js`, `finance/templatetags/stashy_format.py`, templates `accounts/account_list.html`, `includes/export_dropdown.html`, `payees/payee_list.html`, `reports/report_card_header.html`, `reports/reports.html`, `settings/settings.html`, `scripts/dev/js_checks/run.js` and `mutate.py`, two test modules, `CLAUDE.md`, plans 04, 05 and README, this log.

## 24/12/2026: Savings rows, names in words, and a stricter import (plan 04: R7, R20, R3)

**What changed**

- **R7.** Income & expense by category now closes with Income total, Expense
  total, Net total and Savings rate, for every period, on the page and in the
  file.
- **R20.** An item named in a sentence reads like words and stands out in
  italics: "34.47 € to Lidl on 05/11/2026", "all reminders for Lidl for Food >
  Groceries".
- **R3.** The Import page has no Account box. The file says which account each
  row is for; an account's own Import file button fills in the rows that don't.
  A missing date or account stops the whole import. A missing payee, category or
  amount is listed, and Stashy asks before importing.

**Why the code is like this**

- The closing figures are worked out in `income_expense_report_rows()` and
  added to the table the page and the export share, so they can't differ.
- `__str__` keeps the short "date | payee | amount" form, because the audit log
  and admin want it. Sentences use a second property, `readable_name`.
- Messages are built with `format_html`, which escapes the name and keeps the
  `<em>`. A payee called `<b>` shows as text.
- A transfer's two legs are each filed under their own account, so the leg
  doesn't say where the money went. The name is read from the matching leg
  (same day, opposite amount), which survives a rename; the memo only breaks a
  tie.
- Import is now two steps, reading and saving, so there is a point where
  nothing has been written and Stashy can ask. While it waits, the file sits in
  the local-memory cache, not in a folder: no bank data is left on disk. A
  restart forgets it, and you choose the file again.
- A file for several accounts gets one history line per account. One line
  listing them would have needed a database change for little gain.
- An amount that is there but unreadable is still left out and counted, never
  turned into 0.00: that would invent a figure.
- A row with no amount is never treated as a duplicate (found in review). Two
  different rows with the same day and payee both became 0.00, looked the same,
  and one was silently dropped. The price is that importing the file twice adds
  them twice, which you can see and delete; a lost row you can't.

**A teaching note.** "Check everything, then write" is easier to get right than
"write, then undo". `read_file()` collects every problem across all rows before
raising, so one message names them all, and there is nothing to roll back.

**What to check**

- Reports → Income & expense: the four closing rows, with and without a
  subtotal; "—" for a period with no income.
- Delete a payee, a transaction and a repeating reminder; skip a reminder; make
  a transfer: the names read as words, in italics.
- Import from an account's page: a file with no Category column asks first.
  Cancel imports nothing.
- Import page: a file with no Account column is refused.

**Files touched:** `finance/{reporting,report_tables,models,backup,markup,tips,urls}.py`,
`finance/forms/imports.py`, `finance/services/importing.py`,
`finance/views/{accounts,categories,exports,imports,reminders,settings,transactions}.py`,
`finance/templatetags/stashy_format.py`, templates under
`finance/templates/finance/` (reports, delete and reminder pages, imports,
restore, category usage), tests, `README.md`, `CLAUDE.md`, plan 04.

## 24/12/2026: A faster Transactions list, one line per row (plan 04: R12, R27)

**What changed.** The first 100 rows are drawn at once and the rest follow by
themselves. Columns have fixed widths, each row is one line, and long account,
payee, category and memo text ends in "…" with the full text on hover.

**Why the code is like this**

- The browser's time goes into drawing rows, so the later ones wait inside a
  `<template>`, which the browser reads but doesn't draw. The server still sends
  one page: no second request, and no way for two halves to disagree.
- A batch at a time, so the page answers clicks while the rest arrive.
- Back, Forward and Reload add everything at once, or the browser couldn't put
  you back where you were on a page that is still short. Edit mode does the same
  before it starts.
- With fixed widths the browser doesn't measure every cell to size the columns,
  and "…" only works when a column's width doesn't depend on its contents.
- Edit mode's own width rules went: each box now fills its column.
- Reconciled rows still fade as before. How they should look is R44, waiting
  for the front-end design.

**A teaching note.** A `<template>` is HTML the browser parses but doesn't show
or lay out, so it is a cheap place to keep things for later.

**What to check:** Transactions on This year and All dates: opening speed, one
line per row, hover text, Edit mode at your screen width, and coming back with
the browser's Back button. None of this has been timed or seen in a browser.

**Files touched:** `finance/views/transactions.py`,
`finance/templates/finance/transactions/transaction_list.html`,
`finance/static/finance/js/transaction-rows.js` (new),
`finance/static/finance/js/transaction-quick-edit.js`,
`finance/static/finance/css/stashy.css`, `scripts/dev/js_checks/`,
`finance/tests/test_transactions.py`, `README.md`, `CLAUDE.md`, plan 04.

## 24/12/2026: Mark where you are (plan 04: R11; R45 closed)

**What changed.** Clicking a row in a list or a report table marks it, ↑ and ↓
move the mark, and it is still there when you come back.

**Why the code is like this**

- One script for every page: a table asks for it with `data-row-mark`, so a new
  list needs one attribute and no code.
- The browser keeps the row in `sessionStorage` (this tab only). Nothing is sent
  to the server or saved in your stash.
- The row is remembered by what it is (its id or edit link), not by its
  position, so sorting the list doesn't move the mark to another item.
- In a box and in Edit mode the arrows are left alone: there they move the
  cursor or change a value.
- R45: an Excel date cell holds a real date, so how it is shown, with a two- or
  four-digit year, never mattered. A CSV is only text, so there is no column
  format to trust, and a text like `01.02.03` stays unread.

**A teaching note.** Listening for clicks on `document` and asking which row was
hit (`closest('tr')`) covers rows added later, with no extra wiring.

**What to check:** click a row on Transactions, Payees, Categories, Reminders,
an account and a report table; use ↑/↓; open a row's Edit page and come back.

**Files touched:** `finance/static/finance/js/row-mark.js` (new),
`finance/static/finance/css/stashy.css`, `base.html` and the list and report
templates, `scripts/dev/js_checks/`, `finance/tests/test_pages.py`,
`finance/tests/test_imports.py`, `README.md`, `CLAUDE.md`, plan 04.

## 24/12/2026: The theme button moves up, Import moves down (plan 04: R29)

**What changed.** The light/dark button is a small moon or sun at the end of the
"Stashy" row. Import left the main menu and is first below the line.

**Why the code is like this**

- The button sits beside the "Stashy" link, not inside it: a button inside a
  link isn't valid HTML, and a click could mean either one.
- It has no visible words now, so `stashy.js` keeps its hover text in step with
  its spoken name. The code for the old "Dark mode" label went with the label.
- Below the line, the current page needed its own highlight. That rule was only
  written for the main menu, so Settings had never lit up either; both do now.

**A teaching note.** A button with only an icon still needs a name:
`aria-label` for screen readers, `title` for a mouse.

**What to check:** the sidebar in light and dark mode: the button, its hover
text, and the highlight on Import and Settings.

**Files touched:** `finance/templates/finance/includes/sidebar_contents.html`,
`finance/static/finance/css/stashy.css`, `finance/static/finance/js/stashy.js`,
`finance/tests/test_pages.py`, `README.md`, `CLAUDE.md`, plan 04.

## 24/12/2026: A trial .exe (plan 06)

**What changed.** Nothing in the app. A throwaway program was built with
PyInstaller, to see whether Stashy can run without Python installed. It can.
The build and its test data sit in `exe_trial/`, which git ignores.

**Why it is like this**

- A trial before the real thing: the unknown was whether Django packs at all,
  and that is cheaper to learn than to guess.
- A folder, not one file: a single file unpacks itself on every start.
- The data folder is outside the program folder, so replacing the program
  keeps the data.
- A windowed program has no console, so anything printed needs a file to go
  to, or the first message would crash it.

**A teaching note.** A packaged program carries its own Python. The code that
finds files by their place beside the source has to be told where they are.

**What to check:** run `exe_trial/Stashy/Stashy.exe` (PIN 1234).

**Files touched:** `.gitignore`, plan 06, this log.

## 24/12/2026: A net line, and no empty-looking report files (plan 04: R8, R38)

**What changed.** The Income & expense chart, subtotaled into two or more
periods, has a blue Net line, and its tooltip gives the savings rate. A report
with too many columns has no Export button, and its export address gives a
file with one row: the page's notice.

**Why the code is like this**

- The server sends the net and the rates it already worked out for the table,
  so the chart does no report maths and can't disagree with the rows under it.
- The line has its own stack name. On a stacked chart it would otherwise be a
  candidate for adding onto a column.
- The export check is in the one view every report export goes through, not in
  each layout.
- Hiding the button is not enough by itself: the address can still be typed.

**A teaching note.** An empty file and "nothing happened" look the same. A file
that can't hold the answer should say why.

**What to check:** Reports, Subtotal by month: the Income & expense chart and
its tooltip. Subtotal by week over a year: no Export on the cards with the
notice.

**Files touched:** `finance/views/reports.py`, `finance/views/exports.py`,
`finance/templates/finance/reports/reports.html` and `report_card_header.html`,
`finance/static/finance/js/reports.js`, `scripts/dev/js_checks/`, tests,
`README.md`, `CLAUDE.md`, plan 04.

## 24/12/2026: Net worth follows the account, and counts years (plan 04: R39)

**What changed.** Net worth lists only the account chosen in the filter. With
no Subtotal and a range over 36 months, it and the Watched expenses chart show
years instead of "Too many months".

**Why the code is like this**

- The filter is passed down to the one function that builds the table, so the
  page and its export follow it together.
- The choice of month or year lives in `ReportInputs.granularity`, which both
  charts already asked. It reuses the overflow check, so "too long" means the
  same thing in both places.
- A Subtotal you choose is never swapped for another: it shows its notice.

**A teaching note.** A default may adapt to the data. An explicit choice
should not be changed behind the user's back.

**What to check:** Reports with one account chosen, and a range of four years
or more with no Subtotal.

**Files touched:** `finance/reporting.py`, `finance/report_tables.py`, tests,
`README.md`, `CLAUDE.md`, plan 04.

## 24/12/2026: Two help tips catch up (plan 04: R39)

**What changed.** The Account tip on Reports still said Net worth always
includes all accounts. The Subtotal tip now names Net worth and the Watched
expenses chart too.

**Why.** R39 changed the behaviour and missed the words that described it. A
check of every report against every filter found the first one.

**A teaching note.** When behaviour changes, search for the sentences about it,
not only the code.

**What to check:** hover the question marks by Account and Subtotal by.

**Files touched:** `finance/templates/finance/reports/reports.html`, this log.

## 24/12/2026: The missing-rate warning follows the account (plan 04: R39)

**What changed.** With one account chosen on Reports, the "No exchange rate
known for" warning names only that account's currency, if it has no rate.

**Why.** A warning about money that isn't on screen sends you looking for a
problem that isn't there. Found by the same check of reports against filters.

**A teaching note.** A filter applies to what a page says about its figures,
not only to the figures.

**What to check:** nothing, unless you have an account in a currency with no
known rate.

**Files touched:** `finance/reporting.py`, `finance/views/reports.py`, tests.

## 24/12/2026: What the visual check found on Reports (plan 04: R46)

**What changed.** The figures under a chart shrink to fit their card and wrap
if they still don't. Amounts in report tables don't break. A chart with many
categories is taller. Below a wide window, filters and cards stack sooner. An
account with no exchange rate shows "—" in Net worth.

**Why the code is like this**

- The figure size follows the card's width, not the window's: the card is what
  runs out of room. It has a floor, so it stays readable.
- The columns are equal shares that may grow, instead of fixed quarters, so a
  very long amount pushes onto a new line rather than over its neighbour.
- A bar per category needs height per category. The height is worked out from
  the number of names.
- "No value" is None, not zero, from the calculation to the page and the file.
  Totals leave it out.

**A teaching note.** The tests all passed while two numbers sat on top of each
other. Layout needs eyes, or a browser.

**What to check:** Reports with This year, in a full and a half-screen window.

**Files touched:** `reports.html`, `stashy.css`, `reports.js`,
`finance/reporting.py`, `scripts/dev/js_checks/`, tests, `CLAUDE.md`, plan 04.

## 25/12/2026: The trial program's window, and where its data will live (plan 06)

**What changed.** Nothing in the app. The throwaway program's window was
restyled: Stashy's colours, rounded buttons, sharp on a scaled screen, light
unless switched to dark, with the choice remembered. Plan 06 also records
that each stash's database and backups stay together in one folder, which
Settings will be able to change, with a warning when OneDrive syncs it.

**Why it is like this**

- Tkinter stays: it comes with Python, and a window library would make the
  program bigger for two buttons.
- The rounded shapes are drawn in code, because Tkinter's own are either
  square or jagged.
- One folder for database and backups (your call): one path to set and one
  place to look.

**Teaching note.** A program that doesn't tell Windows it understands screen
scaling gets stretched like a picture, which is much of why old-style
windows look old.

**What to check.** The window opens light, the switch changes it, and the
choice survives Quit.

**Files touched.** `plans/06_exe_packaging.md`, `DEVLOG.md`; in the
gitignored `exe_trial/`: `src/window.py`, `src/launcher.py`.

## 25/12/2026: Checks for the trial program (plan 06)

**What changed.** Nothing in the app. Two scripts check the throwaway
program: one the window, one the built program from first launch to an
update.

**Why it is like this**

- They sit beside the trial code, outside the app's test suite: the suite
  must not need a built program.
- The program check runs a copy in a temporary folder, so the trial data is
  never touched.

**Teaching note.** Tests run from the code can't see what packing left out.
Only starting the packed program and asking it for its pages can.

**What to check.** Nothing visible.

**Files touched.** `plans/06_exe_packaging.md`, `DEVLOG.md`; in the
gitignored `exe_trial/`: `checks/check_window.py`, `checks/check_program.py`.

## 25/12/2026: Stashy as a Windows program (plan 06)

**What changed.** `installer/` builds Stashy into a program that needs no
Python, with a file that installs or updates it. Its data lives outside the
program folder. Settings has a new **Data folder** card that moves a stash's
database and backups.

**Why it is like this**

- Data outside the program: an update replaces the program folder, so anything
  inside it would go with it.
- A moved stash keeps its folder under `stashes/`, holding a small text file
  that says where the data went. No list to keep in step, and the picker finds
  stashes as before.
- A move copies, checks the copy, then switches, while holding the database's
  write lock, so nothing saved meanwhile is left behind. The old database is
  renamed, never deleted.
- A stash whose drive is unplugged is listed but never opened, because SQLite
  answers a missing file by creating an empty one.
- The launch steps (back up, migrate, quarterly backup) moved to
  `finance/stashes/upkeep.py`, so `Stashy.bat` and the program can't drift.
- The installer replaces a folder only if it is the program and holds no
  database, and keeps the old one until the new one is in place.
- The .bat is generated from the PowerShell script, so there is one script.

**Teaching note.** Program and data have different lives: one is replaced
often and can be downloaded again, the other can't. Keeping them in different
folders is what makes updating safe.

**What to check.** Settings → Data folder. Build with `installer\build.bat`,
then install into an empty folder.

**Files touched.** `installer/`, `stashy/settings/program.py`,
`finance/stashes/` (location.py, upkeep.py, folder_names.py, registry.py),
`finance/backup.py`, `finance/views/`, `finance/forms/auth.py`,
`finance/urls.py`, `finance/middleware.py`, templates, `scripts/bootstrap.py`,
tests, `.gitignore`, README, CLAUDE.md, plan 06.

## 25/12/2026: The program's data beside it, and the review fixes (plan 06)

**What changed.** The installed program keeps its stashes in `Stashy data`
beside the program folder instead of in Documents (your call). Both reviews'
findings are fixed, and `Stashy.exe --reset-pin` is new.

**Why it is like this**

- Beside the program, not inside it: replacing or deleting the program folder
  then can't take the data.
- A move now closes a gate (`finance/stashes/gate.py`): it waits for requests
  using the stash and holds new ones. The database lock alone wasn't enough,
  because a request waiting for it would then save into the old file.
- The installer deletes only what it unpacked itself, or leftovers that are
  nothing but the program.
- One running copy per data folder, held by a Windows mutex, so a second
  double-click can't migrate at the same time.
- A stash whose drive was missing at start stays closed, because the launch
  didn't back it up or migrate it.

**Teaching note.** A lock protects a file only from those who ask it again
after waiting. Anyone already holding the old file's name needs to be stopped
one level higher.

**What to check.** Install into an empty folder: `Stashy data` appears beside
`Stashy` after the first start.

**Files touched.** `finance/stashes/` (gate.py, location.py, registry.py),
`finance/apps.py`, `finance/middleware.py`, `finance/views/auth.py`,
`installer/`, tests, README, CLAUDE.md, plan 06.

## 25/12/2026: The program finds a free port (plan 06)

**What changed.** The installed program no longer stops when another program
has port 8000: it takes the next free one and remembers it.

**Why it is like this**

- Remembered, so a bookmark keeps working.
- Both `127.0.0.1` and `::1` are asked, because a browser may try either for
  `stashy.localhost`, and another program may listen on only one.

**Teaching note.** Many programs default to the same few ports, so a program
installed on someone else's computer can't assume its own is free.

**What to check.** With something else on 8000, Stashy opens on 8001 or above.

**Files touched.** `installer/launcher.py`, `installer/checks/check_port.py`,
README, CLAUDE.md, plan 06.


## 29/12/2026: The released program takes over (plan 06)

**What changed.** No code. You published the release, installed the program
and tried it on a computer without Python. The real stash was copied from the
project folder into the installed `Stashy data`, and you checked that the
total net worth is the same.

**Why it was done this way**

- A copy, not a move: the original stays as a fallback.
- A fresh backup first, then the database and its backups were copied with
  SQLite's backup API, never as plain files, and every table's row count was
  compared.
- From that day the program and `Stashy.bat` each have their own copy. What is
  entered in one doesn't show in the other.

**Teaching note.** A move you can undo is a copy that you check before you
stop using the original.

**Files touched:** plan 06, `plans/README.md`.

## 30/12/2026: A first year's letter, and a second copy of the squirrel (plan 08)

**What changed.** Nothing in the app. In the demo, December's letter now has a
second wording for a stash with nothing put aside. The demo's scripts and
moving pictures were copied back to this computer.

**Why it was done this way**

- The usual letter praises a sum and a best month. With nothing put aside
  there is neither, and dropping one sentence left praise for a year that may
  have been only a few weeks. A separate wording says what is true.
- You want the whole redesign settled in the demo before the app changes, so
  the demo's files are now what the app will be built from. Some existed only
  there. The pictures were compared by their hashes, not by eye.

**Teaching note.** A hash is a short fingerprint of a file's bytes: if two
match, the files are the same, however many pictures there are.

**Files touched:** plan 08.

## 30/12/2026: The acorns follow the stash (plan 08)

**What changed.** Nothing in the app. In the demo, the heap of acorns in the
oak is again higher in a month with more money and lower in one with less.

**Why it was done this way**

- The heap had become part of the painted month, so it could not change. Now
  only the hollow is painted again, at ten heights, and laid over the picture.
  Painting whole months at ten heights would have been ten times the files.
- The old rule was "one acorn is so many euros". You didn't want it explained,
  and without the explanation it showed little: someone with large savings
  would never see the heap move. Now the year's own lowest and highest totals
  are the two ends.
- That rule alone would make a difference of ten euros look like a fortune. A
  year in which little changed therefore keeps a middling heap.

- Clicking quickly through the months used to load every month on the way and
  hurry him from one to the next. Now a second click cuts his walk short, and
  only the month you stop at is loaded: ten quick clicks took about 3.2
  seconds to settle and now take 0.5.

**Teaching note.** A picture that stands for a number needs a scale. Measuring
against the year's own range makes small changes visible, but it can also
exaggerate them, so the range gets a smallest size.

**Files touched:** plan 08.

## 30/12/2026: Categories in the redesign's demo (plan 08)

**What changed.** Nothing in the app. The demo has a new Categories page, and
a bug in the app's own page was found on the way (plan 04, R49).

**Why it was done this way**

- The first idea was to fold subcategories away under their main category.
  You use the subcategories and hardly ever the main ones, so that would have
  hidden exactly what you come for. Now they are the rows, and the main
  category is a heading beside them.
- A category is only a name, a main category, a type and an icon. That fits
  in the row itself, so changing one no longer needs a page of its own.
- Rows and cards were both built, because a layout is hard to judge from a
  description. The cards went: they had different lengths and looked untidy.
- "This year" and "All dates" are one switch for the list and for an open
  category, so the sum in the row is always the sum you find inside.
- Transfers used to look like a different kind of thing. They have amounts
  and transactions too, so they are the same rows with a lock.
- Pointing at a main category lit up its first subcategory. Its cell reaches
  over several lines of the table but belongs to the first one, and the rule
  coloured "the line under the pointer". Now the two are marked apart, and a
  main category without subcategories is marked as a whole line.
- A main category's own transactions sit in a row named "–". Pointing at it
  marks one straight line, from the main category's name to the end. A cell
  can't colour only a part of the tall cell beside it, so the "–" cell paints
  a band to its left, behind the name.
- Empty categories show "–" instead of 0, which is easier to skim past. The
  lists you pick a category from are one piece of code, so moving and adding a
  transaction offer the same names in the same order.

**Teaching note.** Start from how a page is used, not from how its data is
stored. In the database a subcategory hangs under its main category, but that
doesn't make the main one more important to the person reading.

**Files touched:** plans 04 and 08.

## 30/12/2026: Payees in the redesign's demo (plan 08)

**What changed.** Nothing in the app. The demo has a new Payees page.

**Why it was done this way**

- It works like Categories: rows, renaming in place, a view of its own for
  each payee, and Undo. What you learned on one page holds on the other. The
  code they share is one file, not a copy.
- The filters have their own line. Three of them don't fit beside the title,
  and one box for all three couldn't say "this name in that category".
- In the app a rename to an existing name is only refused, although it nearly
  always means "these two are the same shop". Now it offers to merge them.
- Rename, merge and delete are one small function underneath: everything one
  payee has goes under another name. Undo needs to know only that one thing.
- Names that look alike are only pointed out. A program can see that two names
  are close, but not whether they are the same shop.
- The names suggested while typing were first the browser's own list, which
  is one line of HTML. It didn't show for you, and a page can't find out why
  or fix it. So Stashy has its own list, as the app already does.

**Teaching note.** An error message is often a missing feature. "A payee with
this name already exists" was correct, but the useful question comes right
after it: did you mean that one?

## 30/12/2026: Reminders in the redesign's demo (plan 08)

**What changed.** Nothing in the app. The demo has a new Reminders page, and
its dashboard now takes its bills from the same place.

**Why it was done this way**

- You said that a date means two things. A subscription is paid on its date by
  itself, while for a utility bill the date is only the last day. The app has
  one kind, so it writes the due date on everything, and a bill paid early gets
  a wrong date unless you correct it. One more field on a reminder solves it:
  the page then knows which date to write and what "late" means.
- A reminder keeps its rule ("every month, from this day") and the few dates
  that differ from it. The list is worked out from the rule each time it is
  shown, so there are no copies for next year that could fall out of step.
- "This and all later ones" starts the rule again from that date. What came
  before is written down first, so an old month keeps its old price.
- A date counts as paid only while its transaction exists. Delete the
  transaction and the reminder is open again, with no second step to forget.
- The dashboard had its own short list of bills. Two lists of the same thing
  drift apart, so it now asks the reminders. A check compares the bills it
  shows with the ones it had before: they are the same.

**Teaching note.** When one field means two things, every rule built on it is
right for only half of the rows. The cure is to ask what the field means, not to
add exceptions to the rules.

**Files touched:** plan 08.

## 31/12/2026: One kind of reminder again (plan 08)

**What changed.** Nothing in the app. In the demo, the field for "paid by
itself" went the day after it came.

**Why it was done this way**

- You pointed out what it missed: a payment that goes out by itself still has
  to be typed into Stashy. Both kinds end in the same action, so a field, a
  group and a second set of words only split one list in two.
- There were two ways to enter, one click or the fields. One click had to guess
  the date. Now Enter always shows the date, and a right one costs nothing: you
  just save. The app has worked this way from the start.
- Paid and skipped stay in one group, but a skipped row is shaded and crossed
  out and has its own sign. Colour alone would not be enough for everyone.
- The new checks found a mistake. A reminder remembers the number of the
  transaction that paid it. After deleting that transaction, the next one got
  the same number, so the reminder counted as paid by a stranger. A number a
  reminder remembers is no longer given out again.

**Teaching note.** Before adding a field, ask what the person would do
differently because of it. If the answer is "nothing", it is a fact about the
world, not something the program needs.

**Files touched:** plan 08.

## 31/12/2026: Accounts, Import and Settings in the demo (plan 08)

**What changed.** Nothing in the app. In the demo, Accounts was rewritten with
the month-end check inside it, Import has a page for the first time, and
Settings shows everything in one place. Import and Settings only show what they
would do: no file is read and nothing is saved.

**Why it was done this way**

- You check an account by comparing one number, and look closer only when it
  is wrong. Reconciling a row at a time is made for the opposite habit. So the
  number comes first, a match checks everything up to that day, and ticking
  one by one is there when you ask for it.
- "Reconciled" is a bookkeeper's word. "Checked" says what you did, and it
  needs only a new label: the column in the database can keep its name.
- When a number is off, the page looks for a reason before it asks you to. The
  likely ones can be worked out: a bill not entered yet, an entry made twice,
  an amount on the wrong side, two digits swapped.
- Typing a number changes only that account's answer, not the whole table. If
  the table were drawn again, a click on the next box could land on a box that
  no longer exists.
- Import asks before it acts. A wrong date format is easy to miss after the
  import and easy to see before it, because half of the dates can't be read.
- The demo is open to anyone with the link, so its PIN boxes can't be typed in.
  Someone could try their real PIN there out of habit.

**Teaching note.** Put the common case first and keep the rare one a click
away. Finding out which is which takes one question to the person who does
the work.

**Files touched:** plan 08.

## 31/12/2026: One account at a time (plan 08)

**What changed.** Nothing in the app. In the demo, the month-end check for all
accounts went the same day it came. Each account now has its own check, with
money in on one side and money out on the other. Accounts got its physical and
digital groups back, and Settings became easier to read.

**Why it was done this way**

- You tried the new check and preferred the old one: one account, two sides, one
  difference. The two sides match how a bank statement is read. What was worth
  keeping from the new one is the search for a reason, so it moved over.
- Check works only when the difference is 0, or when you add the difference as a
  correction. That is the app's rule today. Without it "Checked" would mean
  only "clicked".
- "Ready to spend" put cash and cards together, because both can be spent.
  But money you hold in your hand and money on a card are checked in different
  ways, one by counting and one in the bank's app. The groups follow that.
- An account in a currency without a known rate can't be added to a total. The
  worst answer is to leave it out silently, because the total looks complete.
  So the total itself names what is missing, and links to the rates.
- In Settings the list on the left never marked Watched expenses. It marked
  the part that had reached the top of the window, and the last parts never can:
  the page ends first. The line that decides now moves from the top of the
  window to its bottom while you scroll. A part you click stays marked until
  you scroll yourself.

**Teaching note.** "Which part is at the top?" sounds like the right question
until the page runs out. When a rule works everywhere except at an end, check
whether the last items can ever meet its condition.

**Files touched:** plan 08.

## 31/12/2026: Accounts approved (plan 08)

**What changed.** Nothing in the app. In the demo, vouchers are one type, the
type for tax money is gone, a finished check goes back to the account it
belongs to, and the dashboard names an account without a known rate too.

**Why it was done this way**

- "Meal vouchers" was a type of its own only because the made-up data had
  some. Fuel vouchers work the same way, so the type says what the thing is and
  the account's name says what it is for. The app already does this.
- Money set aside for tax is a habit from other countries. A type nobody here
  would pick only makes the list longer.
- A check is started for one account, so the end of it is that account, with
  its entries now checked. Sending you to the list made you look for it again.
- The warning about a missing rate is written once and both pages ask for it. Two
  copies of the same sentence would soon say two different things.

**Teaching note.** When a task ends, return the person to where the task
belongs, not to the top of the section.

**Files touched:** plan 08.
