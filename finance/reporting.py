"""The report maths: the Reports page, its exports and the dashboard's
income, spending and donut tiles add up their numbers here, so they
can't disagree. It takes dates, an account and a currency table, and
returns plain numbers and dicts; it never touches a request or a
template.

- Date ranges: `resolve_range()` turns a filter form's answers into a
  concrete (start, end, interval), and `vs_average_periods()` picks the
  earlier periods a range is averaged against.
- Totals: income and spending, per category (flat, or grouped like the
  category list), per period column and per account (net worth), plus
  the Watched expenses report.

The rule everywhere: a category's own type decides income vs. spending,
never the sign of its amount. Amounts are added up signed, so a refund
(a positive amount in an expense category) shrinks its category, and an
expense report flips the sign once, on the net total (`_as_shown()`).
Every total also passes through an optional `rates` (a `RateTable`
from `services/rates.py`), so multi-currency accounts convert into the
main currency the same way net worth does (D2: latest known rate, not
historical). Net worth is the exception to "one place": the dashboard
and the Accounts page use `convert_balances()` from there and Reports
uses `net_worth_by_account()`. They agree because both convert through
`RateTable`.
"""

from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import Sum
from django.utils import timezone

from dateutil.relativedelta import relativedelta

from .models import Account, Category, Transaction, grouped_accounts, grouped_categories, name_key
from .money import ZERO, to_cent


# Default depth for "Average interval": how many earlier periods to
# average over (see vs_average_periods() below). The Reports page opens
# on This month - no subtotal - Last 3 periods - All accounts.
DEFAULT_LOOKBACK_PERIODS = 3
DEFAULT_RANGE_KEY = "this_month"

EARLIEST_RANGE_KEY = "earliest"
CUSTOM_RANGE_KEY = "custom"

# Past this many subtotal columns, a table/chart shows a short notice
# instead of trying to render them all - 36 is roomy for anything anyone
# would actually want to read (3 years of months, 9 years of quarters,
# 18 years of half-years) without ever being a real limit in practice
# for normal use.
SUBTOTAL_LIMIT = 36
_SUBTOTAL_NEXT_STEP = {
    "week": "month",
    "month": "quarter",
    "quarter": "half_year",
    "half_year": "year",
}
_SUBTOTAL_PLURAL = {
    "week": "weeks",
    "month": "months",
    "quarter": "quarters",
    "half_year": "half-years",
    "year": "years",
}
_SUBTOTAL_SINGULAR = {
    "month": "month",
    "quarter": "quarter",
    "half_year": "half-year",
    "year": "year",
}


def resolve_range(cleaned_data, account=None):
    """A date-range filter's answers as (start, end, interval).

    Reports and Transactions both use it. `range` is one of the Date
    range keys: "custom" with both dates keeps them as typed, and every
    other key works its dates out from today (the stash's own date). An
    empty key means This month, and Last 12 months is the fallback for
    any key it doesn't know, a "custom" with a date missing included.
    "Earliest to date" starts at the first transaction (within
    `account`, when given). `interval` is the Average interval, a
    string, defaulting to the usual look-back.
    """
    today = timezone.localdate()
    range_key = cleaned_data.get("range") or DEFAULT_RANGE_KEY
    start = cleaned_data.get("start")
    end = cleaned_data.get("end")

    if range_key == CUSTOM_RANGE_KEY and start and end:
        return start, end, cleaned_data.get("interval") or str(DEFAULT_LOOKBACK_PERIODS)

    if range_key == EARLIEST_RANGE_KEY:
        start = earliest_transaction_date(account=account) or today
        end = today
    elif range_key == "this_month":
        start = today.replace(day=1)
        end = today
    elif range_key == "last_month":
        first_this_month = today.replace(day=1)
        end = first_this_month - relativedelta(days=1)
        start = end.replace(day=1)
    elif range_key == "this_quarter":
        q_start_month = ((today.month - 1) // 3) * 3 + 1
        start = today.replace(month=q_start_month, day=1)
        end = today
    elif range_key == "ytd":
        start = today.replace(month=1, day=1)
        end = today
    elif range_key == "this_year":
        start = today.replace(month=1, day=1)
        end = today.replace(month=12, day=31)
    elif range_key == "last_year":
        start = today.replace(month=1, day=1, year=today.year - 1)
        end = today.replace(month=12, day=31, year=today.year - 1)
    else:  # last_12_months, default
        start = (today - relativedelta(months=11)).replace(day=1)
        end = today

    return start, end, cleaned_data.get("interval") or str(DEFAULT_LOOKBACK_PERIODS)


def earliest_transaction_date(account=None):
    """The date of the very first transaction (within the Account
    filter), or None with no transactions at all - "Earliest to date"
    starts here, and it's also where "periods before the data begins
    don't count" trims the vs-average lookback."""
    row = Transaction.objects.for_account(account).order_by("date").first()
    return row.date if row else None


def _reportable(start=None, end=None, account=None, expense_only=False, income_only=False):
    """The transactions a report counts
    (TransactionQuerySet.reportable(): a category, and not a transfer),
    narrowed to the date range, the account and the kind when given."""
    qs = Transaction.objects.reportable().of_kind(expense_only, income_only).for_account(account)
    return qs.in_range(start, end) if start else qs


def _convert(amount, currency, rates):
    """`amount` (in `currency`) converted into `rates`'s target
    currency, cents-rounded.

    `rates=None` means "don't convert" (single-currency setups, and
    callers that only ever see one currency) - amounts are trusted to
    already be comparable. With rates given but no known rate for
    `currency`, the amount is left out (0) rather than silently mixed
    into a total in the wrong currency; the page separately warns once
    when this happens (missing a rate is rare and worth a banner, not a
    per-row asterisk)."""
    if rates is None or currency == rates.target:
        return amount
    converted = rates.convert(amount, currency)
    return converted if converted is not None else ZERO


def _as_shown(amount, expense_only):
    """A signed net total the way a report shows it. Expenses are stored
    negative, so an expense report flips the sign once, on the net:
    spending reads positive, and a category whose refunds beat its
    spending reads negative (spent 40, refunded 100 -> -60), which is
    also the dashboard donut's rule. Income reports keep the sign they
    have. Never abs(): that would turn a refund into spending. An
    average that doesn't exist (None) stays None."""
    if amount is None:
        return None
    return -amount if expense_only else amount


def _totals_by_category(qs, rates, column_of=None, width=1):
    """Category id -> the converted, signed amounts of `qs`, one per
    column. Every report adds its amounts up here, so a change to the
    sign or the currency rule is made once.

    Without `column_of`, every amount goes into the single column.
    With it, `column_of(date)` names the column a transaction's date
    falls in, and `width` says how many columns there are. A category
    with no transaction in `qs` has no entry. Nothing is rounded here:
    the caller rounds the totals it keeps.
    """
    totals = {}
    for row in qs.values("category_id", "amount", "date", "account__currency"):
        values = totals.setdefault(row["category_id"], [ZERO] * width)
        column = column_of(row["date"]) if column_of else 0
        values[column] += _convert(row["amount"], row["account__currency"], rates)
    return totals


def _column_finder(periods, granularity):
    """A function that says which of `periods`' columns (as
    `_period_columns()` returned them) a date falls in."""
    index = {p["key"]: i for i, p in enumerate(periods)}

    def column_of(when):
        key, _label = period_bucket(when, granularity)
        return index[key]

    return column_of


def income_and_spending(start, end, account=None, rates=None):
    qs = _reportable(start, end, account)
    income, spending = ZERO, ZERO
    for row in qs.values("amount", "category__category_type", "account__currency"):
        amount = _convert(row["amount"], row["account__currency"], rates)
        if row["category__category_type"] == Category.CategoryType.INCOME:
            income += amount
        elif row["category__category_type"] == Category.CategoryType.EXPENSE:
            spending += amount
    return {"income": to_cent(income), "spending": _as_shown(to_cent(spending), expense_only=True)}


def savings_rate(income, spending):
    """Percentage of income that wasn't spent, to one decimal; None
    when there was no income to save from. A tie rounds up, away from
    zero, like every amount of money (the default would round it to the
    even digit)."""
    if income <= 0:
        return None
    return ((income - spending) / income * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


_MONTH_RANGES = {"this_month", "last_month"}
_YEAR_RANGES = {"ytd", "this_year", "last_year"}


def vs_average_periods(start, end, lookback, range_key=None):
    """The `lookback` earlier periods a Date range is averaged against,
    most recent first: whole earlier periods of the same kind for a
    calendar range - This/Last month against the previous full months,
    This quarter against earlier quarters, year to date/this year/last
    year against earlier full years, Last 12 months against earlier
    12-month blocks. A custom range (or no `range_key`) uses earlier
    windows the same length as [start, end]; Earliest to date has
    nothing before it."""
    if range_key == EARLIEST_RANGE_KEY:
        return []

    if range_key in _MONTH_RANGES:
        step, anchor = relativedelta(months=1), start.replace(day=1)
    elif range_key == "this_quarter":
        step, anchor = (
            relativedelta(months=3),
            start.replace(month=((start.month - 1) // 3) * 3 + 1, day=1),
        )
    elif range_key in _YEAR_RANGES:
        step, anchor = relativedelta(years=1), start.replace(month=1, day=1)
    elif range_key == "last_12_months":
        step, anchor = relativedelta(months=12), start
    else:
        span_days = (end - start).days + 1
        periods = []
        cursor_end = start - timedelta(days=1)
        for _ in range(lookback):
            cursor_start = cursor_end - timedelta(days=span_days - 1)
            periods.append((cursor_start, cursor_end))
            cursor_end = cursor_start - timedelta(days=1)
        return periods

    return [
        (anchor - step * i, anchor - step * (i - 1) - timedelta(days=1))
        for i in range(1, lookback + 1)
    ]


def trimmed_average_periods(start, end, lookback, account=None, range_key=None):
    """`vs_average_periods()`, minus any period that ends before the
    account's first transaction ("periods before the data begins don't
    count, whatever Average interval says") - computed once per page
    load and threaded into every vs-average function below, so they all
    agree on the same real period count."""
    earliest = earliest_transaction_date(account=account)
    periods = vs_average_periods(start, end, lookback, range_key=range_key)
    if not earliest:
        return periods
    return [p for p in periods if p[1] >= earliest]


def income_and_spending_vs_average(start, end, periods, account=None, rates=None):
    """This period's income/spending/savings-rate vs. the average of the
    given trailing `periods` (see trimmed_average_periods()) - the same
    comparison category_totals_vs_average() makes per category, but for
    the overall totals the Income & expense vs average card shows. With
    no earlier periods there is nothing to average, so every average is
    None, as it is per category."""
    current = income_and_spending(start, end, account=account, rates=rates)
    current_net = current["income"] - current["spending"]
    result = {
        "current_income": current["income"],
        "current_spending": current["spending"],
        "current_net": current_net,
        "current_rate": savings_rate(current["income"], current["spending"]),
        "average_periods": len(periods),
    }

    if not periods:
        result.update(
            average_income=None, average_spending=None, average_net=None, average_rate=None
        )
        return result

    incomes, spendings = [], []
    for period_start, period_end in periods:
        period_totals = income_and_spending(period_start, period_end, account=account, rates=rates)
        incomes.append(period_totals["income"])
        spendings.append(period_totals["spending"])

    average_income = to_cent(sum(incomes, ZERO) / len(periods))
    average_spending = to_cent(sum(spendings, ZERO) / len(periods))
    result.update(
        average_income=average_income,
        average_spending=average_spending,
        average_net=average_income - average_spending,
        average_rate=savings_rate(average_income, average_spending),
    )
    return result


def category_totals_top_level(
    start, end, expense_only=False, income_only=False, account=None, rates=None
):
    """Per-main-category totals for the period, transfers excluded (the
    category's type decides, not the amount's sign). A subcategory's
    amount is rolled into its main category's, since charts show one bar
    per main category. expense_only/income_only return each net total as
    _as_shown() has it, sorted biggest-first (for the "by category"
    charts); otherwise totals stay signed (income positive, expense
    negative), sorted low-to-high."""
    qs = _reportable(start, end, account, expense_only, income_only)
    raw = {cid: amount for cid, (amount,) in _totals_by_category(qs, rates).items()}
    if not raw:
        return []

    categories = {
        c.pk: c for c in Category.objects.filter(pk__in=raw.keys()).select_related("parent")
    }
    top_totals, top_names = {}, {}
    for category_id, amount in raw.items():
        category = categories[category_id]
        top = category.parent if category.parent_id else category
        top_totals[top.pk] = top_totals.get(top.pk, ZERO) + amount
        top_names[top.pk] = top.name

    rows = [
        {"category_id": cid, "name": top_names[cid], "total": to_cent(total)}
        for cid, total in top_totals.items()
    ]
    if expense_only or income_only:
        for r in rows:
            r["total"] = _as_shown(r["total"], expense_only)
        rows.sort(key=lambda r: r["total"], reverse=True)
    else:
        rows.sort(key=lambda r: r["total"])
    return rows


def category_totals_vs_average(
    start,
    end,
    periods,
    expense_only=False,
    income_only=False,
    account=None,
    rates=None,
    top_level=False,
):
    """Per category: [start, end]'s total vs. the average of the given
    trailing `periods` (see trimmed_average_periods()). Periods with no
    activity for a category count as zero - the average always divides
    by len(periods), not by how many of them happened to have a row for
    that category. A category with no activity in any earlier period
    averages 0 too (a month without a vacation is a real zero) and is
    marked `no_earlier_activity`, so the table can show "—" for it. Only
    with no earlier periods at all is the average None. `top_level=True`
    rolls subcategories into their main category, for charts."""
    qs = _reportable(account=account, expense_only=expense_only, income_only=income_only)

    # The (id, name) a category is counted under: itself, or with
    # `top_level` its main category.
    counted_under = {}
    for category in Category.objects.select_related("parent"):
        group = category.parent if top_level and category.parent_id else category
        counted_under[category.pk] = (group.pk, group.name)

    def totals_for(s, e):
        totals = {}
        for category_id, (amount,) in _totals_by_category(qs.in_range(s, e), rates).items():
            group_id = counted_under[category_id][0]
            totals[group_id] = totals.get(group_id, ZERO) + amount
        return totals

    current_by_category = totals_for(start, end)
    period_totals_list = [totals_for(s, e) for s, e in periods]
    names = dict(counted_under.values())

    all_ids = set(current_by_category)
    for pt in period_totals_list:
        all_ids |= set(pt)

    result = []
    for cid in all_ids:
        current = to_cent(current_by_category.get(cid, ZERO))
        seen_before = any(cid in pt for pt in period_totals_list)
        average = (
            to_cent(sum((pt.get(cid, ZERO) for pt in period_totals_list), ZERO) / len(periods))
            if periods
            else None
        )
        current = _as_shown(current, expense_only)
        average = _as_shown(average, expense_only)
        result.append(
            {
                "category_id": cid,
                "name": names[cid],
                "current": current,
                "average": average,
                "no_earlier_activity": not seen_before,
            }
        )

    if expense_only or income_only:
        result.sort(key=lambda r: r["current"], reverse=True)
    else:
        result.sort(key=lambda r: r["current"])
    return result


def subtotal_overflow_message(start, end, granularity):
    """None when a subtotal-driven table/chart fits within
    SUBTOTAL_LIMIT columns; otherwise a short notice pointing at the
    next coarser granularity, in the app's own alert style, with no
    exact count in the text."""
    if not granularity:
        return None
    if len(_period_columns(start, end, granularity)) <= SUBTOTAL_LIMIT:
        return None

    next_step = _SUBTOTAL_NEXT_STEP.get(granularity)
    plural = _SUBTOTAL_PLURAL[granularity]
    if next_step:
        return (
            f"Too many {plural} to show here. "
            f"Try subtotaling by {_SUBTOTAL_SINGULAR[next_step]} instead."
        )
    return "Too many years to show here. Try a shorter date range."


def period_bucket(d, granularity):
    """The (sort_key, label) of the period `d` falls into, at the given
    granularity. Computed in plain Python rather than a DB TruncXxx -
    "half-year" has no Django equivalent, and doing every granularity
    the same way keeps this and _period_columns() below in sync."""
    if granularity == "week":
        start = d - timedelta(days=d.weekday())
        return start, start.strftime("%d %b")
    if granularity == "quarter":
        q = (d.month - 1) // 3 + 1
        start = d.replace(month=(q - 1) * 3 + 1, day=1)
        return start, f"Q{q} {d.year}"
    if granularity == "half_year":
        half = 1 if d.month <= 6 else 2
        start = d.replace(month=1 if half == 1 else 7, day=1)
        return start, f"H{half} {d.year}"
    if granularity == "year":
        start = d.replace(month=1, day=1)
        return start, str(d.year)
    start = d.replace(day=1)  # month default
    return start, start.strftime("%b %Y")


def _period_columns(start, end, granularity):
    """Every period bucket touched by [start, end], in calendar order,
    each with the latest date within the range that falls in it (a full
    period's real end, or `end` itself for a bucket the range cuts off
    early) - the "as of" date Net worth needs per column."""
    buckets = {}
    d = start
    while d <= end:
        key, label = period_bucket(d, granularity)
        entry = buckets.setdefault(key, [label, d])
        entry[1] = d
        d += timedelta(days=1)
    ordered = sorted(buckets.items(), key=lambda item: item[0])
    return [{"key": key, "label": label, "end": last_date} for key, (label, last_date) in ordered]


def uncategorized_count(start, end, account=None):
    """How many transactions in the period have no category - excluded
    from every report, since Category stays optional (some imports can't
    supply one)."""
    return (
        Transaction.objects.in_range(start, end)
        .filter(category__isnull=True)
        .for_account(account)
        .count()
    )


def currencies_without_a_rate(rates, account=None):
    """The currencies of accounts that have no known rate into the
    currency of `rates`, sorted. A page warns about them once, not on
    every report that happens to touch one. With an `account`, only its
    currency counts: the others aren't on screen."""
    accounts = Account.objects.exclude(currency=rates.target)
    if account:
        accounts = accounts.filter(pk=account.pk)
    return sorted({a.currency for a in accounts if rates.known(a.currency) is None})


def category_report_rows(
    start,
    end,
    subtotal="",
    expense_only=False,
    income_only=False,
    account=None,
    category_ids=None,
    rates=None,
):
    """Category totals for the period, grouped and ordered like the
    category list page (grouped_categories(): Income group then Expense
    group, a parent immediately followed by its own subcategories) - a
    parent row is rolled up to include its subcategories' amounts on top
    of its own, matching how the category list page already treats a
    category as "itself and what's under it". Amounts are added up
    signed, so a refund shrinks its category, and an expense report
    flips the sign once at the end (_as_shown()). When `subtotal` is a
    period granularity, each row gets one value per period bucket across
    the range plus a row-level total; otherwise each row just gets its
    one total for the whole range (as a single-element values list).

    Returns {"periods": [labels...], "groups": [{"name", "rows":
    [{"name", "is_child", "values", "total"}]}], "totals": {"values":
    [...], "total": Decimal} or None if empty, "overflow": a message
    instead of everything else when the subtotal has too many columns}.
    """
    overflow = subtotal_overflow_message(start, end, subtotal) if subtotal else None
    if overflow:
        return {"periods": [], "groups": [], "totals": None, "overflow": overflow}

    qs = _reportable(start, end, account, expense_only, income_only)
    if category_ids is not None:
        qs = qs.filter(category_id__in=category_ids)

    periods = _period_columns(start, end, subtotal) if subtotal else []
    width = len(periods) if subtotal else 1
    column_of = _column_finder(periods, subtotal) if subtotal else None
    totals = _totals_by_category(qs, rates, column_of, width)

    if not totals:
        return {
            "periods": [p["label"] for p in periods],
            "groups": [],
            "totals": None,
            "overflow": None,
        }

    totals = {
        cid: [_as_shown(value, expense_only) for value in values] for cid, values in totals.items()
    }
    categories = _with_parents(totals)
    totals = _rollup_to_parents(totals, categories, width)
    child_ids_by_parent = _child_ids_by_parent(categories)

    result_groups = []
    grand_totals = [ZERO] * width
    for group in grouped_categories(categories.values()):
        rows = []
        for category in group["categories"]:
            values = totals.get(category.pk)
            if values is None:
                continue
            rows.append(
                {
                    "id": category.pk,
                    "parent_id": category.parent_id,
                    "name": category.name,
                    "is_child": category.parent_id is not None,
                    "has_children": any(
                        cid in totals for cid in child_ids_by_parent.get(category.pk, [])
                    ),
                    "values": values,
                    "total": sum(values, ZERO),
                }
            )
            if not category.parent_id:
                grand_totals = [g + v for g, v in zip(grand_totals, values, strict=True)]
        if rows:
            result_groups.append({"key": group["key"], "name": group["name"], "rows": rows})

    return {
        "periods": [p["label"] for p in periods],
        "groups": result_groups,
        "totals": {"values": grand_totals, "total": sum(grand_totals, ZERO)},
        "overflow": None,
    }


def category_vs_average_report_rows(
    start, end, periods, expense_only=False, income_only=False, account=None, rates=None
):
    """Like category_totals_vs_average(), but grouped/ordered like the
    category list page (parent rolled up to include its subcategories)
    instead of sorted by amount, and with each row's difference
    (current - average) included - shaped for the report's table rather
    than its chart, which keeps using the amount-sorted, flat
    category_totals_vs_average() unchanged. Averages follow
    category_totals_vs_average()'s rule: a category with no earlier
    activity (counting its subcategories', for a main category) averages
    0 and is marked `no_earlier_activity`; only with no earlier periods
    at all is the average None."""
    qs = _reportable(account=account, expense_only=expense_only, income_only=income_only)

    def totals_for(s, e):
        """Category id -> [its total], one column wide, the shape
        _rollup_to_parents() takes."""
        totals = _totals_by_category(qs.in_range(s, e), rates)
        return {cid: [to_cent(total)] for cid, (total,) in totals.items()}

    current_by_category = totals_for(start, end)
    period_totals_list = [totals_for(s, e) for s, e in periods]
    # Taken before the roll-up, which gives a main category an all-zero
    # row in every period even when neither it nor its subcategories had
    # any activity then.
    active_before = {cid for pt in period_totals_list for cid in pt}

    all_ids = set(current_by_category)
    for pt in period_totals_list:
        all_ids |= set(pt)
    if not all_ids:
        return {"groups": [], "totals": None, "average_periods": len(periods)}

    categories = _with_parents(all_ids)

    def rollup(per_category_totals):
        return {
            cid: values[0]
            for cid, values in _rollup_to_parents(per_category_totals, categories, 1).items()
        }

    current = rollup(current_by_category)
    period_totals_list = [rollup(pt) for pt in period_totals_list]
    have_a_row = set(current) | {cid for pt in period_totals_list for cid in pt}

    def average_of(cid):
        if not periods:
            return None
        return to_cent(sum((pt.get(cid, ZERO) for pt in period_totals_list), ZERO) / len(periods))

    child_ids_by_parent = _child_ids_by_parent(categories)

    def had_earlier_activity(cid):
        return cid in active_before or any(
            child in active_before for child in child_ids_by_parent.get(cid, [])
        )

    result_groups = []
    # The total's average is the sum of the main categories' averages,
    # so the column adds up. That is the average of the earlier periods'
    # grand totals (give or take the cents each row's own rounding moves
    # it): a category with no earlier activity averages 0, so it adds
    # nothing to either. With no earlier periods at all, every average
    # is None, and so is this.
    totals = {"current": ZERO, "average": ZERO if periods else None}

    for group in grouped_categories(categories.values()):
        rows = []
        for category in group["categories"]:
            if category.pk not in have_a_row:
                continue
            cur, avg = current.get(category.pk, ZERO), average_of(category.pk)
            cur = _as_shown(cur, expense_only)
            avg = _as_shown(avg, expense_only)
            rows.append(
                {
                    "id": category.pk,
                    "parent_id": category.parent_id,
                    "name": category.name,
                    "is_child": category.parent_id is not None,
                    "has_children": any(
                        cid in have_a_row for cid in child_ids_by_parent.get(category.pk, [])
                    ),
                    "current": cur,
                    "average": avg,
                    "difference": None if avg is None else cur - avg,
                    "no_earlier_activity": not had_earlier_activity(category.pk),
                }
            )
            if not category.parent_id:
                totals["current"] += cur
                if periods:
                    totals["average"] += avg
        if rows:
            result_groups.append({"key": group["key"], "name": group["name"], "rows": rows})

    totals["difference"] = (
        None if totals["average"] is None else totals["current"] - totals["average"]
    )
    return {"groups": result_groups, "totals": totals, "average_periods": len(periods)}


def _summary_row(row_id, name, current, average, **extra):
    """One row of the Income & expense vs average table's Summary group,
    shaped like a category row of category_vs_average_report_rows()."""
    return {
        "id": row_id,
        "parent_id": None,
        "name": name,
        "is_child": False,
        "has_children": False,
        "current": current,
        "average": average,
        "difference": None if average is None else current - average,
        **extra,
    }


def income_expense_vs_average_report_rows(
    start, end, periods, account=None, rates=None, vs_average_totals=None
):
    """The Income & expense vs average table: every category's row, and
    a closing "Summary" group with the Income total and Expense total
    rows. Built here once, so the page and the export hold the same
    rows. `vs_average_totals` is income_and_spending_vs_average()'s
    result for the same arguments when the caller already has it (the
    page's stat row shares it with this table); otherwise it is worked
    out here."""
    table = category_vs_average_report_rows(start, end, periods, account=account, rates=rates)

    if vs_average_totals is None:
        vs_average_totals = income_and_spending_vs_average(
            start, end, periods, account=account, rates=rates
        )

    summary_rows = [
        _summary_row(
            "summary_income",
            "Income total",
            vs_average_totals["current_income"],
            vs_average_totals["average_income"],
        ),
        _summary_row(
            "summary_expense",
            "Expense total",
            vs_average_totals["current_spending"],
            vs_average_totals["average_spending"],
            lower_is_good=True,
        ),
    ]

    table["groups"].append({"key": "summary", "name": "Summary", "rows": summary_rows})
    return table


def income_expense_report_rows(start, end, subtotal="", account=None, rates=None):
    """The Income & expense table: every category's row, and under
    "summary" the closing figures for each column: income, spending
    (shown positive, as the vs-average table's Summary shows it) and the
    savings rate, None where there was no income. "totals" stays the
    net."""
    table = category_report_rows(start, end, subtotal=subtotal, account=account, rates=rates)
    if not table["totals"]:
        return table
    width = len(table["totals"]["values"])

    def column_sums(group_key):
        """The main categories of one group added up, per column."""
        rows = [
            row["values"]
            for group in table["groups"]
            if group["key"] == group_key
            for row in group["rows"]
            if not row["is_child"]
        ]
        return [sum((values[i] for values in rows), ZERO) for i in range(width)]

    income = column_sums("income")
    spending = [_as_shown(value, expense_only=True) for value in column_sums("expense")]

    def summary_line(values):
        return {
            "values": [to_cent(value) for value in values],
            "total": to_cent(sum(values, ZERO)),
        }

    table["summary"] = {
        "income": summary_line(income),
        "expense": summary_line(spending),
        "rate": {
            "values": [savings_rate(i, s) for i, s in zip(income, spending, strict=True)],
            "total": savings_rate(sum(income, ZERO), sum(spending, ZERO)),
        },
    }
    return table


def _with_parents(category_ids):
    """The categories with these ids, plus each one's parent, by id."""
    categories = {
        c.pk: c
        for c in Category.objects.filter(pk__in=list(category_ids)).select_related("parent")
    }
    for category in list(categories.values()):
        if category.parent_id and category.parent_id not in categories:
            categories[category.parent_id] = category.parent
    return categories


def _child_ids_by_parent(categories):
    """Parent id -> the ids of its subcategories among `categories` (a
    dict by id)."""
    children = {}
    for category in categories.values():
        if category.parent_id:
            children.setdefault(category.parent_id, []).append(category.pk)
    return children


def _rollup_to_parents(totals, categories, width):
    """A copy of `totals` (category id -> one amount per column) where
    each parent's amounts also include its subcategories', since a
    parent row means "itself and what's under it". Every parent in
    `categories` with a subcategory there gets a row, even an all-zero
    one."""
    rolled = {cid: list(values) for cid, values in totals.items()}
    for category in categories.values():
        if category.parent_id:
            parent_values = rolled.setdefault(category.parent_id, [ZERO] * width)
            for i, value in enumerate(totals.get(category.pk, [ZERO] * width)):
                parent_values[i] += value
    return rolled


def net_worth_by_account(start, end, granularity, account=None, rates=None):
    """Every account's running balance (D1: opening balance is itself a
    transaction, so a sum to a date already includes it) at the end of
    every period bucket in the range, grouped like the accounts page
    (grouped_accounts(): Physical Liquid, Digital Liquid, Illiquid,
    Inactive) - each group's own rollup row stands in for a category
    table's "parent" row (collapsible, to show/hide the individual
    accounts under it), plus an overall Total row summing every group.
    Every account converts to `rates`'s target currency using the latest
    known rate (D2's simplification, the same the accounts page and
    dashboard already use) - an account with no known rate has no
    values, is left out of the totals and is named in
    "missing_accounts". `account` lists that one alone."""
    overflow = subtotal_overflow_message(start, end, granularity)
    if overflow:
        return {
            "periods": [],
            "groups": [],
            "totals": [],
            "overflow": overflow,
            "missing_accounts": [],
        }

    periods = _period_columns(start, end, granularity)
    width = len(periods)
    accounts = [account] if account else list(Account.objects.all())
    native_by_account = _running_balances(accounts, [p["end"] for p in periods])

    missing_accounts = []
    values_by_account = {}
    for account in accounts:
        native = native_by_account[account.pk]
        if rates is None or account.currency == rates.target:
            values_by_account[account.pk] = native
        else:
            converted = [rates.convert(v, account.currency) for v in native]
            if any(v is None for v in converted):
                missing_accounts.append(account.name)
                # No values, not zeros: a zero would read as an empty
                # account.
                values_by_account[account.pk] = [None] * width
            else:
                values_by_account[account.pk] = converted

    result_groups = []
    grand_totals = [ZERO] * width
    for group in grouped_accounts(accounts):
        rows = [
            {"id": account.pk, "name": account.name, "values": values_by_account[account.pk]}
            for account in sorted(group["accounts"], key=lambda a: name_key(a.name))
        ]
        known = [row["values"] for row in rows if None not in row["values"]]
        group_totals = [sum(column, ZERO) for column in zip(*known, strict=True)]
        result_groups.append(
            {
                "key": group["key"],
                "name": group["name"],
                "rows": rows,
                "totals": group_totals or [None] * width,
            }
        )
        if group_totals:
            grand_totals = [g + v for g, v in zip(grand_totals, group_totals, strict=True)]

    return {
        "periods": [p["label"] for p in periods],
        "groups": result_groups,
        "totals": grand_totals,
        "overflow": None,
        "missing_accounts": missing_accounts,
    }


def _running_balances(accounts, as_of_dates):
    """Each account's balance at the end of each of `as_of_dates`
    (ascending), in its own currency. One query sums the transactions
    per account and day; walking those days in order keeps a running
    balance per account, read off at each date."""
    balances = {account.pk: ZERO for account in accounts}
    columns = {account.pk: [] for account in accounts}
    if not as_of_dates:
        return columns

    daily = iter(
        Transaction.objects.filter(account__in=accounts, date__lte=as_of_dates[-1])
        .values("account_id", "date")
        .annotate(total=Sum("amount"))
        .order_by("date")
    )
    day = next(daily, None)

    for as_of in as_of_dates:
        while day is not None and day["date"] <= as_of:
            balances[day["account_id"]] += day["total"]
            day = next(daily, None)
        for account_id, balance in balances.items():
            columns[account_id].append(to_cent(balance))
    return columns


def watched_expenses_category_ids(profile):
    return list(profile.watched_expenses_categories.values_list("pk", flat=True))


def watched_expenses_totals(start, end, category_ids, account=None, rates=None):
    """Spending per chosen category (the Watched expenses report) - None
    when nothing is chosen, so the view can show the "go to Settings"
    message instead of an empty chart."""
    if not category_ids:
        return None

    qs = _reportable(start, end, account, expense_only=True).filter(category_id__in=category_ids)
    totals = {cid: amount for cid, (amount,) in _totals_by_category(qs, rates).items()}
    names = dict(Category.objects.filter(pk__in=list(totals)).values_list("pk", "name"))

    rows = [
        {
            "category_id": cid,
            "name": names[cid],
            "total": _as_shown(to_cent(total), expense_only=True),
        }
        for cid, total in totals.items()
    ]
    rows.sort(key=lambda r: r["total"], reverse=True)
    return rows


def watched_expenses_series(
    start, end, category_ids, granularity="month", account=None, rates=None
):
    """One line per chosen category, one point per `granularity`
    period - the Reports page passes the Subtotal filter (month when
    none is chosen), the same way Net worth's chart follows it. A period
    with no activity for a category is a real zero point, not a gap."""
    if not category_ids:
        return []

    names = {c.pk: c.name for c in Category.objects.filter(pk__in=category_ids)}
    periods = _period_columns(start, end, granularity)
    qs = _reportable(start, end, account, expense_only=True).filter(category_id__in=category_ids)
    found = _totals_by_category(qs, rates, _column_finder(periods, granularity), len(periods))
    totals = {cid: found.get(cid, [ZERO] * len(periods)) for cid in category_ids}

    return [
        {
            "category_id": cid,
            "name": names.get(cid, ""),
            "points": [
                {
                    "period": p["label"],
                    "total": _as_shown(to_cent(totals[cid][i]), expense_only=True),
                }
                for i, p in enumerate(periods)
            ],
        }
        for cid in category_ids
    ]


def spending_tree(start, end, rates=None):
    """Spending grouped by top-level category, each broken down one
    level further.

    Shaped for the dashboard's drill-down donut. Every category is its
    own net total (the category decides, never the sign) - spent 40 and
    refunded 100 is -60, not +60. The donut draws only positive totals
    but lists the negative ones too, so the totals of every group still
    add up to the Spending tile. Amounts convert into the main currency
    through `rates` like every report, and are summed as Decimal; they
    only become float at the very end, for JSON.
    """
    categories = {category.pk: category for category in Category.objects.all()}

    def lineage(category_id):
        """[top-level, child, grandchild, ...] — stops if a parent loop
        exists in the data."""
        chain, seen = [], set()
        current = categories.get(category_id)
        while current is not None and current.pk not in seen:
            seen.add(current.pk)
            chain.insert(0, current)
            current = categories.get(current.parent_id)
        return chain

    spent = {}
    rows = _reportable(start, end, expense_only=True).values(
        "category_id", "amount", "account__currency"
    )
    for row in rows:
        # Spending is stored negative, so a refund (positive) reduces
        # what was spent.
        amount = _as_shown(
            _convert(row["amount"], row["account__currency"], rates), expense_only=True
        )
        spent[row["category_id"]] = spent.get(row["category_id"], ZERO) + amount

    groups = {}
    for category_id, amount in spent.items():
        chain = lineage(category_id)
        top = chain[0]
        group = groups.setdefault(
            top.pk, {"id": top.pk, "name": top.name, "total": ZERO, "children": {}}
        )
        group["total"] += amount

        branch = chain[1] if len(chain) > 1 else None
        key = branch.pk if branch else top.pk
        child = group["children"].setdefault(
            key,
            {
                "id": key,
                "name": branch.name if branch else f"{top.name} (general)",
                "with_subcategories": branch is not None,
                "total": ZERO,
            },
        )
        child["total"] += amount

    by_total = lambda item: item["total"]  # noqa: E731
    return [
        {
            "id": group["id"],
            "name": group["name"],
            "total": float(to_cent(group["total"])),
            "children": [
                {**child, "total": float(to_cent(child["total"]))}
                for child in sorted(group["children"].values(), key=by_total, reverse=True)
            ],
        }
        for group in sorted(groups.values(), key=by_total, reverse=True)
    ]
