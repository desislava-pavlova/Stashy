"""Accounts: opening balances, transfers between accounts and their
transfer categories, grouping, inactive accounts, the account register's
columns, the account forms, and saving and deleting an account."""

import re
from datetime import date
from decimal import Decimal
from unittest import mock

from django.urls import reverse
from django.utils import timezone

from ..forms.accounts import AccountCreateForm, AccountForm, TransferForm
from ..forms.categories import CategoryForm
from ..models import Account, Category, Payee, Profile, Reminder, Transaction, grouped_accounts
from ..services.accounts import open_account, transfer
from .base import (
    AMOUNTS_THAT_CANCEL_OUT,
    LoggedInTestCase,
    LoggedInWithAccountTestCase,
    StashTestCase,
)


class OpeningBalanceTests(LoggedInTestCase):
    def test_creating_an_account_with_an_opening_balance_makes_a_real_transaction(self):
        response = self.client.post(
            reverse("finance:account_add"),
            {
                "name": "Savings",
                "account_type": "savings",
                "currency": "EUR",
                "is_active": "on",
                "opening_balance": "500.00",
                "opening_balance_date": "01/01/2026",
            },
        )
        self.assertEqual(response.status_code, 302)
        account = Account.objects.get(name="Savings")
        self.assertEqual(account.balance, Decimal("500.00"))

        opening = Transaction.objects.get(account=account)
        self.assertEqual(opening.amount, Decimal("500.00"))
        self.assertEqual(opening.date, date(2026, 1, 1))
        self.assertEqual(opening.payee.name, Payee.OPENING_BALANCE)
        self.assertEqual(opening.category, account.transfer_category)
        self.assertEqual(opening.memo, "Opening Balance")

    def test_an_opening_balance_is_a_regular_editable_transaction(self):
        self.client.post(
            reverse("finance:account_add"),
            {
                "name": "Cash",
                "account_type": "cash",
                "currency": "EUR",
                "is_active": "on",
                "opening_balance": "20",
                "opening_balance_date": "01/01/2026",
            },
        )
        opening = Transaction.objects.get(account__name="Cash")
        response = self.client.post(
            reverse("finance:transaction_edit", args=[opening.pk]),
            {
                "account": opening.account_id,
                "date": "02/01/2026",
                "payee_name": "Opening Balance",
                "category": opening.category_id,
                "memo": "Fixed",
                "amount": "25.00",
            },
        )
        self.assertEqual(response.status_code, 302)
        opening.refresh_from_db()
        self.assertEqual(opening.amount, Decimal("25.00"))

    def test_no_opening_balance_still_makes_a_zero_dated_today_transaction(self):
        """Every new account always gets an opening balance transaction,
        even a zero one dated today when the fields are left blank."""
        self.client.post(
            reverse("finance:account_add"),
            {
                "name": "Wallet",
                "account_type": "cash",
                "currency": "EUR",
                "is_active": "on",
            },
        )
        account = Account.objects.get(name="Wallet")
        self.assertEqual(account.balance, Decimal("0.00"))
        opening = Transaction.objects.get(account=account)
        self.assertEqual(opening.amount, Decimal("0.00"))
        self.assertEqual(opening.date, timezone.localdate())
        self.assertEqual(opening.payee.name, Payee.OPENING_BALANCE)


class OpenAccountServiceTests(StashTestCase):
    """Plan 03, S15: the opening-balance rule (D1) lives in
    services/accounts.py, so every way an account comes in gets it."""

    def test_it_saves_the_account_and_makes_its_opening_balance(self):
        account = open_account(Account(name="Savings"), Decimal("500.00"), date(2026, 1, 1))

        self.assertEqual(account, Account.objects.get(name="Savings"))
        opening = Transaction.objects.get(account=account)
        self.assertEqual(opening.amount, Decimal("500.00"))
        self.assertEqual(opening.date, date(2026, 1, 1))
        self.assertEqual(opening.payee.name, Payee.OPENING_BALANCE)
        self.assertEqual(opening.category, account.transfer_category)
        self.assertEqual(opening.memo, "Opening Balance")

    def test_with_no_amount_or_date_it_is_zero_and_dated_today(self):
        account = open_account(Account(name="Wallet"))

        opening = Transaction.objects.get(account=account)
        self.assertEqual(opening.amount, Decimal("0.00"))
        self.assertEqual(opening.date, timezone.localdate())

    def test_no_account_is_saved_when_its_opening_balance_cannot_be_made(self):
        with (
            mock.patch.object(Transaction.objects, "create", side_effect=RuntimeError("full")),
            self.assertRaises(RuntimeError),
        ):
            open_account(Account(name="Savings"))

        self.assertFalse(Account.objects.filter(name="Savings").exists())


class TransferServiceTests(StashTestCase):
    """Plan 03, S15: a transfer's two legs (D7) are made in
    services/accounts.py."""

    @classmethod
    def setUpTestData(cls):
        cls.checking = Account.objects.create(name="Checking")
        cls.savings = Account.objects.create(name="Savings")

    def test_it_makes_a_payment_and_a_deposit_of_the_same_amount(self):
        payment, deposit = transfer(
            self.checking, self.savings, Decimal("25.50"), date(2026, 3, 4)
        )

        self.assertEqual((payment.account, payment.amount), (self.checking, Decimal("-25.50")))
        self.assertEqual((deposit.account, deposit.amount), (self.savings, Decimal("25.50")))
        for leg in (payment, deposit):
            self.assertEqual(leg.date, date(2026, 3, 4))
            self.assertEqual(leg.payee.name, Payee.TRANSFER_MONEY)
        self.assertEqual(payment.category, self.checking.transfer_category)
        self.assertEqual(deposit.category, self.savings.transfer_category)
        self.assertEqual(payment.memo, "Transfer to Savings")
        self.assertEqual(deposit.memo, "Transfer from Checking")

    def test_two_accounts_in_different_currencies_are_refused(self):
        dollars = Account.objects.create(name="Dollars", currency="USD")

        with self.assertRaisesMessage(ValueError, "both accounts need the same currency"):
            transfer(self.checking, dollars, Decimal("10.00"), date(2026, 3, 4))

        self.assertFalse(Transaction.objects.exists())

    def test_an_account_cannot_transfer_to_itself(self):
        with self.assertRaisesMessage(ValueError, "two different accounts"):
            transfer(self.checking, self.checking, Decimal("10.00"), date(2026, 3, 4))

        self.assertFalse(Transaction.objects.exists())

    def test_an_amount_of_zero_or_less_is_refused(self):
        """A negative amount would quietly turn the payment into a
        deposit."""
        for amount in ("0", "0.00", "-5.00"):
            with (
                self.subTest(amount=amount),
                self.assertRaisesMessage(ValueError, "an amount above zero"),
            ):
                transfer(self.checking, self.savings, Decimal(amount), date(2026, 3, 4))

        self.assertFalse(Transaction.objects.exists())

    def test_neither_leg_is_saved_when_the_second_cannot_be_made(self):
        make_leg = Transaction.objects.create
        legs = []

        def make_then_fail(**fields):
            legs.append(fields)
            if len(legs) == 2:
                raise RuntimeError("disk full")
            return make_leg(**fields)

        with (
            mock.patch.object(Transaction.objects, "create", side_effect=make_then_fail),
            self.assertRaises(RuntimeError),
        ):
            transfer(self.checking, self.savings, Decimal("10.00"), date(2026, 3, 4))

        self.assertEqual(len(legs), 2)
        self.assertFalse(Transaction.objects.exists())


class AccountFormsAndTheServicesTests(StashTestCase):
    def test_a_transfer_form_cannot_be_made_without_its_account(self):
        with self.assertRaises(TypeError):
            TransferForm()

    def test_saving_a_new_account_form_without_committing_makes_nothing(self):
        form = AccountCreateForm(
            {
                "name": "Checking",
                "account_type": "cash",
                "currency": "USD",
                "is_active": True,
                "opening_balance": "100.00",
                "opening_balance_date": "01/01/2026",
            }
        )
        self.assertTrue(form.is_valid(), form.errors)

        account = form.save(commit=False)

        self.assertIsNone(account.pk)
        self.assertFalse(Account.objects.exists())
        self.assertFalse(Transaction.objects.exists())


class TransferCategoryTests(StashTestCase):
    def test_every_account_gets_its_own_transfer_category(self):
        account = Account.objects.create(name="Checking")
        category = account.transfer_category
        self.assertEqual(category.category_type, Category.CategoryType.TRANSFER)
        self.assertTrue(category.is_system_managed)
        self.assertIn("Checking", category.name)

    def test_renaming_the_account_renames_its_transfer_category(self):
        account = Account.objects.create(name="Checking")
        account.name = "Everyday"
        account.save()
        account.transfer_category.refresh_from_db()
        self.assertIn("Everyday", account.transfer_category.name)

    def test_deleting_the_account_deletes_its_transfer_category(self):
        account = Account.objects.create(name="Checking")
        category_id = account.transfer_category.pk
        account.delete()
        self.assertFalse(Category.objects.filter(pk=category_id).exists())

    def test_category_form_rejects_a_system_managed_category(self):
        account = Account.objects.create(name="Checking")
        form = CategoryForm(
            {"name": "Renamed", "category_type": "expense"}, instance=account.transfer_category
        )
        self.assertFalse(form.is_valid())

    def test_transfer_type_is_not_an_available_choice_when_creating_a_category(self):
        form = CategoryForm()
        self.assertNotIn(
            Category.CategoryType.TRANSFER, dict(form.fields["category_type"].choices)
        )


class TransferButtonTests(LoggedInTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.checking = Account.objects.create(name="Checking")
        cls.savings = Account.objects.create(name="Savings")

    def test_transfer_creates_two_paired_transactions(self):
        response = self.client.post(
            reverse("finance:account_transfer", args=[self.checking.pk]),
            {
                "to_account": self.savings.pk,
                "amount": "100.00",
                "date": "05/01/2026",
            },
        )
        self.assertEqual(response.status_code, 302)

        out = Transaction.objects.get(account=self.checking)
        into = Transaction.objects.get(account=self.savings)
        self.assertEqual(out.amount, Decimal("-100.00"))
        self.assertEqual(into.amount, Decimal("100.00"))
        self.assertEqual(out.category, self.checking.transfer_category)
        self.assertEqual(into.category, self.savings.transfer_category)
        self.assertEqual(out.payee.name, Payee.TRANSFER_MONEY)
        self.assertEqual(out.payee_id, into.payee_id)
        self.assertIn("Savings", out.memo)
        self.assertIn("Checking", into.memo)

    def test_a_transfer_of_one_cent_goes_through(self):
        """S1: the amount's minimum was the float 0.01, which is a hair
        more than a cent, so exactly 0.01 was refused."""
        response = self.client.post(
            reverse("finance:account_transfer", args=[self.checking.pk]),
            {"to_account": self.savings.pk, "amount": "0.01", "date": "05/01/2026"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Transaction.objects.get(account=self.checking).amount, Decimal("-0.01"))
        self.assertEqual(Transaction.objects.get(account=self.savings).amount, Decimal("0.01"))

    def test_a_transfer_of_one_cent_goes_through_in_every_number_format(self):
        """S1 with a stash's number style: the style changes how amounts
        are shown, but the box still asks for 0.01 with a dot (a number
        box needs that) and still takes it."""
        url = reverse("finance:account_transfer", args=[self.checking.pk])
        for number_format in ("space_dot", "comma_dot", "dot_comma", "space_comma"):
            with self.subTest(number_format=number_format):
                profile = Profile.for_user(self.user)
                profile.number_format = number_format
                profile.save()

                page = self.client.get(url).content.decode()
                amount_box = re.search(r'<input[^>]*name="amount"[^>]*>', page).group(0)
                response = self.client.post(
                    url, {"to_account": self.savings.pk, "amount": "0.01", "date": "05/01/2026"}
                )

                self.assertIn('min="0.01"', amount_box)
                self.assertEqual(response.status_code, 302)
        self.assertEqual(
            Transaction.objects.filter(account=self.checking, amount=Decimal("-0.01")).count(), 4
        )

    def test_a_transfer_below_one_cent_is_refused_and_moves_no_money(self):
        for amount in ("0.009", "-0.01"):
            with self.subTest(amount=amount):
                response = self.client.post(
                    reverse("finance:account_transfer", args=[self.checking.pk]),
                    {"to_account": self.savings.pk, "amount": amount, "date": "05/01/2026"},
                )
                self.assertEqual(response.status_code, 200)
                self.assertIn("amount", response.context["form"].errors)
        self.assertFalse(Transaction.objects.exists())

    def test_a_transfer_of_nothing_is_refused(self):
        response = self.client.post(
            reverse("finance:account_transfer", args=[self.checking.pk]),
            {"to_account": self.savings.pk, "amount": "0.00", "date": "05/01/2026"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("amount", response.context["form"].errors)
        self.assertFalse(Transaction.objects.exists())

    def test_cannot_transfer_to_the_same_account(self):
        form_response = self.client.get(
            reverse("finance:account_transfer", args=[self.checking.pk])
        )
        options = form_response.context["form"].fields["to_account"].queryset
        self.assertNotIn(self.checking, options)


class TransferWithNowhereToGoTests(LoggedInWithAccountTestCase):
    def test_the_page_says_why_there_is_no_account_to_pick(self):
        response = self.client.get(reverse("finance:account_transfer", args=[self.account.pk]))
        self.assertContains(
            response, f"No other active {self.account.currency} account to transfer to yet."
        )


class TransferAmountLimitTests(StashTestCase):
    """The transfer form's amount: exactly one cent is the smallest
    amount (S1), and nothing under it, at it or below zero gets through.
    """

    @classmethod
    def setUpTestData(cls):
        cls.checking = Account.objects.create(name="Checking")
        cls.savings = Account.objects.create(name="Savings")

    def form(self, amount):
        data = {"to_account": self.savings.pk, "amount": amount, "date": "05/01/2026"}
        return TransferForm(data, from_account=self.checking)

    def test_one_cent_and_anything_above_it_is_accepted(self):
        for amount in ("0.01", "0.02", "1", "9999999999.99"):
            with self.subTest(amount=amount):
                form = self.form(amount)
                self.assertTrue(form.is_valid(), form.errors)

    def test_zero_a_negative_amount_and_fractions_of_a_cent_are_refused(self):
        for amount in ("0", "0.00", "-0.01", "0.009", "0.001"):
            with self.subTest(amount=amount):
                self.assertIn("amount", self.form(amount).errors)

    def test_an_amount_with_too_many_digits_is_refused(self):
        self.assertIn("amount", self.form("10000000000.00").errors)

    def test_the_message_for_too_little_names_the_limit_as_a_clean_cent(self):
        """Not 0.01000000000000000020..., which is what the float limit
        used to print."""
        self.assertEqual(
            self.form("0.00").errors["amount"],
            ["Ensure this value is greater than or equal to 0.01."],
        )


class AccountGroupingTests(StashTestCase):
    def test_groups_follow_the_liquidity_order_then_name(self):
        Account.objects.create(name="Zeta savings", account_type=Account.AccountType.SAVINGS)
        Account.objects.create(name="Alpha cash", account_type=Account.AccountType.CASH)
        Account.objects.create(name="Beta checking", account_type=Account.AccountType.DEBIT_CARD)
        Account.objects.create(
            name="Old wallet", account_type=Account.AccountType.CASH, is_active=False
        )

        groups = grouped_accounts(Account.objects.all())
        self.assertEqual(
            [g["key"] for g in groups], ["physical", "digital", "illiquid", "inactive"]
        )
        self.assertEqual([a.name for a in groups[0]["accounts"]], ["Alpha cash"])
        self.assertEqual([a.name for a in groups[-1]["accounts"]], ["Old wallet"])


class PaymentDepositColumnTests(LoggedInWithAccountTestCase):
    def test_payment_and_deposit_show_in_separate_columns(self):
        Transaction.objects.create(
            account=self.account, date=date(2026, 1, 1), amount=Decimal("-20.00")
        )
        Transaction.objects.create(
            account=self.account, date=date(2026, 1, 2), amount=Decimal("30.00")
        )
        response = self.client.get(reverse("finance:account_detail", args=[self.account.pk]))
        html = response.content.decode()
        # Payment shows unsigned (the column itself already means "money
        # out") - no "-20.00".
        self.assertIn('amount-negative">20.00', html.replace(" ", ""))
        self.assertNotIn('amount-negative">-20.00', html.replace(" ", ""))
        self.assertIn('amount-positive">30.00', html.replace(" ", ""))


class AccountRegisterStatusColumnTests(LoggedInWithAccountTestCase):
    """S38: an unreconciled row shows a plain, muted dash. It used to
    sit in a `text-bg-light` pill, which Bootstrap keeps near-white in
    dark mode, so the dash was barely visible there."""

    def register(self):
        url = reverse("finance:account_detail", args=[self.account.pk])
        return self.client.get(url).content.decode()

    def test_the_register_no_longer_uses_the_light_pill(self):
        Transaction.objects.create(
            account=self.account, date=date(2026, 1, 1), amount=Decimal("-1.00")
        )
        self.assertNotIn("text-bg-light", self.register())

    def test_an_unreconciled_row_shows_a_muted_dash_and_no_badge(self):
        Transaction.objects.create(
            account=self.account, date=date(2026, 1, 1), amount=Decimal("-1.00")
        )
        html = self.register()
        self.assertIn('<span class="text-muted">—</span>', html)
        self.assertNotIn("badge text-bg-light", html)

    def test_a_reconciled_row_keeps_its_green_pill(self):
        Transaction.objects.create(
            account=self.account, date=date(2026, 1, 1), amount=Decimal("-1.00"), reconciled=True
        )
        self.assertIn('<span class="badge text-bg-success">R</span>', self.register())


class AccountRegisterPagingTests(LoggedInWithAccountTestCase):
    """8.11: the register has no date range, so it follows the
    Transactions page's rule for an open range: 1,000 rows per page, and
    the count covers every page."""

    def test_a_long_register_has_pages_and_the_count_covers_them_all(self):
        Transaction.objects.bulk_create(
            Transaction(account=self.account, date=date(2026, 1, 1), amount=Decimal("-1.00"))
            for _ in range(1001)
        )
        url = reverse("finance:account_detail", args=[self.account.pk])
        first, second = self.client.get(url), self.client.get(url, {"page": 2})
        self.assertEqual(len(first.context["transactions"]), 1000)
        self.assertEqual(len(second.context["transactions"]), 1)
        for response in (first, second):
            self.assertContains(response, "1\xa0001 transactions")
        self.assertContains(second, 'aria-current="page"><span class="page-link">2</span>')

    def test_a_short_register_has_no_page_links(self):
        Transaction.objects.create(
            account=self.account, date=date(2026, 1, 1), amount=Decimal("-1.00")
        )
        response = self.client.get(reverse("finance:account_detail", args=[self.account.pk]))
        self.assertContains(response, "1 transaction")
        self.assertNotContains(response, 'class="pagination')


class AccountFormNotesSizeTests(StashTestCase):
    def test_notes_widget_is_two_rows(self):
        form = AccountForm()
        self.assertEqual(form.fields["notes"].widget.attrs.get("rows"), 2)


class InactiveAccountBalanceValidationTests(LoggedInTestCase):
    def test_cannot_deactivate_an_account_with_a_nonzero_balance(self):
        account = Account.objects.create(name="Checking")
        Transaction.objects.create(account=account, date=date(2026, 1, 1), amount=Decimal("50.00"))
        form = AccountForm(
            {
                "name": "Checking",
                "account_type": "cash",
                "currency": "USD",
                "institution": "",
                "is_active": False,
                "notes": "",
            },
            instance=account,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("is_active", form.errors)

    def test_can_deactivate_an_account_with_a_zero_balance(self):
        account = Account.objects.create(name="Checking")
        Transaction.objects.create(account=account, date=date(2026, 1, 1), amount=Decimal("50.00"))
        Transaction.objects.create(
            account=account, date=date(2026, 1, 2), amount=Decimal("-50.00")
        )
        form = AccountForm(
            {
                "name": "Checking",
                "account_type": "cash",
                "currency": "USD",
                "institution": "",
                "is_active": False,
                "notes": "",
            },
            instance=account,
        )
        self.assertTrue(form.is_valid())

    def test_can_deactivate_an_account_with_no_transactions_at_all(self):
        account = Account.objects.create(name="Checking")
        form = AccountForm(
            {
                "name": "Checking",
                "account_type": "cash",
                "currency": "USD",
                "institution": "",
                "is_active": False,
                "notes": "",
            },
            instance=account,
        )
        self.assertTrue(form.is_valid())

    def test_a_new_account_cannot_start_inactive_with_an_opening_balance(self):
        form = AccountCreateForm(
            {
                "name": "Checking",
                "account_type": "cash",
                "currency": "USD",
                "institution": "",
                "is_active": False,
                "notes": "",
                "opening_balance": "100.00",
                "opening_balance_date": "01/01/2026",
            }
        )
        self.assertFalse(form.is_valid())

    def test_a_new_account_can_start_inactive_with_no_opening_balance(self):
        form = AccountCreateForm(
            {
                "name": "Checking",
                "account_type": "cash",
                "currency": "USD",
                "institution": "",
                "is_active": False,
                "notes": "",
                "opening_balance": "",
                "opening_balance_date": "",
            }
        )
        self.assertTrue(form.is_valid())


class AccountDeleteTests(LoggedInWithAccountTestCase):
    def test_confirmation_counts_everything_that_would_be_deleted(self):
        for day in range(1, 4):
            Transaction.objects.create(
                account=self.account, date=date(2026, 1, day), amount=Decimal("-1.00")
            )
        Reminder.objects.create(
            account=self.account, amount=Decimal("500.00"), next_due_date=date(2026, 2, 1)
        )
        response = self.client.get(reverse("finance:account_delete", args=[self.account.pk]))
        self.assertContains(response, "3 transactions")
        self.assertContains(response, "1 reminder")

    def test_empty_account_shows_no_data_loss_warning(self):
        response = self.client.get(reverse("finance:account_delete", args=[self.account.pk]))
        self.assertNotContains(response, "will also delete")


class AccountSaveTests(StashTestCase):
    """6.1 (F12): only a new account or a new name touches its transfer
    category."""

    @classmethod
    def setUpTestData(cls):
        cls.account = Account.objects.create(name="Wallet")

    def test_a_new_account_gets_its_transfer_category(self):
        self.assertEqual(self.account.transfer_category.name, "[Wallet]")

    def test_an_update_fields_save_without_the_name_skips_the_transfer_category(self):
        self.account.is_active = False
        with mock.patch.object(Account, "ensure_transfer_category") as ensure:
            self.account.save(update_fields=["is_active"])
        ensure.assert_not_called()

    def test_a_full_save_with_the_same_name_skips_it(self):
        account = Account.objects.get(pk=self.account.pk)
        account.notes = "Pocket money"
        with mock.patch.object(Account, "ensure_transfer_category") as ensure:
            account.save()
        ensure.assert_not_called()

    def test_a_rename_renames_the_transfer_category(self):
        account = Account.objects.get(pk=self.account.pk)
        account.name = "Piggy bank"
        account.save()
        self.assertEqual(Category.objects.get(account=account).name, "[Piggy bank]")

    def test_a_rename_through_update_fields_renames_it_too(self):
        self.account.name = "Piggy bank"
        self.account.save(update_fields=["name"])
        self.assertEqual(Category.objects.get(account=self.account).name, "[Piggy bank]")

    def test_a_second_save_after_a_rename_skips_it(self):
        self.account.name = "Piggy bank"
        self.account.save()
        with mock.patch.object(Account, "ensure_transfer_category") as ensure:
            self.account.save()
        ensure.assert_not_called()


class BalanceRoundingTests(LoggedInWithAccountTestCase):
    """SQLite adds decimals as floats, so -0.10, -0.20 and 0.30 come
    back as a tiny negative number. A balance shows exactly 0.00, never
    -0.00."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        for amount in AMOUNTS_THAT_CANCEL_OUT:
            Transaction.objects.create(
                account=cls.account, date=date(2026, 1, 5), amount=Decimal(amount)
            )

    def test_amounts_that_cancel_out_give_a_plain_zero(self):
        self.assertEqual(str(self.account.balance), "0.00")

    def test_so_does_a_balance_computed_with_the_account_list(self):
        account = Account.objects.with_balances().get(pk=self.account.pk)
        self.assertEqual(str(account.balance), "0.00")

    def test_a_balance_that_is_not_zero_has_exactly_two_decimals(self):
        # Added as floats these come to 0.6000000000000001.
        other = Account.objects.create(name="Savings")
        for amount in ("0.10", "0.20", "0.30"):
            Transaction.objects.create(
                account=other, date=date(2026, 1, 5), amount=Decimal(amount)
            )
        self.assertEqual(str(other.balance), "0.60")
        self.assertEqual(str(Account.objects.with_balances().get(pk=other.pk).balance), "0.60")

    def test_an_account_with_no_transactions_has_a_balance_of_0_00_both_ways(self):
        empty = Account.objects.create(name="Empty")
        self.assertEqual(str(empty.balance), "0.00")
        self.assertEqual(str(Account.objects.with_balances().get(pk=empty.pk).balance), "0.00")
