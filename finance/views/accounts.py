"""The accounts pages: the list with net worth, an account's register,
add/edit/delete, and the Transfer and Reconcile flows that start from an
account. The rules live in `services/accounts.py` (the opening
balance, a transfer), `services/reconciliation.py` and the models; a
view reads the request and picks the template.
"""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.html import format_html
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .. import regional
from ..currency import SUFFIX_CURRENCIES, format_money
from ..forms.accounts import (
    AccountCreateForm,
    AccountForm,
    ReconcileFinishForm,
    ReconcileStartForm,
    TransferForm,
)
from ..limits import MAX_AMOUNT
from ..markup import item_name
from ..models import Account, grouped_accounts
from ..money import ZERO
from ..services import reconciliation
from ..services.rates import convert_balances
from ..tips import ACCOUNT_TIPS
from ._helpers import AMOUNT_SORT_COLUMNS, CancelLinkMixin, apply_sort, paged


class AccountListView(ListView):
    model = Account
    template_name = "finance/accounts/account_list.html"
    context_object_name = "accounts"

    def get_queryset(self):
        return Account.objects.with_balances()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        main_currency = self.request.stashy_profile.main_currency
        net_worth, missing_rates = convert_balances(ctx["accounts"], main_currency)
        ctx["net_worth"] = net_worth
        ctx["main_currency"] = main_currency
        ctx["missing_rates"] = missing_rates
        ctx["groups"] = grouped_accounts(ctx["accounts"])
        return ctx


ACCOUNT_REGISTER_SORT_FIELDS = {
    "date": ["date", "transaction_number"],
    "num": ["transaction_number"],
    "payee": ["payee__name_key"],
    "category": ["category__name_key"],
    "memo": ["memo"],
    **AMOUNT_SORT_COLUMNS,
}


def account_detail(request, pk):
    account = get_object_or_404(Account, pk=pk)
    transactions = account.transactions.select_related("category__parent", "payee")
    transactions, sort, sort_next = apply_sort(request, transactions, ACCOUNT_REGISTER_SORT_FIELDS)
    # The register has no date range - it always shows the account's
    # whole history - so it follows the Transactions page's rule for an
    # open range and splits into pages.
    rows, page_obj = paged(request, transactions, split=True)

    context = {
        "account": account,
        "transactions": rows,
        "page_obj": page_obj,
        "transaction_count": page_obj.paginator.count,
        "sort": sort,
        "sort_next": sort_next,
    }
    return render(request, "finance/accounts/account_detail.html", context)


class AccountCreateView(CancelLinkMixin, CreateView):
    model = Account
    form_class = AccountCreateForm
    template_name = "finance/form_page.html"
    success_url = reverse_lazy("finance:account_list")
    extra_context = {"title": "Add account", "tips": ACCOUNT_TIPS}


class AccountUpdateView(CancelLinkMixin, UpdateView):
    model = Account
    form_class = AccountForm
    template_name = "finance/form_page.html"
    success_url = reverse_lazy("finance:account_list")
    extra_context = {"title": "Edit account", "tips": ACCOUNT_TIPS}


class AccountDeleteView(CancelLinkMixin, DeleteView):
    model = Account
    template_name = "finance/accounts/account_confirm_delete.html"
    success_url = reverse_lazy("finance:account_list")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        account = self.object
        ctx["transaction_count"] = account.transactions.count()
        ctx["reminder_count"] = account.reminders.count()
        ctx["import_batch_count"] = account.import_batches.count()
        return ctx


def account_transfer(request, pk):
    """The account page's Transfer button (D7): moves money between two
    accounts as a paired transaction."""
    account = get_object_or_404(Account, pk=pk)

    if request.method == "POST":
        form = TransferForm(request.POST, from_account=account)
        if form.is_valid():
            form.save()
            amount = format_money(form.cleaned_data["amount"], account.currency)
            to_account = item_name(form.cleaned_data["to_account"].name)
            messages.success(request, format_html("Transferred {} to {}.", amount, to_account))
            return redirect("finance:account_detail", pk=account.pk)
    else:
        form = TransferForm(from_account=account)

    context = {"form": form, "account": account}
    return render(request, "finance/accounts/transfer_form.html", context)


def _reconcile_review_context(account, statement_date, statement_balance, checked_ids=None):
    opening_balance = account.reconciled_balance()
    candidates = list(
        account.transactions.filter(reconciled=False, date__lte=statement_date).order_by(
            "date", "transaction_number"
        )
    )

    if checked_ids is None:
        # First visit to the checklist starts with nothing checked - use
        # "Mark all" if the statement covers everything. A retry after
        # an unaccepted-difference error always passes the exact set
        # actually submitted instead, even if that's empty.
        checked_ids = set()
    for txn in candidates:
        txn.was_checked = str(txn.pk) in checked_ids

    deposits = [t for t in candidates if t.amount > 0]
    payments = [t for t in candidates if t.amount < 0]
    return {
        "account": account,
        "statement_date": statement_date,
        "statement_balance": statement_balance,
        "opening_balance": opening_balance,
        "currency_is_suffix": account.currency in SUFFIX_CURRENCIES,
        "deposits": deposits,
        "payments": payments,
        "deposits_total": sum((t.amount for t in deposits), ZERO),
        "payments_total": sum((t.amount for t in payments), ZERO),
    }


def _reconcile_refusal(error, account):
    """What the review page says when a reconciliation is refused."""
    if isinstance(error, reconciliation.AmountTooBigError):
        figure = format_money(error.amount, account.currency)
        largest = format_money(MAX_AMOUNT, account.currency)
        return (
            f"A figure in that reconciliation, {figure}, is more than Stashy can store "
            f"({largest}). It is the difference to your statement, or the balance this "
            "account already has reconciled: check the statement balance for a typo."
        )
    return (
        f"That leaves a difference of {format_money(error.difference, account.currency)} — "
        "check the box to accept it and create an adjustment, or fix your selections."
    )


def _reconcile_start_context(account, form):
    """The first step's page, where the statement's date and balance are
    typed."""
    return {
        "account": account,
        "form": form,
        "opening_balance": account.reconciled_balance(),
    }


def _reconcile_finish(request, account):
    """The second step's POST: reconcile what was checked, or say why it
    can't be and show the checklist again."""
    finish_form = ReconcileFinishForm(request.POST, account=account)
    if not finish_form.is_valid():
        # Only a tampered or half-sent page gets here (the fields
        # are hidden), or one whose transactions were reconciled
        # elsewhere meanwhile - start over from step 1.
        messages.error(
            request,
            "Something in that reconciliation didn't come through. Please start it again.",
        )
        context = _reconcile_start_context(account, ReconcileStartForm())
        return render(request, "finance/accounts/account_reconcile_start.html", context)

    statement_date = finish_form.cleaned_data["statement_date"]
    statement_balance = finish_form.cleaned_data["statement_balance"]
    checked = list(finish_form.cleaned_data["transaction"])
    try:
        reconciliation.reconcile(
            account,
            statement_date,
            statement_balance,
            checked,
            accept_difference=finish_form.cleaned_data["accept_difference"],
        )
    except (
        reconciliation.UnacceptedDifferenceError,
        reconciliation.AmountTooBigError,
    ) as error:
        messages.error(request, _reconcile_refusal(error, account))
        checked_ids = {str(t.pk) for t in checked}
        context = _reconcile_review_context(
            account, statement_date, statement_balance, checked_ids
        )
        return render(request, "finance/accounts/account_reconcile_review.html", context)

    message = format_html(
        "{} is reconciled up to {}.",
        item_name(account.name),
        regional.format_date(statement_date),
    )
    messages.success(request, message)
    return redirect("finance:account_detail", pk=account.pk)


def account_reconcile(request, pk):
    """The account page's Reconcile button: a Quicken-style two-step
    flow - state the statement's ending balance and date, then check off
    the transactions it covers."""
    account = get_object_or_404(Account, pk=pk)

    if request.method == "POST":
        if request.POST.get("stage") == "finish":
            return _reconcile_finish(request, account)

        start_form = ReconcileStartForm(request.POST)
        if start_form.is_valid():
            statement_date = start_form.cleaned_data["statement_date"]
            statement_balance = start_form.cleaned_data["statement_balance"]
            context = _reconcile_review_context(account, statement_date, statement_balance)
            return render(request, "finance/accounts/account_reconcile_review.html", context)
    else:
        start_form = ReconcileStartForm()

    context = _reconcile_start_context(account, start_form)
    return render(request, "finance/accounts/account_reconcile_start.html", context)
