"""The words models give themselves for a sentence (`readable_name`)."""

from datetime import date
from decimal import Decimal

from ..models import Account, Category, Payee, Reminder, Transaction
from ..services.accounts import open_account, transfer
from .base import StashTestCase


class ReadableNameTests(StashTestCase):
    """R20: items named in words, for sentences. __str__ stays short."""

    @classmethod
    def setUpTestData(cls):
        cls.checking = Account.objects.create(name="Checking", currency="EUR")
        cls.savings = Account.objects.create(name="Savings", currency="EUR")
        food = Category.objects.create(name="Food", category_type=Category.CategoryType.EXPENSE)
        cls.groceries = food.create_subcategory("Groceries")
        cls.lidl = Payee.objects.create(name="Lidl")

    def name_of(self, amount, **fields):
        fields.setdefault("account", self.checking)
        return Transaction.objects.create(
            date=date(2026, 11, 5), amount=Decimal(amount), **fields
        ).readable_name

    def test_money_out_is_to_the_payee_and_money_in_is_from_it(self):
        self.assertEqual(self.name_of("-34.47", payee=self.lidl), "34.47 € to Lidl on 05/11/2026")
        self.assertEqual(
            self.name_of("1200", payee=self.lidl), "1\xa0200.00 € from Lidl on 05/11/2026"
        )

    def test_without_a_payee_the_category_or_else_the_account_says_what_it_was(self):
        self.assertEqual(
            self.name_of("-34.47", category=self.groceries),
            "34.47 € for Food > Groceries on 05/11/2026",
        )
        self.assertEqual(self.name_of("-34.47"), "34.47 € in Checking on 05/11/2026")

    def test_each_leg_of_a_transfer_names_the_other_account(self):
        payment, deposit = transfer(self.checking, self.savings, Decimal("100"), date(2026, 11, 5))

        self.assertEqual(payment.readable_name, "100.00 € transfer to Savings on 05/11/2026")
        self.assertEqual(deposit.readable_name, "100.00 € transfer from Checking on 05/11/2026")

    def test_a_transfer_is_still_named_after_a_rename_and_an_edited_memo(self):
        payment, _deposit = transfer(
            self.checking, self.savings, Decimal("100"), date(2026, 11, 5)
        )
        self.savings.name = "Rainy day"
        self.savings.save()
        payment.memo = "For the roof"
        payment.save()

        self.assertEqual(payment.readable_name, "100.00 € transfer to Rainy day on 05/11/2026")

    def test_an_opening_balance_names_its_account(self):
        account = open_account(Account(name="Cash", currency="EUR"), Decimal("500"))

        opening = account.transactions.get()

        self.assertEqual(opening.readable_name, "opening balance of Cash, 500.00 €")

    def test_a_reminder_and_its_series_leave_out_what_is_missing(self):
        due = date(2026, 11, 5)
        full = Reminder(
            account=self.checking, payee=self.lidl, category=self.groceries, next_due_date=due
        )
        self.assertEqual(
            full.readable_name, "reminder for Lidl on 05/11/2026 for Food > Groceries"
        )
        self.assertEqual(full.series_name, "all reminders for Lidl for Food > Groceries")
        bare = Reminder(account=self.checking, next_due_date=due)
        self.assertEqual(bare.readable_name, "reminder on 05/11/2026")
        self.assertEqual(bare.series_name, "all reminders here")
