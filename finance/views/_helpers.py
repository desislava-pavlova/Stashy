"""Small pieces several view modules share: column sorting, paging, the
safe "next" redirect, the Cancel link of a form or delete page, plurals,
what the Watched-expenses picker needs on two pages, and the inputs a
report is built from."""

from django.core.exceptions import ImproperlyConfigured
from django.core.paginator import Paginator
from django.db.models import Case, DecimalField, F, When

from ..filters import report_filters
from ..models import Category, grouped_categories
from ..report_tables import ReportInputs
from ..same_site import stays_on_this_site
from ..services.rates import RateTable


# What the Payment and Deposit headers sort by: the amount on that side,
# and NULL on the other. Every column sorts ascending on the first click
# and descending on the second, so these are written so that ascending
# puts the biggest first: a payment is stored negative already, and a
# deposit is negated. The first click then gives "biggest first", the
# second "smallest first", and the rows with nothing in that column
# (NULL) stay at the bottom both times (_order_by()).
PAYMENT_SORT = Case(When(amount__lt=0, then=F("amount")), output_field=DecimalField())
DEPOSIT_SORT = Case(When(amount__gt=0, then=-F("amount")), output_field=DecimalField())
# The same two columns on the Transactions page and on an account's
# register.
AMOUNT_SORT_COLUMNS = {"payment": [PAYMENT_SORT], "deposit": [DEPOSIT_SORT]}
# The Transactions list's sortable columns. Its export sorts by the same
# ones, so they live here and not in either view.
TRANSACTION_LIST_SORT_FIELDS = {
    "date": ["date", "transaction_number"],
    "num": ["transaction_number"],
    "account": ["account__name"],
    "payee": ["payee__name_key"],
    "category": ["category__name_key"],
    "memo": ["memo"],
    **AMOUNT_SORT_COLUMNS,
}


def _order_by(sort_fields, descending):
    """The `order_by()` terms for one column. A plain field name takes a
    "-" to go descending; an expression (a column that is blank on some
    rows) keeps its blank rows last either way."""
    terms = []
    for field in sort_fields:
        if isinstance(field, str):
            terms.append(f"-{field}" if descending else field)
        else:
            terms.append(field.desc(nulls_last=True) if descending else field.asc(nulls_last=True))
    return terms


def next_sort_keys(sortable_columns, current_sort):
    """{column: the sort a click on its header asks for}: a column that
    is the current sort flips to descending, any other starts
    ascending."""
    return {name: (f"-{name}" if current_sort == name else name) for name in sortable_columns}


def apply_sort(request, queryset, sortable_columns):
    """Apply ?sort=field / ?sort=-field (toggling ascending/descending)
    to a queryset.

    Falls back to the model's own default ordering when the column isn't
    sortable or no sort was requested. Returns (queryset, current sort
    key, {column: next sort key}) — the last two are for building column
    headers that link to the next click's sort order.
    """
    sort = request.GET.get("sort", "")
    column = sort.removeprefix("-")
    if column in sortable_columns:
        queryset = queryset.order_by(*_order_by(sortable_columns[column], sort.startswith("-")))
    else:
        sort = ""
    return queryset, sort, next_sort_keys(sortable_columns, sort)


# Rows per page on a long list of transactions. A year of real use stays
# well under this, so only a range of several years ever gets a second
# page.
TRANSACTIONS_PER_PAGE = 1000


def ordered_with_ties_broken(transactions):
    """`transactions` in the order it is already sorted in, ending with
    the primary key. Rows that tie on every sort column (the same payee,
    say, or every row with nothing in a Payment sort) need one fixed
    order, or the database could put the same row on two pages and leave
    another off both. The export uses it too, so it matches the page it
    was made from."""
    ordering = transactions.query.order_by or transactions.model._meta.ordering
    return transactions.order_by(*ordering, "-pk")


def paged(request, transactions, split):
    """(the rows to show, the page or None) for a list of transactions,
    already sorted.

    Only a `split` list is cut into pages, at ?page=N (a missing or
    wrong number shows the nearest real page). Either way the order ends
    with the primary key (see ordered_with_ties_broken())."""
    transactions = ordered_with_ties_broken(transactions)
    if not split:
        return transactions, None
    page = Paginator(transactions, TRANSACTIONS_PER_PAGE).get_page(request.GET.get("page"))
    return page.object_list, page


def safe_next(request, url):
    """`url` if it is a path on this site, else "" - never redirect
    off-site (see `same_site.stays_on_this_site()`). It must start with
    "/": `redirect()` takes a bare word for the name of a view, and
    fails on one that isn't."""
    return url if url.startswith("/") and stays_on_this_site(request, url) else ""


class CancelLinkMixin:
    """Gives a form or delete page its Cancel link: the list the view
    goes on to after saving or deleting. It is a real address, so Cancel
    works however the page was reached. (`history.back()` leaves Stashy
    when the page was opened from outside, and after a refused save it
    goes back only as far as the empty form.)"""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Read from success_url and not get_success_url(): Django's one
        # fills in the saved object's fields, and an Add page has no
        # object yet.
        if not self.success_url:
            raise ImproperlyConfigured(
                f"{type(self).__name__} needs a success_url for its Cancel link."
            )
        context["cancel_url"] = str(self.success_url)
        return context


def plural(count, word, many=None):
    """The count and its word: "1 row", "2 rows". `many` is the plural
    of a word that doesn't just add an s ("category", "categories")."""
    return f"{count} {word if count == 1 else many or word + 's'}"


def report_inputs(request):
    """What the Reports page and every report export build their tables
    from: the filters read off the address, the rates into the stash's
    main currency and its profile."""
    profile = request.stashy_profile
    return ReportInputs(report_filters(request), RateTable(profile.main_currency), profile)


def watched_expenses_picker_context(profile):
    """What the Watched-expenses category picker needs, on Settings and
    in the welcome wizard: the expense categories in groups, the ones
    already chosen, and the button's label."""
    chosen = list(profile.watched_expenses_categories.select_related("parent"))

    if not chosen:
        button_label = "No categories chosen"
    elif len(chosen) == 1:
        button_label = chosen[0].full_name
    else:
        button_label = f"{len(chosen)} categories selected"

    return {
        "watched_category_groups": grouped_categories(
            Category.objects.filter(
                category_type=Category.CategoryType.EXPENSE, account__isnull=True
            ).select_related("parent")
        ),
        "watched_selected_values": {str(category.pk) for category in chosen},
        "watched_button_label": button_label,
    }
