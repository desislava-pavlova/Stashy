"""Report maths in finance/reporting.py: totals per category and period,
averages, date ranges, currency conversion and net worth, plus the
TransactionQuerySet filters every report starts from."""

from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.db import connections
from django.test import SimpleTestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from .. import reporting
from ..forms.filters import DateRangeFilterForm
from ..models import Account, Category, ExchangeRate, Transaction
from ..reporting import income_and_spending, spending_tree
from ..services.rates import RateTable
from .base import LoggedInWithAccountTestCase, StashTestCase, create_accounts_with_a_transaction


EXPENSE, INCOME = Category.CategoryType.EXPENSE, Category.CategoryType.INCOME


def _mondays(start, end):
    """The Monday of every week touched by [start, end]."""
    monday = start - timedelta(days=start.weekday())
    while monday <= end:
        yield monday
        monday += timedelta(days=7)


class CategoryTotalsTests(LoggedInWithAccountTestCase):
    """Every report's shared rules, through the Spending and Income
    charts' totals."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.groceries = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        cls.salary = Category.objects.create(
            name="Salary", category_type=Category.CategoryType.INCOME
        )
        cls.other_account = Account.objects.create(name="Savings")

    def test_expense_only_returns_positive_magnitudes_sorted_biggest_first(self):
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 5),
            category=self.groceries,
            amount=Decimal("-30.00"),
        )
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 6),
            category=self.groceries,
            amount=Decimal("-90.00"),
        )
        rows = reporting.category_totals_top_level(
            date(2026, 1, 1), date(2026, 1, 31), expense_only=True
        )
        self.assertEqual(
            rows,
            [{"category_id": self.groceries.pk, "name": "Groceries", "total": Decimal("120.00")}],
        )

    def test_signed_totals_span_income_and_expense_sorted_low_to_high(self):
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 5),
            category=self.groceries,
            amount=Decimal("-30.00"),
        )
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 6),
            category=self.salary,
            amount=Decimal("2000.00"),
        )
        rows = reporting.category_totals_top_level(date(2026, 1, 1), date(2026, 1, 31))
        self.assertEqual([r["name"] for r in rows], ["Groceries", "Salary"])
        self.assertEqual(rows[0]["total"], Decimal("-30.00"))
        self.assertEqual(rows[1]["total"], Decimal("2000.00"))

    def test_transfers_are_excluded(self):
        transfer_category = self.account.ensure_transfer_category()
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 5),
            category=transfer_category,
            amount=Decimal("-100.00"),
        )
        rows = reporting.category_totals_top_level(date(2026, 1, 1), date(2026, 1, 31))
        self.assertEqual(rows, [])

    def test_account_filter_limits_to_one_account(self):
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 5),
            category=self.groceries,
            amount=Decimal("-30.00"),
        )
        Transaction.objects.create(
            account=self.other_account,
            date=date(2026, 1, 6),
            category=self.groceries,
            amount=Decimal("-15.00"),
        )
        rows = reporting.category_totals_top_level(
            date(2026, 1, 1), date(2026, 1, 31), expense_only=True, account=self.account
        )
        self.assertEqual(
            rows,
            [{"category_id": self.groceries.pk, "name": "Groceries", "total": Decimal("30.00")}],
        )

    def test_a_positive_amount_in_an_expense_category_just_nets_against_it_not_income(self):
        """Phase 13 R1: the category's type alone decides income vs.
        spending, never the amount's sign - a refund (a positive amount
        under an expense category) nets against that category's own
        total instead of counting as income anywhere."""
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 5),
            category=self.groceries,
            amount=Decimal("-100.00"),
        )
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 6),
            category=self.groceries,
            amount=Decimal("30.00"),
        )
        rows = reporting.category_totals_top_level(
            date(2026, 1, 1), date(2026, 1, 31), expense_only=True
        )
        self.assertEqual(
            rows,
            [{"category_id": self.groceries.pk, "name": "Groceries", "total": Decimal("70.00")}],
        )
        totals = reporting.income_and_spending(date(2026, 1, 1), date(2026, 1, 31))
        self.assertEqual(totals["income"], Decimal("0.00"))

    def test_uncategorized_transactions_are_excluded(self):
        Transaction.objects.create(
            account=self.account, date=date(2026, 1, 5), amount=Decimal("-30.00")
        )
        rows = reporting.category_totals_top_level(date(2026, 1, 1), date(2026, 1, 31))
        self.assertEqual(rows, [])


class CategoryTotalsVsAverageTests(LoggedInWithAccountTestCase):
    """The average is always over periods the same length as the given
    [start, end] range - a 31-day range averages over 31-day periods
    immediately preceding it, not calendar months, so these use fixed
    dates rather than "today" to keep period boundaries exact and
    reproducible. `periods` is built with the untrimmed
    reporting.vs_average_periods() (earliest-date trimming comes on top
    of this - see trimmed_average_periods() and
    TrimmedAveragePeriodsTests below)."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.groceries = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        cls.start, cls.end = date(2026, 3, 1), date(2026, 3, 31)  # 31 days

    def test_current_period_total_and_trailing_average(self):
        Transaction.objects.create(
            account=self.account,
            date=self.start,
            category=self.groceries,
            amount=Decimal("-50.00"),
        )
        period_1_end = self.start - timedelta(days=1)  # 2026-02-28
        period_1_start = period_1_end - timedelta(days=30)  # 2026-01-29
        period_2_end = period_1_start - timedelta(days=1)  # 2026-01-28
        Transaction.objects.create(
            account=self.account,
            date=period_1_start,
            category=self.groceries,
            amount=Decimal("-100.00"),
        )
        Transaction.objects.create(
            account=self.account,
            date=period_2_end,
            category=self.groceries,
            amount=Decimal("-300.00"),
        )

        periods = reporting.vs_average_periods(self.start, self.end, 2)
        rows = reporting.category_totals_vs_average(
            self.start, self.end, periods, expense_only=True
        )
        row = next(r for r in rows if r["name"] == "Groceries")
        self.assertEqual(row["current"], Decimal("50.00"))
        self.assertEqual(row["average"], Decimal("200.00"))

    def test_average_uses_periods_the_same_length_as_the_current_range(self):
        # A 10-day range looks back in 10-day chunks, not calendar
        # months.
        start, end = date(2026, 3, 1), date(2026, 3, 10)
        Transaction.objects.create(
            account=self.account, date=start, category=self.groceries, amount=Decimal("-10.00")
        )
        # Falls inside the immediately-preceding 10-day period
        # (2026-02-19 .. 2026-02-28).
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 2, 25),
            category=self.groceries,
            amount=Decimal("-40.00"),
        )
        # Falls just outside that window, so it must not count toward
        # the average.
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 2, 18),
            category=self.groceries,
            amount=Decimal("-999.00"),
        )

        periods = reporting.vs_average_periods(start, end, 1)
        rows = reporting.category_totals_vs_average(start, end, periods, expense_only=True)
        row = next(r for r in rows if r["name"] == "Groceries")
        self.assertEqual(row["average"], Decimal("40.00"))

    def test_period_with_no_activity_for_a_category_counts_as_zero(self):
        """Phase 13 R4: a period with no activity for a category counts
        as zero toward its average, not skipped - 2 periods back, one
        with 0 and one with -20.00, averages to -10."""
        Transaction.objects.create(
            account=self.account,
            date=self.start,
            category=self.groceries,
            amount=Decimal("-30.00"),
        )
        period_1_start = self.start - timedelta(days=31)
        Transaction.objects.create(
            account=self.account,
            date=period_1_start,
            category=self.groceries,
            amount=Decimal("-20.00"),
        )
        # The 2nd trailing period gets no transaction at all - still
        # divides by 2, not 1.
        periods = reporting.vs_average_periods(self.start, self.end, 2)
        rows = reporting.category_totals_vs_average(
            self.start, self.end, periods, expense_only=True
        )
        row = next(r for r in rows if r["name"] == "Groceries")
        self.assertEqual(row["average"], Decimal("10.00"))

    def test_with_no_earlier_periods_there_is_no_average(self):
        # Nothing to compare with at all - no average, and the chart
        # draws no dot. (A category that merely had no activity in
        # existing earlier periods averages 0: plan 04 R6.)
        Transaction.objects.create(
            account=self.account,
            date=self.start,
            category=self.groceries,
            amount=Decimal("-20.00"),
        )
        rows = reporting.category_totals_vs_average(self.start, self.end, [], expense_only=True)
        row = next(r for r in rows if r["name"] == "Groceries")
        self.assertEqual(row["current"], Decimal("20.00"))
        self.assertIsNone(row["average"])

    def test_signed_version_keeps_income_positive_and_expense_negative(self):
        salary = Category.objects.create(name="Salary", category_type=Category.CategoryType.INCOME)
        Transaction.objects.create(
            account=self.account, date=self.start, category=salary, amount=Decimal("2000.00")
        )
        Transaction.objects.create(
            account=self.account,
            date=self.start,
            category=self.groceries,
            amount=Decimal("-50.00"),
        )
        periods = reporting.vs_average_periods(self.start, self.end, 3)
        rows = reporting.category_totals_vs_average(self.start, self.end, periods)
        by_name = {r["name"]: r["current"] for r in rows}
        self.assertEqual(by_name["Salary"], Decimal("2000.00"))
        self.assertEqual(by_name["Groceries"], Decimal("-50.00"))

    def test_account_filter_applies_to_both_the_current_and_average_sides(self):
        other_account = Account.objects.create(name="Savings")
        Transaction.objects.create(
            account=self.account,
            date=self.start,
            category=self.groceries,
            amount=Decimal("-50.00"),
        )
        Transaction.objects.create(
            account=other_account,
            date=self.start,
            category=self.groceries,
            amount=Decimal("-999.00"),
        )
        period_1_start = self.start - timedelta(days=31)
        Transaction.objects.create(
            account=self.account,
            date=period_1_start,
            category=self.groceries,
            amount=Decimal("-30.00"),
        )
        Transaction.objects.create(
            account=other_account,
            date=period_1_start,
            category=self.groceries,
            amount=Decimal("-999.00"),
        )

        periods = reporting.vs_average_periods(self.start, self.end, 1)
        rows = reporting.category_totals_vs_average(
            self.start, self.end, periods, expense_only=True, account=self.account
        )
        row = next(r for r in rows if r["name"] == "Groceries")
        self.assertEqual(row["current"], Decimal("50.00"))
        self.assertEqual(row["average"], Decimal("30.00"))


class CategoryTotalsTopLevelTests(LoggedInWithAccountTestCase):
    def test_subcategory_amount_rolls_up_into_its_top_level_parent(self):
        groceries = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        supermarket = Category.objects.create(
            name="Supermarket", parent=groceries, category_type=Category.CategoryType.EXPENSE
        )
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 5),
            category=groceries,
            amount=Decimal("-20.00"),
        )
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 6),
            category=supermarket,
            amount=Decimal("-30.00"),
        )

        rows = reporting.category_totals_top_level(
            date(2026, 1, 1), date(2026, 1, 31), expense_only=True
        )
        self.assertEqual(
            rows, [{"category_id": groceries.pk, "name": "Groceries", "total": Decimal("50.00")}]
        )

    def test_signed_version_keeps_income_and_expense_separate_top_level_rows(self):
        groceries = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        salary = Category.objects.create(name="Salary", category_type=Category.CategoryType.INCOME)
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 5),
            category=groceries,
            amount=Decimal("-20.00"),
        )
        Transaction.objects.create(
            account=self.account, date=date(2026, 1, 6), category=salary, amount=Decimal("2000.00")
        )
        rows = reporting.category_totals_top_level(date(2026, 1, 1), date(2026, 1, 31))
        by_name = {r["name"]: r["total"] for r in rows}
        self.assertEqual(by_name["Groceries"], Decimal("-20.00"))
        self.assertEqual(by_name["Salary"], Decimal("2000.00"))

    def test_income_only_returns_positive_magnitudes_sorted_biggest_first(self):
        salary = Category.objects.create(name="Salary", category_type=Category.CategoryType.INCOME)
        gift = Category.objects.create(name="Gifts", category_type=Category.CategoryType.INCOME)
        Transaction.objects.create(
            account=self.account, date=date(2026, 1, 5), category=salary, amount=Decimal("2000.00")
        )
        Transaction.objects.create(
            account=self.account, date=date(2026, 1, 6), category=gift, amount=Decimal("50.00")
        )
        rows = reporting.category_totals_top_level(
            date(2026, 1, 1), date(2026, 1, 31), income_only=True
        )
        self.assertEqual([r["name"] for r in rows], ["Salary", "Gifts"])


class PeriodBucketTests(SimpleTestCase):
    def test_month_label(self):
        _key, label = reporting.period_bucket(date(2026, 3, 15), "month")
        self.assertEqual(label, "Mar 2026")

    def test_quarter_label(self):
        _key, label = reporting.period_bucket(date(2026, 8, 1), "quarter")
        self.assertEqual(label, "Q3 2026")

    def test_half_year_label(self):
        self.assertEqual(reporting.period_bucket(date(2026, 2, 1), "half_year")[1], "H1 2026")
        self.assertEqual(reporting.period_bucket(date(2026, 9, 1), "half_year")[1], "H2 2026")

    def test_year_label(self):
        self.assertEqual(reporting.period_bucket(date(2026, 1, 1), "year")[1], "2026")

    def test_same_month_different_days_share_a_bucket_key(self):
        key1, _ = reporting.period_bucket(date(2026, 3, 1), "month")
        key2, _ = reporting.period_bucket(date(2026, 3, 31), "month")
        self.assertEqual(key1, key2)


class CategoryReportRowsTests(LoggedInWithAccountTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.groceries = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        cls.supermarket = Category.objects.create(
            name="Supermarket", parent=cls.groceries, category_type=Category.CategoryType.EXPENSE
        )
        cls.salary = Category.objects.create(
            name="Salary", category_type=Category.CategoryType.INCOME
        )

    def test_parent_rolls_up_its_subcategory_total(self):
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 5),
            category=self.groceries,
            amount=Decimal("-20.00"),
        )
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 6),
            category=self.supermarket,
            amount=Decimal("-30.00"),
        )
        table = reporting.category_report_rows(
            date(2026, 1, 1), date(2026, 1, 31), expense_only=True
        )
        rows = table["groups"][0]["rows"]
        parent_row = next(r for r in rows if r["name"] == "Groceries")
        child_row = next(r for r in rows if r["name"] == "Supermarket")
        self.assertEqual(parent_row["total"], Decimal("50.00"))
        self.assertFalse(parent_row["is_child"])
        self.assertEqual(child_row["total"], Decimal("30.00"))
        self.assertTrue(child_row["is_child"])

    def test_subcategory_appears_right_after_its_parent(self):
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 5),
            category=self.supermarket,
            amount=Decimal("-10.00"),
        )
        table = reporting.category_report_rows(
            date(2026, 1, 1), date(2026, 1, 31), expense_only=True
        )
        names = [r["name"] for r in table["groups"][0]["rows"]]
        self.assertEqual(names, ["Groceries", "Supermarket"])

    def test_income_group_comes_before_expense_group(self):
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 5),
            category=self.groceries,
            amount=Decimal("-20.00"),
        )
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 6),
            category=self.salary,
            amount=Decimal("2000.00"),
        )
        table = reporting.category_report_rows(date(2026, 1, 1), date(2026, 1, 31))
        self.assertEqual([g["name"] for g in table["groups"]], ["Income", "Expense"])

    def test_grand_total_counts_each_top_level_category_once(self):
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 5),
            category=self.groceries,
            amount=Decimal("-20.00"),
        )
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 6),
            category=self.supermarket,
            amount=Decimal("-30.00"),
        )
        table = reporting.category_report_rows(
            date(2026, 1, 1), date(2026, 1, 31), expense_only=True
        )
        # Not -20 + -30 + -50 (which would double count the rolled-up
        # parent) - just -50.
        self.assertEqual(table["totals"]["total"], Decimal("50.00"))

    def test_no_subtotal_gives_a_single_value_and_no_period_columns(self):
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 5),
            category=self.groceries,
            amount=Decimal("-20.00"),
        )
        table = reporting.category_report_rows(
            date(2026, 1, 1), date(2026, 1, 31), expense_only=True
        )
        self.assertEqual(table["periods"], [])
        row = table["groups"][0]["rows"][0]
        self.assertEqual(row["values"], [Decimal("20.00")])

    def test_subtotal_by_month_splits_into_one_column_per_month_plus_a_total(self):
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 5),
            category=self.groceries,
            amount=Decimal("-20.00"),
        )
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 2, 5),
            category=self.groceries,
            amount=Decimal("-30.00"),
        )
        table = reporting.category_report_rows(
            date(2026, 1, 1), date(2026, 2, 28), subtotal="month", expense_only=True
        )
        self.assertEqual(table["periods"], ["Jan 2026", "Feb 2026"])
        row = table["groups"][0]["rows"][0]
        self.assertEqual(row["values"], [Decimal("20.00"), Decimal("30.00")])
        self.assertEqual(row["total"], Decimal("50.00"))

    def test_empty_period_returns_no_groups_and_no_totals(self):
        table = reporting.category_report_rows(
            date(2026, 1, 1), date(2026, 1, 31), expense_only=True
        )
        self.assertEqual(table["groups"], [])
        self.assertIsNone(table["totals"])

    def test_category_ids_restricts_to_that_set(self):
        other = Category.objects.create(name="Rent", category_type=Category.CategoryType.EXPENSE)
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 5),
            category=self.groceries,
            amount=Decimal("-20.00"),
        )
        Transaction.objects.create(
            account=self.account, date=date(2026, 1, 6), category=other, amount=Decimal("-500.00")
        )
        table = reporting.category_report_rows(
            date(2026, 1, 1),
            date(2026, 1, 31),
            expense_only=True,
            category_ids=[self.groceries.pk, self.supermarket.pk],
        )
        names = [r["name"] for group in table["groups"] for r in group["rows"]]
        self.assertEqual(names, ["Groceries"])


class CategoryVsAverageReportRowsTests(LoggedInWithAccountTestCase):
    def test_difference_is_current_minus_average(self):
        groceries = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        start, end = date(2026, 3, 1), date(2026, 3, 31)
        period_start = start - timedelta(days=31)  # 2026-01-29, the same 31-day period back
        Transaction.objects.create(
            account=self.account, date=start, category=groceries, amount=Decimal("-50.00")
        )
        Transaction.objects.create(
            account=self.account, date=period_start, category=groceries, amount=Decimal("-30.00")
        )

        periods = reporting.vs_average_periods(start, end, 1)
        table = reporting.category_vs_average_report_rows(start, end, periods, expense_only=True)
        row = next(
            r for group in table["groups"] for r in group["rows"] if r["name"] == "Groceries"
        )
        self.assertEqual(row["current"], Decimal("50.00"))
        self.assertEqual(row["average"], Decimal("30.00"))
        self.assertEqual(row["difference"], Decimal("20.00"))
        self.assertEqual(table["totals"]["difference"], Decimal("20.00"))

    def test_no_activity_returns_no_groups(self):
        periods = reporting.vs_average_periods(date(2026, 3, 1), date(2026, 3, 31), 3)
        table = reporting.category_vs_average_report_rows(
            date(2026, 3, 1), date(2026, 3, 31), periods, expense_only=True
        )
        self.assertEqual(table["groups"], [])
        self.assertIsNone(table["totals"])

    def test_no_earlier_periods_means_no_average_or_difference(self):
        groceries = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        start, end = date(2026, 3, 1), date(2026, 3, 31)
        Transaction.objects.create(
            account=self.account, date=start, category=groceries, amount=Decimal("-50.00")
        )
        table = reporting.category_vs_average_report_rows(start, end, [], expense_only=True)
        row = next(
            r for group in table["groups"] for r in group["rows"] if r["name"] == "Groceries"
        )
        self.assertIsNone(row["average"])
        self.assertIsNone(row["difference"])
        # 8.8 (F40): the total row follows its rows instead of showing
        # an average of 0.00.
        self.assertIsNone(table["totals"]["average"])
        self.assertIsNone(table["totals"]["difference"])

    def test_the_total_average_is_the_average_of_the_earlier_periods_grand_totals(self):
        # 8.8 (F40): including a category active in one earlier period
        # only, one with no earlier activity at all (it averages 0), and
        # a subcategory rolled into its parent. Each main category's
        # three-period sum divides evenly, so no row's rounding gets in
        # the way.
        food = Category.objects.create(name="Food", category_type=EXPENSE)
        groceries = food.create_subcategory("Groceries")
        rent = Category.objects.create(name="Rent", category_type=EXPENSE)
        gifts = Category.objects.create(name="Gifts", category_type=EXPENSE)
        spending = [
            (date(2026, 6, 3), groceries, "-40.00"),
            (date(2026, 6, 9), food, "-5.50"),
            (date(2026, 6, 20), rent, "-500.00"),
            (date(2026, 7, 4), groceries, "-61.00"),
            (date(2026, 8, 12), rent, "-400.00"),
            (date(2026, 9, 2), gifts, "-30.00"),
            (date(2026, 9, 3), groceries, "-12.00"),
        ]
        for on, category, amount in spending:
            Transaction.objects.create(
                account=self.account, date=on, category=category, amount=Decimal(amount)
            )
        start, end = date(2026, 9, 1), date(2026, 9, 30)
        periods = reporting.vs_average_periods(start, end, 3, range_key="this_month")
        self.assertEqual(min(s for s, _e in periods), date(2026, 6, 1))

        table = reporting.category_vs_average_report_rows(start, end, periods, expense_only=True)

        grand_totals = [
            sum(-Decimal(amount) for on, _category, amount in spending if s <= on <= e)
            for s, e in periods
        ]
        self.assertEqual(
            table["totals"]["average"],
            (sum(grand_totals) / len(periods)).quantize(Decimal("0.01")),
        )
        self.assertEqual(table["totals"]["average"], Decimal("335.50"))


class RefundsNetAgainstTheirCategoryTests(LoggedInWithAccountTestCase):
    """S50: every report adds a category's amounts signed, so a refund
    shrinks its category, and flips the sign once at the end. A category
    whose refunds beat its spending reads negative, the way the
    dashboard's donut already shows it."""

    JANUARY = (date(2026, 1, 1), date(2026, 1, 31))

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.groceries = Category.objects.create(name="Groceries", category_type=EXPENSE)
        cls.organic = Category.objects.create(
            name="Organic", parent=cls.groceries, category_type=EXPENSE
        )
        cls.salary = Category.objects.create(name="Salary", category_type=INCOME)

    def add(self, amount, category, on=date(2026, 1, 10)):
        Transaction.objects.create(
            account=self.account, date=on, category=category, amount=Decimal(amount)
        )

    def spending_rows(self, start=None, end=None, **kwargs):
        start, end = start or self.JANUARY[0], end or self.JANUARY[1]
        table = reporting.category_report_rows(start, end, expense_only=True, **kwargs)
        return {row["name"]: row for group in table["groups"] for row in group["rows"]}, table

    def test_a_refund_shrinks_its_category_in_the_table_and_the_chart(self):
        self.add("-100.00", self.groceries)
        self.add("30.00", self.groceries)

        rows, table = self.spending_rows()
        chart = reporting.category_totals_top_level(*self.JANUARY, expense_only=True)

        self.assertEqual(rows["Groceries"]["total"], Decimal("70.00"))
        self.assertEqual(table["totals"]["total"], Decimal("70.00"))
        self.assertEqual([r["total"] for r in chart], [Decimal("70.00")])

    def test_a_category_that_nets_to_a_refund_is_negative_in_the_table_and_the_chart(self):
        self.add("-40.00", self.groceries)
        self.add("100.00", self.groceries)

        rows, table = self.spending_rows()
        chart = reporting.category_totals_top_level(*self.JANUARY, expense_only=True)

        self.assertEqual(rows["Groceries"]["values"], [Decimal("-60.00")])
        self.assertEqual(table["totals"]["total"], Decimal("-60.00"))
        self.assertEqual([r["total"] for r in chart], [Decimal("-60.00")])

    def test_a_subcategorys_refund_nets_inside_its_parent_row(self):
        self.add("-30.00", self.groceries)
        self.add("10.00", self.organic)

        rows, table = self.spending_rows()

        self.assertEqual(rows["Groceries"]["total"], Decimal("20.00"))
        self.assertEqual(rows["Organic"]["total"], Decimal("-10.00"))
        self.assertEqual(table["totals"]["total"], Decimal("20.00"))

    def test_each_subtotal_period_nets_on_its_own(self):
        self.add("-100.00", self.groceries, on=date(2026, 1, 10))
        self.add("30.00", self.groceries, on=date(2026, 2, 10))

        rows, _table = self.spending_rows(date(2026, 1, 1), date(2026, 2, 28), subtotal="month")

        self.assertEqual(rows["Groceries"]["values"], [Decimal("100.00"), Decimal("-30.00")])
        self.assertEqual(rows["Groceries"]["total"], Decimal("70.00"))

    def test_income_keeps_its_sign_when_it_nets_below_zero(self):
        """A returned salary payment is negative income, not income."""
        self.add("-300.00", self.salary)

        table = reporting.category_report_rows(*self.JANUARY, income_only=True)
        chart = reporting.category_totals_top_level(*self.JANUARY, income_only=True)

        self.assertEqual(table["groups"][0]["rows"][0]["total"], Decimal("-300.00"))
        self.assertEqual([r["total"] for r in chart], [Decimal("-300.00")])

    def test_a_period_with_only_a_refund_has_negative_spending(self):
        self.add("50.00", self.groceries)

        totals = income_and_spending(*self.JANUARY)

        self.assertEqual(totals["spending"], Decimal("-50.00"))
        self.assertEqual(totals["income"], Decimal("0.00"))

    def test_a_period_with_nothing_in_it_has_spending_of_plain_zero_not_negative_zero(self):
        totals = income_and_spending(*self.JANUARY)

        self.assertEqual(str(totals["spending"]), "0.00")

    def test_the_vs_average_reports_net_refunds_too(self):
        self.add("-50.00", self.groceries, on=date(2025, 12, 10))
        self.add("-40.00", self.groceries)
        self.add("100.00", self.groceries)
        earlier = [(date(2025, 12, 1), date(2025, 12, 31))]

        chart = reporting.category_totals_vs_average(
            *self.JANUARY, earlier, expense_only=True, top_level=True
        )
        table = reporting.category_vs_average_report_rows(
            *self.JANUARY, earlier, expense_only=True
        )

        self.assertEqual(
            (chart[0]["current"], chart[0]["average"]), (Decimal("-60.00"), Decimal("50.00"))
        )
        row = table["groups"][0]["rows"][0]
        self.assertEqual(
            (row["current"], row["average"], row["difference"]),
            (Decimal("-60.00"), Decimal("50.00"), Decimal("-110.00")),
        )

    def test_watched_expenses_net_refunds_too(self):
        self.add("-40.00", self.groceries)
        self.add("100.00", self.groceries)
        chosen = [self.groceries.pk]

        totals = reporting.watched_expenses_totals(*self.JANUARY, chosen)
        series = reporting.watched_expenses_series(*self.JANUARY, chosen, granularity="month")

        self.assertEqual([r["total"] for r in totals], [Decimal("-60.00")])
        self.assertEqual([p["total"] for p in series[0]["points"]], [Decimal("-60.00")])


class RefundsAcrossCurrenciesAndAccountsTests(LoggedInWithAccountTestCase):
    """S50 meets the report filters: a refund nets the same way once
    every amount is in the main currency, and inside one account when
    the Account filter is on."""

    JANUARY = (date(2026, 1, 1), date(2026, 1, 31))

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.groceries = Category.objects.create(name="Groceries", category_type=EXPENSE)
        cls.savings = Account.objects.create(name="Savings")
        cls.us_card = Account.objects.create(name="US card", currency="USD")
        cls.uk_card = Account.objects.create(name="UK card", currency="GBP")
        ExchangeRate.objects.create(
            base_currency="USD", quote_currency="EUR", rate=Decimal("0.5"), date=date(2026, 1, 1)
        )

    def add(self, account, amount):
        Transaction.objects.create(
            account=account,
            date=date(2026, 1, 10),
            category=self.groceries,
            amount=Decimal(amount),
        )

    def spending_everywhere(self, **kwargs):
        """What every spending report says about Groceries, as one
        number each."""
        table = reporting.category_report_rows(*self.JANUARY, expense_only=True, **kwargs)
        chart = reporting.category_totals_top_level(*self.JANUARY, expense_only=True, **kwargs)
        watched = reporting.watched_expenses_totals(*self.JANUARY, [self.groceries.pk], **kwargs)
        return {
            "table": table["groups"][0]["rows"][0]["total"],
            "table total": table["totals"]["total"],
            "chart": chart[0]["total"],
            "watched": watched[0]["total"],
            "tile": income_and_spending(*self.JANUARY, **kwargs)["spending"],
        }

    def test_a_refund_in_another_currency_nets_after_conversion(self):
        self.add(self.us_card, "-100.00")  # 50.00 in euro
        self.add(self.us_card, "30.00")  # 15.00 in euro
        self.add(self.account, "-20.00")

        shown = self.spending_everywhere(rates=RateTable("EUR"))

        self.assertEqual(shown, dict.fromkeys(shown, Decimal("55.00")))

    def test_a_refund_in_another_currency_can_beat_the_spending_in_the_main_one(self):
        self.add(self.account, "-10.00")
        self.add(self.us_card, "100.00")  # 50.00 in euro

        shown = self.spending_everywhere(rates=RateTable("EUR"))

        self.assertEqual(shown, dict.fromkeys(shown, Decimal("-40.00")))

    def test_a_currency_with_no_known_rate_leaves_its_spending_and_its_refund_out_together(self):
        self.add(self.uk_card, "-100.00")
        self.add(self.uk_card, "30.00")
        self.add(self.account, "-20.00")

        shown = self.spending_everywhere(rates=RateTable("EUR"))

        self.assertEqual(shown, dict.fromkeys(shown, Decimal("20.00")))

    def test_the_account_filter_nets_each_accounts_own_refunds(self):
        self.add(self.account, "-100.00")
        self.add(self.account, "30.00")
        self.add(self.savings, "-50.00")
        self.add(self.savings, "80.00")

        for account, expected in [
            (self.account, "70.00"),
            (self.savings, "-30.00"),
            (None, "40.00"),
        ]:
            with self.subTest(account=account):
                shown = self.spending_everywhere(account=account)
                self.assertEqual(shown, dict.fromkeys(shown, Decimal(expected)))

    def test_the_vs_average_reports_respect_the_account_filter_too(self):
        self.add(self.account, "-40.00")
        self.add(self.account, "100.00")
        self.add(self.savings, "-500.00")
        earlier = [(date(2025, 12, 1), date(2025, 12, 31))]

        rows = reporting.category_totals_vs_average(
            *self.JANUARY, earlier, expense_only=True, account=self.account, top_level=True
        )

        self.assertEqual(
            [(r["name"], r["current"]) for r in rows], [("Groceries", Decimal("-60.00"))]
        )


class RefundsEdgeCasesTests(LoggedInWithAccountTestCase):
    """S50's corners: a purchase refunded in full, the combined
    income/expense table, and the vs-average totals when a period holds
    only a refund."""

    JANUARY = (date(2026, 1, 1), date(2026, 1, 31))
    DECEMBER = [(date(2025, 12, 1), date(2025, 12, 31))]

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.groceries = Category.objects.create(name="Groceries", category_type=EXPENSE)
        cls.salary = Category.objects.create(name="Salary", category_type=INCOME)

    def add(self, amount, category, on=date(2026, 1, 10)):
        Transaction.objects.create(
            account=self.account, date=on, category=category, amount=Decimal(amount)
        )

    def test_a_purchase_refunded_in_full_stays_listed_at_a_plain_zero(self):
        """Locks in today's behaviour: the category is still listed, at
        0.00 (never "-0.00")."""
        self.add("-100.00", self.groceries)
        self.add("100.00", self.groceries)

        table = reporting.category_report_rows(*self.JANUARY, expense_only=True)
        chart = reporting.category_totals_top_level(*self.JANUARY, expense_only=True)

        self.assertEqual([str(row["total"]) for row in table["groups"][0]["rows"]], ["0.00"])
        self.assertEqual(str(table["totals"]["total"]), "0.00")
        self.assertEqual([str(row["total"]) for row in chart], ["0.00"])
        self.assertEqual(str(income_and_spending(*self.JANUARY)["spending"]), "0.00")

    def test_the_combined_table_keeps_expenses_negative_and_nets_a_refund_into_them(self):
        self.add("-100.00", self.groceries)
        self.add("30.00", self.groceries)
        self.add("1000.00", self.salary)

        table = reporting.category_report_rows(*self.JANUARY)
        rows = {row["name"]: row for group in table["groups"] for row in group["rows"]}

        self.assertEqual(rows["Groceries"]["total"], Decimal("-70.00"))
        self.assertEqual(rows["Salary"]["total"], Decimal("1000.00"))
        self.assertEqual(table["totals"]["total"], Decimal("930.00"))

    def test_a_refund_only_earlier_period_has_negative_average_spending(self):
        self.add("-40.00", self.groceries)
        self.add("50.00", self.groceries, on=date(2025, 12, 10))

        rows = reporting.category_totals_vs_average(
            *self.JANUARY, self.DECEMBER, expense_only=True, top_level=True
        )
        table = reporting.category_vs_average_report_rows(
            *self.JANUARY, self.DECEMBER, expense_only=True
        )

        row = table["groups"][0]["rows"][0]
        self.assertEqual(
            (rows[0]["current"], rows[0]["average"]), (Decimal("40.00"), Decimal("-50.00"))
        )
        self.assertEqual(
            (row["current"], row["average"], row["difference"]),
            (Decimal("40.00"), Decimal("-50.00"), Decimal("90.00")),
        )
        self.assertEqual(table["totals"]["average"], Decimal("-50.00"))

    def test_the_vs_average_totals_with_a_refund_only_current_period(self):
        """Income 1000 and a refund of 50 and nothing spent: spending is
        -50, so the net is 1050 and the savings rate is over 100."""
        self.add("1000.00", self.salary)
        self.add("50.00", self.groceries)
        self.add("800.00", self.salary, on=date(2025, 12, 5))
        self.add("-200.00", self.groceries, on=date(2025, 12, 6))
        november = [(date(2025, 11, 1), date(2025, 11, 30))]
        self.add("600.00", self.salary, on=date(2025, 11, 5))
        self.add("-100.00", self.groceries, on=date(2025, 11, 6))

        totals = reporting.income_and_spending_vs_average(
            *self.JANUARY, [*self.DECEMBER, *november]
        )

        self.assertEqual(totals["current_income"], Decimal("1000.00"))
        self.assertEqual(totals["current_spending"], Decimal("-50.00"))
        self.assertEqual(totals["current_net"], Decimal("1050.00"))
        self.assertEqual(totals["current_rate"], Decimal("105.0"))
        self.assertEqual(totals["average_income"], Decimal("700.00"))
        self.assertEqual(totals["average_spending"], Decimal("150.00"))
        self.assertEqual(totals["average_net"], Decimal("550.00"))
        self.assertEqual(totals["average_rate"], Decimal("78.6"))

    def test_the_summary_rows_show_a_refund_only_periods_expense_total_as_negative(self):
        self.add("1000.00", self.salary)
        self.add("50.00", self.groceries)
        self.add("-200.00", self.groceries, on=date(2025, 12, 6))

        table = reporting.income_expense_vs_average_report_rows(*self.JANUARY, self.DECEMBER)
        income, expense = table["groups"][-1]["rows"]

        self.assertEqual(expense["name"], "Expense total")
        self.assertEqual(
            (expense["current"], expense["average"], expense["difference"]),
            (Decimal("-50.00"), Decimal("200.00"), Decimal("-250.00")),
        )
        self.assertEqual(income["current"], Decimal("1000.00"))


class IncomeExpenseVsAverageTableTests(LoggedInWithAccountTestCase):
    """S3: one builder makes the Income & expense vs average table, so
    the page and its export hold the same Summary rows."""

    JANUARY = (date(2026, 1, 1), date(2026, 1, 31))
    DECEMBER = [(date(2025, 12, 1), date(2025, 12, 31))]

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.salary = Category.objects.create(name="Salary", category_type=INCOME)
        cls.groceries = Category.objects.create(name="Groceries", category_type=EXPENSE)
        for on, category, amount in [
            (date(2026, 1, 5), cls.salary, "1000.00"),
            (date(2026, 1, 6), cls.groceries, "-250.00"),
            (date(2025, 12, 5), cls.salary, "800.00"),
            (date(2025, 12, 6), cls.groceries, "-200.00"),
        ]:
            Transaction.objects.create(
                account=cls.account, date=on, category=category, amount=Decimal(amount)
            )

    def summary_rows(self, periods=DECEMBER, **kwargs):
        table = reporting.income_expense_vs_average_report_rows(*self.JANUARY, periods, **kwargs)
        return table, table["groups"][-1]

    def test_a_summary_group_closes_the_table_with_the_income_and_expense_totals(self):
        _table, summary = self.summary_rows()
        income, expense = summary["rows"]

        self.assertEqual((summary["key"], summary["name"]), ("summary", "Summary"))
        self.assertEqual(
            (income["name"], income["current"], income["average"], income["difference"]),
            ("Income total", Decimal("1000.00"), Decimal("800.00"), Decimal("200.00")),
        )
        self.assertEqual(
            (expense["name"], expense["current"], expense["average"], expense["difference"]),
            ("Expense total", Decimal("250.00"), Decimal("200.00"), Decimal("50.00")),
        )
        self.assertTrue(expense["lower_is_good"])

    def test_the_category_rows_come_before_the_summary(self):
        table, _summary = self.summary_rows()

        names = [row["name"] for group in table["groups"] for row in group["rows"]]

        self.assertEqual(names, ["Salary", "Groceries", "Income total", "Expense total"])

    def test_totals_the_caller_already_has_give_the_same_table(self):
        totals = reporting.income_and_spending_vs_average(*self.JANUARY, self.DECEMBER)

        table_with, _summary = self.summary_rows(vs_average_totals=totals)
        table_without, _summary = self.summary_rows()

        self.assertEqual(table_with, table_without)

    def test_with_no_earlier_periods_the_summary_has_no_average_and_no_difference(self):
        """Like the category rows beside them: with no earlier periods
        at all, the average is None. The page hides this table then, but
        the export doesn't."""
        table, summary = self.summary_rows(periods=[])

        for row in summary["rows"]:
            self.assertIsNone(row["average"])
            self.assertIsNone(row["difference"])
        category_rows = [row for group in table["groups"][:-1] for row in group["rows"]]
        self.assertTrue(all(row["average"] is None for row in category_rows))


class NetWorthByAccountTests(LoggedInWithAccountTestCase):
    def test_each_account_gets_its_own_running_balance_per_period(self):
        savings = Account.objects.create(name="Savings")
        Transaction.objects.create(
            account=self.account, date=date(2026, 1, 10), amount=Decimal("100.00")
        )
        Transaction.objects.create(
            account=savings, date=date(2026, 2, 10), amount=Decimal("50.00")
        )

        table = reporting.net_worth_by_account(date(2026, 1, 1), date(2026, 2, 28), "month")
        self.assertEqual(table["periods"], ["Jan 2026", "Feb 2026"])
        by_name = {
            row["name"]: row["values"] for group in table["groups"] for row in group["rows"]
        }
        self.assertEqual(by_name["Checking"], [Decimal("100.00"), Decimal("100.00")])
        self.assertEqual(by_name["Savings"], [Decimal("0.00"), Decimal("50.00")])

    def test_each_group_gets_its_own_rolled_up_total(self):
        savings = Account.objects.create(name="Savings")
        Transaction.objects.create(
            account=self.account, date=date(2026, 1, 10), amount=Decimal("100.00")
        )
        Transaction.objects.create(
            account=savings, date=date(2026, 1, 15), amount=Decimal("50.00")
        )
        table = reporting.net_worth_by_account(date(2026, 1, 1), date(2026, 1, 31), "month")
        # Both accounts default to the same account_type, so they land
        # in one group together.
        self.assertEqual(len(table["groups"]), 1)
        self.assertEqual(table["groups"][0]["totals"], [Decimal("150.00")])

    def test_total_row_sums_every_account_per_period(self):
        savings = Account.objects.create(name="Savings")
        Transaction.objects.create(
            account=self.account, date=date(2026, 1, 10), amount=Decimal("100.00")
        )
        Transaction.objects.create(
            account=savings, date=date(2026, 1, 15), amount=Decimal("50.00")
        )
        table = reporting.net_worth_by_account(date(2026, 1, 1), date(2026, 1, 31), "month")
        self.assertEqual(table["totals"], [Decimal("150.00")])

    def test_every_column_is_the_accounts_balance_on_its_last_day(self):
        # 8.6 (F34): the running sum must agree with summing each
        # account up to each column's end.
        savings = Account.objects.create(name="Savings")
        cash = Account.objects.create(name="Cash")
        accounts = [self.account, savings, cash]
        day = date(2025, 11, 20)
        for i in range(120):
            amount = Decimal(f"{(i * 37) % 200 - 90}.{(i * 13) % 100:02d}")
            Transaction.objects.create(account=accounts[i % 3], date=day, amount=amount)
            day += timedelta(days=(i % 4))
        start, end = date(2026, 1, 1), date(2026, 3, 31)

        table = reporting.net_worth_by_account(start, end, "week")
        week_ends = [min(end, monday + timedelta(days=6)) for monday in _mondays(start, end)]
        self.assertEqual(len(table["periods"]), len(week_ends))
        by_name = {
            row["name"]: row["values"] for group in table["groups"] for row in group["rows"]
        }
        for account in accounts:
            with self.subTest(account=account.name):
                expected = [
                    sum(
                        (t.amount for t in account.transactions.filter(date__lte=as_of)),
                        Decimal("0.00"),
                    )
                    for as_of in week_ends
                ]
                self.assertEqual(by_name[account.name], expected)

    def test_the_number_of_queries_does_not_grow_with_accounts_or_columns(self):
        def queries_for(account_count, end):
            create_accounts_with_a_transaction(account_count)
            with CaptureQueriesContext(connections[settings.TEST_STASH]) as queries:
                reporting.net_worth_by_account(date(2026, 1, 1), end, "month")
            return len(queries)

        self.assertEqual(queries_for(1, date(2026, 1, 31)), queries_for(5, date(2026, 12, 31)))


class EarliestToDateRangeTests(LoggedInWithAccountTestCase):
    def test_resolves_to_the_first_transactions_date(self):
        Transaction.objects.create(
            account=self.account, date=date(2021, 10, 3), amount=Decimal("10.00")
        )
        Transaction.objects.create(
            account=self.account, date=date(2022, 1, 1), amount=Decimal("5.00")
        )
        start, end, _ = reporting.resolve_range({"range": "earliest"})
        self.assertEqual(start, date(2021, 10, 3))
        self.assertEqual(end, timezone.localdate())

    def test_falls_back_to_today_with_no_transactions_at_all(self):
        start, _end, _ = reporting.resolve_range({"range": "earliest"})
        self.assertEqual(start, timezone.localdate())

    def test_respects_the_account_filter(self):
        other = Account.objects.create(name="Savings")
        Transaction.objects.create(
            account=self.account, date=date(2021, 1, 1), amount=Decimal("1.00")
        )
        Transaction.objects.create(account=other, date=date(2023, 6, 1), amount=Decimal("1.00"))
        start, _, _ = reporting.resolve_range({"range": "earliest"}, account=other)
        self.assertEqual(start, date(2023, 6, 1))

    def test_is_a_choice_on_the_form(self):
        form = DateRangeFilterForm()
        values = [choice[0] for choice in form.fields["range"].choices]
        self.assertIn("earliest", values)


class TrimmedAveragePeriodsTests(LoggedInWithAccountTestCase):
    """Phase 13 R4: "periods before the data begins don't count,
    whatever Average interval says"."""

    def test_periods_entirely_before_the_first_transaction_are_dropped(self):
        groceries = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        start, end = date(2026, 3, 1), date(2026, 3, 31)
        # Only transaction is the current period's own - every one of
        # the 3 trailing 31-day periods ends before it, so none should
        # count.
        Transaction.objects.create(
            account=self.account, date=start, category=groceries, amount=Decimal("-20.00")
        )
        periods = reporting.trimmed_average_periods(start, end, 3, account=self.account)
        self.assertEqual(periods, [])

    def test_a_period_the_range_only_partly_precedes_data_is_kept(self):
        groceries = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        start, end = date(2026, 3, 1), date(2026, 3, 31)
        # The first trailing period is 2026-01-29..2026-02-28; a
        # transaction on 2026-02-15 means that period doesn't entirely
        # precede the data, so it's kept.
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 2, 15),
            category=groceries,
            amount=Decimal("-5.00"),
        )
        periods = reporting.trimmed_average_periods(start, end, 3, account=self.account)
        self.assertEqual(len(periods), 1)

    def test_no_transactions_at_all_keeps_every_period(self):
        periods = reporting.trimmed_average_periods(date(2026, 3, 1), date(2026, 3, 31), 3)
        self.assertEqual(len(periods), 3)


class SubtotalOverflowTests(SimpleTestCase):
    def test_no_message_within_the_limit(self):
        self.assertIsNone(
            reporting.subtotal_overflow_message(date(2026, 1, 1), date(2026, 1, 31), "month")
        )

    def test_message_names_the_next_coarser_granularity_with_no_count(self):
        message = reporting.subtotal_overflow_message(date(2015, 1, 1), date(2026, 1, 1), "month")
        self.assertEqual(
            message, "Too many months to show here. Try subtotaling by quarter instead."
        )
        self.assertNotRegex(message, r"\d")

    def test_exactly_the_limit_fits_and_one_column_more_does_not(self):
        start, last_fitting_day = date(2026, 1, 1), date(2028, 12, 31)  # 36 months
        one_column_more = date(2029, 1, 1)

        columns = reporting._period_columns(start, last_fitting_day, "month")

        self.assertEqual(len(columns), reporting.SUBTOTAL_LIMIT)
        self.assertIsNone(reporting.subtotal_overflow_message(start, last_fitting_day, "month"))
        self.assertIn(
            "Too many months",
            reporting.subtotal_overflow_message(start, one_column_more, "month"),
        )

    def test_years_has_no_next_step(self):
        message = reporting.subtotal_overflow_message(date(1900, 1, 1), date(2026, 1, 1), "year")
        self.assertEqual(message, "Too many years to show here. Try a shorter date range.")

    def test_no_granularity_means_no_overflow(self):
        self.assertIsNone(
            reporting.subtotal_overflow_message(date(1900, 1, 1), date(2026, 1, 1), "")
        )


class ReportCurrencyConversionTests(LoggedInWithAccountTestCase):
    def test_converts_a_foreign_currency_account_using_the_latest_rate(self):
        usd_account = Account.objects.create(name="US Checking", currency="USD")
        groceries = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        Transaction.objects.create(
            account=usd_account,
            date=date(2026, 1, 5),
            category=groceries,
            amount=Decimal("-100.00"),
        )
        ExchangeRate.objects.create(
            base_currency="USD", quote_currency="EUR", rate=Decimal("0.9"), date=date(2026, 1, 1)
        )

        rates = RateTable("EUR")
        rows = reporting.category_totals_top_level(
            date(2026, 1, 1), date(2026, 1, 31), expense_only=True, rates=rates
        )
        self.assertEqual(
            rows, [{"category_id": groceries.pk, "name": "Groceries", "total": Decimal("90.00")}]
        )

    def test_no_known_rate_excludes_it_rather_than_mixing_currencies(self):
        usd_account = Account.objects.create(name="US Checking", currency="USD")
        groceries = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        Transaction.objects.create(
            account=usd_account,
            date=date(2026, 1, 5),
            category=groceries,
            amount=Decimal("-100.00"),
        )
        rates = RateTable("EUR")
        rows = reporting.category_totals_top_level(
            date(2026, 1, 1), date(2026, 1, 31), expense_only=True, rates=rates
        )
        self.assertEqual(
            rows, [{"category_id": groceries.pk, "name": "Groceries", "total": Decimal("0.00")}]
        )

    def test_net_worth_names_an_account_with_no_known_rate(self):
        usd_account = Account.objects.create(name="US Checking", currency="USD")
        Transaction.objects.create(
            account=usd_account, date=date(2026, 1, 5), amount=Decimal("50.00")
        )
        table = reporting.net_worth_by_account(
            date(2026, 1, 1), date(2026, 1, 31), "month", rates=RateTable("EUR")
        )
        self.assertIn("US Checking", table["missing_accounts"])
        values = {row["name"]: row["values"] for group in table["groups"] for row in group["rows"]}
        self.assertEqual(values["US Checking"], [None])
        self.assertNotIn(None, table["totals"])


class CalendarAveragePeriodsTests(SimpleTestCase):
    """Phase 13 R4: a calendar Date range is averaged against whole
    earlier periods of the same kind, not earlier windows of the same
    length (This month on the 15th isn't compared with 15-day blocks).
    """

    def test_this_month_compares_with_previous_full_months(self):
        periods = reporting.vs_average_periods(
            date(2026, 9, 1), date(2026, 9, 15), 3, range_key="this_month"
        )
        self.assertEqual(
            periods,
            [
                (date(2026, 8, 1), date(2026, 8, 31)),
                (date(2026, 7, 1), date(2026, 7, 31)),
                (date(2026, 6, 1), date(2026, 6, 30)),
            ],
        )

    def test_last_month_compares_with_the_months_before_it(self):
        periods = reporting.vs_average_periods(
            date(2026, 8, 1), date(2026, 8, 31), 1, range_key="last_month"
        )
        self.assertEqual(periods, [(date(2026, 7, 1), date(2026, 7, 31))])

    def test_quarter_compares_with_previous_quarters(self):
        periods = reporting.vs_average_periods(
            date(2026, 7, 1), date(2026, 9, 15), 2, range_key="this_quarter"
        )
        self.assertEqual(
            periods, [(date(2026, 4, 1), date(2026, 6, 30)), (date(2026, 1, 1), date(2026, 3, 31))]
        )

    def test_year_to_date_compares_with_previous_full_years(self):
        periods = reporting.vs_average_periods(
            date(2026, 1, 1), date(2026, 9, 15), 2, range_key="ytd"
        )
        self.assertEqual(
            periods,
            [(date(2025, 1, 1), date(2025, 12, 31)), (date(2024, 1, 1), date(2024, 12, 31))],
        )

    def test_last_12_months_compares_with_earlier_12_month_blocks(self):
        periods = reporting.vs_average_periods(
            date(2025, 10, 1), date(2026, 9, 15), 1, range_key="last_12_months"
        )
        self.assertEqual(periods, [(date(2024, 10, 1), date(2025, 9, 30))])

    def test_custom_range_keeps_same_length_windows(self):
        periods = reporting.vs_average_periods(
            date(2026, 3, 1), date(2026, 3, 10), 1, range_key="custom"
        )
        self.assertEqual(periods, [(date(2026, 2, 19), date(2026, 2, 28))])

    def test_earliest_to_date_has_nothing_before_it(self):
        self.assertEqual(
            reporting.vs_average_periods(
                date(2021, 1, 1), date(2026, 9, 15), 3, range_key="earliest"
            ),
            [],
        )


class TransferExclusionTests(StashTestCase):
    @classmethod
    def setUpTestData(cls):
        cls.account = Account.objects.create(name="Checking")
        cls.other = Account.objects.create(name="Savings")
        cls.groceries = Category.objects.create(name="Groceries")

    def test_transfers_are_excluded_from_income_and_spending(self):
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 5),
            category=self.groceries,
            amount=Decimal("-20.00"),
        )
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 6),
            category=self.account.transfer_category,
            amount=Decimal("-100.00"),
        )
        totals = income_and_spending(date(2026, 1, 1), date(2026, 1, 31))
        self.assertEqual(totals["spending"], Decimal("20.00"))

    def test_transfers_are_excluded_from_the_spending_donut(self):
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 5),
            category=self.groceries,
            amount=Decimal("-20.00"),
        )
        Transaction.objects.create(
            account=self.account,
            date=date(2026, 1, 6),
            category=self.account.transfer_category,
            amount=Decimal("-100.00"),
        )
        tree = spending_tree(date(2026, 1, 1), date(2026, 1, 31))
        self.assertEqual([g["name"] for g in tree], ["Groceries"])


class TransactionQuerySetTests(StashTestCase):
    @classmethod
    def setUpTestData(cls):
        cls.wallet = Account.objects.create(name="Wallet")
        cls.bank = Account.objects.create(name="Bank")
        groceries = Category.objects.create(name="Groceries", category_type=EXPENSE)
        salary = Category.objects.create(name="Salary", category_type=INCOME)

        def add(account, day, category, amount):
            return Transaction.objects.create(
                account=account, date=date(2026, 1, day), category=category, amount=Decimal(amount)
            )

        cls.spent = add(cls.wallet, 1, groceries, "-10")
        cls.refund = add(cls.wallet, 31, groceries, "4")  # positive, still spending
        cls.earned = add(cls.bank, 15, salary, "100")
        cls.uncategorized = add(cls.wallet, 10, None, "-1")
        cls.transfer = add(cls.wallet, 10, cls.wallet.ensure_transfer_category(), "-50")
        cls.february = add(cls.wallet, 1, groceries, "-1")
        cls.february.date = date(2026, 2, 1)
        cls.february.save()

    def pks(self, queryset):
        return set(queryset.values_list("pk", flat=True))

    def test_in_range_includes_both_ends(self):
        january = Transaction.objects.in_range(date(2026, 1, 1), date(2026, 1, 31))
        self.assertNotIn(self.february.pk, self.pks(january))
        self.assertIn(self.refund.pk, self.pks(january))

    def test_reportable_leaves_out_transfers_and_uncategorized(self):
        reportable = self.pks(Transaction.objects.reportable())
        self.assertEqual(
            reportable, {self.spent.pk, self.refund.pk, self.earned.pk, self.february.pk}
        )

    def test_of_kind_goes_by_the_category_type_not_the_sign(self):
        self.assertEqual(
            self.pks(Transaction.objects.reportable().of_kind(expense_only=True)),
            {self.spent.pk, self.refund.pk, self.february.pk},
        )
        self.assertEqual(
            self.pks(Transaction.objects.reportable().of_kind(income_only=True)), {self.earned.pk}
        )

    def test_for_account_none_means_every_account(self):
        self.assertEqual(
            Transaction.objects.for_account(None).count(), Transaction.objects.count()
        )
        self.assertEqual(self.pks(Transaction.objects.for_account(self.bank)), {self.earned.pk})


class RollupToParentsTests(StashTestCase):
    def test_a_parent_includes_its_subcategories_per_column(self):
        food = Category.objects.create(name="Food", category_type=EXPENSE)
        groceries = Category.objects.create(name="Groceries", category_type=EXPENSE, parent=food)
        cafe = Category.objects.create(name="Cafe", category_type=EXPENSE, parent=food)
        totals = {
            food.pk: [Decimal("1"), Decimal("0")],
            groceries.pk: [Decimal("2"), Decimal("3")],
        }

        categories = reporting._with_parents([groceries.pk, cafe.pk])
        rolled = reporting._rollup_to_parents(totals, categories, 2)

        self.assertEqual(rolled[food.pk], [Decimal("3"), Decimal("3")])
        self.assertEqual(rolled[groceries.pk], [Decimal("2"), Decimal("3")])
        self.assertEqual(totals[food.pk], [Decimal("1"), Decimal("0")])  # the input is left alone


class ChildIdsByParentTests(StashTestCase):
    def test_a_parent_lists_the_subcategories_among_the_given_categories(self):
        food = Category.objects.create(name="Food", category_type=EXPENSE)
        groceries = Category.objects.create(name="Groceries", category_type=EXPENSE, parent=food)
        cafe = Category.objects.create(name="Cafe", category_type=EXPENSE, parent=food)
        rent = Category.objects.create(name="Rent", category_type=EXPENSE)
        categories = {c.pk: c for c in (food, groceries, cafe, rent)}

        self.assertEqual(
            reporting._child_ids_by_parent(categories), {food.pk: [groceries.pk, cafe.pk]}
        )

    def test_no_subcategories_means_no_entries(self):
        rent = Category.objects.create(name="Rent", category_type=EXPENSE)

        self.assertEqual(reporting._child_ids_by_parent({rent.pk: rent}), {})


class TotalsByCategoryTests(LoggedInWithAccountTestCase):
    """S96: the one place report maths adds amounts up per category,
    so a change to the sign or currency rule is made once."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.groceries = Category.objects.create(name="Groceries", category_type=EXPENSE)
        cls.salary = Category.objects.create(name="Salary", category_type=INCOME)

    def add(self, category, amount, on=date(2026, 1, 5), account=None):
        Transaction.objects.create(
            account=account or self.account, date=on, category=category, amount=Decimal(amount)
        )

    def totals(self, rates=None, **columns):
        return reporting._totals_by_category(Transaction.objects.all(), rates, **columns)

    def test_amounts_add_up_signed_so_a_refund_shrinks_its_category(self):
        self.add(self.groceries, "-30.00")
        self.add(self.groceries, "-20.00")
        self.add(self.groceries, "5.00")  # a refund
        self.add(self.salary, "100.00")

        self.assertEqual(
            self.totals(),
            {self.groceries.pk: [Decimal("-45.00")], self.salary.pk: [Decimal("100.00")]},
        )

    def test_a_category_with_no_transactions_has_no_entry(self):
        self.add(self.groceries, "-30.00")

        self.assertEqual(set(self.totals()), {self.groceries.pk})

    def test_amounts_are_converted_through_the_rates(self):
        dollars = Account.objects.create(name="Dollars", currency="USD")
        ExchangeRate.objects.create(
            base_currency="USD", quote_currency="EUR", rate=Decimal("0.9"), date=date(2026, 1, 1)
        )
        self.add(self.groceries, "-10.00")
        self.add(self.groceries, "-100.00", account=dollars)

        self.assertEqual(self.totals(RateTable("EUR")), {self.groceries.pk: [Decimal("-100.00")]})

    def test_an_amount_with_no_known_rate_counts_as_zero(self):
        francs = Account.objects.create(name="Francs", currency="CHF")
        self.add(self.groceries, "-10.00")
        self.add(self.groceries, "-500.00", account=francs)

        self.assertEqual(self.totals(RateTable("EUR")), {self.groceries.pk: [Decimal("-10.00")]})

    def test_without_rates_nothing_is_converted(self):
        dollars = Account.objects.create(name="Dollars", currency="USD")
        self.add(self.groceries, "-10.00")
        self.add(self.groceries, "-100.00", account=dollars)

        self.assertEqual(self.totals(), {self.groceries.pk: [Decimal("-110.00")]})

    def test_with_columns_each_date_lands_in_its_own(self):
        self.add(self.groceries, "-10.00", on=date(2026, 1, 5))
        self.add(self.groceries, "-20.00", on=date(2026, 2, 5))
        self.add(self.groceries, "-5.00", on=date(2026, 1, 20))
        self.add(self.salary, "100.00", on=date(2026, 2, 1))

        totals = self.totals(column_of=lambda when: when.month - 1, width=2)

        self.assertEqual(totals[self.groceries.pk], [Decimal("-15.00"), Decimal("-20.00")])
        self.assertEqual(totals[self.salary.pk], [Decimal("0"), Decimal("100.00")])


class ColumnFinderTests(SimpleTestCase):
    def test_it_says_which_period_column_a_date_falls_in(self):
        periods = reporting._period_columns(date(2026, 1, 1), date(2026, 3, 31), "month")
        column_of = reporting._column_finder(periods, "month")

        self.assertEqual(
            [
                column_of(date(2026, 1, 1)),
                column_of(date(2026, 2, 28)),
                column_of(date(2026, 3, 31)),
            ],
            [0, 1, 2],
        )

    def test_a_quarter_is_a_single_column(self):
        periods = reporting._period_columns(date(2026, 1, 1), date(2026, 3, 31), "quarter")
        column_of = reporting._column_finder(periods, "quarter")

        self.assertEqual(column_of(date(2026, 2, 10)), 0)


class ForeignCurrenciesInEveryReportTests(LoggedInWithAccountTestCase):
    """_totals_by_category() converts for every report that uses it,
    not only the plain totals: the vs-average reports, the Subtotal
    columns and the Watched expenses lines too. Groceries, in euro: 20
    now and 10 before; on the US card 100 and 60 dollars (rate 0.5); on
    the UK card 999 and 500 pounds, which have no known rate and so
    count as nothing.
    """

    JANUARY = (date(2026, 1, 1), date(2026, 1, 31))
    DECEMBER = [(date(2025, 12, 1), date(2025, 12, 31))]

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.groceries = Category.objects.create(name="Groceries", category_type=EXPENSE)
        cls.fuel = Category.objects.create(name="Fuel", category_type=EXPENSE)
        us_card = Account.objects.create(name="US card", currency="USD")
        uk_card = Account.objects.create(name="UK card", currency="GBP")
        ExchangeRate.objects.create(
            base_currency="USD", quote_currency="EUR", rate=Decimal("0.5"), date=date(2026, 1, 1)
        )
        spending = [
            (date(2026, 1, 10), cls.account, cls.groceries, "-20.00"),
            (date(2026, 1, 11), us_card, cls.groceries, "-100.00"),
            (date(2026, 1, 12), uk_card, cls.groceries, "-999.00"),
            (date(2025, 12, 10), cls.account, cls.groceries, "-10.00"),
            (date(2025, 12, 11), us_card, cls.groceries, "-60.00"),
            (date(2025, 12, 12), uk_card, cls.groceries, "-500.00"),
            # Fuel is only ever paid for in pounds.
            (date(2026, 1, 13), uk_card, cls.fuel, "-80.00"),
            (date(2025, 12, 13), uk_card, cls.fuel, "-70.00"),
        ]
        for when, account, category, amount in spending:
            Transaction.objects.create(
                account=account, date=when, category=category, amount=Decimal(amount)
            )

    def test_the_vs_average_chart_converts_both_the_current_and_the_earlier_period(self):
        for top_level in (False, True):
            with self.subTest(top_level=top_level):
                rows = reporting.category_totals_vs_average(
                    *self.JANUARY,
                    self.DECEMBER,
                    expense_only=True,
                    rates=RateTable("EUR"),
                    top_level=top_level,
                )

                self.assertEqual(
                    [(row["name"], row["current"], row["average"]) for row in rows],
                    [
                        ("Groceries", Decimal("70.00"), Decimal("40.00")),
                        ("Fuel", Decimal("0.00"), Decimal("0.00")),
                    ],
                )

    def test_the_vs_average_table_converts_them_too(self):
        table = reporting.category_vs_average_report_rows(
            *self.JANUARY, self.DECEMBER, expense_only=True, rates=RateTable("EUR")
        )

        rows = {row["name"]: row for group in table["groups"] for row in group["rows"]}
        groceries = rows["Groceries"]
        self.assertEqual(
            (groceries["current"], groceries["average"], groceries["difference"]),
            (Decimal("70.00"), Decimal("40.00"), Decimal("30.00")),
        )
        self.assertEqual((rows["Fuel"]["current"], rows["Fuel"]["average"]), (0, 0))
        self.assertEqual((table["totals"]["current"], table["totals"]["average"]), (70, 40))

    def test_each_subtotal_column_converts_its_own_amounts(self):
        table = reporting.category_report_rows(
            date(2025, 12, 1),
            date(2026, 1, 31),
            subtotal="month",
            expense_only=True,
            rates=RateTable("EUR"),
        )

        rows = {row["name"]: row for group in table["groups"] for row in group["rows"]}
        self.assertEqual(table["periods"], ["Dec 2025", "Jan 2026"])
        self.assertEqual(rows["Groceries"]["values"], [Decimal("40.00"), Decimal("70.00")])
        self.assertEqual(rows["Groceries"]["total"], Decimal("110.00"))
        self.assertEqual(rows["Fuel"]["values"], [0, 0])

    def test_each_watched_expenses_point_converts_its_own_amounts(self):
        series = reporting.watched_expenses_series(
            date(2025, 12, 1),
            date(2026, 1, 31),
            [self.groceries.pk, self.fuel.pk],
            rates=RateTable("EUR"),
        )

        points = {line["name"]: [p["total"] for p in line["points"]] for line in series}
        self.assertEqual(points["Groceries"], [Decimal("40.00"), Decimal("70.00")])
        self.assertEqual(points["Fuel"], [0, 0])


class VsAverageChartMainCategoriesTests(LoggedInWithAccountTestCase):
    """category_totals_vs_average(top_level=True) counts a subcategory
    under its main category, also when the main category has no
    transactions of its own."""

    JANUARY = (date(2026, 1, 1), date(2026, 1, 31))
    DECEMBER = [(date(2025, 12, 1), date(2025, 12, 31))]

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.food = Category.objects.create(name="Food", category_type=EXPENSE)
        cls.groceries = cls.food.create_subcategory("Groceries")
        cls.cafe = cls.food.create_subcategory("Cafe")

    def spend(self, category, amount, on):
        Transaction.objects.create(
            account=self.account, date=on, category=category, amount=Decimal(amount)
        )

    def chart(self, top_level):
        return reporting.category_totals_vs_average(
            *self.JANUARY, self.DECEMBER, expense_only=True, top_level=top_level
        )

    def test_subcategories_add_up_under_a_main_category_with_no_rows_of_its_own(self):
        self.spend(self.groceries, "-30.00", date(2026, 1, 5))
        self.spend(self.cafe, "-20.00", date(2026, 1, 6))
        self.spend(self.groceries, "-50.00", date(2025, 12, 5))

        rows = self.chart(top_level=True)

        self.assertEqual([row["name"] for row in rows], ["Food"])
        self.assertEqual(
            (rows[0]["category_id"], rows[0]["current"], rows[0]["average"]),
            (self.food.pk, Decimal("50.00"), Decimal("50.00")),
        )
        self.assertFalse(rows[0]["no_earlier_activity"])

    def test_without_top_level_each_subcategory_keeps_its_own_row(self):
        self.spend(self.groceries, "-30.00", date(2026, 1, 5))
        self.spend(self.cafe, "-20.00", date(2026, 1, 6))
        self.spend(self.groceries, "-50.00", date(2025, 12, 5))

        rows = {row["name"]: row for row in self.chart(top_level=False)}

        self.assertEqual(set(rows), {"Groceries", "Cafe"})
        self.assertEqual(rows["Cafe"]["current"], Decimal("20.00"))
        self.assertTrue(rows["Cafe"]["no_earlier_activity"])

    def test_a_main_category_only_its_subcategory_spent_on_before_shows_at_zero_now(self):
        self.spend(self.groceries, "-50.00", date(2025, 12, 5))

        rows = self.chart(top_level=True)

        self.assertEqual(
            [(row["name"], row["current"], row["average"]) for row in rows],
            [("Food", 0, Decimal("50.00"))],
        )
