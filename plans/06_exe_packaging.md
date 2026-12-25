# Stashy as a Windows .exe

Plan 06, started 02/10/2026 (numbered 04 until 10/10/2026, then 05 until
23/10/2026). **Status:** idea stage. Nothing here is worked on until you
name it. It's the last of the plans after plan 02: plan 03 makes the code
fit, plan 04 does the updates you want on screen, plan 05 gives the admin
Stashy's look, then this one packages Stashy. Phases 3 and 7
of plan 02 already prepare the ground (see "What plan 02 already does").

## Goal

Stashy runs from a single download on a Windows computer that has no Python
installed. You double-click it and the browser opens. Nothing to install
first, no `.venv`, no `pip`, and no `Stashy.bat`.

Updating Stashy means replacing the program. Your stashes, backups and
settings stay where they are and are upgraded on the first launch, the same
way `Stashy.bat` does it today (back up, then migrate).

## How it would work (first sketch)

- **PyInstaller** (free) packs Python, Django, Waitress, the other
  requirements, Stashy's code, templates, static files and migrations into
  the program. `scripts/bootstrap.py` becomes the program's starting point,
  minus the steps that install things.
- **Static files are collected at build time**, not at each launch. The
  hashed file names from plan 02 item 3.8 are produced once, by the build.
- **Data lives outside the program.** Inside a PyInstaller program the
  code's own folder is temporary, and every update replaces it. So
  `stashes/`, `backups/`, `logs/`, the picker's empty placeholder database
  (`_picker.sqlite3`) and the settings file (today's `.env`) go to
  one stable data folder (see Q1). The program finds that folder in one
  place in the settings. *13/11/2026:* this also tidies the project
  folder, which you asked for; plan 03's S70 has the rest of that check.
- **The first launch** creates the data folder and the settings file (a new
  `SECRET_KEY`, `DEBUG=False`), then opens the stash picker.
- **Every launch** backs up and migrates each stash that needs it, takes the
  quarterly backup when due, and serves with Waitress, all as today.
- **Migrations travel inside the program.** Each stash records by name which
  migrations it has run. The program must carry exactly the files that
  produced those records. Whether they go into git is decided in plan 03's
  last phase, which took over plan 02's item 3.6.

## What plan 02 already does for this

- **3.5 settings package:** one `base.py`, with the folder locations defined
  in one place. Moving them to a data folder later is a small change.
- **3.7 `DEBUG=False` for new installs, and 3.9 error log and error pages:** a
  shipped program must not show debug pages, and its errors must land in a
  log file you can find.
- **3.8 hashed static files.**
- **Phase 7 removes `settings.TESTING`,** so the code paths the program runs
  are the same ones the tests run.

## Things to watch

- **Documents and OneDrive.** On many computers OneDrive syncs Documents.
  Syncing a database while Stashy writes it can damage it, and it copies
  money records to the cloud. The program should ask Windows where
  Documents really is, and warn or choose elsewhere when it is synced.
- **Antivirus and Windows SmartScreen.** Unsigned PyInstaller programs often
  trigger a "Windows protected your PC" warning, and sometimes an antivirus
  false alarm. Code-signing certificates cost money, so they're out (a hard
  rule). The workaround is "More info → Run anyway", which belongs in the
  README.
- **Size.** Expect roughly 40–80 MB, mostly Python and Django.
- **Moving your current data.** The real stash lives in this project's
  `stashes/` folder today. Moving it into the new data folder needs a
  backup, a copy and a check, done once and by hand, not by the program.
- **The 500 page names the log file by hand.** It says the details are in
  `logs\stashy.log` in the Stashy folder, typed into `500.html`, because
  Django gives that page no settings to read. When the logs move to the new
  data folder, that sentence must change too (found 12/11/2026).
- **Tests.** The suite keeps running from source as today. The program
  itself gets a short smoke test after each build: it starts, the picker
  loads, and a test stash opens.

## Decided 24/12/2026 (you)

- The point is that nobody has to install Python.
- A folder holding the program, not one single file (Q2: b), shared as a
  zip (Q3: a plain zip).
- A friendly window instead of the console, if it can be done (Q4). Which
  kind of window is still open.

- The window: a small control window with Open and Quit, Stashy staying
  in the browser. A window of Stashy's own could come later.
- Data: you suggested a folder in Documents, as other programs do. Not
  built yet; see the OneDrive point under "Things to watch".

## The window's look, 25/12/2026 (you)

The trial window looked dated. It was restyled in
`exe_trial/src/window.py`, which the real build should start from:
Stashy's colours, rounded buttons, sharp on a scaled screen, no new
library. It opens light, and a switch in its corner changes to dark and
is remembered.

## The real build, asked 25/12/2026 (you)

The trial works, so the .exe becomes the normal way of running Stashy. It
starts now, ahead of plans 04 and 05.

- The database and backups in one folder, outside the program, movable in
  Settings.
- A script that updates the program by itself, so a new zip can't lead to
  data being deleted by accident.
- A publisher name in Windows' warning, if possible. Only a code-signing
  certificate does that, and they cost money. A name in the file's
  properties is free but doesn't change the warning.

## Built, 25/12/2026

- [x] `installer/`: the program, its build script and its checks.
- [x] Data outside the program; movable per stash in Settings, with the
  OneDrive warning. The database and backups stay together.
- [x] Install or update: one file, in the folder of the previous version
  (else a new one), from a zip beside it or from the GitHub release; and a
  one-line PowerShell command. You asked for both.
- [x] No publisher name (you).
- [ ] Publish a release (you), or the download has nothing to fetch.
- [ ] Try on a computer without Python.
- [ ] Copy the real stash into the installed `Stashy data`, after you've
  tried the program (you agreed).

Changed 25/12/2026 (you): the data is kept in the folder Stashy is installed
into, in `Stashy data` beside the program, not in Documents.

Claude's calls: beside the program folder rather than inside it, so deleting
or replacing the program can't take the data; port 8000, else the next free
one, remembered in `port.txt`; the secret key and log in `%LOCALAPPDATA%\Stashy`.

## Checks for the trial, 25/12/2026 (you)

Two scripts in `exe_trial/checks/`, each saying in its docstring how to
run it: `check_window.py` (the window opens light, the switch, the
buttons) and `check_program.py` (a copy of the built program: first
launch, PIN, wizard, pages and their files, exports, and an update over
existing data). The real build should keep both. Still needing a person:
a computer without Python, SmartScreen and antivirus.

## Data folder, asked 25/12/2026 (you)

- A default folder, in Documents, holds each stash's database and its
  backups.
- Settings can change that folder for a stash.

What it needs when built:

- A small list at a fixed place saying where each moved stash lives,
  because the picker must find a stash before it can open its database.
- Changing the folder moves the data: copy through SQLite's backup API,
  check the copy, then switch. The old files are never deleted unasked.
- A folder that can't be reached (an unplugged drive) is reported. Stashy
  never creates an empty stash in its place.
- A warning when the chosen folder is synced by OneDrive (see "Things to
  watch").

Decided 25/12/2026 (you): the database and its backups always stay
together in one folder, so there is one path to set, and Stashy warns
when OneDrive is syncing it.

## Trial build, 24/12/2026

A throwaway build in `exe_trial/` (gitignored), with its own made-up test
stash. It packs and starts: the folder is 76 MB, the pages and both
transaction exports answered, the window opened and closing it stopped the
program. Not tried: a computer without Python, SmartScreen, antivirus, an
update over existing data, and how it looks.

For the real build: PyInstaller would be a developer requirement; the
launcher must share `scripts/bootstrap.py`'s steps, not repeat them as
the trial does; the port and the data folder need a proper place.

## Open questions (answer when the plan starts, not before)

- **Q1: Where does the data live?**
  - Option a: next to the program, which is easy to find and copy (portable,
    "carry it on a USB stick").
  - Option b: your Windows user folder (`%LOCALAPPDATA%\Stashy`), which is
    the Windows convention and survives deleting the program's folder.
- **Q2: One file or one folder?**
  - Option a: a single `Stashy.exe`. It unpacks itself on every start, so it
    starts more slowly.
  - Option b: a folder holding `Stashy.exe` and its parts. It starts faster
    but is less tidy.
- **Q3: A plain zip, or an installer** (Inno Setup is free) with a Start
  menu entry and an uninstaller?
- **Q4: A console window or a tray icon?** Today a console window stays open
  while Stashy runs, and closing it stops Stashy. A tray icon is tidier but
  needs a small extra library.
- **Q5: Updates:** check for a new version, or only update by hand?
- **Q6: Migrations, keep the history or start fresh?** Open since
  02/10/2026, and it belongs to plan 03's last phase (moved there from plan
  02's item 3.6 on 10/10/2026). Starting fresh (one new
  `0001_initial` per app) would leave every older backup with no automatic
  upgrade path.
