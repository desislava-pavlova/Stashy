"""Importing a bank or finance-app file (CSV, XLSX, OFX or QFX).

Two steps, so the page can ask before anything is written:
`read_file()` reads and checks the whole file, `save_import()` writes
it, and `import_file()` does both. A file Stashy can't read, or one with
a row lacking a date or an account, raises `ImportFileError` and leaves
nothing behind. A row lacking a payee, category or amount is only listed
in `PendingImport.question`.
"""

import csv
import hashlib
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from functools import partial
from pathlib import Path
from zipfile import BadZipFile

from django.db import router, transaction

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from audit.context import system_action

from .. import regional
from ..limits import EARLIEST_YEAR, LATEST_YEAR, MAX_TRANSACTION_NUMBER, is_plausible_date
from ..models import Account, Category, ImportBatch, Payee, Transaction, name_key
from ..money import ZERO, parse_amount
from . import ofx


SUPPORTED_EXTENSIONS = ("csv", "xlsx", "ofx", "qfx")
UNSUPPORTED_FILE_MESSAGE = (
    "Unsupported file type. Please upload a .csv, .xlsx, .ofx, or .qfx file."
)


class ImportFileError(Exception):
    """The uploaded file couldn't be read at all - the message is shown
    to the user as is."""


OFX_NEEDS_ACCOUNT_MESSAGE = (
    "OFX and QFX files don't say which of your accounts they belong to. Open the account's "
    "page and use its Import file button."
)

# The headings a CSV or XLSX column can have, by what it holds.
_COLUMNS = {
    "date": ("date", "transaction date"),
    "account": ("account",),
    "payee": ("payee", "description", "name"),
    "category": ("category",),
    "amount": ("amount",),
    "memo": ("memo", "notes"),
    "number": ("num", "number", "check number"),
    "reconciled": ("reconciled", "cleared", "status"),
}
# The most row numbers one sentence lists before it counts the rest.
_ROWS_LISTED = 5


@dataclass
class ImportRow:
    """One transaction read from a file, not saved yet."""

    date: date
    amount: Decimal
    account: Account
    payee_name: str
    memo: str
    category_name: str = ""
    transaction_number: int | None = None
    reconciled: bool = False
    # The file gave no amount, so `amount` is a stand-in 0.00.
    no_amount: bool = False


@dataclass
class PendingImport:
    """A file that has been read and checked, with nothing written."""

    filename: str
    rows: list = field(default_factory=list)
    # The account whose page the import came from, if it did.
    account: Account | None = None
    # What to ask before importing; "" when nothing is missing.
    question: str = ""
    unreadable: int = 0
    # The date format the rows were read with (CSV and XLSX only).
    date_format: str | None = None
    # Set when a CSV wasn't UTF-8 and was read as Windows-1251 instead.
    encoding_note: str = ""


@dataclass
class _Gaps:
    """The row numbers that lack something, by what they lack."""

    date: list = field(default_factory=list)
    account: list = field(default_factory=list)
    payee: list = field(default_factory=list)
    category: list = field(default_factory=list)
    amount: list = field(default_factory=list)
    # Account name that doesn't exist -> the rows naming it.
    unknown_accounts: dict = field(default_factory=dict)


@dataclass
class ImportResult:
    created: int = 0
    duplicates: int = 0
    unreadable: int = 0
    date_format: str | None = None
    encoding_note: str = ""
    # The accounts the file's rows belong to, in the file's order.
    accounts: list = field(default_factory=list)


def import_file(upload, account: Account | None = None, date_format: str = "auto"):
    """Read and save `upload` at once, answering yes to anything the
    page would have asked."""
    return save_import(read_file(upload, account, date_format))


def read_file(upload, account: Account | None = None, date_format: str = "auto"):
    """Every transaction in `upload`, as a PendingImport.

    A row whose Account column names an account goes there; `account`
    takes the rows that name none. `date_format` is "auto" (read it off
    the file's own dates) or one of regional.DATE_FORMAT_CHOICES; OFX
    files carry real dates and ignore it.
    """
    extension = Path(upload.name).suffix.lower().lstrip(".")
    pending = PendingImport(filename=upload.name, account=account)
    if extension == "csv":
        fieldnames, rows, pending.encoding_note = _read_csv(upload)
    elif extension == "xlsx":
        fieldnames, rows = _read_xlsx(upload)
    elif extension in ("ofx", "qfx"):
        if account is None:
            raise ImportFileError(OFX_NEEDS_ACCOUNT_MESSAGE)
        _take_ofx_rows(pending, _read_ofx(upload))
        return pending
    else:
        raise ImportFileError(UNSUPPORTED_FILE_MESSAGE)

    _take_table_rows(pending, fieldnames, rows, date_format or "auto")
    return pending


def save_import(pending):
    """Write a PendingImport: one ImportBatch for each account the rows
    belong to, skipping rows already imported."""
    result = ImportResult(
        unreadable=pending.unreadable,
        date_format=pending.date_format,
        encoding_note=pending.encoding_note,
    )
    with (
        transaction.atomic(using=router.db_for_write(Transaction)),
        system_action(f"Imported from {pending.filename}"),
    ):
        batches = {}

        def batch_for(account):
            if account.pk not in batches:
                batches[account.pk] = ImportBatch.objects.create(
                    account=account, source_filename=pending.filename
                )
                result.accounts.append(account)
            return batches[account.pk]

        known = _known_fingerprints()
        for row in pending.rows:
            batch = batch_for(row.account)
            # A row with no amount can't be told from another one, so it
            # is never a duplicate, and leaves no fingerprint behind.
            fingerprint = ""
            if not row.no_amount:
                fingerprint = _fingerprint(row.account.pk, row.date, row.amount, row.payee_name)
            if fingerprint and fingerprint in known:
                batch.duplicate_count += 1
                result.duplicates += 1
                continue
            known.add(fingerprint)
            _create_transaction(row, batch, fingerprint)
            batch.row_count += 1
            result.created += 1

        # A file with no rows still shows in the import history.
        if not batches and pending.account:
            batch_for(pending.account)
        for batch in batches.values():
            batch.save(update_fields=["row_count", "duplicate_count"])

    return result


def _create_transaction(row, batch, fingerprint):
    payee = Payee.objects.resolve(row.payee_name, reason=None) if row.payee_name else None
    category = (
        _resolve_category(row.category_name, row.amount)
        if row.category_name
        else _guessed_category(payee)
    )
    Transaction.objects.create(
        account=row.account,
        date=row.date,
        transaction_number=row.transaction_number,
        payee=payee,
        memo=row.memo,
        amount=row.amount,
        reconciled=row.reconciled,
        import_batch=batch,
        import_fingerprint=fingerprint,
        category=category,
    )


# ----------------------------------------------------------------------
# Reading the file
# ----------------------------------------------------------------------


def _read_csv(upload):
    """(fieldnames, numbered rows, encoding note) from an uploaded CSV.

    UTF-8 first (with or without Excel's BOM). Bulgarian bank exports
    are often Windows-1251, so that's the fallback - and the summary
    says so, since a Western file in Windows-1252 would come out with
    Cyrillic letters in place of its accents.
    """
    raw = upload.read()

    try:
        text, note = raw.decode("utf-8-sig"), ""
    except UnicodeDecodeError:
        try:
            text = raw.decode("cp1251")
        except UnicodeDecodeError:
            raise ImportFileError(
                "Stashy couldn't read this file's text. Save it as \"CSV UTF-8\" and try again."
            ) from None
        note = (
            "The file wasn't UTF-8, so it was read as Windows-1251 (Cyrillic) - if names look "
            'wrong, delete what was imported, save the file as "CSV UTF-8" and import it again.'
        )

    try:
        reader = csv.DictReader(io.StringIO(text, newline=""))
        rows = [(reader.line_num, row) for row in reader]
    except csv.Error as error:
        raise ImportFileError(
            f"This doesn't look like a CSV file Stashy can read ({error})."
        ) from None

    return reader.fieldnames or [], rows, note


def _read_xlsx(upload):
    """(fieldnames, numbered rows) from the first sheet of an uploaded
    Excel file."""
    try:
        workbook = load_workbook(upload, data_only=True, read_only=True)
        all_rows = list(workbook.active.iter_rows(values_only=True))
        workbook.close()
    except (BadZipFile, InvalidFileException, KeyError, OSError, ValueError, TypeError):
        raise ImportFileError(
            "Stashy couldn't open this Excel file - it may be damaged or not really an .xlsx file."
        ) from None

    header = all_rows[0] if all_rows else []
    fieldnames = [str(cell).strip() if cell is not None else "" for cell in header]

    rows = []
    for number, values in enumerate(all_rows[1:], start=2):
        row = {}
        for name, value in zip(fieldnames, values, strict=False):
            if not name:
                continue
            if isinstance(value, datetime):
                value = value.date()
            if isinstance(value, date):
                row[name] = value.isoformat()
            elif value is None:
                row[name] = ""
            else:
                row[name] = str(value)
        rows.append((number, row))
    return fieldnames, rows


def _read_ofx(upload):
    """Every transaction in an OFX/QFX file as (date, raw amount, payee
    name, memo)."""
    try:
        upload.seek(0)
        return ofx.read_transactions(upload.read())
    except ValueError:  # OfxError and a file that isn't text
        raise ImportFileError(
            "Stashy couldn't read this OFX/QFX file - it may be damaged or in a different format."
        ) from None


# ----------------------------------------------------------------------
# Turning rows into transactions
# ----------------------------------------------------------------------

# What a Reconciled cell can hold to mean "not reconciled": nothing (a
# blank cell, a cell of spaces, or a file with no such column), n, no,
# false, 0, u, unreconciled, uncleared, and also c, cleared and *.
# Anything else (R, X, reconciled, yes, TRUE, 1, ...) means reconciled.
# Why c, cleared and * are "not": in Quicken a cleared transaction is
# one the bank has, not one you have checked against a statement (only R
# means that). Imported as reconciled, it would never show up in the
# next Reconcile checklist. The value decides, not the column's heading:
# a Yes in a column headed "Cleared" still counts.
_RECONCILED_FALSE_VALUES = {
    "",
    "n",
    "no",
    "false",
    "0",
    "unreconciled",
    "uncleared",
    "u",
    "c",
    "cleared",
    "*",
}


def _take_table_rows(pending, fieldnames, rows, date_format):
    """Fill `pending` from CSV or XLSX rows (the layout Quicken/Money
    "transaction report" exports use). Date and Account are needed, the
    latter unless the import came from an account's page. A blank Payee,
    Category or Amount is asked about, and an empty amount becomes 0.00.
    Num, Memo and Reconciled can be blank."""
    headings = {name.strip().lower(): name for name in fieldnames if name}

    def cell(row, what):
        for heading in _COLUMNS[what]:
            if heading in headings:
                return (row.get(headings[heading]) or "").strip()
        return ""

    # A completely empty line isn't a transaction.
    rows = [
        (number, row)
        for number, row in rows
        if any(isinstance(value, str) and value.strip() for value in row.values())
    ]
    if date_format == "auto":
        detected = _detect_date_format(cell(row, "date") for _number, row in rows)
        date_format = detected or regional.current().date_format
    pending.date_format = date_format
    preferences = regional.Preferences(date_format=date_format)

    accounts = {name_key(a.name): a for a in Account.objects.all()}
    gaps = _Gaps()
    for number, row in rows:
        _take_table_row(pending, gaps, number, partial(cell, row), preferences, accounts)

    if not rows:
        return
    present = {what for what, names in _COLUMNS.items() if any(n in headings for n in names)}
    _refuse_if_unusable(gaps, present)
    pending.question = _table_question(gaps, present)


def _take_table_row(pending, gaps, number, cell, preferences, accounts):
    """Add one row to `pending`, noting in `gaps` what it lacks.
    `cell(what)` is the row's text for that column."""
    txn_date = regional.parse_date(_date_text(cell("date")), preferences)
    if txn_date is None or not is_plausible_date(txn_date):
        gaps.date.append(number)

    account_name = cell("account")
    account = accounts.get(name_key(account_name)) if account_name else pending.account
    if account_name and account is None:
        gaps.unknown_accounts.setdefault(account_name, []).append(number)
    elif account is None:
        gaps.account.append(number)

    raw_amount = cell("amount")
    amount = parse_amount(raw_amount) if raw_amount else ZERO
    if amount is None:
        # Something is there that isn't an amount: not the same as no
        # amount, so it is never turned into 0.00.
        pending.unreadable += 1
        return
    for what, lacking in (("amount", gaps.amount), ("payee", gaps.payee)):
        if not cell(what):
            lacking.append(number)
    if not cell("category"):
        gaps.category.append(number)

    pending.rows.append(
        ImportRow(
            date=txn_date,
            amount=amount,
            account=account,
            payee_name=cell("payee"),
            memo=cell("memo"),
            category_name=cell("category"),
            transaction_number=_parse_transaction_number(cell("number")),
            reconciled=cell("reconciled").lower() not in _RECONCILED_FALSE_VALUES,
            no_amount=not raw_amount,
        )
    )


def _refuse_if_unusable(gaps, present):
    """Raise if any row lacks a date or an account. `present` names the
    columns the file has."""
    failures = []
    if gaps.date:
        if "date" in present:
            failures.append(
                f"{_lack(gaps.date, 'row', 'date')} Stashy can read "
                f"(from {EARLIEST_YEAR} to {LATEST_YEAR})"
            )
        else:
            failures.append("this file has no Date column")
    if gaps.account:
        if "account" in present:
            failures.append(_lack(gaps.account, "row", "account"))
        else:
            failures.append("this file has no Account column")
    for name, numbers in gaps.unknown_accounts.items():
        verb = "names" if len(numbers) == 1 else "name"
        failures.append(
            f"{_row_list(numbers, 'row')} {verb} an account that doesn't exist ({name}), "
            "so create it first"
        )
    if failures:
        raise ImportFileError(f"{_sentence(failures)} Nothing was imported.")


def _table_question(gaps, present):
    missing = {"payee": gaps.payee, "category": gaps.category, "amount": gaps.amount}
    absent = [what.title() for what in missing if what not in present]
    parts = []
    if absent:
        noun = "column" if len(absent) == 1 else "columns"
        parts.append(f"this file has no {_join(absent)} {noun}")
    parts += [
        _lack(numbers, "row", what)
        for what, numbers in missing.items()
        if numbers and what in present
    ]
    return _question(parts, bool(gaps.category), bool(gaps.amount))


def _take_ofx_rows(pending, ofx_rows):
    """Fill `pending` from an OFX file's transactions. They carry no
    account and no category, so they all go into `pending.account` and
    the question is always asked."""
    no_date, no_payee, no_amount = [], [], []
    for number, (txn_date, raw_amount, payee_name, memo) in enumerate(ofx_rows, start=1):
        if not is_plausible_date(txn_date):
            no_date.append(number)
        amount = parse_amount(raw_amount) if raw_amount else ZERO
        if amount is None:
            pending.unreadable += 1
            continue
        if not raw_amount:
            no_amount.append(number)
        if not payee_name:
            no_payee.append(number)
        row = ImportRow(txn_date, amount, pending.account, payee_name, memo)
        row.no_amount = not raw_amount
        pending.rows.append(row)

    if no_date:
        failure = f"{_lack(no_date, 'transaction', 'date')} from {EARLIEST_YEAR} to {LATEST_YEAR}"
        raise ImportFileError(f"{_sentence([failure])} Nothing was imported.")

    if pending.rows:
        parts = ["OFX and QFX files carry no categories"]
        if no_payee:
            parts.append(_lack(no_payee, "transaction", "payee"))
        if no_amount:
            parts.append(_lack(no_amount, "transaction", "amount"))
        pending.question = _question(parts, True, bool(no_amount))


# ----------------------------------------------------------------------
# Saying what is missing
# ----------------------------------------------------------------------


def _join(words):
    """ "a", "a and b", "a, b and c"."""
    words = [str(word) for word in words]
    return " and ".join([", ".join(words[:-1]), words[-1]] if len(words) > 1 else words)


def _row_list(numbers, noun):
    """ "row 4", "rows 2 and 5", and past a few "rows 2, 3, 4, 5, 6 and
    7 more"."""
    if len(numbers) == 1:
        return f"{noun} {numbers[0]}"
    if len(numbers) > _ROWS_LISTED:
        listed = [*numbers[:_ROWS_LISTED], f"{len(numbers) - _ROWS_LISTED} more"]
    else:
        listed = numbers
    return f"{noun}s {_join(listed)}"


def _lack(numbers, noun, what):
    verb = "has" if len(numbers) == 1 else "have"
    return f"{_row_list(numbers, noun)} {verb} no {what}"


def _sentence(parts):
    """The parts as one sentence, starting with a capital."""
    text = ", and ".join([", ".join(parts[:-1]), parts[-1]] if len(parts) > 1 else parts)
    return f"{text[0].upper()}{text[1:]}."


def _question(parts, lacks_category, lacks_amount):
    """What to ask before importing rows with something missing, or ""
    when nothing is."""
    if not parts:
        return ""
    notes = []
    if lacks_amount:
        notes.append("A row with no amount is imported as 0.00, for you to fill in later.")
    if lacks_category:
        notes.append("Where Stashy knows the payee, it fills in that payee's last category.")
    return " ".join([_sentence(parts), *notes, "Import anyway?"])


def _known_fingerprints():
    """Every fingerprint already stored, read in one query. Each row the
    import creates adds its own, so a row repeated within the same file
    counts as a duplicate too."""
    return set(
        Transaction.objects.exclude(import_fingerprint="").values_list(
            "import_fingerprint", flat=True
        )
    )


def _fingerprint(account_id, txn_date, amount, payee):
    """What makes two imported rows "the same transaction": importing a
    file twice skips every row whose fingerprint is already stored."""
    raw = f"{account_id}|{txn_date.isoformat()}|{amount:.2f}|{payee}".encode()
    return hashlib.sha256(raw).hexdigest()


def _guessed_category(payee):
    """The category to pre-fill for an imported row with no Category
    column value: this payee's most recently used category, if any."""
    return payee.latest_category() if payee is not None else None


_CATEGORY_SEPARATOR_RE = re.compile(r"\s*[:>]\s*")


def _resolve_category(raw, amount):
    """Resolve the category named in an import row, auto-creating it if
    Stashy doesn't already have one by that name - the main real-world
    use of this importer is a large one-time historical migration, and
    requiring every category to exist beforehand would be exactly the
    kind of friction that makes migrations painful. Matching is
    case-insensitive, so "Groceries" from a file never creates a
    duplicate of an existing "groceries". Understands "Parent:Child" or
    "Parent > Child" (Quicken's and this app's own separators) for one
    level of subcategory - a third level, if a file somehow has one,
    folds into the child's own name rather than erroring, since this app
    doesn't support deeper nesting anyway.
    """
    raw = (raw or "").strip()
    if not raw:
        return None

    parts = _CATEGORY_SEPARATOR_RE.split(raw, maxsplit=1)
    parent_name = parts[0].strip()
    child_name = parts[1].strip() if len(parts) > 1 else ""
    if not parent_name:
        return None

    category_type = Category.CategoryType.INCOME if amount > 0 else Category.CategoryType.EXPENSE
    parent = Category.objects.main_categories().filter(name_key=name_key(parent_name)).first()
    if parent is None:
        parent = Category.objects.create(
            name=parent_name, category_type=category_type, is_auto_generated=True
        )

    if not child_name:
        return parent

    child = Category.objects.filter(name_key=name_key(child_name), parent=parent).first()
    if child is None:
        child = parent.create_subcategory(child_name, is_auto_generated=True)
    return child


# The date format is guessed once for the whole file, from every row's
# date, before any row is read. The first date that can be read only one
# way settles it for all the rows: a first part over 12 is a day
# (day-first), a second part over 12 is a day (month-first), and a
# 4-digit first part is ISO. A date with both parts 12 or under says
# nothing and is passed over while guessing only: it is still imported,
# in the format the rest of the file settled. When no row in the file
# settles it, the caller uses the profile's own format.
_DATE_CELL_RE = re.compile(
    r"^(\d{1,4})([./-])(\d{1,2})\2(\d{1,4})"
    # What a bank may add after the date: a full stop, the Bulgarian
    # "г." (year) and a time of day, with or without a time zone.
    r"(?:\s*г\.?|\.)?"
    r"(?:[ T]+\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?\s*(?:[AaPp][Mm]|Z|[+-]\d{2}:?\d{2})?)?$"
)


def _date_text(raw):
    """A Date cell as the text `regional.parse_date()` reads: the date
    alone, with the one separator every date format accepts. The
    separator depends on what comes first, since only YYYY-MM-DD is
    accepted by all of them. Anything else comes back as it is."""
    match = _DATE_CELL_RE.match(raw)
    if not match:
        return raw
    first, _separator, second, third = match.groups()
    return ("-" if len(first) == 4 else "/").join((first, second, third))


def _detect_date_format(raw_dates):
    for raw in raw_dates:
        match = _DATE_CELL_RE.match((raw or "").strip())
        if not match:
            continue
        a, _separator, b, _c = match.groups()
        if len(a) == 4:
            return "ymd"
        if int(a) > 12:
            return "dmy"
        if int(b) > 12:
            return "mdy"
    return None


def _parse_transaction_number(raw):
    """A Num cell as a transaction number, or None ("no number") when it
    isn't a whole number Stashy can store - blank, negative, huge,
    "inf", "12.5" or plain text."""
    try:
        number = Decimal(raw.strip())
    except (InvalidOperation, AttributeError):
        return None
    if not number.is_finite() or number != number.to_integral_value():
        return None
    # Compared before it becomes an int: int() of a Decimal like
    # 1e1000000 takes many seconds, with the stash's write lock held.
    return int(number) if 0 <= number <= MAX_TRANSACTION_NUMBER else None
