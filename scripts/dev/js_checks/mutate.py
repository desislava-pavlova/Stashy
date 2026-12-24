"""Put old bugs back into a scratch copy of the scripts, one at a time,
and check that run.js notices each one.

Usage (from the project folder, Node.js installed):
    python scripts/dev/js_checks/mutate.py [js dir] [old js dir]

A check that has never failed proves little. Each row of MUTATIONS is
(script, exact text, replacement, name of the check that must fail).
The replacement is made on bytes in a temporary copy, so the real
scripts are never touched and each keeps its own line endings. A row
whose text is no longer in its script is reported as stale: update the
table when a script changes. A row whose last item is None is a harmless
change that must still pass. The exit code is 1 if any row misbehaves.
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
RUN_JS = Path(__file__).with_name("run.js")
DEFAULT_JS_DIR = ROOT / "finance" / "static" / "finance" / "js"

_SAVE_FAILED = "function () { row.title = 'Could not save - check your connection.'; }"

MUTATIONS = [
    (
        "row-mark.js",
        "        if (marked.closest('table').classList.contains('editing')) return;\n",
        "",
        "row mark: the arrows are left alone",
    ),
    (
        "transaction-rows.js",
        "    if (visit && visit.type !== 'navigate') {",
        "    if (false) {",
        "transaction rows: Back and Reload",
    ),
    (
        "reports.js",
        "            order: -1,   // Chart.js draws the lowest order last, on top of the bars\n",
        "",
        "the average dots are drawn on top",
    ),
    (
        "reports.js",
        "        if (height > 220) wrap.style.height = height + 'px';\n",
        "",
        "a report chart with many categories is taller",
    ),
    (
        "reports.js",
        "        if (incomeExpense.net) {\n",
        "        if (false) {\n",
        "the income and expense chart draws the net line",
    ),
    (
        "transaction-quick-edit.js",
        "                payeeNamesLoaded = false;   "
        "// ask again the next time Edit mode is switched on\n",
        "",
        "Edit mode: the payee list is asked for again",
    ),
    (
        "stashy.js",
        "        if (window.stashyThemeColor) window.stashyThemeColor(theme);\n",
        "",
        "the theme-color <meta> follows",
    ),
    (
        "payee-autofill.js",
        "        latestLookup++;\n        hideCombo();",
        "        hideCombo();",
        "payee-autofill ignores an answer that arrives after the name changed",
    ),
    (
        "payee-autofill.js",
        "            if (thisLookup !== latestLookup) return;\n",
        "",
        "payee-autofill: when two lookups overlap",
    ),
    (
        "stashy.js",
        "return response.ok ? response.json() : null; })\n"
        "            .catch(function () { return null; });",
        "return response.json(); });",
        "payee-autofill copes with an error page",
    ),
    (
        "transaction-quick-edit.js",
        "function () { showSaveResult(row, response, null); }",
        _SAVE_FAILED,
        "Edit mode: a page instead of JSON says what happened",
    ),
    (
        "transaction-quick-edit.js",
        f"            {_SAVE_FAILED}\n        );",
        f"            {_SAVE_FAILED}\n        ).catch({_SAVE_FAILED});",
        "Edit mode: a script error while showing a good reply",
    ),
    (
        "forms.js",
        "option.hidden = !!optionType && optionType !== typeField.value;",
        "option.hidden = !!optionType && optionType === typeField.value;",
        "forms.js: a select with data-options-follow",
    ),
    (
        "forms.js",
        "target.disabled = box.checked;",
        "target.disabled = !box.checked;",
        "forms.js: a ticked data-disables box",
    ),
    (
        "forms.js",
        "const hide = select.value === select.dataset.hideRowsWhen;",
        "const hide = select.value !== select.dataset.hideRowsWhen;",
        "forms.js: data-hide-rows",
    ),
    (
        "forms.js",
        "words[source.value] || ''",
        "words[input.value] || ''",
        "forms.js: the interval shows the unit word",
    ),
    (
        "stashy.js",
        "if (control && control.form) control.form.submit();",
        "if (control) control.form.submit();",
        "data-auto-submit also works for a checkbox",
    ),
    (
        "stashy.js",
        "if (control && !window.confirm(control.dataset.confirm)) event.preventDefault();",
        "if (control) window.confirm(control.dataset.confirm);",
        'data-confirm asks, and a "no" stops the click',
    ),
    (
        "stashy.js",
        "(master.form || document).querySelectorAll",
        "document.querySelectorAll",
        "data-select-all ticks and clears",
    ),
    (
        "charts.js",
        "if (!match) return color;",
        "if (!match) return color + '22';",
        "stashyAlpha turns #rrggbb into rgba",
    ),
    (
        "format.js",
        "|| '\\u00a0'",
        "|| ' '",
        "without marks on <body>",
    ),
    (
        "dashboard.js",
        "category: item.id });",
        "category: item.id === null ? 'none' : item.id });",
        None,
    ),
    (
        "theme-init.js",
        "theme !== 'light' && theme !== 'dark'",
        "theme !== 'light'",
        "theme-init.js sets the saved or the system theme",
    ),
]


def run_checks(js_dir, old_dir):
    """The names of the checks run.js reports as failed, and its exit
    code."""
    command = ["node", str(RUN_JS), str(js_dir)]
    if old_dir:
        command.append(str(old_dir))
    result = subprocess.run(
        command, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False
    )
    failed = [line[5:].strip() for line in result.stdout.splitlines() if line.startswith("FAIL ")]
    return failed, result.returncode


def judge(js_dir, old_dir, mutation):
    """What happened for one row, and whether that is what the table
    expects."""
    name, old, new, expected = mutation
    with tempfile.TemporaryDirectory() as scratch:
        work = Path(scratch) / "js"
        shutil.copytree(js_dir, work)
        path = work / name
        text = path.read_bytes().decode("utf-8")
        # The table has \n line ends; a CRLF script needs CRLF ones.
        newline = "\r\n" if "\r\n" in text else "\n"
        old, new = old.replace("\n", newline), new.replace("\n", newline)
        if text.count(old) != 1:
            return "STALE: its text is not in the script exactly once", False
        path.write_bytes(text.replace(old, new).encode("utf-8"))
        failed, code = run_checks(work, old_dir)
    if expected is None:
        return ("still passes", True) if code == 0 else (f"UNEXPECTED FAILURE {failed}", False)
    if any(expected in title for title in failed):
        return f"caught by {len(failed)} check(s)", True
    return f"NOT CAUGHT (failed: {failed})", False


def main(arguments):
    js_dir = Path(arguments[0]) if arguments else DEFAULT_JS_DIR
    old_dir = Path(arguments[1]) if len(arguments) > 1 else None
    problems = 0
    for mutation in MUTATIONS:
        verdict, as_expected = judge(js_dir, old_dir, mutation)
        problems += not as_expected
        print(f"{mutation[0]:28} {verdict}  <- {mutation[3] or 'a harmless change'}")
    print("\nevery row behaved as expected" if not problems else f"\n{problems} PROBLEM(S)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
