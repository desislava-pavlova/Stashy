"""Exports: CSV and Excel files of the transactions, the lists and every
report, and their file names."""

import codecs
import io
import re
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest import mock

from django.test import SimpleTestCase
from django.urls import reverse
from django.utils import timezone

from openpyxl import load_workbook

from ..models import Account, Category, Payee, Profile, Transaction
from ..views.exports import REPORT_EXPORTS, _csv_cell
from .base import (
    TODAY_13_SEPT,
    LoggedInWithAccountTestCase,
    create_accounts_with_a_transaction,
    csv_rows,
)


class ExportTransactionsTests(LoggedInWithAccountTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        rent = Category.objects.create(name="Rent", category_type=Category.CategoryType.EXPENSE)
        payee = Payee.objects.create(name="Landlord")
        Transaction.objects.create(
            account=cls.account,
            date=date(2026, 1, 1),
            payee=payee,
            category=rent,
            memo="January rent",
            amount=Decimal("-500.00"),
            reconciled=True,
        )
        Account.objects.create(name="Savings")

    def test_csv_export_contains_the_row(self):
        response = self.client.get(reverse("finance:export_transactions"), {"format": "csv"})
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        rows = csv_rows(response)
        self.assertEqual(
            rows[0],
            [
                "Date",
                "Number",
                "Account",
                "Payee",
                "Category",
                "Memo",
                "Amount",
                "Currency",
                "Reconciled",
            ],
        )
        self.assertIn(
            [
                "2026-01-01",
                rows[1][1],
                "Checking",
                "Landlord",
                "Rent",
                "January rent",
                "-500.00",
                "EUR",
                "Y",
            ],
            rows,
        )

    def test_xlsx_export_has_the_right_content_type(self):
        response = self.client.get(reverse("finance:export_transactions"), {"format": "xlsx"})
        self.assertEqual(
            response["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        self.assertTrue(len(response.content) > 0)

    def test_export_respects_the_current_filters(self):
        savings = Account.objects.get(name="Savings")
        Transaction.objects.create(account=savings, date=date(2026, 1, 2), amount=Decimal("10.00"))
        response = self.client.get(
            reverse("finance:export_transactions"), {"format": "csv", "account": self.account.pk}
        )
        rows = csv_rows(response)
        accounts_in_export = {row[2] for row in rows[1:]}
        self.assertEqual(accounts_in_export, {"Checking"})

    def test_export_has_every_matching_row_not_just_the_page_on_screen(self):
        # 8.11: the export link carries the page you're on, and the
        # export ignores it.
        Transaction.objects.bulk_create(
            Transaction(account=self.account, date=date(2026, 1, 1), amount=Decimal("-1.00"))
            for _ in range(1001)
        )
        response = self.client.get(
            reverse("finance:export_transactions"), {"format": "csv", "range": "", "page": 2}
        )
        rows = csv_rows(response)
        self.assertEqual(len(rows), 1 + 1002)  # the header, the rent row and the 1,001 new ones


@mock.patch("django.utils.timezone.localdate", return_value=TODAY_13_SEPT)
class ExportReadsTheFiltersLikeThePageTests(LoggedInWithAccountTestCase):
    """The export and the list read the address with the same function,
    so a range the page doesn't know (an old or hand-typed link) gives
    the same rows in the file as on the screen."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        for memo, on in (("last year", date(2025, 12, 31)), ("this year", date(2026, 3, 1))):
            Transaction.objects.create(
                account=cls.account, date=on, memo=memo, amount=Decimal("-1.00")
            )

    def on_the_page(self, **params):
        response = self.client.get(reverse("finance:transaction_list"), params)
        return sorted(t.memo for t in response.context["transactions"])

    def in_the_csv(self, **params):
        response = self.client.get(reverse("finance:export_transactions"), params)
        return sorted(row[5] for row in csv_rows(response)[1:])

    def test_an_unknown_range_exports_this_year_like_the_page_shows_it(self, _today):
        params = {"range": "not_a_range"}
        self.assertEqual(self.on_the_page(**params), ["this year"])
        self.assertEqual(self.in_the_csv(**params), ["this year"])

    def test_typed_dates_do_not_rescue_an_unknown_range_in_the_file_either(self, _today):
        params = {"range": "not_a_range", "start": "2025-01-01", "end": "2025-12-31"}
        self.assertEqual(self.on_the_page(**params), ["this year"])
        self.assertEqual(self.in_the_csv(**params), ["this year"])

    def test_an_unknown_range_gives_the_excel_file_the_same_rows(self, _today):
        response = self.client.get(
            reverse("finance:export_transactions"), {"format": "xlsx", "range": "not_a_range"}
        )
        sheet = load_workbook(io.BytesIO(response.content)).active
        self.assertEqual([row[5].value for row in sheet.iter_rows(min_row=2)], ["this year"])

    def test_all_dates_and_no_range_still_differ(self, _today):
        self.assertEqual(self.in_the_csv(range=""), ["last year", "this year"])
        self.assertEqual(self.in_the_csv(), ["this year"])


class ExportOtherListsTests(LoggedInWithAccountTestCase):
    def test_accounts_export_lists_every_account(self):
        response = self.client.get(reverse("finance:export_accounts"), {"format": "csv"})
        rows = csv_rows(response)
        names = [row[0] for row in rows[1:]]
        self.assertIn("Checking", names)

    def test_categories_export_is_a_full_export_including_transfer_categories(self):
        # A "full export of the data": system-managed rows are included,
        # just marked, rather than left out silently.
        Category.objects.create(name="Groceries", category_type=Category.CategoryType.EXPENSE)
        response = self.client.get(reverse("finance:export_categories"), {"format": "csv"})
        rows = csv_rows(response)
        by_name = {row[0]: row for row in rows[1:]}
        self.assertIn("Groceries", by_name)
        self.assertEqual(by_name["Groceries"][4], "N")
        transfer_name = self.account.ensure_transfer_category().name
        self.assertIn(transfer_name, by_name)
        self.assertEqual(by_name[transfer_name][4], "Y")

    def test_payees_export_is_a_full_export_including_system_payees(self):
        Payee.objects.create(name="Lidl")
        Payee.system(Payee.OPENING_BALANCE)
        response = self.client.get(reverse("finance:export_payees"), {"format": "csv"})
        rows = csv_rows(response)
        by_name = {row[0]: row for row in rows[1:]}
        self.assertIn("Lidl", by_name)
        self.assertEqual(by_name["Lidl"][2], "N")
        self.assertIn(Payee.OPENING_BALANCE, by_name)
        self.assertEqual(by_name[Payee.OPENING_BALANCE][2], "Y")

    def test_a_system_payee_typed_in_another_case_is_marked_system_managed(self):
        # S53: found through name_key, like Payee.system() finds it.
        Payee.objects.create(name="opening balance")
        Payee.objects.create(name="Opening Balance Fee")
        response = self.client.get(reverse("finance:export_payees"), {"format": "csv"})
        by_name = {row[0]: row for row in csv_rows(response)[1:]}
        self.assertEqual(by_name["opening balance"][2], "Y")
        self.assertEqual(by_name["Opening Balance Fee"][2], "N")

    def test_every_system_payee_is_marked_in_any_case(self):
        # S53: all three names, not just the first two.
        for name in Payee.SYSTEM_NAMES:
            Payee.objects.create(name=name.upper())
            Payee.objects.create(name=f"{name} fee")
        response = self.client.get(reverse("finance:export_payees"), {"format": "csv"})
        marked = {row[0]: row[2] for row in csv_rows(response)[1:]}
        self.assertEqual(
            {name for name, flag in marked.items() if flag == "Y"},
            {n.upper() for n in Payee.SYSTEM_NAMES},
        )
        self.assertEqual(
            {name for name, flag in marked.items() if flag == "N"},
            {f"{n} fee" for n in Payee.SYSTEM_NAMES},
        )


class ExportTests(LoggedInWithAccountTestCase):
    """1.11 (F33, F46): exports open correctly in Excel and can't run
    formulas."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        rent = Category.objects.create(name="Rent", category_type=Category.CategoryType.EXPENSE)
        Transaction.objects.create(
            account=cls.account,
            date=date(2026, 9, 1),
            category=rent,
            payee=Payee.objects.create(name="Магазин"),
            memo='=HYPERLINK("http://evil.example")',
            amount=Decimal("-500.00"),
        )

    def export(self, fmt):
        return self.client.get(reverse("finance:export_transactions"), {"format": fmt})

    def test_csv_starts_with_a_bom_and_escapes_formulas_but_not_amounts(self):
        response = self.export("csv")
        self.assertTrue(response.content.decode("utf-8").startswith("\ufeff"))
        row = csv_rows(response)[1]
        self.assertEqual(row[3], "Магазин")
        self.assertEqual(row[5], '\'=HYPERLINK("http://evil.example")')
        self.assertEqual(row[6], "-500.00")

    def test_every_csv_file_starts_with_one_byte_order_mark_and_no_more(self):
        """The BOM is written once by the one CSV writer, so every list
        and report file has it, and none has it twice (which would show
        as a stray character in the first header)."""
        urls = [
            reverse("finance:export_transactions"),
            reverse("finance:export_accounts"),
            reverse("finance:export_categories"),
            reverse("finance:export_payees"),
            reverse("finance:export_report", args=["spending"]),
        ]
        for url in urls:
            with self.subTest(url=url):
                content = self.client.get(url, {"format": "csv"}).content
                self.assertTrue(content.startswith(codecs.BOM_UTF8))
                self.assertFalse(content[len(codecs.BOM_UTF8) :].startswith(codecs.BOM_UTF8))
                self.assertEqual(content.count(codecs.BOM_UTF8), 1)

    def test_an_excel_file_has_no_byte_order_mark(self):
        content = self.export("xlsx").content
        self.assertTrue(content.startswith(b"PK"))  # a zip file, which is what .xlsx is
        self.assertNotIn(codecs.BOM_UTF8, content[:3])

    def test_xlsx_has_real_numbers_and_dates_and_formulas_stay_text(self):
        sheet = load_workbook(io.BytesIO(self.export("xlsx").content)).active
        date_cell, amount_cell, memo_cell = sheet["A2"], sheet["G2"], sheet["F2"]
        self.assertEqual(date_cell.value, datetime(2026, 9, 1))
        self.assertEqual(date_cell.number_format, "DD/MM/YYYY")
        self.assertEqual(amount_cell.value, -500)
        self.assertEqual(amount_cell.number_format, "0.00")
        self.assertEqual(memo_cell.data_type, "s")
        self.assertEqual(memo_cell.value, '=HYPERLINK("http://evil.example")')


class ExcelControlCharacterTests(LoggedInWithAccountTestCase):
    """S107: a worksheet can't hold most control characters, and text
    pasted from a PDF or a bank's page can carry them. openpyxl refused
    the cell, so one odd memo made the whole Excel export a 500 page."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Transaction.objects.create(
            account=cls.account,
            date=date(2026, 9, 1),
            payee=Payee.objects.create(name="Mar\x0bket"),
            memo="page one\x0cpage\x08 two\x1f",
            amount=Decimal("-5.00"),
        )

    def export(self, fmt):
        return self.client.get(reverse("finance:export_transactions"), {"format": fmt})

    def test_the_excel_export_still_works_and_leaves_the_text_without_them(self):
        response = self.export("xlsx")
        self.assertEqual(response.status_code, 200)
        sheet = load_workbook(io.BytesIO(response.content)).active
        self.assertEqual(sheet["D2"].value, "Market")
        self.assertEqual(sheet["F2"].value, "page onepage two")

    def test_the_two_characters_xml_forbids_beyond_the_control_ones_are_cleaned_too(self):
        """U+FFFE and U+FFFF aren't on openpyxl's own list, but the XML
        writer refuses them when the file is saved, so they were an
        error page of their own (found by the security review)."""
        Transaction.objects.update(memo="a\ufffeb\uffffc")
        sheet = self.xlsx("finance:export_transactions")
        self.assertEqual(sheet["F2"].value, "abc")

    def test_tabs_and_line_breaks_in_a_memo_are_kept(self):
        Transaction.objects.update(memo="one\ttwo\nthree\r\nfour")
        sheet = load_workbook(io.BytesIO(self.export("xlsx").content)).active
        self.assertEqual(sheet["F2"].value, "one\ttwo\nthree\r\nfour")

    def test_a_list_export_with_such_a_name_works_too(self):
        """Every export goes through the same writer: a category name
        needs the same care. (The report exports have their own test
        below.)"""
        Category.objects.create(name="Fuel\x0b", category_type=Category.CategoryType.EXPENSE)
        response = self.client.get(reverse("finance:export_categories"), {"format": "xlsx"})
        self.assertEqual(response.status_code, 200)
        sheet = load_workbook(io.BytesIO(response.content)).active
        self.assertIn(
            "Fuel", [sheet.cell(row=row, column=1).value for row in range(2, sheet.max_row + 1)]
        )

    def xlsx(self, url_name, *args, **params):
        response = self.client.get(reverse(url_name, args=args), {"format": "xlsx", **params})
        self.assertEqual(response.status_code, 200)
        return load_workbook(io.BytesIO(response.content)).active

    @staticmethod
    def column(sheet, number):
        """The cells under the header row, top to bottom."""
        return [sheet.cell(row=row, column=number).value for row in range(2, sheet.max_row + 1)]

    def test_account_names_and_institutions_are_cleaned_in_the_account_and_transaction_files(self):
        savings = Account.objects.create(name="Sav\x0bings", institution="Na\x1ftional Bank")
        Transaction.objects.create(account=savings, date=date(2026, 9, 2), amount=Decimal("10.00"))
        accounts = self.xlsx("finance:export_accounts")
        self.assertIn("Savings", self.column(accounts, 1))
        self.assertIn("National Bank", self.column(accounts, 4))
        transactions = self.xlsx("finance:export_transactions")
        self.assertIn("Savings", self.column(transactions, 3))

    def test_report_exports_clean_the_category_and_account_names_in_their_rows_too(self):
        fuel = Category.objects.create(
            name="Fu\x0bel", category_type=Category.CategoryType.EXPENSE
        )
        Transaction.objects.create(
            account=self.account, date=timezone.localdate(), category=fuel, amount=Decimal("-5.00")
        )
        Account.objects.create(name="Wal\x1flet")
        for slug, expected in (
            ("spending", "Fuel"),
            ("spending-vs-average", "Fuel"),
            ("net-worth", "  Wallet"),
        ):
            with self.subTest(slug=slug):
                self.assertIn(expected, self.column(self.xlsx("finance:export_report", slug), 1))

    def test_text_that_only_looks_like_a_formula_once_the_characters_are_gone_stays_text(self):
        """The characters come out before the cell is told to be text,
        so the "=" they were hiding behind can't turn the memo into a
        formula."""
        Transaction.objects.update(memo="\x0b=1+1")
        memo = self.xlsx("finance:export_transactions")["F2"]
        self.assertEqual((memo.value, memo.data_type), ("=1+1", "s"))

    def test_a_memo_made_only_of_such_characters_leaves_an_empty_cell(self):
        Transaction.objects.update(memo="\x0b\x0c\x08")
        sheet = self.xlsx("finance:export_transactions")
        self.assertIn(sheet["F2"].value, (None, ""))
        # The neighbouring cells are untouched.
        self.assertEqual(sheet["D2"].value, "Market")

    def test_the_csv_export_is_left_as_it_was(self):
        """A CSV has no such limit, so nothing is taken out of it."""
        content = self.export("csv").content.decode("utf-8-sig")
        self.assertIn("page one\x0cpage\x08 two\x1f", content)


class CsvCellTests(SimpleTestCase):
    """S92: the CSV writer escapes text a spreadsheet would read as a
    formula, past any indent."""

    def test_text_that_starts_like_a_formula_gets_an_apostrophe(self):
        for text in ("=1+1", "+1", "-1", "@x", "\t=1", "\r=1"):
            with self.subTest(text=text):
                self.assertEqual(_csv_cell(text), "'" + text)

    def test_the_apostrophe_goes_after_the_indent_so_the_indent_stays(self):
        self.assertEqual(_csv_cell("  =1+1"), "  '=1+1")
        self.assertEqual(_csv_cell("    @x"), "    '@x")

    def test_plain_text_is_left_alone(self):
        for text in ("Groceries", "  Groceries", "  ", "", " a=b"):
            with self.subTest(text=text):
                self.assertEqual(_csv_cell(text), text)

    def test_amounts_dates_and_nothing_are_written_in_their_csv_form(self):
        self.assertEqual(_csv_cell(None), "")
        self.assertEqual(_csv_cell(Decimal("-1.5")), "-1.50")
        self.assertEqual(_csv_cell(date(2026, 1, 2)), "2026-01-02")


class FormulaLikeNamesInReportExportsTests(LoggedInWithAccountTestCase):
    """S92: the layouts indent a subcategory's name with two spaces, and
    used to leave a name that starts like a formula unescaped behind
    that indent. The CSV now looks past the indent; the Excel file keeps
    every name as text."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        main = Category.objects.create(name="=SUM(1)", category_type=Category.CategoryType.EXPENSE)
        sub = Category.objects.create(
            name="+2", parent=main, category_type=Category.CategoryType.EXPENSE
        )
        for category in (main, sub):
            Transaction.objects.create(
                account=cls.account,
                date=timezone.localdate(),
                category=category,
                amount=Decimal("-5.00"),
            )
        Account.objects.create(name="@evil")

    def csv_names(self, slug):
        response = self.client.get(
            reverse("finance:export_report", args=[slug]), {"format": "csv"}
        )
        return [row[0] for row in csv_rows(response)[1:]]

    def xlsx_cells(self, slug):
        response = self.client.get(
            reverse("finance:export_report", args=[slug]), {"format": "xlsx"}
        )
        sheet = load_workbook(io.BytesIO(response.content)).active
        return [sheet.cell(row=row, column=1) for row in range(2, sheet.max_row + 1)]

    def test_csv_escapes_the_main_category_and_the_indented_subcategory(self):
        for slug in ("spending", "spending-vs-average"):
            with self.subTest(slug=slug):
                names = self.csv_names(slug)
                self.assertIn("'=SUM(1)", names)
                self.assertIn("  '+2", names)
                self.assertNotIn("  +2", names)

    def test_csv_escapes_an_indented_account_name_in_net_worth_too(self):
        names = self.csv_names("net-worth")
        self.assertIn("  '@evil", names)
        self.assertNotIn("  @evil", names)

    def test_xlsx_keeps_every_name_as_plain_text(self):
        for slug in ("spending", "spending-vs-average"):
            with self.subTest(slug=slug):
                cells = {cell.value: cell for cell in self.xlsx_cells(slug)}
                for name in ("=SUM(1)", "  +2"):
                    self.assertEqual(cells[name].data_type, "s")

    def give_every_report_some_rows_with_odd_names(self):
        income = Category.objects.create(name="@bonus", category_type=Category.CategoryType.INCOME)
        Transaction.objects.create(
            account=self.account,
            date=timezone.localdate(),
            category=income,
            amount=Decimal("10.00"),
        )
        watched = Category.objects.get(name="=SUM(1)")
        Profile.for_user(self.user).watched_expenses_categories.set([watched])

    def test_every_report_export_escapes_its_names_in_csv(self):
        self.give_every_report_some_rows_with_odd_names()

        for slug in REPORT_EXPORTS:
            names = self.csv_names(slug)
            with self.subTest(slug=slug):
                self.assertTrue(names, "an export with rows to check")
            for name in names:
                with self.subTest(slug=slug, name=name):
                    self.assertFalse(name.lstrip(" ").startswith(("=", "+", "-", "@")))

    def test_every_report_export_keeps_its_names_as_text_in_excel(self):
        self.give_every_report_some_rows_with_odd_names()

        for slug in REPORT_EXPORTS:
            cells = [cell for cell in self.xlsx_cells(slug) if cell.value is not None]
            with self.subTest(slug=slug):
                self.assertTrue(cells, "an export with rows to check")
            for cell in cells:
                with self.subTest(slug=slug, name=cell.value):
                    self.assertEqual(cell.data_type, "s")


class ReportExportTests(LoggedInWithAccountTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.groceries = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        Transaction.objects.create(
            account=cls.account,
            date=timezone.localdate(),
            category=cls.groceries,
            amount=Decimal("-42.00"),
        )

    def test_spending_export_has_a_plain_amount_column_when_not_subtotaled(self):
        response = self.client.get(
            reverse("finance:export_report", args=["spending"]), {"format": "csv"}
        )

        rows = csv_rows(response)
        self.assertEqual(rows[0], ["Category", "Spending"])

    def test_spending_export_gets_period_columns_when_subtotaled(self):
        response = self.client.get(
            reverse("finance:export_report", args=["spending"]),
            {"format": "csv", "subtotal": "month"},
        )

        rows = csv_rows(response)
        self.assertIn("Total", rows[0])
        self.assertGreater(len(rows[0]), 2)  # Category + at least one period + Total

    def test_watched_expenses_export_404s_when_nothing_is_chosen(self):
        response = self.client.get(
            reverse("finance:export_report", args=["watched-expenses"]), {"format": "csv"}
        )
        self.assertEqual(response.status_code, 404)

    def test_net_worth_export_has_a_group_row_an_account_row_and_a_total_row(self):
        response = self.client.get(
            reverse("finance:export_report", args=["net-worth"]), {"format": "csv"}
        )

        rows = csv_rows(response)
        names = [row[0] for row in rows[1:]]
        self.assertIn("  Checking", names)
        self.assertIn("Physical Liquid", names)
        self.assertIn("Total", names)


class ReportExportRegistryTests(LoggedInWithAccountTestCase):
    """5.2 (F15, F4): one registry and view for every report export."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.groceries = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        Transaction.objects.create(
            account=cls.account,
            date=timezone.localdate(),
            category=cls.groceries,
            amount=Decimal("-42.00"),
        )

    def _csv(self, slug, **params):
        response = self.client.get(
            reverse("finance:export_report", args=[slug]), {"format": "csv", **params}
        )
        return response, csv_rows(response)

    def test_every_report_exports_as_csv_and_xlsx(self):
        profile = Profile.for_user(self.user)
        profile.watched_expenses_categories.add(self.groceries)
        for slug in REPORT_EXPORTS:
            for fmt, content_type in (("csv", "text/csv"), ("xlsx", "spreadsheetml")):
                with self.subTest(slug=slug, format=fmt):
                    response = self.client.get(
                        reverse("finance:export_report", args=[slug]), {"format": fmt}
                    )
                    self.assertEqual(response.status_code, 200)
                    self.assertIn(content_type, response["Content-Type"])
                    self.assertIn(
                        f"stashy-{REPORT_EXPORTS[slug].filename}-", response["Content-Disposition"]
                    )

    def test_an_unknown_report_is_a_404(self):
        response = self.client.get(reverse("finance:export_report", args=["no-such-report"]))
        self.assertEqual(response.status_code, 404)

    def test_watched_expenses_without_categories_explains_itself(self):
        response = self.client.get(reverse("finance:export_report", args=["watched-expenses"]))
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "add some in Settings", status_code=404)

    def test_each_layout_keeps_its_columns(self):
        _response, rows = self._csv("income-expense")
        self.assertEqual(rows[0], ["Category", "Amount"])
        _response, rows = self._csv("spending-vs-average")
        self.assertEqual(rows[0], ["Category", "Current", "Average", "Difference"])
        _response, rows = self._csv("net-worth")
        self.assertEqual(rows[0][0], "Account")
        self.assertEqual(rows[-1][0], "Total")

    def test_the_income_and_expense_vs_average_file_closes_with_the_label_the_page_uses(self):
        """S94: the page calls that table's closing row "Net" (it adds
        income and expense), and the file used to say "Total"."""
        # The page draws the table only with two earlier periods to
        # compare with.
        salary = Category.objects.create(name="Salary", category_type=Category.CategoryType.INCOME)
        last_month = timezone.localdate().replace(day=1) - timedelta(days=1)
        month_before = last_month.replace(day=1) - timedelta(days=1)
        for when in (last_month, month_before):
            Transaction.objects.create(
                account=self.account, date=when, category=salary, amount=Decimal("100.00")
            )

        page = self.client.get(reverse("finance:reports")).content.decode()
        page_label = re.search(
            r"incexpavg-.*?<tfoot>\s*<tr[^>]*>\s*<td>([^<]*)</td>", page, re.S
        ).group(1)
        self.assertEqual(page_label, "Net")

        _response, rows = self._csv("income-expense-vs-average")

        self.assertEqual(rows[-1][0], page_label)

    def test_the_other_report_files_still_end_with_a_total_row(self):
        salary = Category.objects.create(name="Salary", category_type=Category.CategoryType.INCOME)
        Transaction.objects.create(
            account=self.account,
            date=timezone.localdate(),
            category=salary,
            amount=Decimal("100.00"),
        )

        for slug in ("spending", "income", "spending-vs-average"):
            with self.subTest(report=slug):
                _response, rows = self._csv(slug)
                self.assertEqual(rows[-1][0], "Total")

    def test_income_expense_vs_average_export_has_the_summary_rows_the_page_shows(self):
        """S3: the page adds an Income total and an Expense total row;
        the export used to lack them."""
        salary = Category.objects.create(name="Salary", category_type=Category.CategoryType.INCOME)
        Transaction.objects.create(
            account=self.account,
            date=timezone.localdate(),
            category=salary,
            amount=Decimal("100.00"),
        )

        _response, rows = self._csv("income-expense-vs-average")
        by_name = {row[0]: row for row in rows[1:]}
        page_table = self.client.get(reverse("finance:reports")).context[
            "income_expense_vs_average_table"
        ]

        self.assertEqual(by_name["Income total"][1], "100.00")
        self.assertEqual(by_name["Expense total"][1], "42.00")
        page_names = [row["name"] for group in page_table["groups"] for row in group["rows"]]
        # Not the last row: that is the footer, which the page names
        # its own way.
        self.assertEqual([row[0].strip() for row in rows[1:-1]], page_names)

    def test_income_expense_vs_average_export_leaves_every_average_blank_with_no_earlier_periods(
        self,
    ):
        """ "Earliest to date" has nothing earlier to average: the
        Summary rows say so like the category rows do, instead of an
        average of 0.00."""
        _response, rows = self._csv("income-expense-vs-average", range="earliest")
        by_name = {row[0].strip(): row for row in rows[1:]}

        self.assertEqual(by_name["Expense total"][1], "42.00")
        for name in ("Groceries", "Income total", "Expense total"):
            with self.subTest(name=name):
                self.assertEqual(by_name[name][2:], ["", ""])  # Average, Difference

    def test_every_export_link_on_the_reports_page_works(self):
        Profile.for_user(self.user).watched_expenses_categories.add(self.groceries)
        page = self.client.get(reverse("finance:reports"), {"subtotal": "month"}).content.decode()
        links = set(re.findall(r'href="(/reports/export/[^"]+)"', page))
        slugs = {re.match(r"/reports/export/([^/]+)/", link).group(1) for link in links}
        self.assertEqual(slugs, set(REPORT_EXPORTS))
        for link in links:
            with self.subTest(link=link):
                response = self.client.get(link.replace("&amp;", "&"))
                self.assertEqual(response.status_code, 200)
                self.assertIn("subtotal=month", link)


class RefundExportTests(LoggedInWithAccountTestCase):
    """S50 and S3 in the files: a refund nets against its category in
    the CSV and the Excel file, a category that nets to a refund is a
    real negative number (never text), and the Income & expense vs
    average file holds the same rows and numbers as the page."""

    JANUARY = {"range": "custom", "start": "01/01/2026", "end": "31/01/2026"}

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.groceries = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        cls.organic = Category.objects.create(
            name="Organic", parent=cls.groceries, category_type=Category.CategoryType.EXPENSE
        )
        cls.salary = Category.objects.create(
            name="Salary", category_type=Category.CategoryType.INCOME
        )

    def add(self, amount, category=None, on=date(2026, 1, 10)):
        Transaction.objects.create(
            account=self.account,
            date=on,
            category=category or self.groceries,
            amount=Decimal(amount),
        )

    def get_export(self, slug, fmt="csv", **params):
        return self.client.get(
            reverse("finance:export_report", args=[slug]),
            {"format": fmt, **self.JANUARY, **params},
        )

    def csv_rows(self, slug, **params):
        response = self.get_export(slug, **params)
        return csv_rows(response)

    def test_a_refund_shrinks_its_category_in_the_spending_csv(self):
        self.add("-100.00")
        self.add("30.00")

        rows = self.csv_rows("spending")

        self.assertEqual(
            rows, [["Category", "Spending"], ["Groceries", "70.00"], ["Total", "70.00"]]
        )

    def test_a_category_that_nets_to_a_refund_is_a_negative_number_in_the_csv_not_escaped_text(
        self,
    ):
        self.add("-40.00")
        self.add("100.00")

        rows = self.csv_rows("spending")

        self.assertEqual(
            rows[1:], [["Groceries", "-60.00"], ["Total", "-60.00"]]
        )  # no leading apostrophe

    def test_a_category_that_nets_to_a_refund_is_a_real_negative_number_in_excel(self):
        self.add("-40.00")
        self.add("100.00")

        sheet = load_workbook(io.BytesIO(self.get_export("spending", "xlsx").content)).active

        for cell in (sheet["B2"], sheet["B3"]):  # the Groceries row and the Total row
            self.assertEqual(cell.value, -60)
            self.assertEqual(cell.data_type, "n")
            self.assertEqual(cell.number_format, "0.00")

    def test_a_subcategorys_refund_is_indented_under_its_parent_and_nets_inside_it(self):
        self.add("-30.00")
        self.add("10.00", self.organic)

        rows = self.csv_rows("spending")

        self.assertEqual(
            rows[1:], [["Groceries", "20.00"], ["  Organic", "-10.00"], ["Total", "20.00"]]
        )

    def test_a_subtotaled_export_nets_each_period_on_its_own(self):
        self.add("-100.00", on=date(2026, 1, 10))
        self.add("30.00", on=date(2026, 2, 10))

        rows = self.csv_rows(
            "spending", range="custom", start="01/01/2026", end="28/02/2026", subtotal="month"
        )

        self.assertEqual(rows[0], ["Category", "Jan 2026", "Feb 2026", "Total"])
        self.assertEqual(rows[1], ["Groceries", "100.00", "-30.00", "70.00"])
        self.assertEqual(rows[2], ["Total", "100.00", "-30.00", "70.00"])

    def test_a_category_refunded_in_full_exports_as_plain_zero_not_minus_zero(self):
        self.add("-100.00")
        self.add("100.00")

        rows = self.csv_rows("spending")

        self.assertEqual(rows[1:], [["Groceries", "0.00"], ["Total", "0.00"]])

    def test_the_watched_expenses_file_nets_a_refund_too(self):
        Profile.for_user(self.user).watched_expenses_categories.set([self.groceries])
        self.add("-40.00")
        self.add("100.00")

        rows = self.csv_rows("watched-expenses")

        self.assertEqual(rows[1:], [["Groceries", "-60.00"], ["Total", "-60.00"]])

    def test_the_combined_file_keeps_expenses_negative_and_nets_a_refund_into_them(self):
        self.add("-100.00")
        self.add("30.00")
        self.add("1000.00", self.salary)

        rows = self.csv_rows("income-expense")

        self.assertEqual(
            rows[1:],
            [
                ["Salary", "1000.00"],
                ["Groceries", "-70.00"],
                ["Income total", "1000.00"],
                ["Expense total", "70.00"],
                ["Net total", "930.00"],
                ["Savings rate (%)", "93.00"],
            ],
        )

    def test_the_spending_vs_average_file_nets_a_refund_in_the_current_and_the_average_columns(
        self,
    ):
        self.add("-40.00")
        self.add("100.00")
        self.add("-50.00", on=date(2025, 12, 10))

        rows = self.csv_rows("spending-vs-average")

        self.assertEqual(rows[0], ["Category", "Current", "Average", "Difference"])
        self.assertEqual(rows[1], ["Groceries", "-60.00", "50.00", "-110.00"])

    def add_two_months_for_the_vs_average_tables(self):
        self.add("1000.00", self.salary)
        self.add("-250.00")
        self.add("30.00")  # a refund this month
        self.add("800.00", self.salary, on=date(2025, 12, 5))
        self.add("-200.00", on=date(2025, 12, 6))

    def test_the_income_and_expense_vs_average_file_has_the_same_rows_and_numbers_as_the_page(
        self,
    ):
        self.add_two_months_for_the_vs_average_tables()

        table = self.client.get(reverse("finance:reports"), self.JANUARY).context[
            "income_expense_vs_average_table"
        ]
        rows = self.csv_rows("income-expense-vs-average")

        def cells(row):
            average, difference = row["average"], row["difference"]
            return [
                f"{row['current']:.2f}",
                "" if average is None else f"{average:.2f}",
                "" if difference is None else f"{difference:.2f}",
            ]

        page_rows = [
            (row["name"], cells(row)) for group in table["groups"] for row in group["rows"]
        ]
        file_rows = [(row[0].strip(), row[1:]) for row in rows[1:-1]]  # not the footer
        self.assertEqual(file_rows, page_rows)
        self.assertEqual(dict(file_rows)["Income total"], ["1000.00", "800.00", "200.00"])
        self.assertEqual(
            dict(file_rows)["Expense total"], ["220.00", "200.00", "20.00"]
        )  # 250 less the refund

    def test_the_income_and_expense_vs_average_excel_file_has_the_summary_rows_as_numbers(self):
        self.add_two_months_for_the_vs_average_tables()

        sheet = load_workbook(
            io.BytesIO(self.get_export("income-expense-vs-average", "xlsx").content)
        ).active

        by_name = {row[0].value.strip(): row[1:] for row in sheet.iter_rows(min_row=2)}
        self.assertEqual([cell.value for cell in by_name["Income total"]], [1000, 800, 200])
        self.assertEqual([cell.value for cell in by_name["Expense total"]], [220, 200, 20])
        for cell in by_name["Expense total"]:
            self.assertEqual((cell.data_type, cell.number_format), ("n", "0.00"))

    def test_a_refund_only_periods_expense_total_is_a_negative_number_in_the_file(self):
        self.add("1000.00", self.salary)
        self.add("50.00")
        self.add("-200.00", on=date(2025, 12, 6))

        rows = {row[0]: row[1:] for row in self.csv_rows("income-expense-vs-average")}

        self.assertEqual(rows["Expense total"], ["-50.00", "200.00", "-250.00"])


class ExportNamesCarryTheTimeTests(LoggedInWithAccountTestCase):
    """Plan 04 R4: several exports on one day get their own names."""

    STAMP = r"\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}"

    def test_a_list_export_has_the_date_and_time(self):
        response = self.client.get(reverse("finance:export_accounts"), {"format": "csv"})
        self.assertRegex(
            response["Content-Disposition"], rf'filename="stashy-accounts-{self.STAMP}\.csv"'
        )

    def test_a_report_export_has_the_date_and_time(self):
        response = self.client.get(
            reverse("finance:export_report", args=["net-worth"]), {"format": "xlsx"}
        )
        self.assertRegex(
            response["Content-Disposition"], rf'filename="stashy-net-worth-{self.STAMP}\.xlsx"'
        )
        self.assertTrue(re.search(self.STAMP, response["Content-Disposition"]))


class AccountExportQueryTests(LoggedInWithAccountTestCase):
    """8.15 (F56): every balance in the accounts export comes from the
    same query."""

    def queries_with(self, count):
        create_accounts_with_a_transaction(count)
        response, query_count = self.get_and_count_queries(reverse("finance:export_accounts"))
        self.assertEqual(response.status_code, 200)
        return query_count

    def test_more_accounts_need_no_more_queries(self):
        self.assertEqual(self.queries_with(1), self.queries_with(4))


class ReportExportAccountFilterTests(LoggedInWithAccountTestCase):
    """The Account filter reaches every report file as it reaches the
    page: both build their table in finance/report_tables.py. Checking
    holds Groceries and Salary, Savings holds Travel and Interest."""

    JANUARY = {"range": "custom", "start": "01/01/2026", "end": "31/01/2026"}
    # What the Savings file lists, its closing row included.
    SAVINGS_ROWS = {
        "spending": ["Travel", "Total"],
        "income": ["Interest", "Total"],
        "income-expense": [
            "Interest",
            "Travel",
            "Income total",
            "Expense total",
            "Net total",
            "Savings rate (%)",
        ],
        "spending-vs-average": ["Travel", "Total"],
        "income-vs-average": ["Interest", "Total"],
        "income-expense-vs-average": [
            "Interest",
            "Travel",
            "Income total",
            "Expense total",
            "Net",
        ],
        "watched-expenses": ["Travel", "Total"],
    }

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        expense, income = Category.CategoryType.EXPENSE, Category.CategoryType.INCOME
        groceries = Category.objects.create(name="Groceries", category_type=expense)
        travel = Category.objects.create(name="Travel", category_type=expense)
        salary = Category.objects.create(name="Salary", category_type=income)
        interest = Category.objects.create(name="Interest", category_type=income)
        cls.savings = Account.objects.create(name="Savings")
        Profile.for_user(cls.user).watched_expenses_categories.add(groceries, travel)
        activity = [
            (cls.account, groceries, "-40.00"),
            (cls.account, salary, "1000.00"),
            (cls.savings, travel, "-300.00"),
            (cls.savings, interest, "50.00"),
        ]
        for account, category, amount in activity:
            Transaction.objects.create(
                account=account, date=date(2026, 1, 10), category=category, amount=Decimal(amount)
            )

    def get_savings_file(self, slug):
        return self.client.get(
            reverse("finance:export_report", args=[slug]),
            {"format": "csv", **self.JANUARY, "account": self.savings.pk},
        )

    def test_each_report_file_lists_only_the_chosen_accounts_rows(self):
        for slug, expected in self.SAVINGS_ROWS.items():
            with self.subTest(report=slug):
                rows = csv_rows(self.get_savings_file(slug))

                self.assertEqual([row[0].strip() for row in rows[1:]], expected)

    def test_the_amounts_in_the_file_are_that_accounts_alone(self):
        rows = csv_rows(self.get_savings_file("income-expense"))

        self.assertEqual(
            rows,
            [
                ["Category", "Amount"],
                ["Interest", "50.00"],
                ["Travel", "-300.00"],
                ["Income total", "50.00"],
                ["Expense total", "300.00"],
                ["Net total", "-250.00"],
                ["Savings rate (%)", "-500.00"],
            ],
        )


class EmptyRangeReportExportTests(LoggedInWithAccountTestCase):
    """A range with nothing in it still exports: a file with its header
    row, and the totals that exist, never an error page."""

    JANUARY = {"range": "custom", "start": "01/01/2026", "end": "31/01/2026"}
    VS_AVERAGE_HEADER = ["Category", "Current", "Average", "Difference"]

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.groceries = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        cls.salary = Category.objects.create(
            name="Salary", category_type=Category.CategoryType.INCOME
        )
        Profile.for_user(cls.user).watched_expenses_categories.add(cls.groceries)

    def get_file(self, slug, fmt="csv"):
        return self.client.get(
            reverse("finance:export_report", args=[slug]), {"format": fmt, **self.JANUARY}
        )

    def add_earlier_activity(self):
        """Groceries in December and Salary in November: before the
        range, so inside the periods it is averaged against."""
        for when, category, amount in (
            (date(2025, 12, 10), self.groceries, "-40.00"),
            (date(2025, 11, 10), self.salary, "100.00"),
        ):
            Transaction.objects.create(
                account=self.account, date=when, category=category, amount=Decimal(amount)
            )

    def test_with_no_transactions_at_all_every_report_exports_as_csv_and_excel(self):
        for slug in REPORT_EXPORTS:
            for fmt in ("csv", "xlsx"):
                with self.subTest(report=slug, format=fmt):
                    response = self.get_file(slug, fmt)

                    self.assertEqual(response.status_code, 200)
                    if fmt == "xlsx":
                        sheet = load_workbook(io.BytesIO(response.content)).active
                        first_heading = "Account" if slug == "net-worth" else "Category"
                        self.assertEqual(sheet.cell(row=1, column=1).value, first_heading)

    def test_the_category_files_of_an_empty_range_hold_only_their_header(self):
        for slug, header in (
            ("spending", ["Category", "Spending"]),
            ("income", ["Category", "Income"]),
            ("income-expense", ["Category", "Amount"]),
            ("watched-expenses", ["Category", "Spending"]),
            ("spending-vs-average", self.VS_AVERAGE_HEADER),
            ("income-vs-average", self.VS_AVERAGE_HEADER),
        ):
            with self.subTest(report=slug):
                self.assertEqual(csv_rows(self.get_file(slug)), [header])

    def test_the_income_and_expense_vs_average_file_of_an_empty_range_has_only_the_summary(self):
        self.assertEqual(
            csv_rows(self.get_file("income-expense-vs-average")),
            [
                self.VS_AVERAGE_HEADER,
                ["Income total", "0.00", "0.00", "0.00"],
                ["Expense total", "0.00", "0.00", "0.00"],
            ],
        )

    def test_net_worth_of_an_empty_range_still_lists_the_account_at_zero(self):
        self.assertEqual(
            csv_rows(self.get_file("net-worth")),
            [
                ["Account", "Jan 2026"],
                ["Physical Liquid", "0.00"],
                ["  Checking", "0.00"],
                ["Total", "0.00"],
            ],
        )

    def test_activity_before_the_range_shows_as_zero_now_against_the_average(self):
        self.add_earlier_activity()

        self.assertEqual(csv_rows(self.get_file("spending")), [["Category", "Spending"]])
        self.assertEqual(
            csv_rows(self.get_file("income-expense-vs-average")),
            [
                self.VS_AVERAGE_HEADER,
                ["Salary", "0.00", "50.00", "-50.00"],
                ["Groceries", "0.00", "-20.00", "20.00"],
                ["Income total", "0.00", "50.00", "-50.00"],
                ["Expense total", "0.00", "20.00", "-20.00"],
                ["Net", "0.00", "30.00", "-30.00"],
            ],
        )


class OverflowingSubtotalReportExportTests(LoggedInWithAccountTestCase):
    """R38: the page answers a Subtotal with more than 36 columns by a
    notice on each card. The card offers no Export; an address typed
    by hand gives a file holding the notice."""

    TWO_MONTHS = {"range": "custom", "start": "01/01/2026", "end": "28/02/2026"}
    WEEKS_OF_2026 = {  # 53 columns
        "range": "custom",
        "start": "01/01/2026",
        "end": "31/12/2026",
        "subtotal": "week",
    }
    CATEGORY_REPORTS = ("spending", "income", "income-expense", "watched-expenses")

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        groceries = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        salary = Category.objects.create(name="Salary", category_type=Category.CategoryType.INCOME)
        Profile.for_user(cls.user).watched_expenses_categories.add(groceries)
        for category, amount in ((groceries, "-40.00"), (salary, "100.00")):
            Transaction.objects.create(
                account=cls.account,
                date=date(2026, 2, 10),
                category=category,
                amount=Decimal(amount),
            )

    def files_that_look_empty(self, **query):
        """The category reports whose file is only its header row."""
        looking_empty = []
        for slug in self.CATEGORY_REPORTS:
            response = self.client.get(
                reverse("finance:export_report", args=[slug]), {"format": "csv", **query}
            )
            if response.status_code == 200 and len(csv_rows(response)) == 1:
                looking_empty.append(slug)
        return looking_empty

    def test_the_same_data_with_a_subtotal_that_fits_has_its_rows(self):
        """The control for the test below: the rows are in the range."""
        self.assertEqual(self.files_that_look_empty(**self.TWO_MONTHS, subtotal="month"), [])

    def test_too_many_subtotal_columns_export_the_notice(self):
        notice = "Too many weeks to show here. Try subtotaling by month instead."
        for slug in (*self.CATEGORY_REPORTS, "net-worth"):
            with self.subTest(report=slug):
                response = self.client.get(
                    reverse("finance:export_report", args=[slug]),
                    {"format": "csv", **self.WEEKS_OF_2026},
                )
                self.assertEqual(csv_rows(response), [["Note"], [notice]])

    def test_a_card_with_the_notice_has_no_export(self):
        def offered(query):
            page = self.client.get(reverse("finance:reports"), query)
            return [
                slug
                for slug in (*self.CATEGORY_REPORTS, "net-worth", "spending-vs-average")
                if reverse("finance:export_report", args=[slug]) in page.content.decode()
            ]

        self.assertEqual(offered(self.WEEKS_OF_2026), ["spending-vs-average"])
        self.assertEqual(len(offered(self.TWO_MONTHS)), 6)
