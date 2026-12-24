"""Reading the filters a page asks for in its address.

The Transactions list and its export share `filtered_transactions()`;
Reports and its exports share `report_filters()`. One reader each, so
a downloaded file always matches the page it was made from. Nothing
here builds a response or touches a template.
"""

import re

from django.core.exceptions import NON_FIELD_ERRORS
from django.db.models import Q

from . import regional
from .forms.filters import DateRangeFilterForm
from .ids import as_id, as_ids
from .models import Category, Payee, Transaction, name_key
from .reporting import (
    CUSTOM_RANGE_KEY,
    DEFAULT_LOOKBACK_PERIODS,
    DEFAULT_RANGE_KEY,
    EARLIEST_RANGE_KEY,
    resolve_range,
    trimmed_average_periods,
)


# The range the Transactions page starts on, and the one it falls
# back to for a range it doesn't know.
TRANSACTIONS_DEFAULT_RANGE = "this_year"
# Every range the Date range box offers. Any other `?range=` is a
# hand-typed or old address.
_RANGE_KEYS = {key for key, _ in DateRangeFilterForm.RANGE_CHOICES}


def _error_lines(form):
    """The form's errors as a banner shows them: each under its box's
    label, or bare for one that is about the form as a whole."""
    return [
        error if name == NON_FIELD_ERRORS else f"{form[name].label}: {error}"
        for name, errors in form.errors.items()
        for error in errors
    ]


def report_filters(request):
    """Shared by the reports page and the report export view, so both
    read the exact same filters off the querystring - what you export
    always matches what's on screen.

    On an invalid submission, `form` is swapped for a fresh, unbound one
    so the widgets show the defaults actually being used rather than
    echoing back the rejected values; the original errors are kept
    separately in "form_errors" for the page's warning banner."""
    submitted = DateRangeFilterForm(request.GET or None)
    invalid = bool(request.GET) and not submitted.is_valid()
    filters = submitted.cleaned_data if submitted.is_valid() else {}
    account = filters.get("account")

    start, end, interval = resolve_range(filters, account=account)
    # "Average interval" is how many earlier periods to average over -
    # see reporting.vs_average_periods() for what an earlier period is.
    try:
        lookback = int(interval)
    except (TypeError, ValueError):
        lookback = DEFAULT_LOOKBACK_PERIODS
    range_key = filters.get("range") or DEFAULT_RANGE_KEY
    periods = trimmed_average_periods(start, end, lookback, account=account, range_key=range_key)

    return {
        "form": DateRangeFilterForm() if invalid else submitted,
        "form_errors": _error_lines(submitted) if invalid else None,
        "start": start,
        "end": end,
        "lookback": lookback,
        "periods": periods,
        "average_periods": len(periods),
        # One earlier period isn't an average, and none at all is
        # nothing to compare with - the vs-average reports say so
        # instead of drawing one.
        "has_average": len(periods) >= 2,
        "subtotal": filters.get("subtotal") or "",
        "account": account,
    }


def _transaction_date_range(request):
    """(range key, start, end) for the Transactions list, read from its
    address. The key is "" for All dates and "custom" for typed dates
    (or dates with no range); otherwise it is one of the Date range
    box's keys, and an unknown one becomes the page's own default."""
    range_key = request.GET.get("range", "")
    if range_key == EARLIEST_RANGE_KEY:
        range_key = ""  # a bookmark from before "Earliest to date" became "All dates"
    elif range_key and range_key not in _RANGE_KEYS:
        # Not Reports' fallback, Last 12 months: this page has its own
        # default, and the Date range box then shows it.
        range_key = TRANSACTIONS_DEFAULT_RANGE
    start = regional.parse_date(request.GET.get("start"))
    end = regional.parse_date(request.GET.get("end"))

    if range_key == CUSTOM_RANGE_KEY:
        return range_key, start, end

    if range_key:
        start, end, _ = resolve_range({"range": range_key})
        return range_key, start, end

    if "range" in request.GET:
        # "All dates". The form still sends its date boxes, holding the
        # previous range's dates.
        return range_key, None, None

    if start is None and end is None:
        # Default view: this year, until you explicitly ask for
        # something else.
        start, end, _ = resolve_range({"range": TRANSACTIONS_DEFAULT_RANGE})
        return TRANSACTIONS_DEFAULT_RANGE, start, end

    # Dates without a range: the dashboard's links.
    return CUSTOM_RANGE_KEY, start, end


def _category_filter(selected_categories, include_uncategorized, with_subcategories):
    """The Q that keeps the transactions in the picked categories, plus
    the uncategorized ones when asked for, or None when nothing was
    picked (a hand-typed id nobody has picks nothing)."""
    if not (selected_categories or include_uncategorized):
        return None

    category_ids = {c.pk for c in selected_categories}
    if with_subcategories:
        for category in selected_categories:
            category_ids.update(sub.pk for sub in category.descendants())

    category_filter = Q(category_id__in=category_ids) if category_ids else Q(pk__in=[])
    if include_uncategorized:
        category_filter |= Q(category__isnull=True)
    return category_filter


def memo_contains(text, field="memo"):
    """The Q for memos holding `text` in either case, in every
    alphabet. A memo has no `name_key` column, and `icontains` is SQL's
    LIKE, which ignores case for A-Z only; Django runs `iregex` through
    Python, which knows them all."""
    return Q(**{f"{field}__iregex": re.escape(text)})


def filtered_transactions(request):
    """Every filter the transaction list applies, shared with its
    CSV/XLSX export so what you export always matches what you're
    currently looking at."""
    transactions = Transaction.objects.select_related("account", "category__parent", "payee")

    account_id = request.GET.get("account", "")
    # Category is multi-select - one or more "category" values, any mix
    # of digit category ids and the literal "none" for uncategorized,
    # matched with OR.
    category_values = request.GET.getlist("category")
    status = request.GET.get("status", "")
    search = request.GET.get("q", "").strip()
    with_subcategories = request.GET.get("with_subcategories") == "1"
    include_uncategorized = "none" in category_values
    selected_categories = list(
        Category.objects.filter(pk__in=as_ids(category_values)).select_related("parent")
    )

    range_key, start, end = _transaction_date_range(request)

    # A payee's page links here for exactly its own transactions, which
    # a search by name can't promise. An id nobody has is ignored.
    payee = Payee.objects.filter(pk=as_id(request.GET.get("payee"))).first()
    if payee is not None:
        transactions = transactions.filter(payee=payee)

    if (account_pk := as_id(account_id)) is not None:
        transactions = transactions.filter(account_id=account_pk)

    category_filter = _category_filter(
        selected_categories, include_uncategorized, with_subcategories
    )
    if category_filter is not None:
        transactions = transactions.filter(category_filter)

    if start:
        transactions = transactions.filter(date__gte=start)
    if end:
        transactions = transactions.filter(date__lte=end)

    if status == "reconciled":
        transactions = transactions.filter(reconciled=True)
    elif status == "unreconciled":
        transactions = transactions.filter(reconciled=False)

    if search:
        transactions = transactions.filter(
            Q(payee__name_key__contains=name_key(search)) | memo_contains(search)
        )

    return transactions, {
        "account_id": account_id,
        "payee": payee,
        "category_values": category_values,
        "selected_categories": selected_categories,
        "include_uncategorized": include_uncategorized,
        "with_subcategories": with_subcategories,
        "status": status,
        "range_key": range_key,
        "start": start,
        "end": end,
        "search": search,
    }
