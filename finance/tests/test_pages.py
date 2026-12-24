"""Checks that hold for every page: no leaked template syntax, nothing
loaded from the internet, the error pages, the frame of the pages
outside the app, the sidebar, the help-card tips, the Cancel link of
every form, and where the scripts live."""

import re
from datetime import date
from decimal import Decimal
from html.parser import HTMLParser

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_not_required
from django.contrib.staticfiles import finders
from django.template.loader import render_to_string
from django.test import Client, SimpleTestCase, override_settings
from django.urls import path as url_path
from django.urls import reverse
from django.utils import timezone

from ..models import Account, Category, Payee, Profile, Reminder, Transaction
from .base import (
    LEAKED_TEMPLATE_SYNTAX,
    LoggedInWithAccountTestCase,
    StashClient,
    StashTestCase,
    every_finance_url,
    leaked_syntax_in,
)


# Public, so the crash happens for an anonymous client too: this URLconf
# has no login page for LoginRequiredMiddleware to redirect to.
@login_not_required
def _broken_view(request):
    raise RuntimeError("deliberate failure for the 500 page test")


urlpatterns = [url_path("broken/", _broken_view)]


class _NamesOnAPage(HTMLParser):
    """Collects what a screen reader needs from a page: the ids it has,
    the ids it points at, and the controls and buttons with no name."""

    CONTROLS = ("input", "select", "textarea")
    NAMED_BY_THEIR_FACE = ("hidden", "submit", "button", "reset")

    def __init__(self):
        super().__init__()
        self.ids, self.references, self.label_targets = set(), set(), set()
        self.not_wrapped, self.nameless = [], []
        self._open_labels = 0
        self._open_clickables = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        named = attrs.get("aria-label") or attrs.get("aria-labelledby") or attrs.get("title")
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        for name in ("aria-describedby", "aria-labelledby"):
            self.references.update((attrs.get(name) or "").split())
        if tag == "label":
            self._open_labels += 1
            if attrs.get("for"):
                self.references.add(attrs["for"])
                self.label_targets.add(attrs["for"])
        is_control = tag in self.CONTROLS and attrs.get("type") not in self.NAMED_BY_THEIR_FACE
        if is_control and not named and not self._open_labels:
            self.not_wrapped.append((tag, attrs))
        if attrs.get("role") == "button" and not named:
            self.nameless.append(f"<{tag} role=button> {attrs}")
        if tag == "canvas" and not (named and attrs.get("role") == "img"):
            self.nameless.append(f"<canvas> {attrs}")
        if tag in ("a", "button"):
            needs_a_name = tag == "button" or "btn" in (attrs.get("class") or "").split()
            self._open_clickables.append([needs_a_name and not named, tag, attrs, ""])

    def handle_data(self, data):
        for clickable in self._open_clickables:
            clickable[3] += data.strip()

    def handle_endtag(self, tag):
        if tag == "label":
            self._open_labels -= 1
        if tag in ("a", "button") and self._open_clickables:
            nameless_without_text, tag, attrs, text = self._open_clickables.pop()
            if nameless_without_text and not text:
                self.nameless.append(f"<{tag}> {attrs}")


def accessibility_gaps(html):
    """What a screen reader would trip over in `html`."""
    page = _NamesOnAPage()
    page.feed(html)
    gaps = [f"nothing has the id {target!r}" for target in page.references - page.ids]
    gaps += page.nameless
    gaps += [
        f"<{tag}> has no label {attrs}"
        for tag, attrs in page.not_wrapped
        if attrs.get("id") not in page.label_targets
    ]
    return gaps


class AccessibilityGapsTests(SimpleTestCase):
    """The check the page tests lean on has to be able to fail."""

    def test_it_reports_each_kind_of_gap(self):
        gaps = accessibility_gaps(
            '<input type="text"><p aria-describedby="gone"></p><button></button>'
            '<canvas></canvas><i role="button"></i>'
        )
        self.assertEqual(len(gaps), 5, gaps)

    def test_named_things_pass(self):
        self.assertEqual(
            accessibility_gaps(
                '<label for="a">A</label><input id="a"><label>B <input></label>'
                '<button aria-label="Edit"></button><a class="btn">Go</a>'
            ),
            [],
        )


class ErrorPageTests(StashTestCase):
    """Tests always run with DEBUG off, the way Stashy.bat runs."""

    def test_a_missing_page_shows_the_friendly_404(self):
        response = self.client.get("/no-such-page/")

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        content = response.content.decode()
        self.assertIn("Nothing stashed here", content)
        self.assertIn("pill-gold", content)
        self.assertIn("Error 404", content)
        self.assertIn("stashy.css", content)
        for syntax in LEAKED_TEMPLATE_SYNTAX:
            self.assertNotIn(syntax, content)

    @override_settings(ROOT_URLCONF=__name__)
    def test_a_crash_shows_the_friendly_500_and_logs_the_traceback(self):
        self.client.raise_request_exception = False

        with self.assertLogs("django.request", level="ERROR") as logs:
            response = self.client.get("/broken/")

        self.assertEqual(response.status_code, 500)
        content = response.content.decode()
        self.assertIn("Something went wrong", content)
        self.assertIn("pill-danger", content)
        self.assertIn("Error 500", content)
        self.assertIn(r"logs\stashy.log", content)
        for syntax in LEAKED_TEMPLATE_SYNTAX:
            self.assertNotIn(syntax, content)
        self.assertIn("deliberate failure for the 500 page test", "\n".join(logs.output))


class MascotFrameTests(LoggedInWithAccountTestCase):
    """S19: the pages outside the app (the picker, the PIN pages, the
    welcome wizard and the error pages) share one frame, so each has the
    squirrel, the wordmark and the light/dark switch."""

    databases = {"default", settings.TEST_STASH}  # the picker looks at the placeholder

    def pages(self):
        """Each kind of page's HTML. The 500 page is rendered the way
        Django renders it: with no request and no context."""
        picker_client = Client()  # no stash chosen yet, so the picker and Create answer
        pin_client = StashClient()
        profile = Profile.for_user(self.user)
        profile.welcome_step = 0
        profile.save(update_fields=["welcome_step"])
        responses = {
            "the picker": picker_client.get(reverse("stash_picker")),
            "create a stash": picker_client.get(reverse("stash_create")),
            "the PIN screen": pin_client.get(reverse("login")),
            "forgot PIN": pin_client.get(reverse("forgot_pin")),
            "a welcome step": self.client.get(reverse("finance:welcome_step", args=[1])),
            "the 404 page": pin_client.get("/no-such-page/"),
        }
        pages = {name: response.content.decode() for name, response in responses.items()}
        pages["the recovery code"] = render_to_string(
            "registration/stash_recovery_code.html",
            {"recovery_code": "ABCD-EFGH-JKLM", "owner_possessive": "Alex's"},
        )
        pages["the 500 page"] = render_to_string("500.html")
        return pages

    def test_every_page_has_the_squirrel_the_wordmark_and_the_theme_switch(self):
        for name, html in self.pages().items():
            with self.subTest(page=name):
                self.assertEqual(html.count("mascot-full-720"), 1)
                self.assertEqual(html.count('class="stashy-wordmark"'), 1)
                self.assertEqual(html.count("data-theme-toggle"), 1)
                self.assertEqual(html.count("finance/js/stashy.js"), 1)

    def test_the_tagline_is_only_on_the_picker_the_pin_screen_and_create(self):
        with_tagline = {"the picker", "create a stash", "the PIN screen"}
        for name, html in self.pages().items():
            with self.subTest(page=name):
                self.assertEqual("Stash smarter." in html, name in with_tagline)

    def test_a_welcome_step_keeps_what_its_date_and_number_boxes_need(self):
        html = self.pages()["a welcome step"]

        self.assertIn("data-date-format=", html)
        self.assertIn("data-decimal-separator=", html)
        # stashy.js reads the date format when it loads, so flatpickr
        # (which it calls) and Bootstrap come first.
        scripts = ("bootstrap.bundle", "flatpickr.min.js", "stashy.js")
        order = [html.index(name) for name in scripts]
        self.assertEqual(order, sorted(order))

    def test_a_welcome_step_that_needs_room_gets_the_wider_card(self):
        profile = Profile.for_user(self.user)
        profile.welcome_step = 1  # so steps 1 and 2 can be viewed
        profile.save(update_fields=["welcome_step"])

        short_form = self.client.get(reverse("finance:welcome_step", args=[1])).content.decode()
        categories = self.client.get(reverse("finance:welcome_step", args=[2])).content.decode()

        self.assertNotIn("login-card-wide", short_form)
        self.assertIn("login-card-wide", categories)


class RenderCheckTests(LoggedInWithAccountTestCase):
    """Every page renders without leaked template syntax."""

    # The URL names in finance/urls.py that are not an HTML page you
    # open with a plain GET. Every other name must render. A new URL
    # name has to be in one of the two groups, so a new page can't skip
    # this check.
    NOT_A_PAGE = frozenset(
        {
            # JSON.
            "api_payee_autofill",
            "api_payee_list",
            # POST only.
            "import_confirm",
            # A file.
            "export_accounts",
            "export_categories",
            "export_payees",
            "export_report",
            "export_transactions",
            # The restore page needs a real backup file; test_backup.py
            # visits it.
            "backup_restore",
            # They only take POST and answer with a redirect or JSON.
            "check_rates",
            "create_backup",
            "reminder_skip",
            "save_watched_expenses",
            "transaction_quick_edit",
            # A finished stash is sent away from the wizard; the next
            # test visits its steps.
            "welcome_step",
        }
    )

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.category = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        cls.payee = Payee.objects.create(name="Corner Shop")
        cls.transaction = Transaction.objects.create(
            account=cls.account,
            date=timezone.localdate(),
            category=cls.category,
            payee=cls.payee,
            amount=Decimal("-5"),
        )
        cls.reminder = Reminder.objects.create(
            account=cls.account, next_due_date=timezone.localdate()
        )
        cls.recurring = Reminder.objects.create(
            account=cls.account,
            next_due_date=timezone.localdate(),
            frequency="monthly",
            end_date=date(2099, 12, 31),
        )
        Profile.for_user(cls.user).watched_expenses_categories.add(cls.category)

    def pk_of(self, url_name):
        """The id of the row this URL name is about (`account_edit` ->
        the account's)."""
        rows = {
            "account": self.account,
            "category": self.category,
            "payee": self.payee,
            "transaction": self.transaction,
            "reminder": self.reminder,
        }
        return rows[url_name.split("_")[0]].pk

    def every_page_html(self):
        """(name, HTML) of each page you can open, and some sent back
        with errors, whose error boxes need their ids."""
        for name, url in every_finance_url(self.pk_of):
            response = self.client.get(url)
            if response.status_code == 200 and "text/html" in response["Content-Type"]:
                yield name, response.content.decode()
        account = self.account.pk
        reconcile = reverse("finance:account_reconcile", args=[account])
        refused = {
            "reconcile's checklist": self.client.post(
                reconcile, {"statement_date": "31/01/2026", "statement_balance": "-5.00"}
            ),
            "a refused reconcile": self.client.post(reconcile, {"statement_date": "x"}),
            "a refused account": self.client.post(reverse("finance:account_add"), {}),
            "a refused transaction": self.client.post(
                reverse("finance:transaction_add"), {"date": "x", "amount": "x"}
            ),
            "a refused transfer": self.client.post(
                reverse("finance:account_transfer", args=[account]), {"amount": "-1"}
            ),
            "a refused import": self.client.post(reverse("finance:import_transactions"), {}),
            "a refused PIN change": self.client.post(reverse("finance:change_pin"), {}),
        }
        for name, response in refused.items():
            self.assertEqual(response.status_code, 200, name)
            yield name, response.content.decode()

    def test_every_control_has_a_name_and_every_reference_an_element(self):
        for name, html in self.every_page_html():
            with self.subTest(page=name):
                self.assertEqual(accessibility_gaps(html), [])

    def test_no_page_leaks_template_syntax(self):
        not_pages = set()
        for name, url in every_finance_url(self.pk_of):
            with self.subTest(name=name):
                response = self.client.get(url)
                if response.status_code != 200 or "text/html" not in response["Content-Type"]:
                    not_pages.add(name)
                    continue
                self.assertEqual(leaked_syntax_in(response.content.decode()), [])
        self.assertEqual(sorted(not_pages), sorted(self.NOT_A_PAGE))

    def test_the_pages_you_only_reach_by_a_choice_or_a_post_dont_leak_either(self):
        edit_url = reverse("finance:reminder_edit", args=[self.recurring.pk])
        reconcile_url = reverse("finance:account_reconcile", args=[self.account.pk])
        pages = {
            "the reminder's scope question": self.client.get(edit_url),
            "editing only this occurrence": self.client.get(edit_url, {"scope": "this"}),
            "editing the whole series": self.client.get(edit_url, {"scope": "series"}),
            "reconcile's checklist": self.client.post(
                reconcile_url, {"statement_date": "31/01/2026", "statement_balance": "-5.00"}
            ),
        }
        for name, response in pages.items():
            with self.subTest(page=name):
                self.assertEqual(response.status_code, 200)
                self.assertEqual(leaked_syntax_in(response.content.decode()), [])

    def test_no_welcome_step_leaks_template_syntax(self):
        profile = Profile.for_user(self.user)
        for step in range(1, Profile.WELCOME_STEPS_DONE + 1):
            with self.subTest(step=step):
                profile.welcome_step = (
                    step - 1
                )  # the wizard shows the step after the last finished one
                profile.save(update_fields=["welcome_step"])
                response = self.client.get(reverse("finance:welcome_step", args=[step]))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(leaked_syntax_in(response.content.decode()), [])
                self.assertEqual(accessibility_gaps(response.content.decode()), [])


class PublicPagesRenderCheckTests(StashTestCase):
    """The pages you reach before logging in render without leaked
    template syntax too."""

    # The stash picker runs before any stash is chosen, on `default`,
    # the empty placeholder.
    databases = {"default", settings.TEST_STASH}

    @classmethod
    def setUpTestData(cls):
        # The stash's own user and Profile, which the PIN pages look
        # for.
        Profile.for_user(
            get_user_model().objects.create_user(settings.TEST_STASH, password="1234")
        )

    def test_no_public_page_leaks_template_syntax(self):
        # A fresh browser hasn't chosen a stash yet; self.client has
        # (see base.py).
        pages = {
            "stash_picker": Client().get(reverse("stash_picker")),
            "stash_create": Client().get(reverse("stash_create")),
            "login": self.client.get(reverse("login")),
            "forgot_pin": self.client.get(reverse("forgot_pin")),
        }
        for name, response in pages.items():
            with self.subTest(page=name):
                self.assertEqual(response.status_code, 200)
                self.assertEqual(leaked_syntax_in(response.content.decode()), [])
                self.assertEqual(accessibility_gaps(response.content.decode()), [])


class HelpCardTipsTests(LoggedInWithAccountTestCase):
    """The help-card tips (finance/tips.py) show beside the forms."""

    def test_the_add_account_page_shows_its_tips(self):
        response = self.client.get(reverse("finance:account_add"))
        self.assertContains(response, "help-card")
        self.assertContains(response, "Institution is optional")
        self.assertContains(response, "Untick Is active instead of deleting it")

    def test_the_reminder_tip_names_the_real_due_soon_window(self):
        response = self.client.get(reverse("finance:reminder_add"))
        self.assertContains(
            response,
            f"Anything due within the next {Reminder.DUE_SOON_DAYS} days "
            "shows up on your dashboard.",
        )

    def test_the_import_page_shows_its_tips(self):
        response = self.client.get(reverse("finance:import_transactions"))
        self.assertContains(response, "Detect automatically")


class OfflineAndThemeTests(LoggedInWithAccountTestCase):
    EXTERNAL_ASSET = re.compile(r'(?:src|href)="https?://')

    def test_pages_load_nothing_from_the_internet(self):
        urls = [
            reverse(name)
            for name in (
                "finance:dashboard",
                "finance:transaction_list",
                "finance:account_add",
                "finance:reports",
                "finance:settings",
                "finance:category_list",
                "finance:category_add",
                "finance:payee_list",
            )
        ]
        urls.append(reverse("finance:account_detail", args=[self.account.pk]))
        for url in urls:
            content = self.client.get(url).content.decode()
            self.assertIsNone(self.EXTERNAL_ASSET.search(content), url)
            self.assertIn("data-theme-toggle", content)
        self.client.logout()
        self.client.choose_stash(settings.TEST_STASH)  # logging out forgets the stash too
        login = self.client.get(reverse("login")).content.decode()
        self.assertIsNone(self.EXTERNAL_ASSET.search(login))
        self.assertIn("mascot-full-720.webp", login)

    def test_every_referenced_static_file_exists(self):
        for path in (
            "finance/css/stashy.css",
            "finance/js/stashy.js",
            "finance/js/charts.js",
            "finance/js/dashboard.js",
            "finance/vendor/bootstrap/css/bootstrap.min.css",
            "finance/vendor/bootstrap/js/bootstrap.bundle.min.js",
            "finance/vendor/bootstrap-icons/bootstrap-icons.min.css",
            "finance/vendor/bootstrap-icons/fonts/bootstrap-icons.woff2",
            "finance/vendor/chartjs/chart.umd.min.js",
            "finance/vendor/flatpickr/flatpickr.min.js",
            "finance/vendor/fonts/nunito/nunito-cyrillic-wght-normal.woff2",
            "finance/vendor/fonts/manrope/manrope-latin-wght-normal.woff2",
            "finance/img/stashy-icon-32.png",
            "finance/img/stashy-icon-180.png",
            "finance/img/stashy-icon-192.png",
            "finance/img/mascot-face-96.png",
            "finance/img/mascot-face-192.png",
            "finance/img/mascot-full-720.webp",
        ):
            with self.subTest(path=path):
                self.assertIsNotNone(finders.find(path))


class CancelLinkTests(LoggedInWithAccountTestCase):
    """Cancel on a form or delete page is a real address, never
    `history.back()`: that leaves Stashy when the page was opened from
    outside, and after a refused save it goes back only as far as the
    empty form."""

    CANCEL = re.compile(r'<a href="([^"]*)"[^>]*>Cancel</a>')

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.category = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        cls.payee = Payee.objects.create(name="Lidl")
        cls.reminder = Reminder.objects.create(account=cls.account, next_due_date=date(2026, 9, 1))
        cls.series = Reminder.objects.create(
            account=cls.account,
            next_due_date=date(2026, 9, 1),
            frequency=Reminder.Frequency.MONTHLY,
            end_date=date(2027, 3, 1),
        )
        cls.transaction = Transaction.objects.create(
            account=cls.account, date=date(2026, 9, 1), amount=Decimal("-5.00")
        )
        cls.register = reverse("finance:account_detail", args=[cls.account.pk])

    def cancel_link(self, url, post=None):
        """Where the page's one Cancel goes (and that the page has no
        `javascript:` address anywhere)."""
        response = self.client.get(url) if post is None else self.client.post(url, post)
        self.assertEqual(response.status_code, 200, url)
        html = response.content.decode()
        self.assertNotIn("javascript:", html)
        found = self.CANCEL.findall(html)
        self.assertEqual(len(found), 1, url)
        return found[0]

    def test_every_form_and_delete_page_cancels_to_its_list(self):
        accounts = reverse("finance:account_list")
        categories = reverse("finance:category_list")
        payees = reverse("finance:payee_list")
        reminders = reverse("finance:reminder_list")
        cases = {
            reverse("finance:account_add"): accounts,
            reverse("finance:account_edit", args=[self.account.pk]): accounts,
            reverse("finance:account_delete", args=[self.account.pk]): accounts,
            reverse("finance:category_add"): categories,
            reverse("finance:category_edit", args=[self.category.pk]): categories,
            reverse("finance:category_delete", args=[self.category.pk]): categories,
            reverse("finance:payee_add"): payees,
            reverse("finance:payee_edit", args=[self.payee.pk]): payees,
            reverse("finance:payee_delete", args=[self.payee.pk]): payees,
            reverse("finance:reminder_add"): reminders,
            reverse("finance:reminder_edit", args=[self.reminder.pk]): reminders,
            reverse("finance:reminder_delete", args=[self.reminder.pk]): reminders,
            reverse("finance:transaction_add"): reverse("finance:transaction_list"),
            reverse("finance:transaction_edit", args=[self.transaction.pk]): self.register,
            reverse("finance:transaction_delete", args=[self.transaction.pk]): self.register,
        }
        for url, expected in cases.items():
            with self.subTest(url=url):
                self.assertEqual(self.cancel_link(url), expected)

    def test_a_form_shown_again_after_a_refused_save_still_cancels_to_its_list(self):
        for add, listing in (
            ("account_add", "account_list"),
            ("category_add", "category_list"),
            ("payee_add", "payee_list"),
            ("reminder_add", "reminder_list"),
            ("transaction_add", "transaction_list"),
        ):
            with self.subTest(page=add):
                url = reverse(f"finance:{add}")
                self.assertEqual(self.cancel_link(url, post={}), reverse(f"finance:{listing}"))

    def test_editing_a_series_cancels_from_the_question_and_from_the_form(self):
        edit = reverse("finance:reminder_edit", args=[self.series.pk])
        for query in ("", "?scope=this", "?scope=series"):
            with self.subTest(query=query):
                self.assertEqual(self.cancel_link(edit + query), reverse("finance:reminder_list"))

    def test_a_transaction_goes_back_to_where_it_was_opened_from(self):
        listing = reverse("finance:transaction_list")
        pk = self.transaction.pk
        for name, args in (
            ("transaction_add", []),
            ("transaction_edit", [pk]),
            ("transaction_delete", [pk]),
        ):
            with self.subTest(page=name):
                url = reverse(f"finance:{name}", args=args)
                self.assertEqual(self.cancel_link(f"{url}?next={listing}"), listing)

    def test_a_next_address_that_leaves_this_site_is_ignored(self):
        pk = self.transaction.pk
        for name, args, expected in (
            ("transaction_add", [], reverse("finance:transaction_list")),
            ("transaction_edit", [pk], self.register),
            ("transaction_delete", [pk], self.register),
        ):
            for next_url in (
                "https://evil.example/",
                "//evil.example/",
                "javascript:alert(1)",
                "/\\evil.example",
            ):
                with self.subTest(page=name, next=next_url):
                    url = reverse(f"finance:{name}", args=args)
                    self.assertEqual(self.cancel_link(f"{url}?next={next_url}"), expected)

    def test_a_refused_edit_still_cancels_to_the_account_the_transaction_is_in(self):
        other = Account.objects.create(name="Savings")
        url = reverse("finance:transaction_edit", args=[self.transaction.pk])
        # Another account picked and no amount: the save is refused.
        post = {"account": other.pk, "amount": "", "date": "2026-01-05"}

        self.assertEqual(self.cancel_link(url, post=post), self.register)

    def test_entering_a_reminder_cancels_to_the_reminders_list(self):
        url = reverse("finance:transaction_add") + f"?reminder={self.reminder.pk}"

        self.assertEqual(self.cancel_link(url), reverse("finance:reminder_list"))


class ScriptsLiveInFilesTests(LoggedInWithAccountTestCase):
    """What a page wants from its scripts is written on the page as
    data- attributes, and the scripts are files: nothing inline, so a
    Content-Security-Policy can be switched on later."""

    def html(self, url):
        return self.client.get(url).content.decode()

    def assert_in_order(self, html, *parts):
        positions = [html.index(part) for part in parts]
        self.assertEqual(positions, sorted(positions), parts)

    def test_every_app_page_loads_the_number_formatter_before_stashy_js(self):
        for name in ("dashboard", "transaction_list", "account_list", "settings", "reports"):
            with self.subTest(page=name):
                html = self.html(reverse(f"finance:{name}"))
                self.assert_in_order(html, "js/format.js", "js/stashy.js")

    def test_chart_js_loads_only_on_the_pages_with_charts(self):
        for name, page_script in (("dashboard", "js/dashboard.js"), ("reports", "js/reports.js")):
            with self.subTest(page=name):
                html = self.html(reverse(f"finance:{name}"))
                self.assert_in_order(
                    html, "js/format.js", "chartjs/chart.umd.min.js", "js/charts.js", page_script
                )
        pages_without_charts = ("transaction_list", "account_list", "payee_list", "settings")
        for name in pages_without_charts:
            with self.subTest(page=name):
                html = self.html(reverse(f"finance:{name}"))
                self.assertNotIn("chart.umd", html)
                self.assertNotIn("js/charts.js", html)

    def test_the_theme_is_set_by_a_file_in_the_head_before_the_styles(self):
        pages = {
            "an app page": self.html(reverse("finance:dashboard")),
            "the error page": render_to_string("500.html"),
            "a mascot page": StashClient().get(reverse("login")).content.decode(),
        }
        for name, html in pages.items():
            with self.subTest(page=name):
                self.assert_in_order(html, "js/theme-init.js", 'rel="stylesheet"')

    def test_the_filters_that_send_themselves_say_so_with_a_data_attribute(self):
        for name, count in (("transaction_list", 3), ("payee_list", 1), ("reminder_list", 1)):
            with self.subTest(page=name):
                html = self.html(reverse(f"finance:{name}"))
                self.assertEqual(html.count("data-auto-submit"), count)
                self.assertNotIn("onchange", html)

    def test_the_select_all_box_names_the_boxes_it_ticks(self):
        category = Category.objects.create(
            name="Groceries", category_type=Category.CategoryType.EXPENSE
        )
        html = self.html(reverse("finance:category_usage", args=[category.pk]))

        self.assertIn('data-select-all="transaction_id"', html)
        self.assertNotIn("<script>", html)

    def test_the_payee_box_carries_the_addresses_its_script_needs(self):
        html = self.html(reverse("finance:transaction_add"))

        self.assertIn("data-payee-autofill", html)
        self.assertIn(f'data-autofill-url="{reverse("finance:api_payee_autofill")}"', html)
        self.assertIn(f'data-payee-list-url="{reverse("finance:api_payee_list")}"', html)
        self.assert_in_order(html, "js/payee-autofill.js", "</body>")
        self.assertNotIn("stashyPayeeAutofill(", html)

    def test_the_recovery_page_asks_with_a_data_attribute_not_an_onclick(self):
        html = render_to_string(
            "registration/stash_recovery_code.html",
            {"recovery_code": "ABCD-EFGH-JKLM", "owner_possessive": "Alex's"},
        )

        self.assertIn("data-confirm=\"Make sure you've written the code down", html)
        self.assertNotIn("onclick", html)

    def test_the_form_pages_load_forms_js_and_nothing_inline(self):
        for name in ("account_add", "category_add", "payee_add", "reminder_add"):
            with self.subTest(page=name):
                html = self.html(reverse(f"finance:{name}"))
                self.assertEqual(html.count("js/forms.js"), 1)
                self.assertNotIn("<script>", html)


class SidebarHighlightTests(LoggedInWithAccountTestCase):
    def test_the_pages_under_settings_highlight_settings(self):
        link = f'<a href="{reverse("finance:settings")}" class="sidebar-action active">'
        for name in ("settings", "change_pin", "recovery_code"):
            with self.subTest(page=name):
                self.assertContains(self.client.get(reverse(f"finance:{name}")), link)

    def test_other_pages_do_not(self):
        response = self.client.get(reverse("finance:account_list"))
        self.assertNotContains(response, 'class="sidebar-action active"')


class SidebarAdminLinkTests(LoggedInWithAccountTestCase):
    def test_admin_link_is_relabeled_and_opens_a_new_tab(self):
        response = self.client.get(reverse("finance:dashboard"))
        html = response.content.decode()
        self.assertIn("Admin &amp; Audit Log", html)
        self.assertIn('target="_blank"', html)


class ItemNamesOnPagesTests(LoggedInWithAccountTestCase):
    """R20: a name inside a sentence is in italics, and escaped."""

    def test_a_delete_page_says_what_kind_of_thing_it_deletes(self):
        payee = Payee.objects.create(name="<b>Lidl</b>")

        response = self.client.get(reverse("finance:payee_delete", args=[payee.pk]))

        self.assertContains(
            response, 'Delete the payee <em class="item-name">&lt;b&gt;Lidl&lt;/b&gt;</em>?'
        )

    def test_a_repeating_reminder_is_deleted_as_all_reminders(self):
        reminder = Reminder.objects.create(
            account=self.account,
            payee=Payee.objects.create(name="Lidl"),
            next_due_date=timezone.localdate(),
            frequency=Reminder.Frequency.MONTHLY,
        )

        response = self.client.get(reverse("finance:reminder_delete", args=[reminder.pk]))

        self.assertContains(response, 'Delete <em class="item-name">all reminders for Lidl</em>?')

    def test_a_message_after_a_redirect_keeps_its_italics(self):
        savings = Account.objects.create(name="Savings", currency=self.account.currency)

        response = self.client.post(
            reverse("finance:account_transfer", args=[self.account.pk]),
            {"to_account": savings.pk, "amount": "1.00", "date": "05/11/2026"},
            follow=True,
        )

        self.assertContains(response, 'to <em class="item-name">Savings</em>.')


class RowMarkTests(LoggedInWithAccountTestCase):
    """R11: the list pages ask row-mark.js to mark rows."""

    def test_each_list_page_asks_for_the_row_mark(self):
        pages = [
            reverse("finance:transaction_list"),
            reverse("finance:account_detail", args=[self.account.pk]),
            reverse("finance:category_list"),
            reverse("finance:payee_list"),
            reverse("finance:reminder_list"),
            reverse("finance:reports"),
        ]
        Transaction.objects.create(
            account=self.account, date=timezone.localdate(), amount=Decimal("-1")
        )
        Payee.objects.create(name="Lidl")
        Category.objects.create(name="Food", category_type=Category.CategoryType.EXPENSE)
        Reminder.objects.create(account=self.account, next_due_date=timezone.localdate())

        for url in pages:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, "data-row-mark")
                self.assertContains(response, "row-mark")

        # A reminder's first link is the same on every row, so its row
        # carries its own id.
        reminder = Reminder.objects.get()
        response = self.client.get(reverse("finance:reminder_list"))
        self.assertContains(response, f'data-pk="{reminder.pk}"')


class SidebarLayoutTests(LoggedInWithAccountTestCase):
    """R29: the theme button sits by "Stashy", and Import is below the
    line, first in its group."""

    def test_the_theme_button_is_by_the_name_and_import_is_below_the_line(self):
        html = self.client.get(reverse("finance:import_transactions")).content.decode()
        sidebar = html.split('<div class="stashy-brand-row">')[1]
        menu, footer = sidebar.split('<div class="stashy-sidebar-footer">')[:2]

        self.assertIn('title="Switch to dark mode"', menu.split("<nav")[0])
        self.assertNotIn(reverse("finance:import_transactions"), menu)
        first = re.search(r"<(a|button)\b[^>]*>", footer).group(0)
        self.assertIn(reverse("finance:import_transactions"), first)
        self.assertIn("sidebar-action active", first)
