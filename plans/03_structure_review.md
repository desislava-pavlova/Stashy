# Stashy Structure Review

Plan 03, started 10/10/2026. Source: a second full pass over the code after
plan 02 finished, on 10/10/2026. You asked for: dead code, tests written for
one plan step that no longer test anything, SOLID, too little or too much
documentation, security discrepancies, and anything else a normal, fully
working Django app should have. The review itself changed no code.

**Where it sits:** this plan is the developer's side, making the code as fit
as possible. Plan 04 is the user's side: updates and fixes to what you see
and use. Plan 05 gives the admin Stashy's look, and plan 06 packages
Stashy as an .exe. The plan was written as plan 05 and renumbered the same
day (your call), so the plans read in the order the work happens. The old
plan 03 (fixes and changes) is now 04, and the old plan 04 (.exe) is now 06
(it was 05 until 23/10/2026, when the admin's look took that number).

**Status:** Q1 answered (yes, 10/10/2026). Q2 answered on 21/12/2026: (b),
report-only first (below), and it has blocked since 24/12/2026. You're
reading the code yourself and may add
findings (see "Your additions"). A phase starts when you name it.
*13/11/2026:* your read added S22–S49, and a whole-code review added
S50–S67 (section G); every one is in its phase's checklist. S68 and S69 (section
H) came from the visual check the same day, and S70 from your wish for a
tidier project folder. S71–S74 (section I) came from the dependency
upgrade, plan 07, on 14/11/2026.
*14/11/2026:* Phase 1 started with part A, security and the PIN (items
1.7–1.10 and 1.22: S7, S8, S10, S24 with plan 04's R9, S54). Parts B–D
are listed at the top of Phase 1. Part A's reviews added S75–S91
(section J), with two new questions, Q3 and Q4, answered the same day.
S75–S79, S83, S86, S87, S88 (the check of the backup file) and S91 are done;
you said yes to both on 14/11/2026. S80–S82, S84, S85, S89, S90 and two
small restore edges of S88 wait for their phases.
*14/11/2026 (later):* Phase 1 part B (money and reports: S1, S3, S33, S50)
is done. Its reviews added S92–S96 (section K): S92, S93 and S95 go into
part D, S94 and S96 into Phase 4.
*16/11/2026:* Phase 1 is complete (parts A–E). Phase 2 is built in three
parts, listed at its heading; part A (S68, S70, S72, S73, S74, S110, S112)
is done, and so is part B, the tests (S11, S25, S34, S56–S62, S85, S90,
S104), on the same day.
*25/11/2026:* Phase 3 part B (code moves into new modules: S15, S16,
S17, S47, S66) is done; its reviews added S127–S132 (section R).
Phase 2 finished on 19/11/2026 and Phase 3's part A on 20/11/2026.
*26/11/2026:* Phase 3 part C (the forms package, the shared helpers and the
small habits: S48, S18's Python parts, S20) is done; its reviews added
S133–S135 (section S). Part D (the small fixes) is done, the OFX reader
(3.15) after your choice; its reviews added S136 to S138 and plan 04's R36.
*27/11/2026:* Phase 3 part E (the views pass and the banners: S42, S45, S49,
with S131 from part B's reviews) is done, which completes Phase 3; its
reviews added S139 to S141 (section T).
*27/11/2026 (later):* Phase 4 (one builder per report: S14, S94, S96, with
S141 and the reports part of S140) is done; its reviews added S142 to S144
(section U) and plan 04's R37 to R39. Phases 5 and 6 are still planned.

**Baseline (10/10/2026):** 723 tests green. `ruff check .` and
`ruff format --check .` are clean, `manage.py check` finds nothing, and
`makemigrations --check` finds no missing migration.

**Guiding idea:** the same as plan 02's C3. No new features, and nothing on
screen changes unless the finding is itself a bug. Every bug fix gets a test
that fails on today's code. No phase changes the database schema, so none
needs a migration or a backup of the real stash. If that changes while
working, the backup comes first, as usual. *13/11/2026:* S46 (Phase 1)
changes a field's default, which needs one small migration, so Phase 1
backs up the real stash before it.

Finding numbers start with **S** so they can't be mixed up with plan 01's
D/R/L/A, plan 02's F/C/Q or plan 04's R items.

---

## What's already in good shape

Checked, so nobody has to check again:

- **No dead code at function level.** A scanner compared every function,
  method and constant name with every use in Python, templates and
  JavaScript. Plan 02's cleanup held: the only leftovers are the few in
  S12.
- **Every template, URL name and template filter is in use.**
- **No script injection path:** no `|safe` in any template, and the few
  `innerHTML` uses only ever receive numbers and a currency symbol.
- **The basics hold:** every form that posts is CSRF-protected, and every
  page needs a login unless it says otherwise. The "next" redirect refuses
  other sites, and a backup name can't point outside its stash's folder.
  The admin login goes through the PIN lockout, and a new recovery code
  never travels in the cookie.
- **Money stays `Decimal`,** every change is audited, and the tests run
  through the real middleware.

## Questions for you

- ~~**Q1 (S7):** Should **New recovery code** ask for the current PIN, like
  **Change PIN** already does? And should wrong current-PINs on both pages
  count toward the 5-tries lockout, with a lockout logging you out to the
  PIN screen?~~ **Answered 10/10/2026 (you): yes to all of it.** Today
  anyone at an unlocked Stashy can make a new recovery code without knowing
  the PIN, then use it to set a new PIN. That makes the Change PIN check
  pointless. Item 1.9 does it.
- ~~**Q2 (S9):** After Phase 5 moves every script out of the HTML, should
  Stashy send a **Content-Security-Policy** header?~~ **Answered
  21/12/2026 (you): (b), report-only first.** *You asked for more detail
  on 10/10/2026:*
  - **What it is:** one extra line Stashy sends with every page, a list
    of where the browser may load things from. Stashy's would say: run
    only script files that come from Stashy itself. Never run a
    `<script>` block or an `onclick=` written inside the page, and never
    load anything from the internet.
  - **What it protects:** the first lock is Django's escaping. Every
    payee, memo or category name, including text from an imported bank
    file, is shown as plain text, never run as code. CSP is a second lock
    behind it. If a future mistake ever let such text through as HTML,
    the browser still wouldn't run it. Without that second lock, script
    running inside Stashy could read and change everything your session
    can.
  - **How big the risk is:** small. The review found no hole today (no
    `|safe`, and `innerHTML` only gets numbers). Stashy only runs on your
    computer, and the data comes from you and your bank's files. CSP is
    insurance against future mistakes, not a fix for a current bug.
  - **What it costs:**
    - Phase 5 moves the scripts out of the HTML anyway, for structure
      (S19). After that, the header itself is a few lines in the settings
      (Django 6.1 has `ContentSecurityPolicyMiddleware` built in).
    - From then on, every script must live in a static file. A test can
      enforce that.
    - Styles would stay relaxed: inline styles are far less dangerous, and
      Bootstrap needs some.
  - **The risk of the change:** if a spot is missed, that one button or
    chart silently stops working. Only the browser's console (F12) says
    why, and there's no browser here.
  - **Options:**
    - **(a) Turn it on straight away.**
    - **(b) "Report-only" first, then on. Recommended.** For a while the
      browser only *logs* what it would have blocked and blocks nothing.
      You click through each page once with F12 open and tell Claude about
      any red "Content-Security-Policy" line. Once nothing shows up, it's
      switched to blocking.
    - *21/12/2026, measured after part C (searches of the code, not a
    browser):*
    - Nothing Stashy's pages do today needs rewriting. No inline script,
      `on…=` attribute or `javascript:` link is left in Stashy's
      templates (a test checks) or in the admin's, and no script we
      serve uses `eval`.
    - The header needs two allowances. Bootstrap's CSS draws its ticks
      and dropdown arrows from pictures written inside the CSS (`data:`
      addresses, 23 of them), so pictures must allow `data:`, or those go
      blank. The dashboard's savings bar sets its width with a `style=`,
      so styles stay relaxed, as above.
    - If you start `/visual-check`, it can read the browser console for
      you, so (b) needn't mean clicking through every page yourself.
  - **(c) No header.** Phase 5 still moves the scripts out, for
      structure.
- ~~**Q3 (S78):** Restoring a backup brings back the PIN, the recovery code
  and the lockout state saved in it. Should a restore keep **today's**
  PIN, recovery code and lockout instead, and bring back only your data?~~
  **Answered 14/11/2026 (you): (a), bring back only data.** Done the same
  day (item 1.28).
  - **(a) Keep today's. Recommended.** A restore is for getting data
    back, not old secrets: a recovery code you replaced because someone
    saw it would otherwise work again.
  - **(b) Restore everything, as today,** with a warning on the confirm
    page that the PIN and recovery code go back to that date.

  Either way, the restore's confirm page asks for your PIN, like Change
  PIN.
- ~~**Q4 (S79):** How long should you stay logged in? Today a login lasts
  two weeks, even after the browser is closed, so anyone who opens the
  browser on this computer in that time is in without the PIN.~~
  **Answered 14/11/2026 (you): (a), until the browser closes, "but we may
  change it later".** Done the same day (item 1.28).
  - **(a) Until the browser closes. Recommended.** Opening Stashy again
    means typing the PIN once.
  - **(b) Until a set time without using Stashy** (say 2 hours), even
    with the browser open.
  - **(c) As today:** two weeks.

---

## Findings

### A. Bugs (each one confirmed by running it)

- **S1 — A transfer of exactly 0.01 is refused.** `TransferForm.amount`
  has `min_value=0.01`, a float. Python compares `Decimal` and `float`
  exactly, and the float 0.01 is really 0.01000000000000000020…, so
  `Decimal("0.01")` counts as smaller. Checked: the form answers "Ensure
  this value is greater than or equal to 0.01." Fix: `min_value=CENT` (a
  `Decimal`).
  *Done 14/11/2026 (item 1.1).* A test posts 0.01 through the page, in all
  four number formats (the number box still sends a dot, `min="0.01"`).
- **S2 — Two hand-edited URLs crash with "Something went wrong"**
  instead of "page not found":
  - `transactions/add/?reminder=abc`;
  - the mass re-categorize on a category's usage page, posted with a
    `move_to` that isn't a number.

  Both send unchecked text to the database lookup. Only a hand-edited URL
  or form gets there, but it fills `logs/stashy.log` with tracebacks. Fix:
  check the value first and answer 404 or show a message. A test covers
  each case.
  *Done 15/11/2026 (item 1.2). One helper, `_as_id()` in `views/_helpers.py`:
  an id is plain ASCII digits that fit SQLite, else nothing. It replaced
  every `str.isdigit()` too (Transactions' account and category filters,
  Payees' category filter), since `isdigit()` is also true for "²", which
  `int()` refuses, and a 30-digit number overflowed SQLite. The reviews
  found two more places that still send an oversized id straight to SQLite:
  S106.*
- **S3 — The Income & expense vs average export lacks two rows that the
  page shows.** The page adds an "Income total" and an "Expense total" row
  (built inside `reports_view`). The export builds the table on its own
  and never gets them. Checked: page groups `income, expense, summary`;
  export rows `Salary, Food, Total`. That breaks the rule "what you export
  matches what's on screen". Fix: `reporting.py` builds those two rows
  once, and both the page and the export use that. S14 then does this for
  every report.
  *Done 14/11/2026 (item 1.3).*
  `reporting.income_expense_vs_average_report_rows()` builds the table and
  its Summary group once; the page passes in the totals it already has.
  With no earlier periods the Summary rows now have no average, like the
  category rows beside them (the totals used to say 0.00; the page hides
  the table then, but the export doesn't).
- **S4 — Name sorting ignores case only for A-Z.**
  - **Dropdowns** (`categories_alphabetical()`) sort with SQLite's
    `LOWER()`, which folds only A-Z. Checked: "Аптека, Вода, бензин, яйца"
    instead of "Аптека, бензин, Вода, яйца".
  - **The Payee and Category columns on Transactions and the account
    register** sort on the plain name. That puts "lidl" after "Zara" in
    any alphabet.

  This is R1's cause (plan 04) in sorting instead of searching. Fix: sort
  on the `name_key` column that already exists for exactly this.
  *Done 15/11/2026 (item 1.4): the dropdowns, the Payee and Category columns,
  and `Category.Meta.ordering` and `Payee.Meta.ordering` (both now
  `["name_key"]`, which also drops Category's join to its parent). Python-side
  sorts that still use `.lower()` and the accounts are S109.*
- **S5 — An internal code shows on screen.** The Number field's help text
  on the transaction form ends in "…starting over each year, **D9**)". Fix:
  drop "D9".
  *12/11/2026 (template review): the form page no longer shows this help
  text at all; its template renders the Number box without it. Templates
  are yours to word, so it isn't put back: the fix becomes deleting the
  unused help text in `TransactionForm.__init__`.*
  *Done 15/11/2026 (item 1.5).*
- **S6 — Edit mode's "saved" flash ignores dark mode.** The animation uses
  `--stashy-success-rgb`, which is never defined, so its fallback, Bootstrap's
  fixed green, always applies. Meanwhile `--stashy-positive-soft` (a pale
  green with a dark-mode twin) is defined and used nowhere. Fix: use it.
  *Done 15/11/2026 (item 1.6), with a test that every `--stashy-*` variable
  the stylesheet uses is defined in it (this was the only one that wasn't).*

### B. Security

- **S7 — Inside the app, getting a new recovery code is easier than
  changing the PIN.** See Q1. Also: `ChangePinForm.clean_current_pin()`
  checks the PIN without counting wrong tries, so all 10,000 PINs can be
  tried there with no lockout. **Decided (Q1, 10/10/2026):**
  - New recovery code gets a current-PIN box, like Change PIN.
  - A wrong PIN on either page counts toward the same 5-tries lockout as
    the PIN screen.
  - Reaching the lockout logs you out to the PIN screen, which shows the
    usual "try again in about N minutes" message.

  *Done 14/11/2026 (item 1.9).* One check, `security.check_pin()`, serves
  both pages through `CurrentPinForm` (Change PIN's form builds on it). A
  right PIN also clears earlier wrong tries, as the PIN screen does, and a
  locked stash refuses even the right PIN.
- **S8 — `.env.example` ships a usable secret key.** It says
  `SECRET_KEY=change-me-to-a-long-random-string`. README's manual setup
  copies it, and Stashy then runs with a key that's public on GitHub. The
  settings say there's deliberately "no fallback" for exactly this reason.
  Fix: leave the value empty, so Django refuses to start until it's set.
  Related: `bootstrap.py` writes `.env` from its own text, not from
  `.env.example`. The two have already drifted, and README says
  `.env.example` "is copied to .env on first run", which isn't true.
  Fix (Claude's call): `bootstrap.py` copies `.env.example` and fills in a
  new key and the port. One template, and README becomes true. Your own
  `.env` is never touched: this only runs when there's no `.env` at all.

  *Done 14/11/2026 (item 1.7), with two corrections (Claude's call):*
  - "Django refuses to start" wasn't true. With an empty key Django starts,
    and only the first page fails, as an error page. So `settings/base.py`
    stops Stashy itself, with a message that says how to make a key.
  - Only the key is filled in. With no `.env` yet, the port is always
    8000, which `.env.example` already says.
- **S9 — Inline scripts block a Content-Security-Policy.** There are 8
  inline `<script>` blocks, 6 `onchange=`/`onclick=` attributes and one
  `javascript:history.back()` link. See Q2 and S19.
  *12/11/2026 (template review): `history.back()` is in 4 templates, not 1:
  `generic_form`, `generic_confirm_delete`, `reminder_edit_scope` and
  `transaction_form`. S19's real Cancel link covers all four.*
  *Done 19/12/2026 (part B): no template has an inline script, an event
  attribute or a `javascript:` link, and a test fails for one. The header
  itself is item 5.10: it has blocked since 24/12/2026.*
- **S10 — Small hardening odds and ends.**
  - `manage.py check --deploy` shows four HTTPS warnings that can never
    apply to a localhost-only app. Silence those four by name, with a
    comment, so a real new warning stands out.
  - The "last stash" cookie can be read by page scripts. Nothing secret
    is in it, but `httponly` costs nothing.

  *Done 14/11/2026 (item 1.8), with G's note on the cookie. A test runs
  `check --deploy` and fails on any warning, so a new one can't hide.*

### C. Leftovers: dead tests, dead code, history notes

- **S11 — 21 tests only check that something removed stays removed.**
  They can't catch a bug: they'd fail only if someone added the old thing
  back on purpose. They guard history, not behaviour.
  - Fields and models: Category `is_active` (2), Reminder
    `auto_enter_days_before`, `is_active`, `name` (4), "biweekly", tags (5),
    `Transaction.payee_name`, payee default fields.
  - Removed text: the old starter-categories button, "top5-data", two old
    helper texts on the account form (2), two old Settings cards (2).
  - `WatchedExpensesMigrationPrefillTests` says it checks plan 01's Phase
    13 migration but never runs it. It only sets a many-to-many field.

  Fix: delete those 21. Three more tests mix a real check with "old label
  gone" lines; keep the check and drop the old-label lines. Where a deleted
  test shares its class with a real one (Skip, the reminder's label,
  weekly-every-2-weeks, payee search), keep the real one under a name that
  says what it checks. **Claude's call:** negative checks that protect
  behaviour stay (no pager for a short range, a secret never shown twice,
  nothing leaked into a page).
- **S12 — Dead bits.**
  - `stashyDate()` in `charts.js` is never called.
  - `CheckRatesForm` in `forms.py`: the settings view passes it as
    `check_rates_form`, and `settings.html` never uses it (found
    12/11/2026).
  - `.inline-add-row` styles a register row that no longer exists.
  - `db_router.clear_current_stash_alias()` is used only by tests; they
    can use `use_stash()`. `set_current_stash_alias()` stays, since
    CLAUDE.md uses it for the shell.
  - `STATICFILES_DIRS` points at a `static/` folder that doesn't exist.
  - `ReminderForm.Meta.help_texts["amount"]` repeats the model's own help
    text word for word.
  - `dashboard.REMINDER_LOOKAHEAD_DAYS` is only another name for
    `Reminder.DUE_SOON_DAYS`.
  - A stale comment says export files end in `<YYYYMMDD>`. Since plan 04's
    R4 they also carry the time.
  - `mascot-full-360.webp` is never used. **Claude's call:** use it in
    S19's shared page as the small-screen image (it was made for that),
    instead of deleting it.
- **S13 — History notes still in code comments.** Plan 02's C2 moved
  them to DEVLOG for the files it touched and left the rest "for when a
  file is next edited". 48 lines in 12 files still read like a changelog
  ("2026-09-14 follow-up", "Phase 12:", "the user's own call,
  16/09/2026").
  - **Number clash:** code comments say "R3", "R4", "R5", "R8" meaning
    plan 01's report decisions. Plan 04 has its own R1–R9, so `forms.py`'s
    "R3: reports default to This month" reads as plan 04's R3 (the import
    change). CLAUDE.md's "(R1)" for the category-type rule has the same
    clash with plan 04's R1 (the search bug).
  - **Fix:** one pass. Describe the rule in words, and keep the "why".
    D1–D10 stay: CLAUDE.md uses them as the names of settled rules.
  - **Boilerplate:** Django's template docstrings in `stashy/urls.py`,
    `wsgi.py` and `asgi.py`, and `.gitignore`, which is GitHub's 200-line
    Python template (Flask, Scrapy, Celery, SageMath…).
    **Claude's call:** cut `.gitignore` down to what Stashy really has,
    keeping every entry that matters here.

### D. Structure (SOLID and Django conventions)

- **S14 — The Reports page is one 231-line function.** `reports_view`
  computes all eight reports inline. Part of report 6's logic (the summary
  rows) lives only there, which is how S3 happened. The export registry
  builds its own versions of the same tables.
  - **Fix:** one builder per report in `reporting.py` (or a small
    `reports` module) that returns that report's table and chart data. The
    page loops over them, and `REPORT_EXPORTS` points at the same
    builders.
  - **Behaviour:** identical, apart from S3. It also makes "only compute
    what's on screen" possible later, if Reports ever feels slow.
  - *Done 27/11/2026 (items 4.1 and 4.2).*
- **S15 — Domain rules live in forms.**
  - **What:** `AccountCreateForm.save()` creates the opening-balance
    transaction, and `TransferForm.save()` creates both transfer legs.
    Because the rule sits in a form, the admin's **Add account** skips the
    opening balance, which D1 says every account has. Plan 02's F54 fixed
    the same kind of gap for other rules.
  - **Fix:** `services/accounts.py` with `open_account()` and
    `transfer()`. The forms, the welcome wizard and the admin's add page
    all call it.
  - *Done 25/11/2026 (item 3.1).*
- **S16 — View modules borrow each other's private helpers.**
  - `exports.py` imports `_report_filters` from `reports.py` and
    `_filtered_transactions` from `transactions.py`. Every view imports
    `_`-named functions from `_helpers.py`.
  - The CSV/XLSX writers sit in `_helpers.py` but only `exports.py` uses
    them.
  - `forms.py` holds two helpers that aren't forms
    (`watched_expenses_picker_context`, `convertible_currencies`).
  - **Fix:** a `finance/filters.py` with public `transaction_filters()`
    and `report_filters()`. The writers move into `exports.py`. The helper
    names lose the underscore, since the module name `_helpers` already
    says "internal". The two helpers move next to their callers.
  - *Done 25/11/2026 (item 3.2).*
- **S17 — `currency.py` does three jobs.** It holds the currency list and
  money formatting (no database), `RateTable` (database reads) and the
  Frankfurter fetch (network and writes). That's why `models.py` and
  `currency.py` import each other, with two "Imported here" workarounds.
  Fix: move `RateTable`, `convert_balances()` and `fetch_latest_rates()`
  to `services/rates.py`. `currency.py` keeps only plain data and
  formatting, and both workarounds go. *Done 25/11/2026 (item 3.3).*
- **S18 — The same thing written in several places.**
  - **Category totals in `reporting.py`:** "sum each category's converted
    amounts over a range" is written five times. One helper.
  - **Reminder copies:** the same 8-field copy is written twice in
    `Reminder` (`record_period`, `regenerate_occurrences`), although
    `SERIES_FIELDS` already lists the fields. The "who is it for" label is
    also written twice.
  - **Category type order:** both a dict and a `Case/When` copy of it.
  - **Stash folder layout:** "backups" is named three times
    (`backup.BACKUP_DIR_NAME`, `registry.BACKUPS_DIR_NAME`, a bare string
    in `views/settings.py`), and "db.sqlite3" four times. `bootstrap.py`
    repeats `list_stashes()` with its own hard-coded `stashes` folder.
    Plan 06 (the .exe) wants every folder path in one place.
  - **JavaScript:** the money formatter is copied in `dashboard.js` and
    `account_reconcile.js`. The number helpers live in `charts.js`, so
    every page loads Chart.js (about 200 KB) even with no chart on it.
  - **Plurals:** written four different ways (`_plural()`, inline
    `'s' if`, `categor{'y'…}`).
  - **Form styling:** `BootstrapFormMixin` exists, but four forms still
    set their CSS classes by hand.
  - **Dates in imports:** `importing._parse_date()` repeats
    `regional.parse_date()`.
  - *The Python parts were done 25/11/2026 (item 3.4); the category totals
    are S96 (4.4) and the JavaScript (`format.js`, Chart.js only where
    there is a chart) was done 19/12/2026 (item 5.4).*
- **S19 — Templates repeat themselves, and the generic form isn't
  generic.**
  - **Shared page frame:** seven pages (the 5 picker and PIN pages, the
    welcome wizard, the error page) each repeat the same 25-line frame:
    head, mascot panel, wordmark, theme button. One shared base template.
    *12/11/2026 (you, reading `registration/`): one base for the left side,
    so changing the image means changing one file. This is that item: the
    mascot image is in all 7 files today.*
    *Later on 12/11/2026 (you, after noticing `welcome_base.html` repeats
    the login frame): two frames with names that say what they are. Your
    choice: `base.html` stays (inside the app, with the sidebar; it's the
    name every Django developer looks for first) and the new frame is
    `mascot_base.html` (squirrel on the left, card on the right), both at
    the top of `finance/`. Three levels, as Django's own docs suggest: the
    two frames; thin area layouts that sit with their pages (S28 "by use"):
    `welcome/welcome_base.html` adds the step counter and the date-picker
    scripts, `error_base.html` beside `404.html`/`500.html` adds S30's
    error tag and the Back to Stashy button; then the pages. The five
    picker and PIN pages extend `mascot_base.html` directly. Today's
    differences become switches in the frame: the "Stash smarter." line
    under the squirrel stays on login, picker and create stash only. You
    chose the light/dark switch on all seven (today forgot PIN, recovery
    code and both error pages lack it); the frame loads `stashy.js`, which
    is a static file, so the 500 page can still do without any context.*
  - **Generic form:** `generic_form.html` carries Reminder-only and
    Category-only scripts. Two of them are the same code with different
    field names. Move them into one static `forms.js`, driven by
    `data-` attributes on the fields, the way `data-range-date` already
    works.
    *12/11/2026 (you, reading templates): "generic forms seems really
    random", maybe the name, maybe what's inside. Both: the name says how
    it's used, not what it is, and 100 of its 143 lines are five scripts for
    one form each (one for categories, four for reminders), plus the
    reminder-only "whole series" banner. Claude's additions to this item:
    rename it `form_page.html` (and `generic_confirm_delete.html` to
    `delete_page.html`), and give reminders a small `reminder_form.html`
    that extends it and adds the series banner, so the shared page holds
    only what every form has: title, fields, Save/Cancel, tips. You
    accepted these the same day.*
  - **Auto-submit:** `onchange="this.form.submit()"` (5 places) becomes
    a `data-auto-submit` attribute handled in `stashy.js`.
  - **Cancel button:** it becomes a real link back to the list instead
    of `javascript:history.back()`, which leaves Stashy if the page was
    opened directly.
  - *The shared frame was done 19/12/2026 (item 5.1). The generic form,
    auto-submit and Cancel parts are items 5.2 and 5.3, done the same day
    (part B).*
- **S20 — Small Django habits and rule slips.**
  - `reminder_skip` checks for POST by hand (a GET redirects); everything
    else uses `@require_POST` (a GET gets "405 not allowed").
  - `SystemManagedCategoryGuard` loads the category, then the edit view
    loads it again.
  - The admin's Transactions, Reminders and Reconciliations lists load
    each row's payee and category one row at a time. Fix:
    `list_select_related`.
  - **Money rule:** CLAUDE.md says aggregates go through `to_cent()`.
    The Transactions total and the payee totals don't, and
    `Account.balance` and `reconciled_balance()` round with
    `.quantize(CENT)`, a different rounding mode.
  - `transaction_form_view` is 104 lines. Pre-filling from a reminder
    becomes its own helper, and "the memo used last time with this
    category" becomes a `Payee` method.
  - An unknown `?range=` value on Transactions silently becomes "Last 12
    months" (Reports' fallback). **Claude's call:** treat it as the
    page's own default, "This year".
  - *Done 25/11/2026 (item 3.5), apart from the second initial-value block of
    `transaction_form_view` (3.7, S45).*

### E. Documentation

- **S21 — Too little where it matters, too much where it doesn't.**
  - **Too little:** no module docstring in `models.py`, `forms.py`,
    `middleware.py`, `money.py` or the view modules. `resolve_range()`,
    the date-range rules every report and the Transactions page rely on,
    has none. `reporting.py`'s module docstring describes only half the
    module. `Profile`'s docstring says "preferences", but it also holds
    the owner name, the wizard step, the PIN lockout and the recovery
    code.
  - **Too much:** the history notes (S13), Django boilerplate, and long
    narrative comments that retell what the next line says.
  - **Wrong:** README's `.env.example` line (S8). The reminder tip
    hard-codes "7 days" instead of reading `Reminder.DUE_SOON_DAYS`. So does
    the dashboard's empty Due-soon message ("Nothing due this week", "in
    the next 7 days"), while the line above it reads the real value (found
    12/11/2026).
  - **Fix:** one short paragraph at the top of each module (what it's for
    and what it must not do), docstrings on the few central functions,
    and trim the rest.

### F. Your additions

Things you find strange while reading the code yourself go here. Write
them in yourself, or tell Claude "add to 03: …" in chat. Claude files each
one as the next S number (S22, S23, …), checks it against the code, and
then proposes which phase it joins. A new item doesn't start on its own.
Anything you ask for while reading the code goes here, even a change you'd
see on screen (your call, 24/10/2026). Claude fixes nothing from it until
you say so. Plan 04 ("add to 04: …") stays for what you notice while using
Stashy.

| # | Added | Where | What | Status |
|---|-------|-------|------|--------|
| S22 | 24/10/2026 | `audit/admin.py`, `format_timestamp()` | The audit log's time showed milliseconds and the offset (`2026-09-15 15:06:48.930 +03:00`): more than you need, and the `+03:00` kept confusing you. Now `2026-09-15 15:06:48`, still in your own time zone and year first (you chose that over the stash's date format). Overrules part of plan 01's A3 (15/09/2026). | **done 24/10/2026**, fixed before it was filed. |
| S23 | 24/10/2026 | `audit/tests.py`, `OnCommitUsesTheStashTests` | PyCharm showed a red "Unresolved reference 'db_for_write'" in a test that runs fine: `mock.patch("audit.signals.router.db_for_write")` names a path PyCharm can't follow. Now `mock.patch.object(audit_signals.router, "db_for_write", …)`. | **done 24/10/2026**, fixed before it was filed. |
| S24 | 11/11/2026 | `finance/management/commands/reset_pin.py`, `handle()` and the `--pin` help text | Without `--pin`, the command asks for the new PIN with `getpass`, which shows nothing at all while you type ("Omit to be prompted (input is hidden)"). You'd like a `*` for each digit, so you can see how many you've typed. Python 3.14's `getpass` can do that (`echo_char="*"`), but Stashy runs on 3.12. Fix: a small helper that reads one key at a time on the Windows console (`msvcrt.getwch()`), prints `*` per key, takes Backspace back, finishes on Enter and stops on Ctrl+C; anywhere else (input piped in, or not Windows) it falls back to plain `getpass`. The help text becomes "Leave it out to be asked (each digit shows as *)". A test feeds it keys. Proposed phase: 1, next to S7, the other PIN-entry item. Note: plan 04's R9 (the same command crashing when the owner name's case differs from the folder's) is in this file too. *11/11/2026 (you): do them together. Both are Phase 1, item 1.10.* *14/11/2026: plan 07 moved Stashy to Python 3.14, so the command uses `getpass`'s own `echo_char="*"` and needs no key reader of its own (Claude's call). `Stashy.bat` still installs on 3.12 and 3.13, which have no `echo_char`; there it asks as before, with nothing shown.* | **done 14/11/2026** (item 1.10) |
| S25 | 11/11/2026 | `finance/services/importing.py`, `_detect_date_format()` and the comment above it | You'd like date detection to cover the whole file: one date like `1/13/2022` means every date in it is month-first. **It already works that way (Claude checked the code):** every row's date is looked at before any row is read, and the first date that can only be read one way settles the whole file, so with `1/13/2022` anywhere, `03/04/2022` is read as 4 March. Two things make it look otherwise. The comment says "Ambiguous rows … are skipped", which means skipped *while guessing*, not left out of the import. And today's tests have only one row each, so nothing proves an earlier ambiguous row follows a later deciding one. Fix: reword the comment, and add a test with ambiguous rows before the deciding one. Claude's find: a file mixing both ways (`13/01/2022` and `01/13/2022`) trusts whichever comes first. Under plan 04's R3 (a date Stashy can't read fails the import, listing the rows), such a file will fail and say which rows, which is enough. Proposed phase: 2 (documentation and tests). | **done 16/11/2026** (item 2.6) |
| S26 | 11/11/2026 | `finance/templates/finance/account_reconcile_review.html`, the reconcile page | **Mark all** sits on its own line above the two tables, on the right, while **Finish reconciling** and **Cancel** are at the very bottom, on the left. You'd like one line: Mark all on the left, Finish reconciling and Cancel on the right, on the line where Mark all is now. Proposed phase: 5 (templates). | done 21/12/2026 (item 5.5) |
| S27 | 12/11/2026 | `finance/templates/finance/account_reconcile_start.html`, the reconcile page's first step | Today only **Opening balance** is a row with its label on the left and the amount on the right. The two statement boxes have their labels above them, fill the card's width, and the balance box has the hint "The ending balance shown on your bank or card statement." under it. You'd like all three as rows, labels on the left and values on the right, with the hint centred below. **Claude's suggestion (your choice):** the three rows as you describe, with the two boxes only as wide as a date or an amount, right-aligned, so the three values line up under each other like on a statement. The hint goes under its own label, on the left, small and grey, instead of centred below: it stays next to what it explains, and the right side stays a clean column of values. Start reconciling and Cancel go on the right, the same side as on the next page after S26. On a phone the rows fall back to the label above its box. Proposed phase: 5, with S26. *12/11/2026 (you): the hint under its label, on the left, on one line, not two. So the wording stays short ("as shown on your bank or card statement") and the label side is wide enough to hold it on one line on a normal screen; only a phone may wrap it.* | done 21/12/2026 (item 5.5) |
| S28 | 12/11/2026 | `finance/templates/finance/` (34 pages and an `includes/` folder, all side by side) | You're uneasy that every template sits in one folder; you'd usually split them by area (transactions, reminders, …). **Claude:** both are normal in Django. One flat folder named `<thing>_<action>.html` is Django's own default (its generic views look for `finance/transaction_list.html`), and it's fine for small apps. At Stashy's size, folders per area are clearer, and the code is already split that way: `views/` has one module per area and the tests one file per area. So the templates follow the same map: `accounts/` (list, detail, delete, transfer, both reconcile steps), `categories/`, `payees/`, `transactions/`, `reminders/`, `imports/`, `reports/` (with its three report-only pieces from `includes/`), `settings/`, `dashboard/`, `welcome/`. Shared pages stay at the top of `finance/`: `base.html`, `error_page.html`, and S19's `form_page.html` and `delete_page.html`; `includes/` keeps only pieces several areas use. Two folders stay where they are, because Django looks for them by name: `registration/` (the picker and PIN pages; Django's login view looks there) and `404.html`/`500.html` at the top. Claude's call: files keep their full names (`transactions/transaction_list.html`, not `transactions/list.html`), so PyCharm's tabs and search results never show five files all called `list.html`. The work is mechanical: move the files, update each view's `template_name`, the `{% extends %}`/`{% include %}` paths and the tests that name a template. Proposed phase: 5, as its first step, so S19's new files land straight in their folders. *12/11/2026 (you): "folders it is", and you accept Claude's other suggestions here and in S19, S25 and S27.* *Later on 12/11/2026 (you): each layout sits with the pages that use it ("by use"), not all layouts together. So `welcome_base.html` goes into `welcome/` with the five steps, and the error pages' layout leaves `finance/` to sit beside `404.html` and `500.html` at the top of `finance/templates/`, renamed `error_base.html` (Stashy names its layouts `*_base.html`, like `welcome_base.html`). `404.html` and `500.html` themselves don't move: Django looks them up by exact name at the top, and moving them would need our own error handlers in `stashy/urls.py`. The only cost: `error_base.html` is outside the app's own `finance/` folder, which normally keeps names from clashing with another app's, and nothing Stashy installs has a template of that name.* | done 19/12/2026 (item 5.0) |
| S29 | 12/11/2026 | `finance/templates/finance/settings.html` (Watched expenses card) and `welcome_watched_expenses.html`, with `includes/category_checkbox_filter.html` | Found while checking the two red "Invalid id reference" marks PyCharm shows in `settings.html`. **Those two are false alarms (Claude checked the rendered page):** every label points at a box that exists (`id_main_currency`, …, `id_watched_expenses_title`) and no id repeats. PyCharm reads the template as plain HTML, so it takes `{{ field.id_for_label }}` as a literal id; nothing to change in the code. The real find: the **Categories** label next to the tick-some-categories dropdown has no `for`, and the dropdown's button has no id, so clicking the word does nothing and a screen reader doesn't connect the two. Fix: the include gives its button an id built from `field_name`, and both pages' Categories labels point at it with `for` (clicking the label then opens the dropdown). Transactions has no visible label there and needs none: its button text already says "All categories" or "3 categories selected". Proposed phase: 5 (templates). | done 21/12/2026 (item 5.6) |
| S30 | 12/11/2026 | `finance/templates/404.html`, `500.html` and their shared `finance/error_page.html` (`error_base.html` beside them after S28) | You like how the two error pages look, but they're hard to tell apart from the PIN login page: same squirrel, same card, nothing that says "error". You chose a small coloured tag above the heading, with a warning icon (`bi-exclamation-triangle-fill`, from the Bootstrap Icons Stashy already ships): **Error 404** in soft gold (a missing page is a mild problem, usually an old link) and **Error 500** in soft red (something really broke). Everything else stays as it is: the squirrel, the wordmark, the headings, the text and the button. How: `error_page.html` gets a block for the tag and each page fills in its code and colour. The 500 page gets no context, and the tag needs none (plain HTML and a class). Claude's call: the colours come from the tokens the reminders' Overdue and Today badges already use (`--stashy-negative(-soft)`, `--stashy-gold-soft`/`--stashy-gold-ink`), as one shared pair of pill classes that those badges switch to as well, so the colours are defined once and dark mode comes for free. A test checks that each page shows its tag. Proposed phase: 5 (templates). | done 21/12/2026 (item 5.7) |
| S31 | 12/11/2026 | `finance/views/dashboard.py`, `dashboard.html` (Net worth tile) | Found by the template review you asked for (12/11/2026), like S32-S37. The dashboard's net worth quietly leaves out every account whose currency has no known exchange rate. The Accounts page warns about this ("No known rate for USD — not included above"), and the dashboard view gets the same list (`missing_rates` from `convert_balances()`) but the page never shows it, so the total is simply lower, with no hint why. Fix: the same warning under the Net worth tile, from one small include that the Accounts page uses too (no copy-paste). A test with a USD account and no USD rate. Proposed phase: 1. | done 15/11/2026 (item 1.11) |
| S32 | 12/11/2026 | `finance/templates/finance/settings.html`, the Exchange rates table | The "As of" date is `{{ known.date }}` without `sdate`, so it ignores the stash's date format (a month-first stash still sees day-first). "Source" shows the stored code (`manual`, `Frankfurter`) instead of its label from `ExchangeRate.Source` ("Typed in", "Frankfurter (ECB)"): the same kind of slip as S5. Fix: `sdate`, and the label instead of the code. A test with a month-first stash and a typed-in rate. Proposed phase: 1. | done 15/11/2026 (item 1.12) |
| S33 | 12/11/2026 | `dashboard.html` ("Saved in" tile), `reports.html` (report 5's "Savings rate"), `percent_fmt()` in `finance/views/reports.py` | The savings rate is printed the Python way, so a stash with the `10.000,50` number format sees "71.2%" next to "1.200,00 €". Fix: through the stash's number format (`money:1` in the templates, the same `regional` formatting in `percent_fmt()`). A test with the `10.000,50` format. Proposed phase: 1. | **done 14/11/2026** (item 1.13) |
| S34 | 12/11/2026 | `finance/tests/test_pages.py`, `RenderCheckTests` | The test that catches leaked template code renders only 14 pages and looks only for `{#`, `#}`, `{%`, `%}`. Not covered: the transfer page, both reconcile steps, every add/edit/delete page, category usage, payee detail, the reminder scope page, backup restore, the welcome steps, login, picker, create stash, forgot PIN, 404 and 500. The review rendered all of them and none leaks today, so this is a safety gap, not a bug. Your call (12/11/2026): "fix whatever you need here", so Claude's call on the details: every page Stashy has, plus a check that fails when a new page in `finance/urls.py` is missing from the list (with a short, commented skip list for POST-only URLs and exports), so a new page can't be forgotten; it also looks for `{{`/`}}` outside `<script>` blocks; and the test's `date.today()` becomes `timezone.localdate()`, as the rules say. Proposed phase: 2. | **done 16/11/2026** (item 2.7) |
| S35 | 12/11/2026 | Templates across `finance/` and `registration/`; `transaction-quick-edit.js`, `reports.js` | Things a screen reader or keyboard user trips over; nothing changes on screen except that clicking a label now puts you in its box. **Labels not linked to their box** (the S29 kind): Import (Account, File, Date format), the Reports filters (Date range, Subtotal by, Average interval, Account, Start, End); on Reports the "?" icon moves out of the label, so clicking it doesn't jump into the box. **Controls with no name:** the login PIN box, the reconcile tick boxes ("Reconcile Lidl 05/11/2026"), Edit mode's controls in `<template id="quick-edit-controls">`, and the pencil and bin buttons on the Accounts, Categories, Payees and Reminders lists (`aria-label="Edit"`/`"Delete"`, as Transactions already has). **Not reachable with Tab:** Reports' show/hide-subcategories arrow (`report-toggle-icon`, in both report tables and the Net worth table) becomes a real button that says whether it's open, looking the same; the "?" help icons get a name ("About Date range"). **Headings:** 15 pages use `<h3>` for their page title; they get `<h1 class="h3">` like the rest (same look). **Charts:** the 8 report charts and the dashboard donut get `role="img"` and a short description. **Transactions' Rec. tick** gets hidden "Reconciled" text. Your call (12/11/2026): none of this is yours to decide. Proposed phase: 5. | done 21/12/2026 (item 5.6) |
| S36 | 12/11/2026 | `account_list.html`, `transaction_form.html`, `reports.html`, `includes/sidebar_contents.html`, the transaction counts | Small on-screen slips, Claude's to fix (polish): Accounts' warning repeats a currency once per left-out account ("No known rate for USD, USD"), so each shows once (with S31's shared warning); the transaction form's browser tab says "New transaction" while its heading says "Enter reminder" (the title gets the same if/elif); Reports' error box uses internal field names ("Interval: Select a valid choice…" for the box labelled "Average interval"), so it uses the labels; the sidebar highlights Settings on Change PIN, New recovery code and Restore backup too; counts like "2500 transactions · showing 1001–2000" get the stash's thousands separator (worked out from the code, check when building). Proposed phase: 5. | done 21/12/2026 (item 5.8) |
| S37 | 12/11/2026 | `reports.html`, `welcome_categories.html`, `includes/head_assets.html`, `account_reconcile_review.html`, three pages with an inline width, `settings.html` | Leftovers in the templates, nothing you'd notice today: Reports' "View them" link puts display-format dates in the URL (`start|sdate`), while Stashy's own links carry YYYY-MM-DD (`regional.parse_date()`), so `date:"Y-m-d"`; "26 top-level categories" on the welcome step is typed in, so the view counts them from the spreadsheet; the `theme-color` tag is the light colour in both modes, so it gets a dark twin; reconcile's hidden balance and `data-amount` use the raw value where Transactions uses `unlocalize`, so they do too; `style="max-width: 560px;"` written into `generic_confirm_delete`, `backup_restore_confirm` and `reminder_edit_scope` becomes one class in `stashy.css` (with S19's `delete_page.html`); Settings' Restore link gets `urlencode` on the backup name (safe today: the names are plain letters, digits, `-`, `_` and `.`). Proposed phase: 5. | done 21/12/2026 (item 5.8) |
| S38 | 12/11/2026 | `finance/templates/finance/account_detail.html`, the register's Status column | Rows that aren't reconciled show "—" in a `badge text-bg-light text-muted border` pill. Bootstrap keeps `text-bg-light` near-white in dark mode, while `text-muted` turns the dash pale, so every such row gets a bright pill with a barely visible dash. Same kind of bug as S6. You looked at it and said fix it (12/11/2026). Claude's call: a plain muted "—" without the pill, as Transactions' Rec. column already does; it reads the same in both modes and needs no new CSS. The green **R** pill for reconciled rows stays. A test that the register no longer uses `text-bg-light`. Proposed phase: 1, next to S6. Built as a muted dash in a `<span class="text-muted">`, like the register's other dashes. | done 14/11/2026 (item 1.14) |
| S39 | 12/11/2026 | `finance/views/transactions.py` (`TRANSACTION_LIST_SORT_FIELDS`), `finance/views/accounts.py` (`ACCOUNT_REGISTER_SORT_FIELDS`), `transaction_list.html`, `account_detail.html` | The Payment and Deposit headers both sort by `amount`, so clicking either does the same thing and both show the arrow. Your call (12/11/2026, yes to Claude's suggestion): each sorts its own side. Payment: the first click puts the biggest payment first, the second the smallest; rows with no payment (deposits) stay at the bottom either way. Deposit works the same way for deposits. Only the clicked header shows the arrow. On both Transactions and the account register. A test for each column and each direction. Proposed phase: 1 (two headers doing the same is a bug). Built with the keys `payment` and `deposit`; the old `?sort=amount` is ignored. Also on the export. | done 14/11/2026 (item 1.15) |

| S40 | 13/11/2026 | `pyproject.toml` (`[tool.ruff.lint.isort]`) and the 14 files whose imports it reorders | You group imports as Python's own, then Django, then the project's (your SpotiCode habit). Stashy already groups and sorts them, through ruff's `I` rule (`ruff check .` fails on a wrong order, `ruff check --fix .` sorts), but Django shares one group with the other outside libraries (dateutil, ofxparse, openpyxl, whitenoise, tzlocal), sorted alphabetically, so `dateutil` comes before `django`. Fix: Django gets its own group, after Python's and before the other libraries (`section-order` plus a `django` section, three lines in `pyproject.toml`), then `ruff check --fix .` rearranges the 14 files that mix Django with another library: 9 app files and 5 test files (a dry run, 13/11/2026; nothing else changes). No group labels like `# Django`: the sorter keeps a comment attached to the import below it, so after sorting the labels land in the wrong place and split the groups (Claude tried it on a copy), and the blank lines and the module names already say which group is which. Your call (13/11/2026): Claude's way. **Also (your habit, added 13/11/2026): two blank lines after the imports in every file.** PEP 8 asks for two before a top-level `def` or `class` and gives no number before anything else. Ruff's sorter decides by what follows: two before a `def` or `class` (36 files today), one before a constant (38 files, e.g. `PAYEE_SORT_KEYS` in `payees.py`). `lines-after-imports = 2` in the same `[tool.ruff.lint.isort]` block makes it two everywhere (Claude tried it on scratch files), and `ruff check --fix` adds the missing line in those 38 files. Proposed phase: 3, as its first step (3.0), so the moves after it are written in the new order and the reshuffle stays out of their diffs. **Built 20/11/2026** exactly so: `section-order`, `lines-after-imports = 2` and a `django` section in `[tool.ruff.lint.isort]`, then `ruff check --fix` reordered 47 files (the ones that mix Django with another library, plus the ones that only gained their second blank line). | **done 20/11/2026** (item 3.0, first commit) |
| S41 | 13/11/2026 | `finance/services/importing.py` (`_RECONCILED_FALSE_VALUES`, `_import_rows()`), `finance/tests/test_imports.py` | You'd like an empty Reconciled cell to count as "no". **It already works that way (Claude checked the code):** an empty cell, a cell holding only spaces and a file with no Reconciled column all become `""`, and `""` is in `_RECONCILED_FALSE_VALUES`, so the transaction comes in unreconciled. The same goes for `n`, `no`, `false`, `0`, `u`, `unreconciled` and `uncleared`, and for Excel's FALSE and 0. Anything else counts as reconciled (`R`, `yes`, TRUE, `1`, …). What's missing: no test proves it. `test_an_excel_file_with_real_dates` has a row with an empty Reconciled cell but checks only its payee, and no CSV test has the column at all. Fix: one test with an empty cell, a spaces-only cell and a missing column (CSV and Excel) that all come in unreconciled, next to one marked `R` that comes in reconciled; and the docstring says what a blank means ("blank means not reconciled"), not only that it may be blank. **Claude's find, your call (13/11/2026: "yes, file it"):** `c` and `cleared` count as reconciled today, but in Quicken `c` means the bank has the transaction and you haven't reconciled it against a statement yet; only `R` means reconciled. Imported as reconciled, a cleared transaction never shows up in the next Reconcile checklist and is already counted in the opening balance Reconcile starts from. So `c`, `cleared` and `*` (older Quicken files mark cleared with `*`) join the "no" list and come in unreconciled, while `R`, `X` and `reconciled` still come in reconciled. Transactions already imported stay as they are. Claude's call: the value decides, not the column's heading, so a `Yes` in a column headed "Cleared" still counts as reconciled (rare in bank files). The same test covers the new values. Proposed phase: 1, since it's now a behaviour fix and the test goes with it. | done 15/11/2026 (item 1.16) |
| S42 | 13/11/2026 | `finance/views/*.py`: the 26 `render()` calls that build their dictionary inside the call, the 2 that pass `_reconcile_review_context(...)`, and `CLAUDE.md` | Every function view builds `context = {...}` first and ends with `return render(request, "<template>", context)`, the way you write views elsewhere. Today Stashy has no rule: 26 calls build the dictionary inside `render()`, and only the three biggest views (dashboard, Reports, the transaction list) use a `context` variable. Why (agreed 13/11/2026): the `return` line looks the same everywhere and stays short, the context reads as its own block, a key added only sometimes is a plain `if`, and it's what Django's tutorial teaches. Per file: accounts 4 (+2 helper calls), auth 5, categories 1, imports 1, payees 2, reminders 3, settings 4, transactions 2, welcome 4. **Your find:** `import_transactions`'s `render()` line is longer than PEP 8's "Maximum Line Length" (79). Claude checked them all: 7 `render()` lines are over 79 only because the dictionary sits on the same line, and this change brings each to 75 or less: `accounts.py` (`account_transfer`), `auth.py` (`stash_picker`), `imports.py` (`import_transactions`), `payees.py` (`payee_detail`), `reminders.py` (`reminder_edit`'s scope page), `settings.py` (`recovery_code_view`, `backup_restore`). Claude's calls: (1) a value that is a calculation is worked out in a named variable above the context, not inside it, so no context line runs long either: `lockout_minutes` in `forgot_pin`, `recent_backups` in `settings_view`, the payee list's `categories`, and the two `cleaned_data` values reconcile passes to `_reconcile_review_context()`; (2) `account_reconcile` builds the same start-page context twice, so one `_reconcile_start_context(account, form)` builds it; (3) `context = _reconcile_review_context(...)` also counts as "context first". Six `render()` lines stay over 79 afterwards, because a long template name sits deep inside an `if` (both reconcile steps, both recovery-code pages, the transaction form): fine under Stashy's 119 limit, the only limit ruff checks. Nothing changes on screen, and no test changes. CLAUDE.md gets the rule. Proposed phase: 3, item 3.6. | **done 27/11/2026** (item 3.6) |
| S43 | 13/11/2026 | `pyproject.toml` (`line-length`), then every file `ruff format` rewraps; plan 02's decision C1 | Lines may be 99 characters, not 119. PEP 8's "Maximum Line Length" is 79, and it lets a team agree on up to 99, no more. Plan 02's C1 (25/09/2026) chose 119 and gave as its reason that PEP 8 allows "up to 99/119", which misreads PEP 8. You asked for PEP 8 then, and again on 13/11/2026. Measured on a scratch copy (13/11/2026): with `line-length = 99`, `ruff format` rewraps 59 files by itself, and 63 lines are left for hand fixing (long strings and comments ruff can't split). The other 30 files don't change. **Comments and docstrings (your call, 13/11/2026):** PEP 8's 99 comes with a second condition, that comments and docstrings stay within 72. That's PEP 8's number for comments at any code width; you said 79, and 72 is what PEP 8 means. 1,162 comment and docstring lines are longer than 72 today, and 1,043 are longer than 79, so the work is about the same either way. Claude first suggested skipping it as too much hand work. You pointed out that S21's pass reads every comment and docstring anyway, which makes the extra work small, so they're rewrapped to 72 in that pass (Phase 2, item 2.5). At the end of it, ruff's `W505` is switched on with `max-doc-length = 72`, so it stays true. (Pick 79 instead if you'd rather: same work, one number in `pyproject.toml`.) When built, plan 02's C1 gets a revision note pointing here. Proposed phase: 3, item 3.0, with S40: both are tool settings that reshuffle many files, so they go first, each as its own commit, and the structural moves after them start from the new layout. **Built 20/11/2026** exactly so: `line-length = 99`, then `ruff format .` rewrapped 67 files by itself (the 59 of the 13/11 count, plus the `scripts/dev` tools and files that grew since), and 39 lines were left for hand fixing (the 63 of the count had shrunk: the 72-column comment pass had already rewrapped many). Claude's calls on the 39: a long message or help text is split into adjacent string literals at a space, so the text is byte for byte the same (checked: a script compared every changed file's syntax tree with its copy from before, and only 10 places differ: 8 where a name was introduced, and the fixture and its regex below); a long f-string gets its calculation in a named variable above it (`changelist`, `due_date`, `rate_date`, `figure`/`biggest`, `created`/`rows`, `noun`, `mode`); and the one test fixture that is data, `OFX_FILE`'s transaction line in `test_imports.py`, was broken after `<FITID>1` (OFX files put tags on separate lines; the file reads the same), which made `test_a_transaction_repeated_within_one_ofx_file_is_a_duplicate` need `re.DOTALL` on its regex, the one test edited. The code review (section Q) then found five more lines that ruff skips because they have no whitespace (`backup.py`'s name pattern, three test strings, the OFX fixture's last line): split too, so no code line anywhere is over 99. Plan 02's C1 got its revision note. | **done 20/11/2026** (item 3.0, second commit) |
| S44 | 13/11/2026 | `finance/views/payees.py` (`payee_list`), and the rule for the whole code | You find `payees.py` heavy with comments. You want docstrings and comments, but only ones that explain something a reader wouldn't see from the code, not ones that retell common logic. Your rule: trim, don't strip. Claude checked each of the four comments: all four explain a real "why", so none goes, but two are wordier than they need to be. (1) The 5-line comment above the three queries: it says the page asks the database once per kind of data rather than once per payee, because the list can hold hundreds of payees. That's worth keeping, in 2 lines; the part that lists what each query fetches repeats the code below it. (2) The 3-line comment on `.order_by()`: Transaction's default ordering by date would slip into the `DISTINCT` and repeat each category once per date. A real Django trap; keep it, in 2 lines. (3) "sort key only - the template shows one per row": keep. (4) The currency-blind `total_sort_value`: keep, in 1 line, since adding up different currencies is deliberate and only good for ordering. `payee_list`, the file's longest function, has no docstring; it gets a one-line one. Note: the whole-code review of 13/11/2026 (not filed yet) suggests moving this maths out of the view into a helper; if that happens, the comments go with the code, and comment (1) becomes the helper's docstring. The same rule applies to every file in S21's "trim the rest" pass (Phase 2). *Later on 13/11/2026:* the comment in `welcome.py`'s `_step_watched_expenses` ("The model's "Bills & Utilities" default…") read to you like a category that doesn't exist. It's right and it stays: it means `Profile.watched_expenses_title`'s default (`default="Bills & Utilities"` in `models.py`), and it explains why the first visit blanks the title box. It gets reworded to name the field, e.g. "Don't pre-fill the title's model default ("Bills & Utilities") on a first visit; coming Back keeps what was saved." *(Superseded the same day by S46: the default becomes "Watched expenses", and that line and its comment go.)* Proposed phase: 2, with S21. | open (decided 13/11/2026) |
| S45 | 13/11/2026 | 19 files of app code (tests not counted); the worst listed below | You see places where a lot of code sits in one block, with no blank line between its steps. **Not overstated (Claude measured, 13/11/2026):** 47 stretches of 15 or more lines holding 8 or more statements with no blank line, in 19 files. PEP 8: "Use blank lines in functions, sparingly, to indicate logical sections." Rule (Claude's call): one blank line between a function's steps (read the request, query, build, respond), none inside one step. So an `if`/`elif` chain that makes one decision stays together: `resolve_range()`, `period_bucket()` and `_zone_table()` look dense but are lookup tables, and blank lines would only break them up. The ones that need it: `transaction_form_view` (about 90 lines with one blank line; it needs more than blank lines: the initial values for a reminder's Enter and for a new transaction each become a small helper, by your rule of one job per function), `account_reconcile` (40 lines; S42's start-page helper shortens it too), `reminder_list` (30 lines, its comments also trimmed by S44's rule), `audit/signals.py`'s `log_save` and `log_m2m`, `Reminder.regenerate_occurrences()`, `Category.clean()` (to check: it may be one chain of rules), `_report_filters`, `_import_ofx_rows`, the welcome steps, `stash_create`, `forgot_pin`, `category_usage`, `transaction_quick_edit`, `fetch_latest_rates`, and the rest of the 47 by the same rule. `reporting.py`'s (`category_vs_average_report_rows` and seven more) and `reports_view` wait for S14, which rewrites them in Phase 4, so they're touched once. Nothing changes on screen. Proposed phase: 3, item 3.7, in the same pass as S42, which already opens every function view. | **done 27/11/2026** (item 3.7) |
| S46 | 13/11/2026 | `finance/models.py` (`Profile.watched_expenses_title`), `finance/views/welcome.py` (`_step_watched_expenses`), a migration, `test_reports.py`, `test_welcome.py` | The Watched expenses title's default becomes **"Watched expenses"** instead of "Bills & Utilities" (your call, 13/11/2026). Why: the old default dates from Phase 13 (September 2026), when Watched expenses replaced a fixed "Bills & Utilities" report and the matching title meant "nothing looks different on day one" for the stashes that existed then. That reason has passed. Today a new stash that skips the welcome step gets a "Bills & Utilities" title on Settings and on Reports' card that nobody chose. Existing stashes keep the title they have saved (no data change): one showing "Bills & Utilities" may have kept it on purpose, and it can be renamed in Settings. **Claude's call:** the welcome step stops emptying the Title box on a first visit. It did that only to hide the old default; a neutral "Watched expenses" is a sensible starting title, so the box shows it and you can keep it or type over it. That line and its comment go, so S44's note about rewording that comment falls away. Tests: `test_default_title_is_bills_and_utilities` becomes the new default, and `test_title_starts_empty_…` becomes "starts with Watched expenses". A small migration records the new default; nothing in the data changes, but it is a migration, so the real stash is backed up first (`Stashy.bat` does that before it migrates). Proposed phase: 1. | done 15/11/2026 (item 1.17) |
| S47 | 13/11/2026 | `finance/content.py` → `finance/tips.py`; the six views that import it; `test_pages.py`, `CLAUDE.md`, `README.md` | You'd like the module's name to say what's in it. `content.py` holds only the six `*_TIPS` lists (the "Stashy tips" beside the forms), 42 lines, nothing else, so `tips.py` (Claude's call: plain and short; `from ..tips import ACCOUNT_TIPS` reads well). The six imports in `views/` (accounts, categories, imports, payees, reminders, transactions), `TipsMovedOutOfTheViewsTests`' docstring in `test_pages.py`, CLAUDE.md's architecture map and README's folder tree follow. Nothing changes on screen. The tips' wording is yours to review and maybe change, another day; that's separate from the rename. Proposed phase: 3, item 3.8 (with 3.2's other moves and renames). | **done 25/11/2026** (item 3.8) |
| S48 | 13/11/2026 | `finance/forms.py` (542 lines) and `finance/auth_forms.py` (116) → a `finance/forms/` package; the 21 import lines that name them (views, admin, tests) | One `forms.py` per app is Django's default and normal, but in Stashy it's the odd one out: views are split by area (`views/`), tests are one module per area, and templates get folders per area (S28). Your call (13/11/2026): split forms the same way. `forms/_base.py`: `DateInput`, `BootstrapFormMixin` (shared by all). `forms/accounts.py`: `AccountForm`, `AccountCreateForm`, `TransferForm`, `ReconcileStartForm`, `ReconcileFinishForm`. `forms/categories.py`: `CategoryForm`, `CategoryParentSelect`. `forms/payees.py`, `forms/transactions.py`, `forms/reminders.py`, `forms/imports.py`: one form each. `forms/settings.py`: `ProfileForm`, `CheckRatesForm`, `WatchedExpensesForm`. `forms/auth.py`: everything in today's `auth_forms.py` (`PinField`, `PinConfirmMixin` and the PIN forms), so its odd name goes too. Claude's call: `DateRangeFilterForm` goes to `forms/filters.py`, since both Transactions and Reports use it, matching S16's `finance/filters.py`, which turns its answers into dates. As with `views/`, `forms/__init__.py` re-exports nothing, so every import names the real module (`from ..forms.accounts import AccountForm`). The tests stay as they are: each form is already tested in its area's module, so only their imports change. Nothing changes on screen. CLAUDE.md's architecture map follows. Proposed phase: 3, item 3.9, after 3.2 (S16 moves the two non-form helpers out of `forms.py` first). | done 25/11/2026 (item 3.9) |
| S49 | 13/11/2026 | `finance/models.py` (1,000 lines) | You don't like one file for every model. Claude advised against splitting it: one `models.py` is Django's default, and the models refer to each other a lot (a transfer category belongs to an account, a reminder fills in a transaction), so a `models/` package would invite import loops for little gain. It would also be the one package that must re-export everything (Django finds models through `models`). Your call (13/11/2026): one file, with visual sections. A section banner before each group, in the style `views/exports.py`, `views/_helpers.py` and `services/importing.py` already use (a `# ----` line, the name, a `# ----` line). The file's order already matches, so nothing moves: Names (`name_key()` and its helper), Profile, Accounts (`AccountType`, the groups, `AccountQuerySet`, `Account`, `grouped_accounts()`), Categories (`CategoryQuerySet`, `Category`, `categories_alphabetical()`, `grouped_categories()`), Payees, Transactions, Imports (`ImportBatch`), Reminders, Exchange rates, Reconciliations. The same rule for `reporting.py`, the other long module, when S14 rewrites it (Phase 4). Nothing changes on screen. Proposed phase: 3, item 3.14 (numbered 3.10 when filed; moved to the end on 13/11/2026 when the whole-code review's items joined the phase), last, after any item that moves code in or out of `models.py`. | **done 27/11/2026** (item 3.14) |

Also from that review, 12/11/2026: you settled the date rule (complete dates always go through `sdate`/`regional`; short decorative dates such as the dashboard's "Thursday, 12 November" and Reports' "28 Sep" may keep a fixed style), now written in CLAUDE.md, so nothing to fix there. The last two items from the review are S38 and S39 above.

### G. Whole-code review (13/11/2026)

At your request (12/11/2026), a `code-reviewer` agent read all the code
except the templates, which had their own review: the Python, the
JavaScript and CSS, `Stashy.bat`, `pyproject.toml`, and the tests, standing
in for your own read of them. ruff, `manage.py check` and the 723 tests
were all clean. Claude checked the two worst findings (S50, S51) in the
code itself. You went through the findings on 13/11/2026, agreed with all
of them, and left it to Claude which plan each goes into: all of them go
here, by phase. Findings that extend an older item are notes at the end.

**Phase 1 (bugs):**
- **S50 — Reports add refunds to spending.** `category_report_rows()`
  makes each transaction positive before adding them up, for the
  Spending, Income and Watched expenses tables, their exports and the
  stacked charts. So Groceries with −100.00 and a +30.00 refund shows
  130.00 in the table and 70.00 in the chart. `income_and_spending()`
  takes `abs()` of the total, so a period with only a +50 refund counts
  as "spent 50" on the dashboard's Spending tile, the net and the savings
  rate.
  - **Fix:** add the signed amounts, roll subcategories up to their
    parent, then flip the sign once per row.
  - **Your call (13/11/2026):** a category whose refunds beat its
    spending shows negative, the dashboard's rule since 27/09/2026 (plan
    02, item 1.9). **Stays:** a normal refund shrinks its category (spent
    100, refunded 30 → 70, in the table and the chart). **Changes:** that
    table's 130 becomes 70; spent 40, refunded 100 shows −60 (140 today);
    a refund-only period's spending is −50, not 50.
  - **Tests:** a refund in `CategoryReportRowsTests`, a category that
    nets to a refund, and a refund-only period in `income_and_spending()`.
  - *Done 14/11/2026 (item 1.18).* One helper, `reporting._as_shown()`,
    replaces every `abs()` in the report maths: amounts are added up
    signed, and an expense report flips the sign once at the end. It
    covers the tables, the flat and stacked charts (`_stacked_series()`
    keeps signs, so a category that nets to a refund draws below the
    axis), the vs-average reports, Watched expenses, the exports and the
    dashboard's Spending tile (a refund-only month shows −50). Income keeps
    its sign: a returned salary payment is negative income. **Seen on
    screen:** a category refunded in full stays listed at 0.00 (the old
    table showed 200 for it), and with refunds beating spending the savings
    rate can pass 100% (income 1 000, a net refund of 60: 106,0%). Both are
    in plan 04 as R32, for your call.
- **S51 — An unpaid reminder period can vanish.** Delete the transaction
  that paid an occurrence of a recurring reminder, and the occurrence
  correctly turns overdue. But the next Enter, Skip or full save of the
  series deletes it: `Reminder.regenerate_occurrences()` removes every
  occurrence that is neither paid nor skipped and isn't a wanted future
  date. **Fix:** only previews dated after the series' `next_due_date`
  are removed. A test.
  *Done 14/11/2026 (item 1.19), with one correction to the wording: the
  cut-off is "on or after", because after an Enter or a Skip the preview
  on the series' new due date must still go. A due date moved later by hand
  is S98.*
- **S52 — Entering a recurring reminder names the new date twice.**
  `transaction_form_view` formats `{reminder}` after `mark_entered()` has
  moved it on: "Entered 01/11/2026 | Landlord | -500.00 and moved it to
  01/11/2026." `reminder_skip` already takes the label first. **Fix:**
  the same. A test. (Plan 04's R20 assumes the old date, which this
  restores.)
  *Done 14/11/2026 (item 1.20).*
- **S53 — System payees are matched by exact spelling.** The payee
  autocomplete list (`views/api.py`) and `export_payees` check
  `name in Payee.SYSTEM_NAMES`. `Payee.system()` reuses a payee typed in
  another case ("opening balance"), which then shows in the autocomplete
  and exports as not system-managed. **Fix:** one `Payee.is_system`
  through `name_key`, and a `name_key__in` exclude. Tests.
  *Done 15/11/2026 (item 1.21): `Payee.SYSTEM_KEYS` and `Payee.is_system`.*
- **S54 — The time-zone setting accepts any text.** `ProfileForm`'s
  `time_zone` is a `CharField` with a `Select` widget, so a hand-made
  POST saves anything, and `regional` quietly falls back to the default
  zone. **Fix:** a `ChoiceField` over the same list. A test.
  *Done 14/11/2026 (item 1.22). The welcome wizard uses the same form, so
  it's covered too.*
- **S55 — Two Edit-mode slips on Transactions**
  (`transaction-quick-edit.js`, `saveRow()`). Each change posts the whole
  row with no queue. Waitress runs 8 threads, so two quick changes to one
  row can finish out of order, and the older one overwrites the newer: a
  lost edit. And with both amount boxes empty it sends `0`, so the
  transaction is saved as 0.00 without a word. **Fix:** one queue per row
  (each save waits for the previous one), and an empty amount is sent as
  empty, so the form answers "This field is required". A test for the
  empty amount; the queue is JavaScript only, so it's checked by hand.
  *Done 14/11/2026 (item 1.23). The amount error also marks the Payment
  and Deposit boxes red, since a tooltip on the row alone wouldn't be seen.
  The server's half is tested; the script's half was checked against a
  stand-in page (S103). Review found the amount boxes didn't save by
  themselves: S97.*

**Phase 2 (tests and leftovers):**
- **S56 — Tests that build what the rules forbid.** `CategoryDeleteTests`
  (`test_categories.py`) and `SpendingTreeTests` (`test_dashboard.py`)
  build a three-level category tree with `objects.create()`, which skips
  `clean()`, so they pin behaviour the one-level rule makes impossible.
  **Fix:** a valid tree.
- **S57 — Tests that can't fail, or check something other than their
  name.**
  - `test_imports.py`: looks for "auto", which every page has
    (`ms-auto`).
  - `test_reconciliation.py`: "-40.00" is also in a hidden field.
  - `test_settings.py`: named "no Generate button reappears", but checks
    that a Generate warning does.
  - `test_transactions.py`: the "total in a flex row" test only finds a
    CSS class somewhere, and "search finds payees and memos" checks only
    payees.
  - `test_reminders.py`: `initial or ONE_TIME` passes with no default at
    all, plus two weak string checks.

  **Fix:** each one checks the real thing.
- **S58 — Near-duplicate tests.**
  - `test_reminders.py`: two identical bodies, and two classes that both
    check "a fresh visit defaults to this month".
  - `test_payees.py`: `CaseInsensitivePayeeTests` repeats
    `PayeeResolutionViewTests`.
  - `test_imports.py`: the category guess, twice.
  - `test_auth.py`: the PIN rule, twice.
  - `test_pages.py`: three tests that newer ones cover.
  - One pair each in `test_backup.py` and `test_middleware.py`, and one
    across `audit/tests.py` and `test_imports.py`.

  **Fix:** keep the clearer one of each. Then measure `test_reminders.py`
  (1,194 lines today) again: if it's still that big, split the reminder
  rules from the page, the way `test_reporting.py` and `test_reports.py`
  are split.
- **S59 — Test names and docstrings that mislead.**
  `StashPathHelperTests` tests PINs; `LockoutTests`' docstring mentions
  the `default` database, which tests can't use; `OfflineAndThemeTests`
  also holds a tips test; `test_admin.py`'s module docstring misses a
  class. (`OneTimeIntervalTests` is already in S11.)
- **S60 — Test rule slips.** A test in `test_transactions.py` logs in
  inside the test (the rule: in `setUp`). `name__iexact` in
  `test_categories.py`, `test_imports.py` and `test_payees.py` (the rule:
  `name_key` or `.named()`). One class in `test_reports.py` never touches
  the database, so it should be a `SimpleTestCase`.
- **S61 — Copied test set-up and small leftovers.**
  - Copied set-up: the starter-spreadsheet temp file is written three
    times, CSV replies are read two different ways, the upload helper has
    five shapes, `queries_with` is in four modules, the leaked-syntax list
    is in five, and admin tests log in by hand. These become shared
    helpers in `base.py`, including a `LoggedInAsSuperuserTestCase`.
  - Leftovers: a blank line right after `def` in about nine places,
    `__import__("datetime")` where `timedelta` is already imported, an
    unused `INCOME` alias, and `set("01OI-") - {"-"}`.
- **S62 — Exchange-rate fetching has no test.** Not tested at all:
  - `currency.fetch_latest_rates()`: reading the reply, BGN, what it
    stores, the unavailable list;
  - `RateTable`'s rule that a typed-in rate beats a fetched one on the
    same date.

  **Fix:** tests in `test_currency.py`, with the network call mocked.

**Phase 3 (structure):**
- **S63 — `bootstrap.py`'s imports inside functions.** Three have a real
  reason (they run before Django is set up) but no
  `# Imported here: <why>` comment. The guard test in `test_project.py`
  checks only `finance/` and `audit/`, and only imports directly in a
  function's body. **Fix:** the comments, and the test also checks
  `scripts/` and imports inside `if`/`try`/`with`. *The comments were done
  16/11/2026, with S110; the test is still to do (item 3.10).*
- **S64 — Small slips.**
  - The four regional settings are copied into a Profile in two places
    (`registry.py`, `models.py`): one helper.
  - `savings_rate()` rounds the Python way (half to even), while money
    rounds half up: the same as money.
  - A variable named `messages` in `transaction_quick_edit` hides
    Django's `messages`.
  - `Reminder.apply_to_series()` saves the series head outside
    `system_action()` and its occurrences inside, so the audit log labels
    them differently.
  - `Stashy.bat` tries `py -3.14` before 3.12, the version Stashy
    targets. Check whether that's deliberate (plan 01's upgrade) before
    changing it.
- **S65 — Work done again and again.**
  - The import guesses a category for every row by loading the payee's
    whole history (`category_history()`) each time: it remembers it per
    payee for one import.
  - The dashboard and Reminders load every paid or skipped occurrence
    there has ever been and filter them in Python: they filter in the
    database.
- **S66 — `payee_list`'s maths into a helper.** About 95 lines of
  grouping and totals sit in the view (the rule: thin views), and it
  rebuilds "Parent > Child" by hand instead of using
  `Category.full_name`. **Fix:** one `payee_summaries()` helper next to
  the model, whose docstring takes over S44's first comment. With S16.
  *Done 25/11/2026 (item 3.13).*

**Phase 5 (JavaScript and CSS):**
- **S67 — JavaScript and CSS tidy-ups.**
  - `payee-autofill.js`: neither `fetch` handles a failed or non-JSON
    reply, and an older answer can arrive after a newer one; stale
    answers get ignored.
  - `charts.js`: its "Read once" comment is wrong (*reworded in
    Phase 2 part C*), and it swaps the
    no-break thousands space for a normal one, against `regional`'s "an
    amount never wraps". Keep the swap with a reason, or drop it.
  - `dashboard.js`: the Uncategorized link branch can never run.
  - `stashy.css`: `.diff-good`/`.diff-bad` use raw colours instead of
    tokens, and the sidebar has hard-coded whites.
  - `reports.js`: a hex alpha that works only while the token is a
    six-digit hex colour.

**Notes on older items:**
- **S2:** also `transaction_id=abc` on category usage (`category_usage`)
  gives a 500; keep only digit ids.
- **S4:** `Category.Meta.ordering = ["parent__name", "name"]` adds a join
  to every Category query and sorts upper and lower case apart.
- **S10:** the last-stash cookie isn't signed, and any folder holding a
  `db.sqlite3` is accepted, absolute paths included. Accept only names
  from `registry.list_stashes()`, with a test in `test_middleware.py`.
  *Done 14/11/2026 (item 1.8).*
- **S11:** seven more history-only checks: three in `test_reports.py`,
  two in `test_reminders.py`, the old admin label in `test_pages.py`, and
  "same as before the merge" in `test_exports.py`.
- **S13:** comments that are wrong today:
  - `settings/base.py`: "plan 05" for the .exe (it's 06), and
    `finance.stashes.ensure_registered()` (it's in `registry`).
  - `forms.py`: "same granularities as Interval", and "base.html's
    flatpickr" (it's `stashyDatepicker`).
  - `services/importing.py`: "D9" (D9 is transaction numbers).
  - `formats/en/formats.py`: "settings.py" (it's `settings/base.py`).
  - Two bare codes in tests: "Folds in R2" and "(R1)".
- **S15:** `TransferForm(from_account=None)` uses it straight away;
  make it required.
- **S24 (item 1.10):** `reset_pin_directly()` changes the audited Profile
  with `.update()`, so no audit row is written. Use `save()` inside
  `use_stash()` and `system_action()`. *Done 14/11/2026 (item 1.10), in
  one transaction on that stash.*
- **S34:** `date.today()` in about 40 lines of eight more test modules
  (not `test_backup.py`, which is right to use the computer's clock).
- **S35:** `.usage-empty` colours its "0" with the border token, about
  1.3:1 contrast on white.
- **Phase 6.1:** `test_backup.py` migrates to `finance` 0016/0017, which
  aren't in git, so a fresh copy from GitHub fails that test.

### H. Found while checking (13/11/2026)

- **S68 — `.gitignore` misses the browser tool's folder.** The browser
  tool that `/visual-check` uses (Playwright) can save its screenshots and
  page snapshots only into a `.playwright-mcp/` folder inside the project,
  and `.gitignore` doesn't list it. The visual-checker moves its files to
  the scratchpad when it finishes, so nothing is there today. A run that
  stops halfway would leave the folder behind, and a `git add .` would
  commit its screenshots, which show the test stash's data. **Fix:** one
  line, `.playwright-mcp/`, in `.gitignore`. Proposed phase: 2, with S13's
  `.gitignore` trim. *Done 16/11/2026 (item 2.10; S13's trim is still to
  come).*
- **S69 — Payees keeps a sort it doesn't know.** `payee_list` sorts its
  rows in Python (the totals are worked out per row, so `_sorted()`, which
  sorts a query, doesn't fit). An unknown `?sort=` value (a hand-typed or
  old link, e.g. `?sort=nonsense`) sorts by name, as it should, but stays
  in `sort`. So no header shows an arrow, and the first click on "Payee"
  seems to do nothing: it asks for `sort=name`, which looks the same.
  Transactions and the register reset an unknown value to `""`.
  **Fix:** `payee_list` falls back to `"name"` when the column isn't in
  `PAYEE_SORT_KEYS`, with a test in `test_payees.py`. Found by the
  qa-tester while checking R21. Proposed phase: 1.
  *Done 15/11/2026 (item 1.24).*
- **S70 — The starter categories file sits at the project's top level.**
  You asked on 13/11/2026 for fewer items at the top of the project
  folder. Most of them have to stay there, because the tools look for
  them there: git, the virtual environment, PyCharm, Claude Code (`.claude`,
  `CLAUDE.md`, `CLAUDE.local.md`), `.env` with its example, `manage.py`,
  `pyproject.toml`, the requirements files, `README.md`, `LICENSE`,
  `Stashy.bat`, the three Django packages, and `check.bat` (the
  frontend-checker recreates it there). The runtime folders (`stashes/`,
  `logs/`, `_picker.sqlite3`) move to one data folder in plan 06; moving
  them now would move the real stash twice. That leaves
  `starter_categories.xlsx`: only `finance/starter_categories.py` (the
  welcome wizard's Categories step) reads it. **Fix:** move it to
  `finance/starter_categories.xlsx`, next to the code that reads it.
  `starter_categories_path()` looks beside its own module, not in
  `BASE_DIR`. The module docstring, the welcome page's "wasn't found"
  message, README (its text and the structure tree) and CLAUDE.md's map
  follow. The file is in git, so the commit also records the old path's
  removal. Proposed phase: 2. *Done 16/11/2026 (item 2.11).*

### I. Found by the dependency upgrade (plan 07, 14/11/2026)

- **S71 — The OFX importer depends on an abandoned library.** ofxparse
  0.21 hasn't had a release since 31/05/2021 and calls Beautiful Soup's
  deprecated `findAll` throughout. Plan 07 pinned Beautiful Soup, so a
  fresh install can't break today. But no later upgrade can move Beautiful
  Soup past the version that removes `findAll`, or OFX imports stop
  working with no change to Stashy's code. **Fix (a question for you when
  the phase starts):** replace ofxparse with another OFX reader, or keep a
  copy of it inside Stashy with `findAll` renamed to `find_all`. Either
  way, the import tests that read OFX files must pass unchanged. Proposed
  phase: 3. *Done 26/11/2026 (item 3.15): an own reader.*
- **S72 — The test run leaves its temporary folder to chance.**
  `stashy/settings/test.py` makes a `tempfile.TemporaryDirectory` for the
  test stashes and never cleans it up itself. Python still deletes it, but
  every run with warnings shown (`-Wa`) ends with a `ResourceWarning`, and
  that noise could hide a real warning. **Fix:**
  `atexit.register(_test_run_folder.cleanup)` right after it. Proposed
  phase: 2. *Done 16/11/2026 (item 2.12): the `ResourceWarning` was shown
  before and is gone after.*
- **S73 — `Stashy.bat` has Unix line endings.** Windows runs a batch
  file with LF endings, but its `goto` and `call` can miss a label that
  crosses a 512-byte boundary in the file, with no warning. The labels
  are safe today; a later edit could move one. **Fix:** add
  `*.bat text eol=crlf` to `.gitattributes`, and save `Stashy.bat` (and
  `check.bat`, already CRLF) with CRLF. Git already stores every text file
  with LF (`* text=auto`), so what's in git doesn't change and no git step
  is needed. Proposed phase: 2. *Done 16/11/2026 (item 2.13). `Stashy.bat`
  was in fact LF (only `check.bat` was CRLF); it is CRLF now.*
- **S74 — The first-run instructions describe an installer that's going
  away.** `README.md` and `Stashy.bat`'s "Stashy needs Python" message
  tell new users to tick "Add python.exe to PATH". python.org now points
  Windows users to the Python install manager, which has no such box, and
  stops making the classic installer after 3.15. Plan 07 found it on this
  computer: the manager and the old launcher each brought a `py` command.
  **Fix:** both texts describe the install manager: download it from
  python.org, run it, then start `Stashy.bat` again (its search already
  tries `py -3.15` and `py -3.14`). Plan 06 makes Python unnecessary in
  the end, but that's far off. Proposed phase: 2. *Done 16/11/2026 (item
  2.14). The wording follows PEP 773 (no box to tick; the first Python is
  installed on first use) and is untested on a computer with no Python.*

### J. Found by the reviews of Phase 1, part A (14/11/2026)

Five reviewers (code, security, database, front end, QA) read part A.
These were fixed the same day, with a test each: an open redirect (after
logging out, a link to `//other-site/` on Stashy's address sent the
browser to that site), the PIN screen's lockout tested through real
requests, `reset_pin` on a stash without its user or Profile, the
recovery-code page losing the new code after a PIN re-hash, the old
`.env.example` placeholder key refused, and owner names compared through
`name_key()`. The rest:

**Critical (you said yes on 14/11/2026; all three done the same day):**
- **S75 — The PIN pages count from an old copy of the Profile.**
  `request.stashy_profile` is loaded by middleware before the request
  takes the stash's write lock. Several requests sent at once all start
  from the same count, so most wrong PINs aren't counted, and one that
  started before a lockout can erase it with a right PIN. The Settings
  and Watched-expenses saves write the whole Profile row, lockout fields
  and recovery-code hash included, from that same early copy. **Fix:**
  `check_pin()` and the recovery-code reset re-read the two lockout fields
  first (inside the write lock, so the read is current), and the Profile
  forms save only their own fields. A test with two copies of the Profile.
  Found by the code, database and security reviewers. *Done 14/11/2026.*
- **S76 — The admin's own "change password" page skips the lockout.**
  `/admin/password_change/` is Django's page, not Stashy's: a logged-in
  browser can guess the PIN there with no limit, and set any password,
  even one the PIN screen can't accept (checked: it set "a"). Older than
  part A, but it undoes S7. **Fix:** like `admin/login/`, send
  `admin/password_change/` (and its "done" page) to Stashy's Change PIN. A
  test. Found by the security reviewer. *Done 14/11/2026.*
- **S77 — A time zone saved under an old name is replaced without a
  word.** The zone detected when a stash is created can be an old name
  (`Europe/Kiev`, `Etc/UTC`) that the dropdown's list doesn't have. The
  dropdown then shows its first zone, Africa/Abidjan, and the next save
  of Settings or the welcome wizard's step 1 stores it. Older than S54.
  The real stash's zone is in the list. **Fix:** detection only ever
  saves a listed zone, and the form keeps a stash's saved zone as a choice
  even when it isn't listed. The test is in `test_welcome.py`, marked as
  an expected failure until then. Found by QA and the code reviewer.
  *Done 14/11/2026. Old names are translated through the time zone
  database's own list of renamed zones (tzdata.zi), so Europe/Kiev
  becomes Europe/Kyiv, not just any zone on the same clock.*

**Questions:**
- **S78 — Restoring a backup brings back its PIN, recovery code and
  lockout,** and asks for no PIN. Q3 above. *Done 14/11/2026: today's PIN,
  recovery code and lockout are put back after the restore, and the
  confirm page asks for the PIN.*
- **S79 — A login lasts two weeks.** Q4 above. *Done 14/11/2026:
  `SESSION_EXPIRE_AT_BROWSER_CLOSE`. A browser set to reopen its last tabs
  may keep the login, since it keeps such cookies on purpose.*

**Later:**
- **S80 — Pages showing a new recovery code may be cached by the
  browser.** `never_cache` on `recovery_code_view`, `stash_create` and
  `forgot_pin`, so Back doesn't show the code again. Proposed: Phase 1,
  part D.
  *Done 15/11/2026 (item 1.29).*
- **S81 — The session's stash is still checked as a path.**
  `StashSelectionMiddleware` uses `stash_exists()`. The session is
  signed, so only someone with the secret key could use it, but checking
  `list_stashes()` like the cookie costs little. Proposed: Phase 1,
  part D.
  *Done 15/11/2026 (item 1.29): `registry.is_stash()`, used for the session
  and the cookie, so the rule has one home.*
- **S82 — The PIN is saved in three places** (`views/settings.py`,
  `security.reset_pin_with_recovery_code()`, `registry.reset_pin_directly()`).
  One `security.set_pin()`. Proposed: Phase 3.
- **S83 — `reset_pin` follow-ups** (you agreed on 14/11/2026; done the
  same day):
  ask for the new PIN twice, as every PIN box on the website does; say in
  `--pin`'s help that the shell saves it in its history. A reset with no
  lockout to clear leaves no audit row, since passwords aren't audited;
  that stays.
- **S84 — Error messages aren't tied to their boxes for screen readers.**
  Django gives a box with an error `aria-describedby="<id>_error"`, but no
  template gives the error that id. The same label-box-errors block is
  copied in about 14 templates. **Fix:** one `includes/form_field.html`
  that gives the error its id, used everywhere. Looks the same. Proposed:
  Phase 5.
- **S85 — The leaked-template-syntax tuple is typed out in three test
  modules** (`test_auth.py`, `test_imports.py`, `test_transactions.py`).
  Part A moved the shared one to `tests/base.py`; those three use it.
  Proposed: Phase 2. *Done 16/11/2026 (item 2.15).*

- **S86 — Two restores at the same moment can destroy the safety copy.**
  A backup's file name is stamped to the second, and `backup_now()`
  writes over a file that already exists. A double-click on "Yes, restore
  this backup" sends two requests; if the two safety copies get the same
  second, the second (already restored data) replaces the first (your
  data from before). **Fix:** `backup_now()` never overwrites: it moves
  the stamp on by a second until the name is free. A test with a frozen
  clock. Found by the database reviewer, older than part A. *Done
  14/11/2026 (item 1.31).*
- **S87 — A right PIN on Change PIN or Restore can log you out after a
  Django update.** Checking a PIN with `user.check_password()` re-saves
  the hash in a newer format when Django's preferred hasher has changed,
  and the login is tied to that hash. The recovery-code page already
  renewed the login after its check; Change PIN (a mistyped confirmation)
  and Restore did not. **Fix:** `check_pin()` checks through
  `security._check()`, which never saves, so the PIN pages can't change
  the hash. Only logging in does, and it stores the new session hash in
  the same step. The workaround on the recovery-code page goes. Found by
  the code, database and security reviewers. *Done 14/11/2026 (item
  1.31).*
- **S88 — The restore's edges** (found by the database, security and QA
  reviewers; **Critical item 1: you said yes on 14/11/2026, done the same
  day, item 1.32**). The PIN,
  the recovery code and the lockout are put back in two steps now (the PIN
  right after the copy, the rest after `migrate`), and a failed `migrate`
  still tries the second step.
  - **Critical (QA): a restore of an empty or cut-short backup file wipes
    the stash.** An interrupted backup can leave a 0-byte `*_backup_*.sqlite3`
    in the list. One click plus the PIN replaces the live database with it,
    the put-back finds no `auth_user` table, and every page gives a 500.
    Nothing is lost for good (the safety copy `before_restore` is taken
    first), but getting it back means copying a file by hand. **Fix:**
    before touching the live database, open the backup read-only and check
    that it's a SQLite database with a user, and refuse with a message
    otherwise. Part A's `backup_now()` no longer leaves an empty file when
    a copy fails (S86), but older ones and power cuts can. *Done:*
    `registry._check_backup_can_be_restored()` runs first in
    `restore_stash()`. It opens the file read-only, runs SQLite's
    `quick_check` (which also catches a file cut short part way), and needs
    the stash's own user in it. The tests that were expected failures are
    real tests now, with more: a text file, an empty file, a half file, a
    database without the stash's user.
  - **A backup with no Profile row** (very old, from before a first login)
    would keep the PIN, but today's recovery code and lockout would have no
    Profile to go back into. *Done:* the same check refuses it, with a
    message, but only when today's stash has a Profile (a stash with none
    has nothing to lose).
  - A failed restore showed a 500 page. *Done for a refused backup:* the
    page says why on Settings. A restore that fails half way (the disk, a
    migration) still shows the error page, with the safety copy in
    `backups/`.
  - **Left open (checklist 3.18, with S89):** `restore_stash()` hangs if some
    day it's called inside a transaction (SQLite's backup waits for the
    lock), so it should refuse with a clear error. The Profile's
    recovery code stays the backup's for the seconds `migrate` takes;
    closing that fully means writing today's login state into a copy of
    the backup before it replaces the live file. And two restores at the
    same moment (a double click, on two server threads): the second can read
    "today's login" after the first has copied the backup in, and write the
    backup's old PIN and recovery code back. Older than part A, found by
    the third round's security review by reading the code, not by running
    it. A module-level `threading.Lock` around `restore_stash()` is enough
    (Stashy is one process).
  Checklist item 1.32.
- **S91 — The locked-out PIN screen promised a way out that didn't
  exist** (found by QA, older than part A). While the stash was locked, the
  PIN screen said "…or reset it with your recovery code", but Forgot PIN
  refused even the right code until the lockout ended, and showed no form.
  **You said yes on 14/11/2026: a right recovery code works during a
  lockout** (the recommended choice). A recovery code has 12 characters of
  32, so it can't be guessed the way a 4-digit PIN can, and whoever has it
  can reset the PIN anyway. This also stops anyone from keeping you locked
  out by guessing wrong PINs. *Done 14/11/2026 (item 1.33):* a right code
  resets the PIN and ends the lockout; a wrong one is refused and, during a
  lockout, counts for nothing (as a wrong PIN doesn't), so the lockout is
  never extended. The page shows the form with a notice instead of hiding
  it.
- **S89 — Small duplication around the PIN pages** (found by the code
  reviewer; proposed: Phase 3). `lockout_seconds_remaining(...) // 60 + 1`
  is typed twice in `views/auth.py` (`security.lockout_minutes_remaining()`,
  with a comment on the round-up); the PIN pages repeat "invalid form,
  then if locked, log out"; `recovery_code_view` does two jobs; the PIN
  pages and the restore could be a `views/pin.py` (check against the
  Settings split in Phase 3 first); `RequireStashMiddleware` imports its
  "stays on this site" check's twin from `views/_helpers.py`, and a
  middleware shouldn't import from `views`, so both move to one neutral
  module; `put_back_login_state` and `reset_pin_directly` share one
  "system change in a stash" context manager (done 14/11/2026, with S86).
  Checklist item 3.17.
- **S90 — Test scaffolding** (found by the code reviewer; extends S85;
  proposed: Phase 2). `type(self).databases |= {...}`, `create_stash()`
  and `addCleanup(self._unregister, ...)` appear five times: one
  `TemporaryStashesMixin.create_stash(owner, pin)`, which also makes
  `_unregister` public. `ResetPinCommandTests` builds and migrates a stash
  for each of its ten tests, which is part of why the suite grew from 25 s
  to 40 s. `RenderCheckTests.LEAKS` in `test_pages.py` is one more copy of
  `LEAKED_TEMPLATE_SYNTAX`, and the login-lasts-until-the-browser-closes
  test sits in the lockout class, not `test_project.py`. Checklist item
  2.16, with 2.15. *Done 16/11/2026.*

### K. Found by the reviews of Phase 1, part B (14/11/2026)

Four reviewers (code, security, front end, QA) read part B. The code
reviewer's "should fix" items were done the same day: the Summary rows
follow the category rows' rule (no earlier periods, so no average, where
the totals used to say 0.00), `_as_shown()` passes `None` through and the
dashboard donut uses it too, the stale docstrings say what is true, and
`totals=` became `vs_average_totals=`. QA added 44 tests: refunds across
currencies and accounts, the exports as CSV and XLSX, and savings rates
below 0 and above 100 in all four number formats. Nothing was Critical.
The rest:

- **S92 — A subcategory's name reaches the CSV writer already indented**
  (security reviewer; proposed: Phase 1, part D). The layouts put two
  spaces before a subcategory's name, so a name that starts with `=`,
  `+`, `-` or `@` doesn't get the `'` that stops a spreadsheet reading it
  as a formula. It is safe only because a leading space makes the cell
  plain text. A main category's name is escaped correctly, and XLSX keeps
  all text as text. **Fix:** escape first and indent afterwards (or look
  past the indent in the writer). A test with a formula-like main category
  and subcategory, in the CSV and XLSX of one category report and one
  vs-average report. Checklist item 1.34.
  *Done 15/11/2026: the writer looks past the indent and puts the `'` after
  it (`  '=cmd`), so it also covers the net worth layout. XLSX was already
  plain text.*
- **S93 — Extreme custom dates make Reports crash or crawl** (security
  reviewer; an older problem on the paths part B touched; proposed:
  Phase 1, part D). `/reports/?range=custom&start=0001-01-01&end=0002-01-01`
  overflows `start - timedelta(days=1)` (an error, so the friendly 500
  page), `end=9999-12-31` overflows in `_period_columns()`, and a
  century-wide range makes Net worth walk every day. Only the logged-in
  user can do it. **Fix:** `DateRangeFilterForm.clean()` refuses a custom
  range outside a sane window (say 1900 to 2100) or longer than about 100
  years; the page already turns an invalid form into its warning banner
  with the default filters. A test each. Same family as S2. Checklist
  item 1.35.
  *Done 15/11/2026: 1900 to 2100 and at most 100 years, in
  `DateRangeFilterForm.clean()`, so Reports and every report export. The
  reviews found the Transactions list's own crash in year 9999
  (`_longer_than_a_year()`), fixed too; other dates are S108.*
- **S94 — The export's footer row says "Total", the page's says "Net"**
  (code reviewer; proposed: Phase 4). The Income & expense vs average card
  passes `total_label="Net"` to its table; `_vs_average_layout()` always
  writes "Total". Pass the label through `ReportExport`, with the
  builders. Checklist item 4.3.
  *Done 27/11/2026.*
- **S95 — `to_cent()` can return `-0.00`** (code reviewer; proposed:
  Phase 1, part D). Checked: `to_cent(Decimal("-0.0033"))` is
  `Decimal('-0.00')`, and the CSV writer prints it as `-0.00`. It shows
  only in the signed combined reports, with one-cent amounts; part B's
  `_as_shown()` already avoids it for expense-only reports. **Fix:** give
  back zero without its sign (`result or ZERO`). A test. Checklist item
  1.36.
  *Done 15/11/2026.*
- **S96 — The report maths repeats a few shapes** (code reviewer;
  proposed: Phase 4). "Add the converted, signed amounts per category" is
  written five times (`category_totals_top_level`, both `totals_for`
  helpers, `category_report_rows`, `watched_expenses_totals`), and the
  `child_ids_by_parent` block twice. One small helper for each, so the
  next change to a sign rule touches one place. It goes with S14's
  builders. Checklist item 4.4.
  *Done 27/11/2026.*
- **Noted, not filed as items:**
  - How refunds look on screen is yours to judge, so it went into plan 04
    as R32 (a fully refunded category stays listed at 0.00, the savings
    rate can pass 100%, a refund draws in the spending colour, and
    Reports' savings rate isn't red when negative).
  - The Reports filter labels and charts that have no names are S35 (item
    5.6).
  - Posting `0,01` to a transfer in a stash that uses the decimal comma is
    refused with "Enter a number.". Only a hand-made request does that
    (the number box always sends a dot) and every amount form behaves the
    same, so nothing to do unless typed commas should ever work; then the
    forms read amounts through `money.parse_amount`.

### L. Found by the reviews of Phase 1, part C (14/11/2026)

Five reviewers (code, database, security, front end, QA) read part C. The
code reviewer's one Critical item (S97) and the database reviewer's one
question (S98) were done the same day with your answers, and S99 with
them. Nothing else was Critical; the security review found nothing that
needed a change, and QA found no bug in part C's own code. QA added 25
tests (amounts a cent apart, a sort across a page boundary with the page
size lowered to 4, the sort with filters, the default order's ties, the
due date moved earlier and later for every frequency, the Skip message).
The rest:

- **S97 — Payment and Deposit boxes didn't save on their own** (code
  reviewer, Critical; already so before part C). In Edit mode a row saved
  when a box with `data-field` changed. The Payment and Deposit boxes have
  none (the amount is worked out from the pair), so changing only one of
  them saved nothing: the amount travelled along only when another box on
  the row changed. S55's "This field is required" could only be reached
  that way too. **Fix (your yes, 14/11/2026):** the script listens for the
  class every control shares, `quick-edit-cell`. Two tests (every control
  carries the class; the script's handler names it), and a check of the
  script against a stand-in page: a change to only the Payment box sends
  one save, where before it sent none. Not tried in a browser. | done
- **S98 — A due date moved later left its previews behind** (database and
  code reviewers; a question). S51's rule ("only open occurrences dated on
  or after the due date are removed") can't tell an unpaid earlier period,
  kept on purpose, from previews a hand edit skipped over: a monthly
  reminder due 20/09 whose due date is edited to 20/11 kept its October
  preview as an overdue row. **Your call (14/11/2026): delete them.**
  `save()` reads the stored due date before it saves and hands it to
  `regenerate_occurrences(previous_due_date=...)`; a preview is an open
  occurrence dated from the earlier of the old and the new due date. Tests
  for moving later (previews go, an unpaid earlier period stays). | done
- **S99 — The export didn't break ties like the page** (database
  reviewer). The transactions export applied the sort but not `_paged()`'s
  `-pk` tie-break, so rows that tie (with the new Payment and Deposit
  sorts, the whole other side) came out in the database's own order. **Fix:**
  one `_ordered_with_ties_broken()` in `_helpers.py`, used by `_paged()`
  and the export; a test that fails without it. | done
- **S100 — "Could not save - check your connection" for every failure**
  (security reviewer; cosmetic; Phase 5, 5.9). A failed security check or
  a server error answers with a page, so `response.json()` throws and the
  message blames the connection.
- **S101 — `regenerate_occurrences()`'s smaller things** (database and
  code reviewers; Phase 3, 3.19). `existing` is a dict keyed by date, so
  two occurrences on one date collapse into one and a Paid one can hide an
  open one; every old Paid and Skipped row is loaded on each regeneration;
  `wanted_dates` is a list used with `in`; outside a request the loop
  isn't atomic (the next regeneration heals a crash).
- **S102 — Two older reminder quirks** (database reviewer; not caused by
  part C; your call before anything is built). (a) Entering a future
  occurrence before the series reaches it leaves the series due on a date
  that is already Paid, so that period could be paid twice. QA reproduced
  it: a monthly series due 20/09 with previews 20/10, 20/11 and 20/12;
  Enter the 20/11 preview, then the series twice. The series now stands at
  20/11, unpaid, beside a Paid 20/11. `regenerate_occurrences()` skips
  wanted dates that already exist but never compares them with the
  series' own date; what the series should do (skip periods already
  Paid?) is the question. (b) Hand-editing an occurrence's date to one
  that isn't on the schedule gets it deleted at the next regeneration; the
  docstring only promises that amount edits survive. (c) Moving the
  series' due date back before an unpaid earlier period (unpaid 20/09, due
  date moved from 20/10 to 05/09) takes that period in as a preview and
  deletes it. That is how the old rule behaved too, and QA's test pins it;
  say if an unpaid bill should survive that as well.
- **S103 — No browser tests for Edit mode** (front-end checker; your
  call). Playwright isn't installed, so the Edit-mode script (the queue,
  the amount save, the red boxes) has no automated test: part C's script
  changes were checked against a stand-in page by hand. QA noted that Node
  is installed here, so a small test could run the script against a
  hand-made fake page too, which would make Node a test dependency. Installing
  Playwright and its Chromium (free, development only) would let the
  front-end checker keep a small smoke suite and run it from `check.bat`.
  It adds a download and a step.

Not filed: the Enter and Skip messages word "moved it to" differently
("... and moved it to ..." and "...; moved it to ..."); plan 04's R20
rewrites those sentences anyway. Edit mode's controls without names are
already in S35 (5.6), and `pip-audit` is in "Noticed, not planned".

### M. Found by the reviews of Phase 1, part D (15/11/2026)

Four reviewers (code, database, security, front end) read part D. The QA
tester started and was stopped by you before its final report; by then it had
added about 40 tests (a check that no model change is waiting for its
migration, the import through the page, the rate table, the category order),
which pass but were not each checked against a broken version. Nothing was
Critical. The small findings were done the same day: a currency named
twice in the missing-rate hint when two accounts share it (it now names each
once, alphabetically), `_as_id()` failing on a string of over 4,300 digits,
the Transactions list's own crash on a date in year 9999, one
`registry.is_stash()` for the session and the cookie, and test polish. The
rest:

- **S104 — A test that depends on which other tests run** (found while running
  subsets). `test_the_deploy_check_only_finds_what_it_was_told_to_skip`
  (`test_project.py`) runs Django's checks, and the JSON-field check asks the
  `default` database a question; a run with no test that sets that database
  up gets "queries to 'default' are not allowed". It passes in the full suite
  and fails alone. **Fix:** give the test the database, or mock the one query.
  Phase 2, 2.16. *Done 16/11/2026.*
- **S105 — An owner named "Default" collides with the `default` database
  alias** (database and security reviewers; older). The folder name comes
  from the owner name (`default`), and Stashy's placeholder database is the
  alias `default`: `ensure_registered("default")` does nothing, so
  `create_stash()` would migrate and fill the placeholder, and the stash
  folder would never get a `db.sqlite3`, so it is never listed or backed up.
  Read from the code, not run. Windows device names (`con`, `nul`, `aux`,
  `com1`...) are the same kind of trouble as folder names. **Fix:** names
  that are an alias or a device name get the same suffix a duplicate does; a
  test with "Default". Part E, 1.40.
- **S106 — Two multi-choice fields send an oversized id to SQLite** (security
  reviewer). `ReconcileFinishForm.transaction` and
  `WatchedExpensesForm.watched_expenses_categories` use Django's
  `ModelMultipleChoiceField`, which runs `pk__in=[<huge number>]`: an
  OverflowError, so a hand-made POST gets a 500 page. The single-choice field
  gives a form error. **Fix:** one small field subclass that turns the error
  into "not a valid choice". Part E, 1.41.
- **S107 — A control character in a memo makes the Excel export a 500 page**
  (security reviewer). openpyxl refuses `\x0b`, `\x0c` and similar in a cell,
  and text pasted from a PDF or a bank page can hold them. The importer
  doesn't clean them either. **Fix:** strip them in `_xlsx_response()` (and,
  optionally, on import). A test. Part E, 1.42.
- **S108 — Dates in the data have no limits** (security reviewer; your call).
  Transactions, imports, Reconcile's statement date and reminders accept years
  1 to 9999. A typo like `0026` makes "Earliest to date" start in year 26,
  and a reminder due in year 9999 or a yearly interval of 32767 overflows in
  `_advance()` (a 500 page); a recurring reminder due long ago generates up to
  500 past rows per save. **Proposal:** one date validator (1900 to 2100) on
  the model fields and in the importer (a row outside it is "unreadable"), and
  a sane maximum `interval` (say 120). It would add validators to the
  migration state. Not planned until you decide.
- **S109 — Two sort rules** (code and database reviewers; Phase 3, 3.20). SQL
  and the dropdowns sort on `name_key` (casefold); the Python-side sorts use
  `.lower()` (`grouped_categories()`, `PAYEE_SORT_KEYS`, two in
  `views/categories.py`). They differ for characters like "ß", so a list and a
  dropdown could disagree in rare cases. **Fix:** use `.name_key` there.
  Accounts have the same "lidl after Zara" fault S4 fixed for payees and
  categories (`Account.Meta.ordering`, the Account column) and no `name_key`;
  that is your call.

What part E's reviews found (16/11/2026; nothing Critical). Done the same day:
- S107 was only partly done: U+FFFE and U+FFFF aren't on openpyxl's own list,
  but the XML writer refuses them when the file is saved, so a memo holding
  one was an error page again (the security review measured it). The writer
  now has its own pattern with them in it.
- S106's field first caught the `OverflowError` and asked the database about
  every id; the review measured up to 900 queries for one hand-made request.
  It now refuses an id outside the database's own integer range before any
  query (no queries, no `OverflowError` to catch).
- The shared field class moved up in `forms.py`, the Excel writer's string
  handling is in one place, and test wording was fixed. Three dashboard tests
  were already failing before part E, because they still checked the old
  wording of the missing-rates hint, which you have since changed; they now
  follow your wording.

Filed:
- **S110 — A `default` folder put in `stashes/` by hand is still listed**
  (code, QA and security reviewers). `create_stash()` can no longer make one
  (S105), but `list_stashes()` lists any folder holding a `db.sqlite3`, so a
  copy named `default` would appear in the picker and point at the picker's
  empty placeholder database. Very unlikely: it takes a hand-made folder with
  that exact name. **Proposal (Claude):** `list_stashes()` skips the reserved
  folder names. Phase 2, 2.17. *Done 16/11/2026, with the launch script's
  own scan (see 2.17).*
- **S111 — An imported amount with too many digits is a 500 page** (security
  reviewer, measured by it; not part E's code). 30 digits, or a 1 followed by
  400 zeros, raises `decimal.InvalidOperation` inside the save; the import is
  rolled back, so nothing half-imports, but the whole import ends in an error
  page. **Proposal (Claude):** a row whose amount the model can't hold counts
  as "unreadable", like a bad date or amount does today. It belongs with S108
  (limits on imported values), so it waits for your decision there. The same
  review noted that the importer stores control characters as typed; the Excel
  writer now copes with them on the way out, so cleaning them on the way in
  stays optional.
- **S112 — The admin's lists overflow on a huge number in the address** (security
  reviewer, measured by it; low). A signed-in superuser editing
  `/admin/finance/transaction/?id__in=<30 digits>` (also `date__year`) gets a
  500 page. **Proposal (Claude):** one small mixin on every `ModelAdmin` that
  turns the `OverflowError` into Django's usual "invalid filter" redirect.
  Phase 2, 2.18. It could also wait for plan 05, which touches the admin.
  *Done 16/11/2026 (item 2.18). Measured first: `id__in` and a huge
  `date__year` raised two different `OverflowError`s, on the Transactions
  list and on the audit log's.*
- One item for plan 04: R33 (Reconcile refuses about a thousand ticked rows).

Visible side effects of S4, for your eye: the categories export is now one
A to Z list (it was top-level first, then subcategories by parent; the Parent
column is still there), and Watched expenses' chart may draw its series in a
different order, which can change their colours. In the admin, the category
dropdowns sort by the bare name while showing "Parent > Child".

### N. Found by the reviews of Phase 2, part A (16/11/2026)

Three reviewers (code, security, QA) read part A. Nothing was Critical. Done
the same day: S112's guard now also catches `ValueError` (`?date__year=9999`
and every `__iso_year` value were still 500 pages, found by both the security
reviewer and the QA tester), logs each refusal with the parameter names, and
its docstring no longer promises a note Django doesn't show; S110's scan is
one shared function (code and security reviewers); a test that the files
`bootstrap.py` imports are standard-library only (nothing checked that); the
"every admin has the guard" test checks the mixin comes before `ModelAdmin`;
the repeated `sys.path` line is one helper (S63's comments came with it);
the QA tester added 17 tests (the real starter file's rules, the welcome
step with it, the stash scan and the session and cookie, the exit cleanup).

Filed (all about the admin, so they could also wait for plan 05, like S112):
- **S113 — The Add page takes a prefilled value it can't use.**
  `/admin/finance/transaction/add/?account=<30 digits>` (also `category`,
  `payee`) is a 500 page, and so is `?account=zz`. The autocomplete widget looks
  the prefilled value up while the page is drawn, after the view has returned,
  so the mixin's `try` can't catch it. Only `TransactionAdmin` has
  `autocomplete_fields`. **Proposal (Claude):** `get_changeform_initial_data()`
  in `StashyModelAdmin` drops a value `_as_id()` rejects. Phase 2, 2.19.
- **S114 — The bulk-action form takes a huge id.** `POST` to a list with
  `action=delete_selected` and `_selected_action=<30 digits>` is a 500 page
  (`OverflowError`; `abc` is a `ValueError`, stock Django). The checkboxes
  can't send one, so it takes a hand-made request with a login and a CSRF
  token. **Proposal (Claude):** `response_action()` in the same mixin, with
  the same catch, and a redirect to the plain list. The QA tester's test, to
  start from: POST `{"action": "delete_selected", "_selected_action":
  ["9" * 30]}` to `admin:finance_transaction_changelist` with a client that
  doesn't re-raise (`StashClient(raise_request_exception=False)`), and assert
  the status is under 500. Phase 2, 2.20.
- **S115 — A bad regular expression in the address is a 500 page.**
  `?memo__regex=(` raises `OperationalError`, because Django's
  `lookup_allowed` accepts any lookup on a local field. Not a number, so the
  mixin doesn't cover it. **Proposal (Claude):** catch `OperationalError` in
  the same place, or restrict the lookups an admin accepts. Phase 2, 2.21.

**Done 19/11/2026 (part D).** Reproduced first, with a probe: all three were
500 pages, and so was one the filing missed: **a POST of the Add form with a
bad `account`** (the autocomplete widget looks the value up again to draw
the form with its error). That is why S113 is fixed in the widget and not in
`get_changeform_initial_data()` as proposed: the proposal covered the address
and left the POST. S114 checks the ids before Django uses them. S115 refuses
the lookup (the filing's second proposal), because `OperationalError` is
also what "database is locked" raises. One thing worth keeping from the
probe: the regex 500 only shows when the table has a row (SQLite calls the
pattern per row), so a test on an empty table passes on the broken code.

### O. Found by the reviews of Phase 2, part D (19/11/2026)

Three reviewers (code, security, QA) read part D. Nothing was Critical, and
none found a way round the new checks. Done the same day, from their
findings: the log line writes each parameter name through `ascii()` and cuts
the whole at 200 characters (the audit log's JSON column is the one place a
name can be free text, so a crafted address could have put a line break or
a terminal escape into `stashy.log`; it was S112's line, not part D's);
`range` joined `regex` and `iregex` in the refused lookups (`?id__range=1`
was an `IndexError` on every list); `key_fits()` and the log helper have
their own tests; three copies of the huge number in the tests are one; a
test that only checked "not a 500" says what it is. The QA tester also
left six expected-failure tests for the open gaps in S117; they are not in
the suite (every run would read "OK (expected failures=6)"), the queries
are in S117 instead, as S114's test was.

- **S116 — Three copies of "can this be a database id?"** (code reviewer;
  Phase 3, 3.21). `_as_id()` in `views/_helpers.py` (ASCII digits, at most
  2**63 - 1), `SafeModelMultipleChoiceField._check_values()` in `forms.py`
  (`int()` and the BigInteger range) and `key_fits()` in
  `stashy/admin_mixins.py` (the key field's own `to_python()` and the
  database's range). They differ a little on purpose: the admin's one asks
  the real key field and database, the views' one is stricter about the
  digits. The reviewer judged `key_fits()` no worse than the others. **Fix
  to decide in Phase 3:** one function in the project package that the
  three call (the project package can't import from `finance`, and `audit`
  can't either, so that is the one place all three can reach).
- **S117 — More hand-typed requests that are still 500 pages** (security
  reviewer and QA tester, each measured by them; Phase 2, 2.22). The same
  family as S112 to S115, but each needs a small decision, so none was fixed
  in part D. Each needs a row in the table to show.
  - `?values__contains=1`, `?values__contained_by=1` and
    `?values__foo__contains=1` on the audit log list: `NotSupportedError`
    (SQLite can't compare JSON documents); `?values__has_keys=` and
    `?values__has_any_keys=` with nothing after the `=`: `OperationalError`.
    **Proposal (Claude):** refuse any lookup whose first part is `values` on
    that list; no page sends one.
  - `?q=` of over about 50,000 characters on any list that has a search
    (`LIKE or GLOB pattern too complex`; Waitress lets a 60 KB address
    through), `?q=` of about 3,000 words (`Expression tree is too large`),
    and the autocomplete address's `?term=` the same way (Django's own
    view). **Proposal:** override `get_search_results()` in the mixin, which
    runs for both: a search word over about 200 characters, or more than
    about 50 words, finds nothing.
  - `?id__in=` with more than about 32,000 different values: `too many SQL
    variables`. **Proposal:** `lookup_allowed()` refuses a value over about
    1,000 characters.
  - An empty `?_to_field=` on any change or delete page: `FieldDoesNotExist`,
    a Django 6.1.3 bug (`get_object()` tests `from_field is None` and its
    callers read "" as not given). **Proposal:** `get_object()` in the
    mixin passes `from_field or None`.
  - Don't catch `DatabaseError` for these: it would also hide "database is
    locked".
  - The tests to start from (the QA tester's, each asserting a status under
    500 with a row present): `{"values__contains": "1"}`,
    `{"values__contained_by": "1"}`, `{"values__foo__contains": "1"}`,
    `{"values__has_keys": ""}`, `{"values__has_any_keys": ""}` on
    `admin:audit_auditlogentry_changelist`; `{"q": "a" * 60_000}` on that
    list and on `admin:finance_transaction_changelist`; `admin:autocomplete`
    with `app_label=finance`, `model_name=transaction`, `field_name=payee`
    and `term="a" * 60_000`; `{"_to_field": ""}` on the change and the
    delete page of a transaction.
- **S118 — A transaction number of 9223372036854775807 breaks every later
  new transaction of that year** (security reviewer, measured; joins S108,
  your call). The number's form field accepts it, in the admin and in the
  Transactions page's `TransactionForm` (which has no maximum either), so it
  isn't an admin problem. `Transaction.next_number()` then returns 2**63,
  and every new transaction of that year, from a form or an import, is an
  `OverflowError` until that number is edited. **Proposal (Claude):**
  `max_value` on the form field and a model validator, and a
  `next_number()` that copes with a huge maximum. It is the same question as
  S108 (should stored numbers and dates have limits?), so it waits for your
  answer there; the security reviewer also found that a reminder due on
  31/12/9999 is a 500 page through the admin too, which is S108's example.
- **S119 — The admin's account dropdown pages an unordered list** (QA
  tester; Phase 2, 2.22). `AccountAdmin.get_queryset()` uses
  `with_balances()`, whose GROUP BY drops `Account.Meta.ordering`, so the
  Transaction Add page's account dropdown pages rows in no set order
  (`UnorderedObjectListWarning`) and could repeat or skip an account from
  one page to the next. **Proposal (Claude):** `ordering = ("name", "pk")`
  on `AccountAdmin`. By name, not by `name_key`, because accounts have
  none yet (S109).

**Done 19/11/2026 (part E):** S117 (all but the audit log's JSON lookups,
which are not worth it: one column nobody types an address for), S119,
S108 (dates, the reminder interval), S111 (imported amounts) and S118 (the
transaction number), see 2.22 and 2.23. S108's example of a reminder due
on 31/12/9999 is now a form error instead of a 500 page, and so is a
yearly interval of 32767.

### P. Found by the reviews of Phase 2, part E (19/11/2026)

Four reviewers (code, database, security, QA) read part E. The database
reviewer rehearsed the migration on a scratch copy with deliberately bad
rows, forwards, backwards and forwards again: nothing changed in any
table. Done the same day from their findings: a Num of `1e1000000` took
20 seconds to import, holding the stash's write lock (`int()` ran before
the limit was looked at; it is compared first now); `next_number()` can't
go past the limit (it gave 1,000,000,000, which the Add page then refused
itself); `parse_amount()` no longer rounds with `abs()` (a number of a
million digits was an uncaught `decimal.Overflow`, a hand-made Excel file
could cause it); the exchange-rate fetch refuses a date outside the limits
and leaves out a rate that is NaN, too big for its column or zero once
rounded (a rate of 1e11 would have broken every page that converts
money, including the Settings page that fetches rates); a one-time
reminder ignores the interval and end date the page hides for it (an
error in a hidden row made Save look like it did nothing); the importer's
summary says that a date outside 1900 to 2100 is skipped; `limits.py` has a
test that it imports nothing from the app (a cycle would stop Django
starting) and a note that migrations refer to its validator by name; and
tests: boundaries on both sides, every date box (a test fails for a new
one without the limit), every entry page says why, and a stored row outside
the limits can still be opened and fixed.

- **S120 — A Reconcile can store an adjustment too big for an amount**
  (QA tester, Critical; the security reviewer found it too; **fixed
  19/11/2026** on your answer; Phase 2, 2.24). The adjustment is the gap between the
  statement and the account, `statement_balance - (opening + checked)`,
  and the same goes for a `Reconciliation`'s opening balance. No form
  checks a sum, so two amounts inside the limit can make one outside it.
  SQLite doesn't enforce `max_digits=12` when it writes, but Django does
  when it reads the row back, so the account's register, the Transactions
  page, the Transactions export and the transaction's own delete page all
  end in `decimal.InvalidOperation` until the row is fixed by hand in the
  database file. Reproduced through the real view: an account with one
  reconciled transaction of -500, a statement balance of 9999999999.00 and
  "accept difference" give a gap of 10000000499.00 (13 digits); or one
  transaction of 9,999,999,999.99 and a statement balance of
  -9,999,999,999.99 give 14. Not caused by part E (the amounts are old
  limits), but it is the same family. It needs sums near ten billion,
  so a typo in the statement balance is the realistic way in.
  **Proposal (Claude):** in `reconcile()`, before anything is written,
  refuse a gap or an opening balance over `MAX_AMOUNT` with a message the
  review page shows (like `UnacceptedDifferenceError`). The QA tester's
  test, to start from: a reconciled transaction of -500, then POST to
  `finance:account_reconcile` with `stage=finish`,
  `statement_date=2026-02-01`, `statement_balance=9999999999.00` and
  `accept_difference=on`; assert no transaction's amount is over
  `MAX_AMOUNT` and the account's page answers 200. Also an option, with
  more cost: a `CheckConstraint` (see "Noticed").
- **S121 — The importer's robustness against a hostile file** (security
  reviewer; not caused by part E; Phase 3 or later, your call). A
  Category cell of 40,000 spaces takes 6 seconds, because
  `_CATEGORY_SEPARATOR_RE` (`\s*[:>]\s*`) is quadratic on a run of spaces
  with no separator; splitting on `[:>]` and stripping the parts, as the
  code already does afterwards, would fix it. An Excel sheet that claims
  a very wide or tall `<dimension>` makes the reader build every row at
  that width (`list(iter_rows())`); ofxparse is quadratic on one long
  field (100,000 digits take 8 seconds); a memo or payee of any length
  is stored, since SQLite ignores `max_length`, and then fails the edit
  form until shortened. **Proposal:** an upload size cap of a few MB, a
  cap on the rows read, `max_col` of the header's width, and a length
  limit on imported text. All of it needs a file made on purpose.
- **S122 — `parse_amount()` misreads some odd input without saying**
  (security reviewer and QA tester; not caused by part E). The first
  thing it does is strip every character that isn't a digit, comma,
  point or sign, so `1e5` reads as 15.00 and an Arabic decimal mark
  (`٣٫٥`) as 35.00. A bank file doesn't write amounts like that, so it
  is unlikely; the fix would refuse a cell with a letter in it as
  unreadable, which changes what imports (`€ -5` has one).
- **S123 — Enter and Skip can move a recurring reminder past the limit,
  and old data can still overflow `_advance()`** (QA tester and security
  reviewer; Phase 3, 3.19 with S101). `advance_due_date()` saves with
  `update_fields`, which skips validators, so a monthly reminder due in
  December 2100 becomes January 2101, and its edit form then asks for a
  new date. The form says so and typing one fixes it. Separately, a
  yearly reminder stored before the limits with a due date in 9998 gives
  a 500 page on every Skip (`OverflowError`); the real stash holds none.
  **Claude's call:** left as it is, because a reminder 74 years away is
  not a real case. **Proposal if wanted:** catch the overflow in
  `_advance()` and answer with a message, and stop a series at 2100.
- **S124 — The amount's size is written in about eight places** (code
  reviewer; Phase 3, 3.21). See 3.21.

### Q. Found by the review of Phase 3, part A's second half (20/11/2026)

The code reviewer read the 22 files with hand edits from S43 (not the 67
that `ruff format` rewrapped, whose syntax trees are unchanged). Nothing
Critical, and every restructured message and `__str__` gave the same text
as before. Done the same day from its findings: five lines that ruff
skips because they have no whitespace (`backup.py`'s name pattern, three
test strings, the OFX fixture's last line) were split too, so "code lines
wrap at 99" in `CLAUDE.md` has no exception; `_import_summary()` and
`_reconcile_refusal()` got clearer variable names; the `re.DOTALL` in
`test_imports.py` got a comment. Not done, filed here:
- **S125 — Three small duplications the new line length makes easier to
  see** (code reviewer; Phase 3, 3.5 with S20). (1) `audit/admin.py` builds
  "the audit list's address plus a query" two ways: `same_operation` with a
  `changelist` variable and `AuditHistoryAdminMixin.history_view` inline;
  `audit/tests.py` does the same in two tests. One helper, for example
  `_audit_list_url(**filters)`. (2) `Reminder.__str__` and
  `Reminder.advance_due_date()` both write the five-line "payee name, else
  category's full name, else 'Reminder'" expression: one small method.
  (3) The OFX skeleton is copied in `test_limits.py`'s `ofx()` helper and
  in `OFX_FILE` in `test_imports.py`, while `CLAUDE.md` says a shared test
  helper lives in `tests/base.py`. *Done 25/11/2026 (item 3.5): (1) is
  `audit_list_url()`, (2) went in with item 3.4 as `_who_for()`, and (3) is
  `ofx_file()` in `tests/base.py`, byte for byte the old `OFX_FILE`.*
- **S126 — The restructured texts have no test that pins them** (code
  reviewer; Phase 3, 3.5 with S20). The syntax-tree comparison proved the
  S43 edits safe, but a later edit to these lines would go unnoticed:
  `Reminder.__str__` (its format and the "varies" case, next to the
  `str(reminder)` use in `test_reminder_rules.py`), `ExchangeRate.__str__`
  (`test_currency.py`), the singular "Added 1 category from ..." message
  (`test_welcome.py`), the unknown-account sentence of the import summary
  (`test_imports.py`), the "Same operation" link in `AuditAdminTests`, and
  the two figures inside the "more than Stashy can store" message
  (`test_reconciliation.py` checks only the phrase). *Done 25/11/2026 (item
  3.5): a test for each.*
- The same review's grammar slip ("1 duplicates skipped" in the import
  summary) changes what you read, so it is plan 04's R34.

### R. Found by the reviews of Phase 3, part B (25/11/2026)

The code, database and security reviewers read part B (code moved into new
modules). Nothing Critical. Done the same day from their findings, because
the code was written in this part: `transfer()` also refuses an amount that
isn't above zero (a negative one would have turned the payment into a
deposit; the form's minimum was the only guard); a sentence on what
`AccountCreateForm.save(commit=False)` does (nothing is saved, no opening
balance); `TransferForm`'s currency comment now points at `transfer()`
instead of repeating its explanation; `reporting.py`'s docstring names
`RateTable` and where it lives, since `rates` is also a parameter's name;
`models.py`'s docstring says `payee_summaries()` only shapes a model's own
rows for a list page, like `grouped_accounts()`; the `as_id()` tests moved
from `test_transactions.py` into a new `test_ids.py` (tests follow the code
they test); the welcome wizard's test checks the opening balance it makes;
and the guard that keeps `currency.py` free of models also catches an
import spelled in full (`from finance.models import ...`).
Not done, filed here, because they are in code that was only moved:
- **S127 — A payee's total can carry a float residue** (database reviewer;
  Claude ran it, 25/11/2026; Phase 3, 3.11 with S64). SQLite adds decimals
  as floats, and `payee_summaries()` (before the move, `payee_list`) doesn't
  pass each currency total through `money.to_cent()`, which the domain rules
  ask for. Three amounts of -0.10, -0.20 and +0.30 for one payee come back as
  -2.77555756156289E-17, not 0.00. The page prints "0.00", but its
  `{% if total < 0 %}` paints the total red, and the amount sort sees a
  real negative. **Fix:** `to_cent(row["total"])`, with a test of exactly
  that example. Not fixed in part B, whose rule is that every page reads the
  same as before. *Done 25/11/2026 with item 3.5 (S20's money rule names the
  payee totals), with a test of exactly that example; the other S64 slips
  are still item 3.11.*
- **S128 — A cut-off Frankfurter reply is a 500 page** (security reviewer;
  Phase 3, 3.11 with S64). `fetch_latest_rates()` catches `OSError`,
  `ValueError` and friends, but not `http.client.HTTPException`
  (`IncompleteRead` and `BadStatusLine` aren't `OSError`s), and
  `json.load(response)` has no size cap. It needs a flaky network or a
  hostile server, so this is availability only. **Fix:** add
  `HTTPException` to the tuple, read at most a capped body, and test a mocked
  cut-off reply.
- **S129 — The CSV's BOM is an invisible character in the source**
  (security and code reviewers; Phase 3, 3.5 with S20). `_csv_response()`
  writes a literal U+FEFF between quotes. `test_exports` would catch its loss,
  but the cause is hard to see, and an editor that tidies invisible
  characters could drop it. **Fix:** `codecs.BOM_UTF8` (the response takes
  bytes; the file is byte for byte the same), done with
  `scripts/dev/apply_edits.py` and a check of the bytes. *Done 25/11/2026
  (item 3.5); the new line has no invisible character and the file starts
  with the same three bytes.*
- **S130 — Small things in `payee_summaries()`** (database reviewer; Phase 3,
  3.20 with S109 for the first). (1) `sorted(labels)` is case-sensitive
  ("zebra" sorts after "Zara"); 3.20's rule is `name_key`. (2)
  `categories[category_id]` would give the whole page a 500 for a dangling
  category id; that can't happen with foreign keys on and one transaction per
  request, but `.get()` with a fallback label would cost one row, not the
  page. (3) `payee_id__in=[...]` sends one SQL variable per payee; this
  computer's SQLite allows 32,766, so only a stash with that many payees
  would notice, and a subquery would remove the limit. (4) The usage count
  could ride on the totals query, one query fewer.
- **S131 — `filtered_transactions()` does three jobs, and `filters.py` has no
  test module** (code reviewer; Phase 3, 3.7 with S45). About 75 lines: read
  the query string, work out the date range (with a do-nothing
  `if range_key == "custom": pass`), build the queryset. Split out a
  `_date_range(request)` and a category helper, and add
  `finance/tests/test_filters.py` for the range branches, which today are
  tested only through the pages. In the same place:
  `TRANSACTION_LIST_SORT_FIELDS` lives in `views/transactions.py`, and
  `views/exports.py` imports it from there (a public name, so allowed, but
  the export then depends on the Transactions page's module); beside
  `AMOUNT_SORT_COLUMNS` in `views/_helpers.py` is the likelier home.
  *Done 27/11/2026 (part E, with 3.7). `filtered_transactions()` reads
  its date range through `_transaction_date_range()`, whose `pass` branch
  became early returns, and its category rule through
  `_category_filter()`; `finance/tests/test_filters.py` (18 tests) names
  every branch of the range and the category filters, and a scratch
  break of three of them was caught by three tests. The sort fields live
  in `views/_helpers.py`, and the export imports them from there.*
- **S132 — Small duplications the moves made easier to see** (code reviewer;
  Phase 3, 3.4 with S18). (1) The `sort_next` dict is written in
  `views/payees.py` and in `apply_sort()`: one `next_sort_keys()`. (2) Two
  inline plurals in `views/settings.py` and `views/categories.py` beside the
  shared `plural()` (S18 already lists plurals). (3) The dashboard builds
  two `RateTable`s: `convert_balances()` makes its own, then the dashboard
  makes another (an extra query with a foreign-currency account); pass
  `rates=`, which the function already takes. (4) `services/rates.py` writes
  `from django.db import transaction as db_transaction`, while the other
  services import `transaction`. (5) `test_project.py` has three
  hand-written import walkers; one helper in `tests/base.py`. *All five done
  25/11/2026 (item 3.4).*
- Judged not worth planning: `open_account()` doesn't check that the account
  is new (nothing passes a saved one), `transfer()` doesn't check the
  stored-amount limit (the form's `max_digits` does), and
  `AccountCreateForm.save()` never calls `save_m2m()` (Account has no
  many-to-many field; a new one would need it). `staticfiles/` and `.idea/`
  are still tracked in git (the security reviewer noticed): that is Phase 6,
  item 6.2. `S126` names `test_currency.py` for `ExchangeRate.__str__`: the
  rate tests are in `test_rates.py` since 25/11/2026.

### S. Found by the reviews of Phase 3, part C (26/11/2026)

The code, database and security reviewers and the QA tester read part C
(you stopped the QA tester before it reported; it had added about 75 tests,
which all pass). Nothing Critical. Done the same day, because the code was
written in this part: the category guard lost a dead line and its docstring
says why keeping the category on the object is safe; `convert_balances()`
asks `rates is None`; a stash's backups folder is one function,
`backup.backups_folder()`, in place of four copies of "folder / name";
`Payee.remembered_memo()` asks for one row instead of the payee's whole
history; `regenerate_occurrences()` works the shared values out once; three
form modules' docstrings say what they must not do; a docstring that was one
column too wide; and in the tests: POSTs to the category guard, an edit and a
delete that really change something, `imported_modules()` keeps both dots of
`from .. import x`, the guard on every plain form's date box checks that it
found the forms, the three amounts that cancel out are one constant in
`tests/base.py`, and a test that `forms/__init__.py` re-exports nothing. The
QA tester also found a bug that part C did not cause: plan 04's R35.
Filed here:
- **S133 — Ruff never looks inside `finance/stashes/`** (database reviewer;
  Phase 3, 3.22). `extend-exclude = ["stashes"]` in `pyproject.toml` skips a
  folder of that name at any depth, not only the data folder at the top, so
  "`ruff check .` is clean" has been true for those files only because they
  are not read: `folder_names.py` (an import block), `security.py` (an
  import block) and `registry.py` (five lines over 99 columns), found by
  running ruff on the folder by path. Part C's own docstring there was caught
  the same way and fixed. **Fix:** the pattern `"/stashes"`, then
  `ruff check --fix` and `ruff format` on the folder, and a look at whether
  `scripts/dev`'s tools skip it the same way (their own skip list is the
  top-level folder only).
- **S134 — The admin's Category filter reads each subcategory's parent**
  (found while writing part C's admin test; Phase 3, 3.23). The Transactions
  list's sidebar labels each category with `Category.__str__`, which is
  `full_name`, which reads `parent`: one query per subcategory on every
  visit of that list. `list_select_related` doesn't reach a filter. **Fix:**
  a small `RelatedFieldListFilter` subclass for that one filter whose choices
  come from `select_related("parent")`, with a query-count test like
  `AdminListQueryTests`.
- **S135 — The reconcile page's date box has no `form-control` class**
  (found by the form-styling work; Phase 5, 5.5 with S27). Only the amount
  box on the first step is styled by `ReconcileStartForm`; the date box is
  plain. Part C left it so that no page changes, and says why in a comment.
  S27 redoes that layout and should decide it.
- Already planned: `grouped_categories()` and the two sorts in
  `views/categories.py` still sort on `name.lower()` and not `name_key`
  (two reviewers; that is S109, item 3.20). An upload size limit and
  `pip-audit` are in "Noticed, not planned" below.
- Judged not worth planning: `reconcile()`'s `gap.quantize(CENT)` (the
  figures already have two decimals, so nothing is rounded, see 3.5);
  `forms/filters.py` shares a name with `finance/filters.py` (kept, as S48
  named it; each docstring says what the other is); `_series_values()` reads
  `account`, `payee` and `category` as objects and could read their ids (it
  did before); `initial_from_reminder()` could live on `Reminder`; the older
  `safe_next()` and `watched_expenses_picker_context()` tests could move into
  `test_view_helpers.py`; and `_db_file()` repeats the preamble of
  `_stash_dirs()` in `scripts/bootstrap.py`.
- Your own steps from the security review, already in "Noticed, not
  planned": the git history checks, and `git rm -r --cached staticfiles
  .idea` (Phase 6).

- **S136 — A restore still puts today's recovery code and lockout back
  after `migrate`, not before** (the third part of 3.18; Claude's call not
  to build it in part D). While `migrate` runs on a restored backup, the
  live file holds the backup's recovery code and lockout. For a backup of
  today's schema that is milliseconds. For an older one it is as long as
  the migration, and writing the code into the backup beforehand isn't
  possible, because its Profile table lacks the columns until it is
  migrated. **Fix if wanted:** build the restored database as a separate
  file first (copy the backup, register it under a temporary name, migrate
  it, put today's PIN, recovery code and lockout in through the ORM), then
  replace the live file with the finished one. That also means a failed
  migration leaves the live stash untouched, which today it doesn't. A
  redesign of `restore_stash()`, not a small edit; proposed: its own part.

- **S137 — The owner name's limit is typed in three places** (code
  reviewer; part D). `60` and its message are in `registry.validate_owner_name()`,
  `Profile.owner_name` (`max_length=60`) and `forms/auth.py`. **Fix:** one
  `OWNER_NAME_MAX_LENGTH` constant that the three read, like S124's
  amounts. Proposed: Phase 3, part E or Phase 2's leftovers. *Not done in
  part E (27/11/2026): it is outside part E's three items (3.6, 3.7, 3.14),
  so it still waits for your call. It would fit a small part of its own,
  or the start of Phase 4.*
- Judged not worth planning, from part D's reviews (26/11/2026):
  `transaction_form_view` is about 100 lines with four levels of nesting
  (already 3.7's: its two initial-value blocks become helpers);
  `views/auth.py` builds its form empty and then again on a POST (`request.POST or None` would
  change what an empty POST shows, so it stays); `regenerate_occurrences()`'s
  Paid-or-skipped filters were left as `resolved()` and `unresolved()` and not
  `not_done()`, because `not_done()` follows `status()` (a recurring row with a
  stale link is not paid) and the occurrence rule does not.
- A reviewer's claim not borne out: `CategoryAdmin`'s list is said to read
  each row's parent and account one at a time; the existing query-count test
  (`test_more_categories_need_no_more_queries`) shows the same count for 1
  and 5 categories, so Django's own join covers it.

- **S138 — Imported text isn't cleaned or capped, and an upload has no
  size limit** (security reviewer, on the new OFX reader; older than it, the
  same on CSV, XLSX and OFX; joins S121's "imported text length"). A payee
  name or a memo of megabytes is stored whole (SQLite ignores `max_length`
  and `objects.create()` skips validators), so the edit form then refuses
  to save that row and every page that lists it carries the text; control
  characters and bidirectional marks (`&#x202E;`) are kept. Nothing bypasses
  the CSV/XLSX export's formula escaping (checked). Parsing is linear (5 MB
  in about half a second), and the server listens on this computer only, so
  it is self-inflicted. **Fix if wanted:** one `_clean_text(value, limit)` in
  `importing.py` (drop control characters, collapse whitespace, cut at the
  column's `max_length`) used by all three readers, and `clean_file` on
  `ImportUploadForm` refusing a file over about 10 MB.

### T. Found by the reviews of Phase 3, part E (27/11/2026)

The code and security reviewers read part E (the views pass, the blank
lines and the banners). Nothing Critical, and the security reviewer found
no property that moved: the recovery code's one-time guard, the PIN
lockout, the restore's PIN check, `safe_next()` and `as_id()` all hold.
Done the same day, because the code was written in this part: the new-code
read in `recovery_code_view` is a named variable above the context (it
changes the session and the cache, so a reader should see it); `forgot_pin`
computes `locked_out` before `lockout_minutes` again, the order it always
had; `account_reconcile` asks "is it a POST?" once; three comments that the
line-length change had left hanging in odd places sit where they read
(`_import_ofx_rows`, `RateTable._load`, `ReportExport.amount_label`); and
the tests the code reviewer found missing or weak: three for the recovery
code's cache delete (removing that line left the whole suite green before;
two of the new tests fail without it), two for the reconcile refusals (a
refused difference keeps the ticks and says how big it is; a garbled finish
shows the first step again with a fresh form), four more date-range cases
(a known or unknown range beats typed dates, a custom range with no dates,
month-first dates), an empty `account=` for a blank Add form, and the guard
test for S42 now runs its rule on a good and a bad sample. The claim that
the blank-line edits change nothing else was checked mechanically, not by
eye: for every edit in the 20 files meant to change only blank lines or
banners, old and new text are identical once blank lines and banner
comments are left out.
Filed here:
- **S139 — `transaction_form_view` still does two jobs of its own** (code
  reviewer; part E). Its redirect ladder after a save (a reminder's Enter,
  Save and add another, a new one, an edit: about 20 lines) is a job of its
  own, `_redirect_after_save(request, txn, instance, next_url)`, and its
  "make an inactive account active again" block is business logic that
  would be `Account.reactivate()` on the model, with its own
  `system_action` and a test of its own. **Fix if wanted:** both; the view
  then falls to about 40 lines. Proposed: a later small part, your call.
- **S140 — A few calculations still sit inside a context** (code
  reviewer; part E). `transaction_list` works out `edit_categories` and
  `selected_category_obj` inside its dictionary, and its category-filter
  label is an `if/elif` in the view (a `_category_filter_label()` would
  name it); the dashboard's `savings_bar` and the comprehensions in
  `reports_view` are the same. They were outside S42's list, which named
  the views that built the dictionary inside the call; `reports_view` waits
  for S14 anyway. **Fix if wanted:** name them above the context, by
  S42's own rule. Proposed: with Phase 4 for the reports view, the rest
  any time. *27/11/2026: Phase 4 did the reports view's part (each card
  names its calculations above the dictionary it returns); the
  Transactions list's and the dashboard's are still open.*
- **S141 — The range key "custom" is typed in five places** (code
  reviewer; part E). `filters.py` (twice), `reporting.py` and
  `forms/filters.py` (twice), while `EARLIEST_RANGE_KEY` and
  `DEFAULT_RANGE_KEY` have constants beside `resolve_range()`. **Fix:** a
  `CUSTOM_RANGE_KEY` there, and a test like S116's that fails for a second
  copy. Proposed: Phase 4, which rewrites `reporting.py`.
  *Done 27/11/2026 (item 4.5).*
- Judged not worth planning: `views/auth.py` builds its form empty and then
  again on a POST (part D's reviewers judged the same: `request.POST or
  None` would change what an empty POST shows); `_category_filter()`'s
  `Q(pk__in=[])` is redundant when only "uncategorized" is picked, and
  `descendants()` runs once per picked category (the dashboard's link sends
  one; both kept as they were, since part E changes no behaviour). From the
  security review, older than part E: an upload has no size limit (S138),
  `pip-audit` isn't installed ("Noticed, not planned"), and the reviewer
  notes that a wrong recovery code during a lockout is checked but not
  counted (written in `security.py`'s docstring; a 12-character code from
  32 symbols is about 2^60 guesses, each paying for a password hash, on a
  server that listens on this computer only).

### U. Found by the reviews of Phase 4 (27/11/2026)

The code, security and QA reviews read Phase 4 (the report tables, the
Reports page as a loop of cards, the exports' registry). The security
reviewer found nothing Critical or Should fix: every text cell of an export
(the new closing-row label included) still passes the CSV and Excel
escaping, a run of hostile addresses and names gave no 500 page, and
`ReportInputs` lives for one request. The code reviewer found nothing
Critical either, and checked that every context key the old `reports_view`
made is still made (by reading the old compiled view and comparing at run
time). The QA tester found one bug that is older than Phase 4 (R38 below).
Done the same day, because the code was written in this phase: the
missing-rate rule left the view for `reporting.currencies_without_a_rate()`
(it had no test at all; it has three now); `views/_helpers.report_inputs()`
builds the inputs for the page and the export in one place; the page's own
keys come from `_page_keys()`, so the card-overlap test covers them too;
the watched card's nested `if`s became `_watched_chart_series()`;
`ReportInputs` says `range_totals` and `earlier_periods` (not `totals` and
`periods`, which read like a table's columns); `_category_table()` has an
honest `category_ids` parameter; stale docstrings that named
`reports_view()`; and the tests the reviewers found missing: that a page
load works out each shared sum once (deleting
`vs_average_totals=inputs.vs_average_totals` left every test green), the
Account filter through every builder and export, a Subtotal over the
column limit, foreign currencies (a rate, and none) in every report, empty
ranges in every export, a sweep of all eight exports for formula-like names
in CSV and Excel (only three were covered), and that `stashy.js` and the
"View them" link spell the same range key as `CUSTOM_RANGE_KEY`. Not done:
`income_expense_vs_average_report_rows()` keeps its `vs_average_totals=None`
branch, which only tests reach now (dropping it would make two older tests
work the totals out themselves); its docstring says so.
Filed here:
- **S142 — `reporting.py` still repeats a few shapes** (code reviewer;
  Phase 4). Not among S96's five: the average formula
  `to_cent(sum(...) / len(periods))` in `category_totals_vs_average()` and
  `category_vs_average_report_rows()`; the "biggest first for income or
  expense, else ascending" sort in `category_totals_top_level()` and
  `category_totals_vs_average()`; the category-name query in
  `watched_expenses_totals()` and `watched_expenses_series()` (the totals'
  lookup is also why the Reports page makes one query more than before when
  Watched expenses has categories); and `spending_tree()`, which converts and
  adds per category by its own loop and flips the sign per row (the same
  result as flipping once at the end, a third way of writing it). **Fix if
  wanted:** a helper for each. Proposed: with the next change to the report
  maths.
- **S143 — Equal totals have an accidental order** (code reviewer; older
  than Phase 4). In the by-category charts, `category_totals_top_level()`
  keeps the transactions' own order for equal totals (the more recent
  category first), while `category_totals_vs_average()` breaks the tie by id
  order, so the same two categories can swap places between two charts.
  Adding an `order_by()` to the shared adder would reorder ties silently,
  and no test would notice. **Fix:** sort ties on `name_key` in both and pin
  it with a test. Visible only for two equal totals; your call.
- **S144 — Two small hardening notes** (security and code reviewers). The
  export's header row is written without the escaping the other rows get;
  every header is a constant or a date-made label today (the writer's
  docstring says so), so nothing can be exploited, but a header made from a
  name someday would skip both protections. **Fix:** the same two
  protections for the header row, or a test that fails when a header comes
  from user text. And the range keys `"earliest"` (in the form's choices)
  and `"this_month"` (in `resolve_range()`) are still typed out although
  `EARLIEST_RANGE_KEY` and `DEFAULT_RANGE_KEY` exist; S141's guard could
  cover them too. Proposed: whenever the form's choices are next touched.
- To plan 04, not here, because you see them: **R37** (the "View them" link
  under Reports' uncategorized notice drops the chosen Account), **R38** (an
  export of a Subtotal with more than 36 columns is a header-only file;
  needs your call, and `test_too_many_subtotal_columns_do_not_export_as_an_empty_report`
  is an expected failure until then) and **R39** (Net worth ignores the
  Account filter, and counts months when no Subtotal is chosen).
- Judged not worth planning: `category_totals_vs_average(top_level=False)`
  is used by tests only (the page always passes `True`); `net_total` in the
  income and expense card subtracts two numbers the module already has;
  the unreachable defensive lines in `reporting.py` that no test reaches.

### V. Found by the reviews of Phase 5, part B (19/12/2026)

The front-end and code reviewers read part B. Neither found anything
Critical. Done on the spot: **a refused edit's Cancel went to the account
just picked in the form** instead of the one the transaction is in (a
bound ModelForm copies the posted values onto its instance, so the address
was read too late; it is now worked out before the form is built, with a
test that fails on the old order), the unsafe `?next=` test also tries
`javascript:` and a backslash address, a test that every `data-` attribute
the reminder form sets is read by name in `forms.js` (a typo on both
sides used to pass), and `format.js`'s comment saying "every page". What
is left, none of it caused by part B unless it says so:
- **S145 — Edit mode's payee-name fetch is not hardened** (front-end
  reviewer; Phase 5, 5.8). `loadPayeeNames()` in `transaction-quick-edit.js`
  has no `response.ok` check and no failure handler, and `payeeNamesLoaded`
  is set before the fetch, so an error page leaves Edit mode with no
  payee suggestions and an unhandled error in the console, until the page
  is reloaded. `payee-autofill.js` already has `getJson()` for this.
  S67 listed only the other script. **Fix:** the same pattern.
- **S146 — Three small leftovers in the scripts and templates** (front-end
  reviewer; Phase 5, 5.8). `dashboard.js` writes `mainCurrency` into
  `innerHTML` (a currency symbol from a fixed list, so safe, but
  `textContent` and a span is cleaner); `data-finish-button` in
  `accounts/account_reconcile_review.html` is written and no script reads
  it. Both older than part B.
- **S147 — Reports' six filter labels have no `for=`** (front-end reviewer;
  Phase 5, 5.6; older than part B). `reports/reports.html` writes each
  `<label>` beside `{{ form.range }}` and the others without linking them,
  so a screen reader reads the fields with no name. **Fix:** `for="{{
  form.range.id_for_label }}"` and the same for the rest, with S29.
- **S148 — Three small code notes on the Cancel link** (code reviewer;
  Phase 5, after the parts). (a) `CancelLinkMixin` turns a missing
  `success_url` into the text "None", and is wrong for a view that
  overrides `get_success_url()`; raise `ImproperlyConfigured` for a
  missing one, or read `get_success_url()`. (b) The account register's
  address is built in three places in `views/transactions.py`, and
  `_form_cancel_url()` mirrors the after-save rule, so the two can drift;
  one small helper would serve both. (c) `CategoryParentSelect` is now also
  the Reminder form's Category select, so "Parent" misleads; a name like
  `TypeTaggedCategorySelect` would read better.
  *Done 21/12/2026, all three. (a) The mixin raises
  `ImproperlyConfigured` for a missing `success_url`; it doesn't read
  `get_success_url()` (Claude's call: Django's fills in the saved
  object's fields, and an Add page has no object yet). (b)
  `_after_change_url()` in `views/transactions.py` is the one place that
  says "the page you came from, else the account's register", for Save,
  Delete and both Cancel links. (c) Renamed. Nothing changes on screen.*
- **Your call, not a bug:** Cancel is now always the list (or a safe
  `?next=`). Edit account, Edit payee and Add transaction with `?account=`
  are opened from a detail page, so Cancel no longer returns there, while
  the old Back did. It matches where Save goes. If you would rather Cancel
  went back to the detail page, the account and payee views would have
  to honour a safe `?next=` the way the transaction views do (they ignore
  it today), and the three links in `account_detail.html` and
  `payee_detail.html` would send it.

<!-- Next number: S149 -->

---

## Phase 1 — Bugs and quick security fixes  (S1–S8, S10, S24 with plan 04's R9, S31–S33, S38, S39, S41, S46, S50–S55, S69, S75–S81, S83, S86–S88, S91–S93, S95, S97–S99; part E: S105–S107)

Built in four parts (Claude's proposal, 14/11/2026), each one a commit:
- **A, security and the PIN:** S7, S8, S10, S24 with R9, S54 (items 1.7–1.10,
  1.22). **Done 14/11/2026.** Its reviews found three Critical items,
  S75–S77 (1.25–1.27), and two questions, Q3 and Q4 (1.28). With your
  answers they were done the same day, with S83 (1.30). A second round of
  reviews found S86–S91; S86, S87, S88 and S91 (1.31–1.33) are done, with
  your yes on 14/11/2026.
- **B, money and reports:** S1, S3, S33, S50 (1.1, 1.3, 1.13, 1.18).
  **Done 14/11/2026.** Its reviews found nothing Critical; their findings
  are S92–S96 (section K), and the code reviewer's "should fix" items were
  done the same day.
- **C, reminders and transactions:** S38, S39, S51, S52, S55 (1.14, 1.15,
  1.19, 1.20, 1.23). **Done 14/11/2026.** Its reviews found one Critical
  item, S97 (the Payment and Deposit boxes didn't save on their own), and
  one question, S98 (a due date moved later). With your answers both were
  done the same day, with S99 (1.37–1.39). The rest is S100–S103
  (section L).
- **D, small fixes:** S2, S4, S5, S6, S31, S32, S41, S53, S69, S80, S81,
  S92, S93, S95, and S46, the phase's one migration, so the real stash is
  backed up first (1.2, 1.4–1.6, 1.11, 1.12, 1.16, 1.17, 1.21, 1.24, 1.29,
  1.34–1.36). **Done 15/11/2026.** The migration is
  `0019_phase1d_title_default_and_name_ordering`: two ordering changes and the
  title's new default, no data. On SQLite a default change rebuilds the
  `finance_profile` table, so it was rehearsed on a scratch database with
  made-up data (every row, index and foreign key kept, a saved "Bills &
  Utilities" title kept), and the real stash was checked read-only
  (`foreign_key_check` clean, integrity ok) before `Stashy.bat` backs it up and
  migrates it. The reviews found nothing Critical; their small findings were
  done the same day (S104 aside, see section M).
- **E, what part D's reviews found** (Claude's proposal, 15/11/2026): S105,
  S106 and S107 (1.40–1.42). **Done 16/11/2026.** No migration, so no backup
  of the real stash was needed.

- [x] **1.1** S1: `min_value=CENT` on the transfer amount; test with 0.01.
- [x] **1.2** S2: both bad URLs answer 404 or show a message; a test each.
  Also category usage's `transaction_id=abc` (G's note).
- [x] **1.3** S3: the two summary rows built once in `reporting.py`, used by
  the page and the export; a test that the export has them.
- [x] **1.4** S4: dropdowns and the Payee/Category columns sort by
  `name_key`; a test with Cyrillic names in mixed case. Also
  `Category.Meta.ordering` (G's note).
- [x] **1.5** S5: the unused Number help text (with its "D9") out of the
  form.
- [x] **1.6** S6: the saved flash uses `--stashy-positive-soft`.
- [x] **1.7** S8: empty `SECRET_KEY` in `.env.example`; `bootstrap.py`
  creates `.env` from it. Settings stop Stashy on an empty key.
- [x] **1.8** S10: silence the four HTTPS checks by name; `httponly` on the
  last-stash cookie, which also accepts only a real stash name (G's
  note).
- [x] **1.9** S7 (Q1, yes): current PIN for a new recovery code; wrong
  current-PINs on both pages count toward the lockout; a lockout logs out.
- [x] **1.10** S24 and plan 04's R9, together (your call, 11/11/2026), both in
  `manage.py reset_pin`: a `*` for each typed digit, and the owner name
  works in any upper/lower case. A test each. Also `reset_pin_directly()`
  saves the Profile through `save()`, so the audit log sees it (G's note).
- [x] **1.11** S31: the dashboard warns about accounts left out of net
  worth, from one include shared with the Accounts page.
- [x] **1.12** S32: Settings' rate date through `sdate`, and Source shows
  its label.
- [x] **1.13** S33: the savings rate in the stash's number format.
- [x] **1.14** S38: the register's "—" without the pill.
- [x] **1.15** S39: Payment and Deposit sort separately, each biggest
  first.
- [x] **1.16** S41: blank Reconciled cells and `c`/`cleared`/`*` import as
  not reconciled; a test.
- [x] **1.17** S46: "Watched expenses" as the default title. A migration:
  the real stash is backed up first.
- [x] **1.18** S50: refunds net against their own category in Reports and
  on the dashboard; a category that nets to a refund shows negative.
- [x] **1.19** S51: an unpaid reminder period survives regeneration.
- [x] **1.20** S52: the reminder message shows the date it was due.
- [x] **1.21** S53: system payees recognised through `name_key`.
- [x] **1.22** S54: the time zone is a `ChoiceField`.
- [x] **1.23** S55: Edit mode saves a row's changes in order, and an empty
  amount is refused.
- [x] **1.24** S69: Payees falls back to sorting by name for an unknown
  sort, so the Payee header shows its arrow.
- [x] **1.25** S75 (Critical): the lockout counts from
  the current database row, and the Profile forms save only their own
  fields.
- [x] **1.26** S76 (Critical): the admin's change
  password page sends you to Stashy's Change PIN.
- [x] **1.27** S77 (Critical): a saved time zone the
  list doesn't have is kept, and detection saves only listed zones.
- [x] **1.28** S78 and S79 (Q3 and Q4): a restore keeps today's PIN,
  recovery code and lockout and asks for the PIN; a login ends when the
  browser closes.
- [x] **1.29** S80 and S81: `never_cache` on the three recovery-code
  pages; the session's stash checked against `list_stashes()`.
- [x] **1.30** S83: `reset_pin` asks twice, and `--pin`'s
  help mentions the shell's history.
- [x] **1.31** S86 and S87: `backup_now()` never overwrites a file; the PIN
  pages check through `_check()`, so they never re-save the hash.
- [x] **1.32** S88: a check of the backup file before anything is replaced
  (empty, damaged, cut short, no user, no Profile), and a message on
  Settings instead of an error page. (The guard against a transaction and
  the recovery code's gap during `migrate` are 3.18.)
- [x] **1.33** S91: a right recovery code works during a lockout (your
  call, yes).
- [x] **1.34** S92: a subcategory's name is escaped before it is indented,
  so a formula-like name gets its `'` in the CSV; a test for the CSV and
  the XLSX.
- [x] **1.35** S93: a custom range outside a sane window or longer than
  about 100 years is refused with the warning banner, not a 500 page; a
  test each.
- [x] **1.36** S95: `to_cent()` gives zero without a sign; a test.
- [x] **1.37** S97 (Critical, your yes): a change to only the Payment or
  Deposit box in Edit mode saves; the script listens for `quick-edit-cell`.
- [x] **1.38** S98 (your call: delete them): moving a recurring reminder's
  due date later removes the previews it skipped over; an unpaid earlier
  period stays.
- [x] **1.39** S99: the transactions export ends its order with `-pk`,
  like the page, through one `_ordered_with_ties_broken()`.
- [x] **1.40** S105: an owner named "Default" doesn't take the folder (and the
  database alias) `default`; Windows device names too. A test.
- [x] **1.41** S106: the two multi-choice fields (Reconcile's transactions,
  Watched expenses' categories) refuse an oversized id with a form error, not
  a 500 page. A test each.
- [x] **1.42** S107: the Excel export strips characters a worksheet can't
  hold, so one odd memo doesn't turn Export into a 500 page. A test.

**Done when:** each fix has a test that fails on today's code, the suite is
green, and the render check of the changed pages shows no leaked template
syntax.

## Phase 2 — Leftovers and documentation  (S11, S12, S13, S21, S44, S43's comments, S25, S34, S56–S62, S68, S70, S72–S74, S85, S90, S104, S108, S110–S115, S117–S119)

Built in four parts (Claude's call, 16/11/2026: one phase of 18 items is
too much for one review, and Phase 1 went the same way; the admin items
became a fourth part on 19/11/2026), each one a commit:
- **A, small and standalone:** 2.10–2.14, 2.17, 2.18 (S68, S70, S72, S73,
  S74, S110, S112). **Done 16/11/2026.** Each touches one or two files and
  none depends on the others. S110 also changed `scripts/bootstrap.py`,
  which scans `stashes/` on its own (see 2.17).
- **B, the tests:** 2.1, 2.6–2.9, 2.15, 2.16 (S11, S25, S34, S56–S62, S85,
  S90, S104). Test files only (`tests/base.py` included), plus one reworded
  comment in `services/importing.py` (S25). **Done 16/11/2026**, suite from
  1,134 to 1,115 tests.
- **C, dead bits and comments:** 2.2–2.5 (S12, S13, S21, S44, S43's
  comments). Last, because it touches almost every file, and part B has
  already removed the tests that only describe history. **Done
  17/11/2026.** The suite went from 1,115 to 1,119 tests: the front-end
  check added four (three for the dashboard's Due-soon card, one for the
  reminder tip), and one test was replaced by another (see 2.2). 957 comment
  and docstring edits were made by a script that proved the code unchanged,
  the rest by hand.
- **D, the admin's 500 pages:** 2.19–2.21 (S113–S115). **Done
  19/11/2026**, in `stashy/admin_mixins.py` (the mixin is now
  `HandMadeRequestMixin`, since it does more than handle huge numbers),
  `finance/admin.py` and `audit/admin.py` (the rename) and
  `finance/tests/test_admin.py`. Each was reproduced with a probe first: all
  three were 500 pages, and so was one the filing missed (see S113). The
  suite went from 1,119 to 1,154 tests. The reviews' own findings are
  S116–S119 (section O).
- **E, the rest of the admin's 500 pages and limits on stored values:**
  2.22 and 2.23 (S117, S119, S108, S111, S118). **Done 19/11/2026**, on
  your word ("2.22 and A"): the new `finance/limits.py`, validators on
  seven columns (a new migration, which changes no data), the forms, the
  importer, `parse_amount()`, the exchange-rate fetch and the admin mixin.
  The suite went from 1,154 to 1,211 tests. The reviews' findings are
  S120–S124 (section P); S120 was Critical and is fixed (2.24).

- [x] **2.1** S11: delete the 21 history-only tests, trim three, rename the
  kept classes; plus the seven more from G's note. *Done 16/11/2026: the 21
  went (counted: Category 2, Reminder 4, "biweekly" and the five tags tests,
  the payee name column and the payee default fields, the starter button,
  "top5-data", two account helper texts, two Settings cards, the migration
  prefill). Three more tests were deleted outright ("vs. average of last",
  Reminders' "Varies", "same as before the merge") and six had their
  old-label lines dropped, keeping the real check: the Settings page's old
  buttons and old card lines (two tests), the Reminders `<th>Name</th>` line,
  the old Expand-button id, "Contract" and the old admin label. The classes that shared a file with a real test have clear
  names now: `ReminderSkipTests`, `ReminderIntervalTests`, `ReminderLabelTests`,
  `TransactionSearchTests`.*
- [x] **2.2** S12: remove the dead bits. *Done 17/11/2026. Gone:
  `stashyDate()` in `charts.js` (only the function: the `data-date-format`
  attribute on `<body>` stays, `stashy.js` reads it for the date picker), `CheckRatesForm` and the `check_rates_form` context key,
  the `.inline-add-row` rules, `db_router.clear_current_stash_alias()`,
  `STATICFILES_DIRS`, `ReminderForm.Meta.help_texts["amount"]`,
  `dashboard.REMINDER_LOOKAHEAD_DAYS` (the view reads
  `Reminder.DUE_SOON_DAYS`) and the `<YYYYMMDD>` comment (a file name has the
  time too). The tests that called `clear_current_stash_alias()` use
  `set_current_stash_alias(None)` for their clean-up and `use_stash()` where
  a test sets a stash itself; one test, "clearing goes back to no stash",
  became "leaving a `use_stash()` block puts back the stash that was current
  before". `mascot-full-360.webp` stays for S19, as decided.*
- [x] **2.3** S13: history notes out of the code, R-codes in code and
  CLAUDE.md replaced by words, boilerplate docstrings and `.gitignore`
  trimmed; plus the comments that are wrong today (G's note). *Done
  17/11/2026. A scan that looks only inside comments and docstrings (not
  code or test data) found 286 lines in 48 files, more than the first count
  of 48 lines in 12 files, because Phase 1 and part A added "(plan 03,
  S75)" notes of their own. Every one in application code is gone or put in
  words (the rule stays, the history doesn't), as are the wrong comments of
  G's note (`plan 05`, `ensure_registered()` without `registry`, "same
  granularities as Interval", "base.html's flatpickr", "D9" in the importer,
  "settings.py" in `formats.py`) and Django's template docstrings in
  `stashy/urls.py`, `wsgi.py` and `asgi.py`. `.gitignore` went from 196 lines
  to 55: every entry for something Stashy can produce stays (secrets,
  stashes, databases, logs, `CLAUDE.local.md`, the browser tool's folder) and
  what went is Flask, Scrapy, Celery, Sage and the like. The security review
  asked for a safety net, so `*.sqlite3`, `*.sqlite3-*`, `backups/`, `.env.*`
  (but not `.env.example`) and `*.log.*` were added: a database or a backup
  that lands outside `stashes/` by mistake is still kept out of a commit. **Claude's call, in
  the tests:** `finance/tests/__init__.py` documents that a test's docstring
  may start with the plan item it came from ("S75", "Plan 04 R4", "Phase 13
  R4"), because that is how a test is traced back to its reason, so those
  stay (its paragraph now lists the forms in use). Dates, "follow-up", "the
  user's call" and the bare R-codes went from the tests too, and "R1 (Phase
  13)" became "Phase 13 R1". CLAUDE.md's "(R1)" is in words, and a new
  "Comments and docstrings" section holds the rule. "Done when" below is
  read the same way: no history in application code.*
- [x] **2.4** S21: module docstrings, `resolve_range()`, `Profile`, the
  reminder tip. *Done 17/11/2026. A module docstring (what it is for, what it
  must not do) on `models.py`, `forms.py`, `middleware.py`, `money.py`,
  `context_processors.py`, `admin.py`, `urls.py`, `stashy_format.py`, the
  `audit` admin and models, and the view modules `accounts`, `categories`,
  `dashboard`, `imports`, `payees`, `reminders`, `reports` and
  `transactions` (the others had one already; the `apps.py` files and the
  twelve-line `audit/middleware.py` were left bare). `reporting.py`'s now
  describes the whole module, `resolve_range()` and `Profile` say what they
  do, the reminder tip reads `Reminder.DUE_SOON_DAYS`, and the dashboard's
  empty Due-soon card no longer says "7 days": its title is "Nothing due
  soon" and its text "...in the next few days...", since the panel's
  subtitle above it prints the number (Claude's call, polish).*
- [x] **2.5** S44: `payees.py`'s comments trimmed (none removed) and a
  docstring for `payee_list`; your rule for S21's pass in every file:
  keep a comment that explains something you can't see from the code,
  trim one that retells it, and never strip docstrings. In the same pass,
  S43's comment part: every comment and docstring wrapped at 72, then
  ruff's `W505` (`max-doc-length = 72`) switched on so it stays that way.
  *Done 17/11/2026. `payees.py` as written in S44, and
  `categories_alphabetical()`'s docstring cut by a third. A script that flags
  a comment whose words mostly appear in the code under it found nothing
  else to trim (only section labels such as `# Accounts` in `urls.py`), so
  the "trim" half stopped there; it did not read every comment of every
  file. S43's half: all 1,735 over-long comment and docstring lines were
  rewrapped to 72 by a script that changes only whitespace (before it writes
  a file it checks that the code is identical and that every comment keeps
  its words in order), a dash used as punctuation never starts a line, and
  `W505` with `max-doc-length = 72` is on in `pyproject.toml`. Eleven
  one-line docstrings that were 73 to 75 columns with their quotes were
  shortened by hand, because `ruff format` moves the closing quotes back onto
  the text line. Afterwards (17/11/2026, at your word "if I need them for
  further use, save them") the four tools were kept as files in `scripts/dev/`
  (`rewrap_comments.py`, `apply_edits.py`, `find_history_notes.py`,
  `find_retelling_comments.py`), made to pass the project's own ruff rules.*
- [x] **2.6** S25: the import's date-detection comment reworded, and a
  test with ambiguous rows before the deciding one. *Done 16/11/2026. The
  test has a day-first and a month-first file; the month-first one is the
  one that matters, because the profile's default is day-first, so a
  detection that did nothing would still pass the other.*
- [x] **2.7** S34: the render check covers every page; `date.today()`
  becomes `timezone.localdate()` in every test module that compares with
  the app's dates (G's note). *Done 16/11/2026. The check visits every URL
  name in `finance/urls.py` with ids of real rows and fails if a name is
  neither a rendered HTML page nor in the commented `NOT_A_PAGE` list, in
  either direction (a page that starts rendering must leave the list). It
  also visits the welcome steps, the pages you reach only by a choice or a
  POST (the reminder's scope question, its two edit forms, reconcile's
  checklist), and the public pages (picker, create stash, PIN screen, forgot
  PIN); and it looks for `{{` and `}}` outside `<script>` blocks. Not in the
  list: the restore-backup confirmation (it needs a real backup file;
  `test_backup.py` has its own leak check) and the 404 and 500 pages
  (`ErrorPageTests`). `date.today()` became `timezone.localdate()` in seven
  modules, 42 places; `test_backup.py` keeps the computer's clock.*
- [x] **2.8** S56–S61: the tests' findings: valid category trees, tests
  that check the real thing, duplicates removed, clear names, the test
  rules, shared set-up in `base.py`. *Done 16/11/2026. Claude's calls on
  which of each duplicate pair stays: the payee tests keep
  `PayeeResolutionViewTests` (it also gained the "new name still creates a
  payee" test); the import's category guess keeps the one under
  `CategoryAutoCreateTests`, now with two earlier categories so it really
  proves "most recent"; the PIN rule keeps `PinRuleTests` (it checks the
  message and more cases); the two backup-list tests keep the three-scheme
  one; the session/cookie exact-name tests keep the one that goes through
  every middleware; the import's "logged as automatic" test stays in
  `audit/tests.py`, where the audit log is the subject. Shared helpers in
  `base.py`: `csv_rows`, `csv_upload`, `post_import`,
  `create_accounts_with_a_transaction`, `create_reminders`,
  `StashTestCase.get_and_count_queries`, `StarterCategoriesFileMixin`,
  `LoggedInAsSuperuserTestCase`, `every_finance_url`, `leaked_syntax_in`.
  The `INCOME` alias S61 mentions is still used in all three modules, so it
  stays. S58's last step, measuring `test_reminders.py` again: 1,455 lines
  (1,194 when the plan was written), so it is split, by whole classes
  (Claude's call on the name, following `test_reporting.py` and
  `test_reports.py`): `test_reminder_rules.py` (822 lines: the schedule and
  its occurrences, status, the form's checks, entering and skipping, what a
  save regenerates) and `test_reminders.py` (651 lines: the pages). The same
  tests run before and after.*
- [x] **2.9** S62: tests for fetching exchange rates and for typed-in
  rates beating fetched ones. *Done 16/11/2026. The second half already
  existed in `test_currency.py` (three tests, both orders of saving, and the
  other way round), so only the fetching needed new tests: fourteen, with
  `urlopen` replaced, covering the reply, what is stored, the request's
  address, the lev, nothing to fetch, a rate that is missing, zero or
  negative, being offline, a timeout and who is asking, six kinds of unusable
  reply and one that isn't JSON, and the audit reason.*
- [x] **2.10** S68: `.playwright-mcp/` in `.gitignore`.
- [x] **2.11** S70: `starter_categories.xlsx` moves into `finance/`, and
  the code, the welcome page's message, README and CLAUDE.md follow. A test
  reads the real file (every older test swaps in one of its own).
- [x] **2.12** S72: the test settings clean up their temporary folder at
  exit; a `-Wa` run ends with no `ResourceWarning`.
- [x] **2.13** S73: `*.bat text eol=crlf` in `.gitattributes`, and
  `Stashy.bat` saved with CRLF.
- [x] **2.14** S74: README and `Stashy.bat`'s message describe the Python
  install manager.
- [x] **2.15** S85: the three test modules use `tests/base.py`'s
  `LEAKED_TEMPLATE_SYNTAX`, and `test_pages.py`'s own copy too. *Done
  16/11/2026.*
- [x] **2.16** S104: `test_the_deploy_check_only_finds_what_it_was_told_to_skip`
  passes alone and in any subset. *Done 16/11/2026: the test is in its own
  `DeployCheckTests`, which lists the two databases the checks reach, like
  `PendingMigrationsTests`. It failed alone on the old code and passes alone
  now.*
- [x] **2.16** S90: one `TemporaryStashesMixin.create_stash()`, the
  `ResetPinCommandTests` stash built once per class, and the browser-close
  test moved to `test_project.py`. *Done 16/11/2026: `create_stash()` (with
  `allow_databases()` and a public `unregister()`) replaces nine copies of the
  three-line set-up; `ResetPinCommandTests` builds its stash in `setUpClass`
  and gives each test a copy of how it was then (15 tests in about 4 seconds
  instead of one migration each); the cookie test is `LoginCookieTests` in
  `test_project.py`.*
- [x] **2.17** S110: `list_stashes()` skips the reserved folder names
  (now `finance/stashes/folder_names.py`), so a hand-made `default` folder
  isn't listed; a test. `scripts/bootstrap.py` had its own copy of the scan
  of `stashes/` (it runs before Django is set up); without a change there,
  a reserved name the app no longer registers would still be migrated at
  launch and stop Stashy starting. After the reviews the scan is one
  function, `stash_folders()` in the same standard-library-only module, used
  by both. Tests: the script's scan, the two against each other, and one that
  the files the script imports use only the standard library (nothing
  checked that before, for `backup.py` either).
- [x] **2.18** S112: a mixin on every `ModelAdmin` turns an `OverflowError`
  (or `ValueError`, found by the reviews) from a value in an admin list's
  address that the database or the calendar can't hold into Django's "invalid
  filter" redirect, and logs it; a test. Claude's call: the mixin lives in `stashy/admin_mixins.py` (the
  audit app can't import from `finance`, and its own admin needed it
  too), and `finance/admin.py` has one `StashyModelAdmin` base for the
  nine admins. A test checks that every registered admin has it, ahead of
  `ModelAdmin` in its bases.
- [x] **2.19** S113: the Add page's autocomplete dropdown skips a value that
  can't be a key, so `?account=<huge>` and `?account=zz` aren't a 500 page,
  and neither is a form posted with one. **Claude's call, different from the
  proposal:** the check is in the widget (`SafeAutocompleteSelect`, put in
  by `formfield_for_foreignkey()`), not in `get_changeform_initial_data()`,
  because the probe found that a POST of the Add form with a bad `account`
  was a 500 page too, through the same widget; the address-only proposal
  would have left it. Tests for both paths, for a real id still selected,
  and that every autocomplete field is a foreign key (the widget is made
  for those).
- [x] **2.20** S114: `response_action()` checks every selected id before
  Django uses it, and answers a bad one with a warning and no change (what
  Django says for "nothing selected", so the list redirects to itself).
  **Claude's call:** checked up front, not a `try` round the whole action,
  which could hide a real bug inside an action. Tests, with a real row
  selected next to the bad id to prove nothing is deleted.
- [x] **2.21** S115: `lookup_allowed()` refuses `regex`, `iregex` and (the
  QA tester's find, one word more) `range` in an address: a 400, like any
  lookup the admin doesn't allow. **Claude's call:** the second of the
  filing's two proposals, because catching `OperationalError` would also
  hide "database is locked". Tests with a row in each list, since SQLite
  only runs a pattern once there is a row to look at.
- [x] **2.22** S117 and S119, trimmed on your word ("2.22") as proposed:
  a search word of over 200 characters or a search of over 50 words finds
  nothing (`get_search_results()`, which the list's `q` and the
  autocomplete's `term` both use); a filter value of over 1,000
  characters is refused like a regex lookup; an empty `_to_field` is read
  as not given (`get_object()`, a Django 6.1.3 bug); the account
  dropdown pages in name order (`ordering = ("name", "pk")`). **Not
  done, Claude's call:** the audit log's JSON-column lookups
  (`values__contains` and the like): only that one column, and nobody
  types those addresses. Tests with a row present, and boundary tests at
  200 and 201 characters, 50 and 51 words, 1,000 and 1,001.
- [x] **2.23** Limits on stored values (option A, your word "A"):
  S108 (dates), S111 (amounts) and S118 (a transaction number), in one
  place, `finance/limits.py`. A date from 1900 to 2100, a reminder
  interval of at most 120, a transaction number of at most 999,999,999
  and an amount of at most 9,999,999,999.99, on seven model columns (so
  every ModelForm and the admin have them) and on the four plain forms'
  date boxes (`PlausibleDateField`). An imported row outside them is
  "unreadable" (CSV, Excel and OFX); a Num over the limit comes in as no
  number, as before with a lower maximum; `parse_amount()` returns None
  for a too-big amount. `next_number()` leaves out a stored number above
  the limit and never goes past it. The migration is validators only, all
  "(no-op)" in `sqlmigrate`, so no table is rebuilt and no data changes;
  the real stash holds nothing outside the limits (a read-only check
  before building). **Claude's calls:** a Num over the limit keeps its
  old meaning (no number, the row still comes in) instead of making the
  row unreadable, because only the Num is wrong; a one-time reminder
  ignores the interval and end date the page hides for it; a rate or a
  date fetched from the network that breaks a limit is left out. A
  database `CheckConstraint` was left out, see "Noticed".
- [x] **2.24** S120, a Reconcile whose gap is too big for an amount
  (Critical, section P). **Done 19/11/2026** on your answer ("Fix: refuse
  with a message"): `reconcile()` raises `AmountTooBigError` when the gap
  to the statement, or the account's reconciled balance (the opening
  balance, a sum), is over `MAX_AMOUNT`, even when "accept difference" is
  set; the review page says so and nothing is saved. Tests: the gap, the
  opening balance, the largest gap that fits and one cent over, and the
  page. No `CheckConstraint`, as you chose.

**Done when:** the suite is green (fewer tests than 723 was the aim when this
was written; today's count is 1,211, down from 1,134 before part B, since
history-only tests and duplicates went and some new ones came), and a grep for the
history patterns finds nothing in the application code outside `plans/` and
`DEVLOG.md` (tests keep their plan references, see 2.3). *Parts A to E are
done (19/11/2026), and with them all of Phase 2.*

## Phase 3 — Python structure  (S40, S43, S15, S16, S17, S18, S20, S42, S45, S47, S48, S63–S66, S49, S71, S82, S89, S101, S109, S116)

Built in five parts (Claude's call, 20/11/2026: 22 items is too many for one
review, and Phases 1 and 2 went the same way), each one a commit, in this
order because the notes on the items below say which must come after which:
- **A, the two tool settings:** 3.0 (S40, S43), each its own commit, as the
  item says. First, because they reshuffle dozens of files and every later
  move should start from the new layout.
- **B, code moves into new modules:** 3.1, 3.2, 3.3, 3.8, 3.13 (S15, S16,
  S17, S47, S66). 3.8 and 3.13 ride with 3.2, as their notes say.
- **C, the forms package and the shared helpers:** 3.9, 3.4, 3.5 (S48, S18's
  Python parts, S20). 3.9 needs 3.2 done first.
- **D, the small fixes:** 3.10, 3.11, 3.12, 3.15 to 3.23 (S63, S64, S65, S71,
  S82, S89, S88's edges, S101, S109, S116, S124, S133, S134). After C, so the PIN and id
  helpers are written in the forms' final places.
- **E, the views pass, and the banners last:** 3.6, 3.7, 3.14 (S42, S45,
  S49). The views are touched once, in their final places.

*Part B done 25/11/2026 (items 3.1, 3.2, 3.3, 3.8 and 3.13), with
section R's S127–S132 from its reviews.*

*Part C built 25/11/2026 and closed 26/11/2026 (items 3.9, 3.4 and 3.5; S125,
S126, S127, S129 and S132 closed on the way), with section S's S133–S135 from
its reviews.*

*Part D built and closed 26/11/2026 (items 3.10 to 3.12 and 3.16 to 3.23; 3.15,
the OFX reader, the same day after your choice of an own reader), with S136
to S138 and plan 04's R36 from its reviews.*

*Part E built and closed 27/11/2026 (items 3.6, 3.7 and 3.14, with S131 from
part B's reviews), which completes Phase 3; its reviews added S139 to S141
(section T).*

- [x] **3.0** First, the two tool settings, each as its own commit:
  S40, Django gets its own import group and `lines-after-imports = 2` in
  `pyproject.toml`, then `ruff check --fix .` reorders the 14 files and
  adds the second blank line in 38; S43, `line-length = 99`,
  then `ruff format .` rewraps 59 files and the 63 lines left over are
  fixed by hand. Numbered 3.0 so the items below keep their numbers.
  *S40 done 20/11/2026 (47 files, 1,211 tests unchanged). S43 done
  20/11/2026: `ruff format .` rewrapped 67 files (the three `scripts/dev`
  tools and files that grew since the 13/11 count are in it) and 39 lines
  were left for hand fixing (the 72-column pass of Phase 2 had already
  shortened many of the 63). 1,211 tests, one of them given
  `re.DOTALL`; see S43's row.*
- [x] **3.1** S15: `services/accounts.py`; the forms, the wizard and the
  admin use it. `TransferForm`'s `from_account` becomes required (G's
  note). *Done 25/11/2026. `open_account()` and `transfer()`; the Add
  account form (so the wizard too) and the Transfer form call them, and
  the admin's Add account now makes the opening balance as well (zero,
  dated today: the admin has no box for an amount). Claude's call:
  `transfer()` also refuses the same account, two currencies and an
  amount that isn't above zero. It does no conversion and moves the
  money, so the rule belongs to it and not only to the form's dropdown.
  A new account is saved and given its transaction in one `atomic()`,
  and a transfer's two legs likewise.*
- [x] **3.2** S16: `filters.py`, the writers into `exports.py`, public
  helper names. *Done 25/11/2026. Claude's calls: (1) `_sorted()` is
  `apply_sort()`, because a bare `sorted` would hide Python's own;
  (2) the Transactions reader keeps today's name,
  `filtered_transactions()`, instead of the plan's
  `transaction_filters()`, since it returns the queryset as well as
  the filters (`report_filters()` is as planned); (3) `as_id()` and
  `as_ids()` went into a new `finance/ids.py`, because `filters.py`
  needs them and a module outside `views/` shouldn't import from it
  (3.21 later puts the shared "can this be a database id?" check
  under them); (4) the writers keep their underscore in `exports.py`,
  since only that module uses them; (5) `convertible_currencies()` was
  one line with one caller, so it is inside `_rate_currencies()`, and
  `watched_expenses_picker_context()`, which two views call, is in
  `views/_helpers.py`.*
- [x] **3.3** S17: `services/rates.py`; no more "Imported here" in
  `currency.py`. *Done 25/11/2026. `currency.py` is the currency list and
  `format_money()`; `FRANKFURTER_URL` and `NOT_ON_FRANKFURTER` went
  with the fetch. `test_currency.py` became `test_rates.py`, named after
  the code it tests, and a test keeps `currency.py` free of models,
  services and Django, so the cycle can't come back.*
- [x] **3.4** S18: the shared helpers (Python parts; the JavaScript waits
  for Phase 5). *Done 25/11/2026, with S132's five items. A Reminder's
  copy of its shared fields is `_series_values()` and its "who is it
  for" label is `_who_for()`; the category type order is one dict that
  the `Case/When` and the Python sort both read; the stash folder
  layout is named once; `plural()` takes the plural of an irregular
  word and `next_sort_keys()` is the one place the "next click" sort is
  worked out; `BootstrapFormMixin` styles the plain forms too
  (`control_size = "sm"` for the filter bar); the importer reads dates
  through `regional.parse_date()`; the dashboard builds one `RateTable`;
  `services/rates.py` imports `transaction` like the other services; and
  the tests share one `imported_modules()` instead of three import
  walkers. Claude's calls: (1) a stash's backups folder is named by
  `backup.backups_folder()` (backup.py makes the backups) and its
  database file by `folder_names.DB_FILE_NAME`, not both in
  `folder_names.py`: `backup.py` must stay standard-library only, and
  the test that checks it counts even a relative import as something
  else, so it can't import `folder_names`; bootstrap got a `_db_file()`
  helper for its one in-function import. (2) `ReconcileStartForm` stays
  hand-styled: its date box has no `form-control` class today, and the
  mixin would add one, which changes how the page looks. Not here: the
  category totals in `reporting.py` are S96 (4.4, with S14).*
- [x] **3.5** S20: the small habits and rule slips. *Done 25/11/2026,
  with S125, S126 and S129. Reminder Skip is `@require_POST` like every
  other action, so a GET now answers 405 (the test that expected a
  redirect says 405); the category guard reads the category once; the
  admin's Transactions, Reminders and Reconciliations lists read each
  row's payee and category with the page (`list_select_related`); every
  sum goes through `to_cent()`: `Account.balance`,
  `reconciled_balance()`, the Transactions total and each payee total,
  which is also S127; the reminder pre-fill of `transaction_form_view` is
  `initial_from_reminder()` and "the memo used last time" is
  `Payee.remembered_memo()` (the other initial-value block waits for 3.7);
  an unknown `?range=` on Transactions is "This year". Claude's call: the
  payee totals went in here because S20 names them, which closes S127 in
  the same step. `reconcile()`'s gap is left on `.quantize(CENT)`: it
  subtracts figures that already have two decimals, so nothing is
  rounded.*
- [x] **3.6** S42: every function view builds `context` first and ends
  with `return render(request, "<template>", context)`; calculations go
  in named variables above it; one helper for reconcile's start page.
  Last in the phase, so it touches the views in their final places.
  *Done 27/11/2026. All 32 `render()` calls in `views/` now pass a
  variable called `context`, and a test
  (`FunctionViewsBuildTheirContextFirstTests`) reads the views' syntax
  trees and fails for any other third argument, so the rule can't drift.
  Calculations are named above the context: `lockout_minutes` in
  `forgot_pin`, `backup_files` and `recent_backups` in the Settings
  page, the payee list's `categories`, a payee's `history`, and the two
  `cleaned_data` values reconcile passes on. Claude's calls: (1)
  `account_reconcile`'s second step is its own function,
  `_reconcile_finish()`, so the view reads as "which step is this" and
  each step has one job; the first step's context is
  `_reconcile_start_context()`, as planned. (2) The welcome wizard's
  four steps each repeated `step_number` and `step_total`, so
  `_step_context(step, **values)` adds them. (3) `transaction_form_view`
  rendered the same five-key dictionary twice (the inactive-account
  question adds a sixth), so `_transaction_form_context()` builds it and
  the question adds its key with a plain assignment. (4)
  `recovery_code_view`'s "show it once" half is
  `_take_new_recovery_code()`: read from the cache, deleted, and the
  token popped from the session; the view still answers both the POST and
  the page it redirects to, because they share one address. Left as
  they were, from 3.17's list: the "invalid form, then if locked, log
  out" two-liner in three views (a helper would be longer than the lines
  it replaces), and the `views/pin.py` idea (a file for one function).
  Nothing changes on screen and no existing test changed.*
- [x] **3.7** S45, in the same pass: a blank line between a function's
  steps in the dense stretches (not inside one `if`/`elif` decision);
  `transaction_form_view`'s two initial-value blocks become helpers.
  `reporting.py` and `reports_view` wait for S14 (Phase 4).
  *Done 27/11/2026. The rule (a blank line between a function's steps,
  none inside one `if`/`elif` decision) went into 27 files: the views,
  `models.py`, `audit/signals.py`, `backup.py`, the services, two forms
  and the small modules. Measured again with the same idea (15 or more
  lines, 8 or more statements, no blank line; the 13/11 count of 47 was
  made another way and this one also counts helpers): 98 stretches in 36
  files before, 48 in 19 after. What is left is `reporting.py` and
  `views/reports.py` (S14, Phase 4), `scripts/` (developer tools and the
  launch script), and about twenty stretches that are one job each:
  lookup and decision chains (`as_id()`, `_period_end()`, `_csv_cell()`,
  `import_file()`'s file type), the small parsers (five helpers in
  `ofx.py`, `_read_xlsx()`, `_read_rows()`), loops with one body
  (`log_save()`'s and `log_m2m()`'s) and text built line by line
  (`_import_summary()`); a blank line inside those would only cut a rule
  or a loop in two. The second initial-value block of
  `transaction_form_view` is `initial_for_new_transaction(query)`, which
  takes the address's parameters so a test can pass a plain dict (four
  tests). Claude's call: a reminder's Enter, `_enter_reminder()`, left
  the view too, since the part D review had flagged the function's size:
  from 99 lines to 65. S131 (the part B review's `filtered_transactions()`
  split) went in here, see its entry.*
- [x] **3.8** S47: `content.py` becomes `tips.py` (six imports, a test
  docstring, CLAUDE.md, README). Best done with 3.2's moves. *Done
  25/11/2026.*
- [x] **3.9** S48: `forms.py` and `auth_forms.py` become a `forms/`
  package split by area, like `views/`, with no re-exports; the 21
  import lines follow. After 3.2. *Done 25/11/2026: `_base`, `accounts`,
  `categories`, `payees`, `transactions`, `reminders`, `imports`, `filters`,
  `settings` and `auth`, cut out of the old files byte for byte by a script,
  and the HTML of 27 form renders (bound and unbound) is identical before
  and after. Claude's calls: `PlausibleDateField` and
  `SafeModelMultipleChoiceField` sit in `_base.py` with the two pieces S48
  named, and `_use_regional_dates` lost its underscore because other
  modules import it; `ProfileColumnsOnlyMixin` went with the settings
  forms; the reminder form imports `CategoryParentSelect` from
  `forms/categories.py`, as S48 put it there. `CheckRatesForm` no longer
  exists. One test changed beyond its imports: the guard that every plain
  form's date box carries the limits now walks every module of the package.*
- [x] **3.10** S63: `bootstrap.py`'s in-function imports get their
  comment, and the guard test checks `scripts/` and nested imports. (The
  comments were written on 16/11/2026 with S110, which added a third import
  and one `_make_project_importable()` for the repeated `sys.path` line;
  the guard test is still to do.) *Done 26/11/2026. The test now walks
  `finance`, `audit`, `stashy`, `scripts` and `manage.py`, and finds an
  import in an `if`, `try`, `with` or inner function (a helper with its own
  test). It found two bare imports in `bootstrap.py` (`waitress` and
  `stashy.wsgi`, both waiting for the installed requirements and `.env`)
  and Django's own import in `manage.py`; all three have their reason now.*
- [x] **3.11** S64: the small slips (one regional-settings helper, the
  savings rate's rounding, `messages` shadowed, `apply_to_series()`
  inside `system_action()`, `Stashy.bat`'s Python version checked).
  *Done 26/11/2026. `regional.profile_defaults_from_computer()` is the one
  place the four detected settings become Profile columns (a new stash and
  a Profile made on first login both call it); `savings_rate()` rounds half
  up, so 12.25 is 12.3 and -12.25 is -12.3 (it gave 12.2); the loop
  variable in `transaction_quick_edit` is `problems`; `apply_to_series()`
  saves the head and the occurrences inside one `system_action()`, so the
  audit log labels them alike. `Stashy.bat` is deliberate: plan 07 put
  `py -3.15` first on purpose (the installer page offers the newest Python
  and the list needs it to find that one), and Stashy itself runs on 3.14
  and 3.12 or newer, so nothing changed.*
- [x] **3.12** S65: the import remembers each payee's history; the
  dashboard and Reminders filter resolved occurrences in the database.
  *Done 26/11/2026. Claude's call on the first half: not a per-import
  cache. A cached answer would miss a row of the same file that is newer
  than what was stored, so `Payee.latest_category()` reads the payee's
  newest transaction only (one row, not the whole history) and the answer
  is exactly `category_history()[0]`'s. A test makes the file's own newer
  row count and fails if `category_history()` is called. The second half:
  `ReminderQuerySet.not_done()` is the database's version of `status()`'s
  "paid or skipped" rule (skipped, or one-time with a linked transaction;
  a recurring head with a stale link is not paid), used by the dashboard
  and the Reminders list; a test holds the two rules together.*
- [x] **3.13** S66: `payee_list`'s maths into `payee_summaries()`. With
  3.2. *Done 25/11/2026, in `models.py` after `Payee`. It builds "Parent >
  Child" through `Category.full_name`, which costs one query: the
  category rows are read once by id, so the page makes the same number
  of queries for 1 payee or 600 (a test counts them).*
- [x] **3.14** S49: section banners in `models.py` (Names, Profile,
  Accounts, Categories, Payees, Transactions, Imports, Reminders, Exchange
  rates, Reconciliations). Last, once nothing else moves code in or out.
  *Done 27/11/2026. Ten banners in the style `views/exports.py` uses (a
  `# ----` line, the name, a `# ----` line, 72 columns), and nothing
  moved. Claude's call: `AMOUNT_NOT_NEGATIVE` and `_reminder_transaction()`,
  which sit between `ImportBatch` and `ReminderQuerySet`, are in the
  Reminders section, because only `Reminder` uses them.*
- [x] **3.15** S71: OFX files read without ofxparse's deprecated calls
  (another reader, or a copy kept inside Stashy: your choice). The OFX
  import tests pass unchanged. It doesn't touch `models.py`, so 3.14
  doesn't have to wait for it. *Done 26/11/2026, on your choice of "an own
  reader, with the time-zone shift kept". `finance/services/ofx.py`
  (`read_transactions()`, standard library only, a test checks) reads the
  bank and card transactions of a version 1 (SGML) or version 2 (XML)
  file: date, amount, payee name, memo. Claude's calls: (1) a date with an
  offset (`[-5:EST]`) is moved to UTC and the day is the one it lands on,
  exactly what ofxparse did, because the importer's duplicate check
  compares dates, so a file imported before must give the same dates to be
  recognised again (a test imports a file twice); the odd side of that rule
  is written in the tests: midnight in Sofia (`[+2:EET]`) is the day
  before, noon in New Zealand too. Moving to the stash's own zone instead
  would be a one-line change, but it would change the dates of files
  already imported. (2) The amount reads exactly as ofxparse's did
  (`1.234,56`, `12,50`, `1 025,53`, `null` is zero). (3) More lenient than
  before: an empty payee name is a blank payee, and a file with no encoding
  header is read as UTF-8, else Windows-1252 (a UTF-8 XML file with
  Cyrillic names was refused before; a charset that is no code page, such
  as `NONE`, is read as if none was named). (4) Investment statements are
  refused, as a trade has no place in Stashy. (5) Hardened after a security
  review: a date or amount over 100 characters is refused before a pattern
  runs over it, the transactions are cut out in one pass however many tags
  are left open, and a CDATA-wrapped name is read. Proved by comparing 170 generated
  files with ofxparse before it was removed: every file it could read gave
  the same rows, and the 13 differences were all files it refused.
  `ofxparse`, `beautifulsoup4`, `soupsieve`, `typing_extensions`, `lxml` and
  `six` left `requirements.txt` (nothing else needed them), and S121's
  "ofxparse is quadratic on one long line" is gone with it.*
- [x] **3.16** S82: one `security.set_pin()` for the three places that
  save a PIN. *Done 26/11/2026. Change PIN, the reset with the recovery
  code and `reset_pin` all call it. Claude's call: it also checks the PIN
  rule and raises `StashError`, so a caller that skipped the form's check
  can't store a bad PIN, and a test fails if any app code other than
  `security.py` calls `set_password()`.*
- [x] **3.17** S89: the PIN pages' small duplication, and one "stays on this
  site" check outside `views/`. *Done 26/11/2026, in part.
  `security.lockout_minutes_remaining()` replaced the two copies of the
  round-up; `finance/same_site.py` holds `stays_on_this_site()`, which
  `safe_next()` and the stash middleware both call (a test fails if any
  other module asks Django's `url_has_allowed_host_and_scheme`). Left for
  3.6, where the views are rebuilt anyway: the "invalid form, then if
  locked, log out" two-liner in three views (a helper would be longer than
  the lines it replaces), `recovery_code_view`'s two jobs, and the
  `views/pin.py` idea.*
- [x] **3.18** S88's small edges: `restore_stash()` refuses to run inside
  a transaction (it would wait forever for the lock), today's recovery
  code goes into a copy of the backup before it replaces the live file, and
  one lock keeps two restores at the same moment apart. *Done 26/11/2026
  for two of the three: a call inside a transaction on the stash raises a
  `RuntimeError` (a mistake in the code, not in what someone typed), and a
  module-level lock keeps two restores apart: a second one at the same
  moment is refused with "A restore is already running" instead of waiting
  on a server thread (a test checks the lock is held while the file is
  copied and always let go). The middle one is not
  built, Claude's call, and filed as S136: closing it means preparing the
  whole restored database (copy, migrate, put today's login back) as a
  separate file and swapping it in, because a backup from before an
  update has no columns to write the recovery code into until it is
  migrated.*
- [x] **3.19** S101: `regenerate_occurrences()`'s smaller things (two
  occurrences on one date, a set for the wanted dates, not loading every
  old Paid row, atomic outside a request). *Done 26/11/2026. It reads the
  open previews and only the dates from the first wanted one on, so old
  Paid rows are never loaded and a Paid row can't hide an open one on the
  same date; the wanted dates are a set; the drops and additions are one
  `atomic(using=self._state.db)` (the instance's own stash, so no router
  is needed in a model). Three tests, each failing on the old code. S123
  stays as it was.*
- [x] **3.20** S109: the Python-side name sorts use `name_key`, like the
  database (your call for the accounts). *Done 26/11/2026 for the sorts:
  `category_name_order()` (a subcategory right after its parent, both by
  `name_key`) is used by `grouped_categories()` and the two sorts in
  `views/categories.py`; the Payees page sorts by `name_key`; the account
  sorts and the picker's owner names do too. A test uses "Straße", which
  folds to "strasse" and so sorts before "Strasse2", where `.lower()` put
  it after. **Still your call:** accounts have no `name_key` column, so
  `Account.Meta.ordering` and the Account column still sort by spelling
  ("lidl" after "Zara"); giving them one is a migration, like S4's.*
- [x] **3.21** S116: one "can this be a database id?" function in the
  project package, called by `_as_id()`, `SafeModelMultipleChoiceField` and
  `key_fits()`; the existing tests of the three pass unchanged. With it
  S124: `max_digits=12, decimal_places=2` is written in about eight
  places, and `MAX_AMOUNT` is a ninth copy of the same fact; constants in
  `limits.py` that the columns and `MAX_AMOUNT` both read. *Done
  26/11/2026. `stashy/key_range.py` (`key_range()`, `fits_the_database()`)
  is read by `as_id()`, the multi-choice field and `key_fits()`; the
  tests of the three pass unchanged. `limits.py` has `AMOUNT_MAX_DIGITS`
  and `AMOUNT_DECIMAL_PLACES` (`MAX_AMOUNT` is worked out from them) and,
  the same way, `RATE_MAX_DIGITS` and `RATE_DECIMAL_PLACES` for the
  exchange rate; every column and form box reads them. Two tests fail on a
  second copy: no `integer_field_range` outside `key_range.py`, no
  `max_digits=<digit>` in app code. No migration.*
- [x] **3.22** S133: ruff looks inside `finance/stashes/`: the pattern
  becomes `"/stashes"` (the data folder at the top only), and the seven
  errors that were hidden there are fixed. *Done 26/11/2026: two import
  blocks sorted, `registry.py`'s long messages split at a space, and a
  test reads `pyproject.toml` and fails if a bare name in `extend-exclude`
  hides a folder of code. The pattern is `"./stashes"`, not the plan's
  `"/stashes"`: on Windows the leading slash matched nothing (the data folder
  was skipped only because `.gitignore` also lists it), which the code reviewer
  found by probing a folder with no `.gitignore`; `./stashes` skips the top-level
  folder and reads `finance/stashes/`. `scripts/dev`'s tools skip only the
  top-level `stashes`, so they already read this folder.*
- [x] **3.23** S134: the admin Transactions list's Category filter reads
  each subcategory's parent in one query, not one per subcategory. *Done
  26/11/2026: `CategoryFilter`, a `RelatedFieldListFilter` whose choices
  are read with `select_related("parent")`. The query-count test fails on
  the old filter (12 queries against 16) and passes on the new one.*

**Done when:** the suite is green with no test edited except for moved
imports, and every page renders the same as before. *Met 27/11/2026: 1,451
tests, none of the older ones edited, and no template, static file or URL
changed. Part E's changes to the views are structure only; the pages were not
compared render by render, since no part of Phase 3 changes what a page
contains.*

## Phase 4 — One builder per report  (S14, S94, S96, S141, and S140's reports part)

- [x] **4.1** One builder per report, shared by the page and the export
  registry. *Done 27/11/2026: the new `finance/report_tables.py` has
  `ReportInputs` (the filters, the rates and the profile, with the sums two
  reports share, each worked out once per page load) and one table builder
  per report, `spending_table()` to `watched_expenses_table()`. The page
  and every entry of `REPORT_EXPORTS` call the same eight functions.*
- [x] **4.2** `reports_view` becomes a short loop. *Done 27/11/2026:
  `views/reports.py` has one small card function per report, which shapes
  that report's chart data and returns the context keys its card reads;
  `reports_view` takes the page's own keys from `_page_keys()` and loops
  over `REPORT_CARDS`. No template changed, so every key keeps its name.*
- [x] **4.3** S94: the export's footer row carries the page's label ("Net"
  on the Income & expense vs average card), through `ReportExport`. *Done
  27/11/2026: `ReportExport.total_label`, "Total" unless an export says
  otherwise; the three layouts take it. A test ties the file's closing row
  to the word the page prints.*
- [x] **4.4** S96: one helper for "add the converted, signed amounts per
  category" and one for `child_ids_by_parent`, in place of the copies in
  `reporting.py`. *Done 27/11/2026: `_totals_by_category()` (one column, or
  one per period) replaces the five copies and the two per-period ones in
  `category_report_rows()` and `watched_expenses_series()`;
  `_child_ids_by_parent()` replaces the two copies; `_column_finder()` says
  which period column a date falls in.*
- [x] **4.5** S141 (added): `CUSTOM_RANGE_KEY` beside the other range keys,
  used by `filters.py` and the form, and a test that fails for a second
  `"custom"` in app code. *Done 27/11/2026.*
- [x] **4.6** S45 for `reporting.py` and the cards (left for this phase by
  Phase 3's part E). *Done 27/11/2026: a blank line between the steps of
  eleven functions. Measured with the same recipe as part E: 37 stretches
  in 17 files, against 48 in 19 after part E (25 in 13 files of app code,
  12 in 4 of `scripts/`). `reporting.py` has 6 left, all one decision
  (`resolve_range()`, `vs_average_periods()`, `period_bucket()`) or one
  loop building one table; `views/reports.py` and `report_tables.py` have
  none.*

**Done when:** a test renders Reports and every export on a varied data
set, before and after, and compares them; the only difference is S3's
rows, which Phase 1 already added. *Met 27/11/2026, with S94's label as the
one expected difference. A throwaway test (deleted afterwards) built a
varied data set (four accounts in three currencies, one with no rate,
subcategories, refunds, transfers, uncategorized rows, 36 months) and
recorded the Reports page (HTML and every context value) and all eight
exports, CSV and Excel, for 21 filter combinations, with Watched expenses
chosen and not. After the work the page's HTML and context were identical
and so were seven of the eight exports; the eighth differed only in its
closing row's name, "Net" for "Total", in 80 files. The page makes one
query more (the names lookup of the Watched expenses totals) when
categories are watched; the exports make the same number. 1,525 tests
(74 new), and of the older ones only two were edited: they skipped the
footer by its old name, "Total", and now skip it by position.*

## Phase 5 — Templates and JavaScript  (S28, S19, S18's JavaScript part, S26, S27, S29, S30, S35–S37, S67, S84, S100; S9 last, if Q2 is yes)

Built in four parts (Claude's call, 19/12/2026: 12 items is too many for
one review, and Phases 1 to 3 went the same way), each one a commit, in
this order because each part builds on the one before:
- **A, the folders and the shared frame:** 5.0, 5.1 (S28, S19's frame).
  First, because every later item lands in its final folder and the
  frame's blocks, and nothing else can change the seven pages' markup
  while they are being merged into one.
- **B, JavaScript out of the HTML:** 5.2, 5.3, 5.4, 5.9 (S19's form and
  auto-submit parts, S18's JavaScript part, S67, S100). Every script
  that sits inside a template moves to a static file, which is also what
  5.10 needs.
- **C, what you see and hear:** 5.5, 5.6, 5.7, 5.8, 5.11 (S26, S27, S135,
  S29, S35, S30, S36, S37, S84): the reconcile layout, labels and screen
  reader names, the error pages' tag, small slips, the shared form field.
- **D, the Content-Security-Policy header:** 5.10 (S9), only if Q2 is
  yes. Last, because it needs every inline script gone and you to click
  through each page once.

- [x] **5.0** S28 first: the templates move into folders per area, so
  S19's new files land straight in their folders. *Done 19/12/2026: 31
  pages moved into `accounts/`, `categories/`, `dashboard/`, `imports/`,
  `payees/`, `reminders/`, `reports/` (with its three report-only pieces
  from `includes/`), `settings/` (the settings page, Change PIN, the
  recovery code and the restore confirmation: their views are in
  `views/settings.py`), `transactions/` and `welcome/` (with
  `welcome_base.html`), all under `finance/templates/finance/` and each
  keeping its full name. `error_page.html` became `error_base.html`
  beside `404.html` and `500.html`. `includes/` keeps the nine pieces
  several areas use (`missing_rates_hint.html` serves Accounts and the
  dashboard, `category_checkbox_filter.html` Transactions, Settings and
  the wizard). `generic_form.html` and `generic_confirm_delete.html` stay
  at the top until item 5.2 renames them. 66 quoted names in 24 files
  (templates, views, tests) were rewritten by a script that works on
  bytes, so every file kept its own line endings. A test lists what may
  sit at the top of `finance/`, and two more fail for a template name no
  file has (an include in a branch no test reaches would hide one).*
- [x] **5.1** One shared frame, `mascot_base.html`, for the seven picker,
  PIN, welcome and error pages, with the light/dark switch on all seven.
  *Done 19/12/2026: `finance/mascot_base.html` holds the head, the squirrel,
  the card with the wordmark and the switch, and `stashy.js`; a page fills
  `card` (and `title`). The five picker and PIN pages extend it directly;
  `welcome/welcome_base.html` and `error_base.html` are thin layouts over
  it (the step counter and the date and number scripts; the "Back to
  Stashy" button). The "Stash smarter." line is a block that login, the
  picker and Create a stash fill with `includes/mascot_tagline.html`, so
  the text is written once and the other pages show nothing (Claude's call:
  an empty block by default, not the line by default, so a new page gets a
  clean frame). The four welcome steps name their tab with `title` now (it
  was `welcome_title`). The frame uses nothing from the context, since the
  500 page gets none. New on screen: the light/dark switch on Forgot PIN,
  the recovery code page, the 404 and the 500 page, and `stashy.js` loading
  on the two error pages; everything else renders as before. Tests: the
  frame's parts on all seven kinds of page, the tagline on three, the
  welcome step's scripts in order, the wider card, and a test that fails for
  a second copy of the frame.*
- [x] **5.2** `forms.js` and `data-` attributes instead of the scripts in
  `generic_form.html`; a real Cancel link. *Done 19/12/2026: the page is
  now `form_page.html` (and `generic_confirm_delete.html` is
  `delete_page.html`), renamed first on its own and checked against the
  rendered HTML of 76 pages before anything else changed. The five
  scripts became one `forms.js` with four behaviours, each asked for by a
  `data-` attribute that the form class sets on its own field, so the
  template has no flags any more: `data-options-follow` (the Category
  form's Parent list follows Type), `data-disables` (No end date),
  `data-hide-rows` with `data-hide-rows-when` (a one-time reminder hides
  four rows) and `data-unit-follows` with `data-unit-words` (the interval's
  "week(s)"). A second field is named by its form field name, found in the
  same form. The reminders' banner moved into `reminders/reminder_form.html`,
  which extends `form_page.html` and fills its new `form_top` block, as S19
  asked. The unit words used to travel in a `json_script` block; they are
  now a JSON attribute on the interval box, so the page has no script data
  at all. Cancel is a real link on all four pages S9 named, and on the
  nine add, edit and delete pages of accounts, categories and payees:
  class views get `{{ cancel_url }}` from the new `CancelLinkMixin` (their
  success address), the reminder and transaction views build it
  themselves. It is the list, or the page the person came from when a safe
  `?next=` says so (Claude's call: it used to be the browser's Back, which
  after a refused save only went back one more step of the same form).*
- [x] **5.3** `data-auto-submit` instead of `onchange=`; the remaining
  inline scripts into static files. *Done 19/12/2026: `data-auto-submit`
  (Transactions' three filters, Payees', Reminders') and two more small
  attributes, `data-confirm="Question?"` (the recovery-code page's
  "continue?") and `data-select-all="name"` (Category usage's header box),
  are three delegated listeners in `stashy.js`, so they also work for rows
  a script adds later. The Add transaction page's own call became
  `data-payee-autofill` plus the two addresses and the two suggestion
  boxes as `data-` attributes; `payee-autofill.js` starts itself from
  them and the boxes' ids are gone. The theme script in the `<head>` is
  `theme-init.js` (a plain script in the head, so the page still never
  flashes the wrong theme and the 500 page, which has no context, still
  works). No template has an inline `<script>`, an `on…=` attribute or a
  `javascript:` link, and `TemplateScriptTests` fails for one, which is
  what 5.10 needs. `json_script` blocks stay: they are data, not code.*
- [x] **5.4** One shared money formatter in a small `format.js`; Chart.js
  loads only on pages with charts. *Done 19/12/2026: `format.js`
  (`stashyNumber()`, `stashyMoney()`) loads on every app page before
  `stashy.js`; the dashboard's and the reconcile page's copies of the
  formatter are one line each. Chart.js and `charts.js` (colours only now,
  plus the new `stashyAlpha()`) load through `includes/chart_scripts.html`
  on the dashboard and Reports only, so the other 40-odd pages no longer
  download about 200 KB they never use.*
- [x] **5.5** S26 and S27: the two reconcile steps' layout (Mark all on
  the left, the buttons on the right; labels on the left, values lined up
  on the right). With S135: the first step's date box gets the same
  `form-control` class as the amount box, or says why not. *Done
  21/12/2026: step two's Finish reconciling and Cancel moved up to Mark
  all's line; step one is three rows (`.reconcile-row`), the values in
  an 11rem column on the right, the hint under its label and now "As
  shown on your bank or card statement." S135: the date box gets the
  class, so `ReconcileStartForm` uses `BootstrapFormMixin` like every
  other form (no form styles itself by hand any more).*
- [x] **5.6** S29 and S35: labels linked to their boxes, names for the
  controls a screen reader can't name, page headings, charts described,
  and `.usage-empty` readable (G's note). *Added 19/12/2026 from part A's
  front-end check (both older than part A): the PIN box on the Log in page
  has no label and no `aria-label` (`_pin_widget()` in `forms/auth.py`
  could add `"aria-label": "PIN"`), and the "Categories" label on the
  wizard's Watched expenses step has no `for`, so its dropdown button
  isn't named by it.* *Also S147 (Reports' six filter labels have no
  `for=`), from part B's front-end check.* *Done 21/12/2026: every label
  is linked, every control and icon button has a name, the report arrows
  are real buttons with `aria-expanded`, page titles are `<h1>`, the
  eight report charts and the donut are `role="img"` with a
  description, Edit mode's Rec. tick says "Reconciled", the wizard's and
  Settings' Categories label opens its dropdown, and `.usage-empty` is
  the muted grey. A new test in `test_pages.py` fails a page for a
  control with no name or a `for=`/`aria-*` that points at nothing.*
- [x] **5.7** S30: the error pages' tag (gold 404, red 500). *Done
  21/12/2026. The dashboard's Overdue and Today badges use the same two
  classes now (`.pill-danger`, `.pill-gold`).*
- [x] **5.8** S36 and S37: the small on-screen slips and the template
  leftovers. *With S145 and S146 (Edit mode's payee-name fetch, and two
  small leftovers in the scripts and templates), from part B's checks.*
  *Done 21/12/2026: the Accounts warning already named each currency
  once (S31's filter); the rest are fixed, including counts with the
  stash's thousands separator and a `theme-color` that follows the
  light/dark switch. Edit mode's payee list uses the same
  `stashyGetJson()` as the Add page and asks again after a failure.*
- [x] **5.9** S67 and S100: the JavaScript and CSS tidy-ups, and Edit
  mode's "Could not save" message, which blames the connection for every
  failure. *Done 19/12/2026, all of S67: `payee-autofill.js` handles a
  failed, error or non-JSON reply (no suggestions, no error) and drops an
  answer that is older than the last keystroke or lookup (a counter);
  `stashyNumber()` no longer swaps the no-break space for a plain one
  (Claude's call: that swap was only there for canvas text, which never
  wraps, and `regional` promises HTML amounts never wrap; the default is
  the same no-break space the server writes); `dashboard.js` lost the
  Uncategorized branch (`_reportable()` needs a category, so an id of
  `null` never arrives); the sidebar's whites and the two Difference
  tints are tokens (`--stashy-on-forest*`, `--stashy-diff-good/-bad`,
  written in both themes; nothing changes on screen except the login
  art's subtitle, 78% white before and 74% now, to share the sidebar's
  muted token), and a test fails for a colour written in any rule;
  `reports.js` calls `stashyAlpha(color, 0.13)` instead of appending
  `22` to a hex colour, and a test checks the token is a six-digit hex in
  both themes. S100: Edit mode says what happened: signed out or a page
  that moved ("the page is out of date, or you were signed out. Reload
  it"), a server error ("Stashy ran into a problem. Try again in a
  moment"), any other answer by its number, and "check your connection"
  only when the request never got a reply. The Node checks that proved
  this part were kept as a developer tool, `scripts/dev/js_checks/`
  (your choice, 19/12/2026).*
- [x] **5.11** S84: one `includes/form_field.html`, whose error box has
  the id the box's `aria-describedby` names. Before 5.10. *Done
  21/12/2026, with `field_help.html` and `field_errors.html` for the
  hand-laid fields. The transfer page now shows its "No other active
  account" message, which the form set and no template printed. The
  number box's help text and the transfer amount's, never shown, were
  cleared, so those pages look as before.*
- [x] **5.10** S9 (only if Q2 is yes), last: the Content-Security-Policy
  header, then you check each page once with the console open. (It was
  5.5 until 13/11/2026; it stays last because it needs every inline script
  gone first.) *Done 24/12/2026. On 21/12/2026 every page began to send
  it in report-only mode (`SECURE_CSP_REPORT_ONLY` in
  `settings/base.py`), after your answer (b). Two checks found nothing
  it would have blocked: on 21/12/2026 a script read the rendered HTML of
  112 pages (the app, the admin's lists, forms, popups and delete pages,
  the welcome steps, the error pages, the picker and the logins), and on
  24/12/2026 `/visual-check` opened every page in both themes with the
  console open.
  So the setting is now `SECURE_CSP`, which blocks, and
  `test_the_policy_blocks_and_is_not_a_trial_any_more` replaced
  `test_nothing_is_blocked_yet`. No browser has seen the welcome wizard,
  Reconcile's second step, the pages shown after a save, the dashboard
  donut or the download files; they use the same templates and scripts as
  the pages that were checked. The same visual check's other finds are
  plan 04's R40 to R43.*

**Done when:** the suite is green, `collectstatic` runs clean into a
scratch folder, the rendered HTML of every changed page is read, and you've
clicked through the changed pages. This phase can't be checked visually
here.

## Phase 6 — Last: migrations in git  (moved from plan 02, item 3.6)

**This phase always stays the last one in this plan.** Any phase added
later goes before it. Moved here on 10/10/2026 (your call), when plan 02's
item 3.6 was closed as saved for later.

- [ ] **6.1** Decide with you whether migrations go into git. Today they're
  kept out (`**/migrations/*.py` in `.gitignore`, your choice on
  01/10/2026), so git holds only `finance/migrations/0001_initial.py`. A
  fresh copy from GitHub therefore gets models that no committed migration
  builds. The options:
  - **(a) Commit them all, as they are.**
  - **(b) Keep them local,** and accept that the repository alone can't
    set up a new copy.

  Either way, `test_backup.py` migrates to `finance` 0016/0017, so a
  fresh copy without those migrations fails that test (G's note).
  - **(c) Start fresh with one new `0001_initial` per app.** Then every
    older backup loses its automatic upgrade path (plan 06's Q6).

  Plan 06 (the .exe) needs the program to carry exactly the migrations
  each stash has already run, so the answer matters there too.
- [ ] **6.2** Your own step from the same item: `git rm -r --cached
  staticfiles .idea`. Both folders are ignored, but some of their files
  are still tracked. Claude doesn't run git; you do.

**Done when:** 6.1 is decided and carried out, and 6.2 is done.

---

## Noticed, not planned

- Reports computes all eight reports on every visit. That's fine at
  today's size, and S14 makes "only what's on screen" easy later.
- When an import creates a category the file names, it guesses income or
  expense from the amount's sign. That's a reasonable first guess for a
  category Stashy didn't know. The rule that the type decides is about
  reports, not about this.
- Owner names are compared with `casefold()` since 14/11/2026, through
  `name_key()`, like payees and categories.
- From part A's security review (14/11/2026), design choices, not bugs:
  - A login "until the browser closes" is only a request to the browser.
    With signed-cookie sessions the server still accepts a copied cookie
    for `SESSION_COOKIE_AGE`, two weeks by default, and a browser set to
    "continue where you left off" keeps it. Setting `SESSION_COOKIE_AGE`
    to, say, 12 hours limits the time since login; adding
    `SESSION_SAVE_EVERY_REQUEST = True` makes it an idle timeout (Q4's
    option b). You said Q4 may change later; this is where.
  - The lockout never grows: 5 tries per 5 minutes is about 1,440 guesses
    a day, so all 10,000 PINs fall in about a week. Only programs on this
    computer can try, since Stashy listens on 127.0.0.1 only. Longer
    lockouts after repeated lockouts would change that.
  - `pip-audit` isn't installed. Adding it to `requirements-dev.txt` would
    let you check the pinned libraries for known holes.
  - From part D's security review (15/11/2026), hardening, not bugs:
    `@sensitive_post_parameters` on the PIN pages (it matters only if DEBUG
    is ever on); `Cache-Control: no-store` on every page with financial data
    (a middleware), so Back after logging out shows nothing; an upload size
    limit and `defusedxml` for imported Excel files; the CSV escape could also
    look past other whitespace and treat a leading line feed as a prefix
    (low confidence that any spreadsheet cares); `CategoryAdmin` lacks
    `list_select_related` (one query per row, about 150).
  - The PIN protects the website, not the files: the stashes and their
    backups aren't encrypted and hold the PIN's hash, which a 4-digit PIN
    can't resist. Keep the `stashes/` folder out of cloud-synced folders.
  - A reset by `manage.py reset_pin` on a stash with no lockout to clear
    leaves no audit row (passwords aren't audited).
- From Phase 2 part A's reviews (16/11/2026), judged too unlikely to plan:
  - The reserved-name check is an exact match, so a hand-made folder like
    `nul.txt`, `con.` (trailing dot or space) or `com¹` isn't caught, though
    Python's `ntpath.isreserved` would. The app only makes `[a-z0-9-]` names,
    Explorer refuses most of these, and on this computer `nul.txt` is an
    ordinary name. If it's ever wanted, `ntpath` is standard library, so the
    check could use it without importing Django; Stashy.bat accepts Python
    3.12, which lacks `isreserved`, so it would need its own rule there.
  - A hand-made folder with a reserved name and a database inside is skipped
    without a word, by the picker and by the launch script, and gets no
    backup. `bootstrap.py` could print one line saying so.
  - `bootstrap.py` hard-codes `ROOT / "stashes"`, while the app reads
    `settings.STASHES_DIR`. Plan 06 moves the data folder, and defines it in
    one place then.
- From Phase 2 part C's reviews (17/11/2026), small and left alone:
  - `.gitignore` has no `build/`, `dist/` or `*.spec`, because Stashy makes
    none yet. Plan 06's PyInstaller step should add them, since its output
    could hold a bundled copy of `.env` or a database.
  - The dashboard's "Next {{ reminder_lookahead_days }} days" would read
    "Next 1 days" if `Reminder.DUE_SOON_DAYS` ever became 1 (a `pluralize`
    fixes it). The reminder tip in `content.py` is built when the module is
    imported, so a test can't patch the constant to check it.
  - The rewrap leaves about 24 comments whose last line is one word, and
    some docstrings with the closing `"""` on its own line. Both are legal
    and consistent enough; rewording would be polish only.
  - The history check the security review asked for (whether a database, a
    spreadsheet, a `.env` or `CLAUDE.local.md` was ever committed to the
    public repository) can only be run with git, so it is yours to do:
    `git log --all --name-only --pretty=format: | Sort-Object -Unique`, and
    `git log --all -S"<the real stash's name>" --oneline`.
- From Phase 2 part D's reviews (19/11/2026), judged not worth planning:
  - Django's own security log records every refused lookup (the regex and
    range ones too) at ERROR level with a traceback and the name as typed.
    Repeating one would fill the 2 MB rotating log and push older real
    errors out. That is Django's normal answer to any lookup an admin
    doesn't allow; turning that logger down to one line is the choice if
    it ever matters.
  - `get_changelist_instance()` turns every `ValueError` into the redirect
    and one warning line with no traceback (S112's design), so a real bug
    of that kind in an admin's own `get_queryset()` would be hidden the
    same way. The line names the exception's type, which is the clue.
  - The mixin is written for `ModelAdmin`: an inline admin (none today)
    would need its own copy of the dropdown and lookup guards, and
    `key_fits()` doesn't follow a key that is itself a relation (no model
    has one). Both are said in the mixin's docstrings.
- From Phase 2 part E's reviews (19/11/2026), left alone:
  - SQLite doesn't enforce `max_digits`, so any way of writing a row that
    skips the validators (a `save()` or `bulk_create()` in code, a backup
    restore) can store a number too big to read back, and the pages that
    read it fail. A `CheckConstraint` on the amount, balance and rate
    columns would turn that into an error at the write. It is left out:
    on SQLite it rebuilds the table, and it makes the migration fail,
    and Stashy not start, if any stored row already breaks it. The
    validators and the code that writes sums (S120) are the answer for
    now.
  - A weekly reminder due on 01/01/1900 passes the date limit and then
    generates the most it ever does, 500 previews (0.23 seconds), on each
    full save. It is capped, and it needs an absurd date.
  - `parse_amount()` checks `is_finite()` after a regular expression that
    has already removed every letter, so `inf` and `nan` never reach it.
    Harmless.
  - A reminder's interval has a minimum in the database (a check
    constraint) and now a maximum only in the validators. Same reason as
    the first point.
