"""The project around the app: settings, logging, static files, the
stashy.localhost address, and rules the code itself follows (imports at
the top, the audit app on its own)."""

import ast
import copy
import logging.config
import os
import re
import runpy
import secrets
import shutil
import subprocess
import sys
import tempfile
import tomllib
from io import StringIO
from pathlib import Path
from unittest import mock

from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.contrib.staticfiles.storage import staticfiles_storage
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from scripts import bootstrap
from stashy.settings import base

from ..models import Profile
from ..stashes import folder_names, registry
from .base import LoggedInWithAccountTestCase, StashTestCase, imported_modules


TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"


class LogFileTests(SimpleTestCase):
    """The app's own LOGGING (base.py, not the test settings) writes
    errors, with their traceback, to a file."""

    def test_errors_and_their_traceback_land_in_the_log_file(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        log_file = Path(tmp.name) / "stashy.log"
        config = copy.deepcopy(base.LOGGING)
        config["handlers"]["file"]["filename"] = log_file
        config["root"]["handlers"] = ["file"]
        logging.config.dictConfig(config)
        # Runs before tmp.cleanup (cleanups run last-in, first-out),
        # which closes the file so Windows lets the folder be deleted.
        self.addCleanup(logging.config.dictConfig, settings.LOGGING)

        try:
            raise RuntimeError("deliberate failure for the log file test")
        except RuntimeError:
            logging.getLogger("django.request").exception("Internal Server Error: /broken/")
        logging.getLogger("finance").info("routine detail, below the log's level")
        logging.shutdown()

        text = log_file.read_text(encoding="utf-8")
        self.assertIn("ERROR django.request: Internal Server Error: /broken/", text)
        self.assertIn("Traceback (most recent call last):", text)
        self.assertIn("RuntimeError: deliberate failure for the log file test", text)
        self.assertNotIn("routine detail", text)

    def test_the_log_rotates_instead_of_growing_forever(self):
        handler = base.LOGGING["handlers"]["file"]

        self.assertEqual(handler["class"], "logging.handlers.RotatingFileHandler")
        self.assertGreater(handler["maxBytes"], 0)
        self.assertGreater(handler["backupCount"], 0)
        self.assertEqual(Path(handler["filename"]).parent, base.LOG_DIR)


class StaticFileTests(SimpleTestCase):
    def test_collectstatic_succeeds_with_the_apps_own_storage(self):
        """Stashy.bat runs collectstatic on every launch, so if it
        fails, Stashy doesn't start. Fingerprinting stops at any file a
        CSS or JS file points to that doesn't exist (the vendored
        libraries' missing .map files did exactly that before
        StashyStaticFilesStorage)."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        with override_settings(STATIC_ROOT=tmp.name, STORAGES=base.STORAGES):
            call_command("collectstatic", interactive=False, verbosity=0)
            stylesheet = staticfiles_storage.stored_name("finance/css/stashy.css")
            icons = staticfiles_storage.stored_name(
                "finance/vendor/bootstrap-icons/bootstrap-icons.min.css"
            )

        self.assertRegex(stylesheet, r"^finance/css/stashy\.[0-9a-f]{12}\.css$")
        # References inside CSS are rewritten too, so the icon font is
        # fetched by its new name.
        icons_css = (Path(tmp.name) / icons).read_text(encoding="utf-8")
        self.assertRegex(icons_css, r'url\("fonts/bootstrap-icons\.[0-9a-f]{12}\.woff2')

    def test_every_stashy_variable_the_stylesheet_uses_is_defined_in_it(self):
        """An undefined `var(--stashy-x)` quietly uses its fallback, or
        nothing: S6's Edit-mode flash named `--stashy-success-rgb`,
        which was never defined, so it was always Bootstrap's fixed
        green and ignored dark mode."""
        css = finders.find("finance/css/stashy.css")
        text = Path(css).read_text(encoding="utf-8")
        used = set(re.findall(r"var\(\s*(--stashy-[a-z0-9-]+)", text))
        defined = set(re.findall(r"(--stashy-[a-z0-9-]+)\s*:", text))
        self.assertTrue(used)
        self.assertEqual(sorted(used - defined), [])

    def test_the_edit_mode_flash_uses_the_pale_green_that_has_a_dark_mode_twin(self):
        text = Path(finders.find("finance/css/stashy.css")).read_text(encoding="utf-8")
        flash = text[text.index("@keyframes quick-edit-flash") :].split("}")[0]  # the `from` step
        self.assertIn("var(--stashy-positive-soft)", flash)

    def test_every_stashy_token_the_light_theme_sets_is_set_in_the_dark_theme_too(self):
        """A colour defined only for light mode stays that colour on the
        dark page. The tokens that are the same in both themes (the
        fonts) are the only ones left out on purpose. The flash above is
        the example: its pale green needs its own dark twin."""
        text = Path(finders.find("finance/css/stashy.css")).read_text(encoding="utf-8")
        light_start = text.index('[data-bs-theme="light"] {')
        dark_start = text.index('[data-bs-theme="dark"] {')
        token = r"(--stashy-[a-z0-9-]+)\s*:"
        light = set(re.findall(token, text[light_start:dark_start]))
        dark = set(re.findall(token, text[dark_start:].split("\n}\n")[0]))
        self.assertIn(
            "--stashy-positive-soft", light
        )  # so a change to the file's layout can't empty this
        self.assertEqual(sorted(light - dark), ["--stashy-font-body", "--stashy-font-display"])
        self.assertEqual(sorted(dark - light), [])

    def test_the_stylesheet_names_a_colour_only_in_its_token_blocks(self):
        """A rule says `var(--stashy-x)`, so light and dark mode (and a
        later change of palette) work from the two blocks at the top.
        Left out on purpose: a shadow that tints a token, and the
        mascot picture's own background."""
        text = Path(finders.find("finance/css/stashy.css")).read_text(encoding="utf-8")
        tokens_start = text.index(':root,\n[data-bs-theme="light"] {')
        dark = text.index('[data-bs-theme="dark"] {')
        outside = text[:tokens_start] + text[text.index("\n}\n", dark) :]
        colour = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(")

        raw = [
            line.strip()
            for line in outside.splitlines()
            if colour.search(line) and "rgba(var(--" not in line
        ]

        self.assertEqual(raw, ["background: #f8f4ea; /* the full-body render's own background */"])

    def test_the_colour_a_chart_tints_is_a_six_digit_hex_in_both_themes(self):
        """charts.js `stashyAlpha()` turns "#rrggbb" into a see-through
        colour and leaves anything else fully opaque, so a token it
        tints has to stay in that form."""
        text = Path(finders.find("finance/css/stashy.css")).read_text(encoding="utf-8")

        values = re.findall(r"--stashy-positive:\s*([^;]+);", text)

        self.assertEqual(len(values), 2)  # light and dark
        for value in values:
            self.assertRegex(value, r"^#[0-9a-fA-F]{6}$")

    def test_every_static_file_a_template_names_exists(self):
        """With fingerprinted names, `{% static %}` raises for a file
        that doesn't exist, so a typo would turn the whole page into an
        error instead of one missing image."""
        pattern = re.compile(r"""\{%\s*static\s+['"]([^'"]+)['"]""")
        names = set()
        for template in TEMPLATES_DIR.rglob("*.html"):
            names.update(pattern.findall(template.read_text(encoding="utf-8")))

        self.assertTrue(names)
        missing = sorted(name for name in names if finders.find(name) is None)
        self.assertEqual(missing, [])


class TemplateFoldersTests(SimpleTestCase):
    """S28 and S19: a page sits in the folder of its area, and the
    frame the pages outside the app share is written once."""

    # What stays at the top of `finance/`: the two frames and the pages
    # every area uses. Everything else sits in a folder for its area.
    SHARED_AT_THE_TOP = {
        "base.html",
        "mascot_base.html",
        "form_page.html",
        "delete_page.html",
    }
    TEMPLATE_NAME = re.compile(r"""\{%\s*(?:extends|include)\s+["']([^"']+)["']""")

    def test_only_the_shared_pages_sit_at_the_top_of_the_finance_folder(self):
        top = {path.name for path in (TEMPLATES_DIR / "finance").glob("*.html")}

        self.assertEqual(top, self.SHARED_AT_THE_TOP)

    def test_the_squirrel_frame_is_written_once(self):
        """Seven pages once repeated the same 25 lines: the squirrel,
        the card and the theme switch."""
        frames = [
            path.name
            for path in TEMPLATES_DIR.rglob("*.html")
            if 'class="login-art"' in path.read_text(encoding="utf-8")
        ]

        self.assertEqual(frames, ["mascot_base.html"])

    def test_every_template_a_template_extends_or_includes_exists(self):
        """Django looks an include up only when its branch runs, so a
        wrong name in a branch no test reaches would stay hidden."""
        names = {}
        for template in TEMPLATES_DIR.rglob("*.html"):
            for name in self.TEMPLATE_NAME.findall(template.read_text(encoding="utf-8")):
                names[name] = template.name

        self.assertTrue(names)
        missing = {name: used_in for name, used_in in names.items() if not self.exists(name)}
        self.assertEqual(missing, {})

    def test_every_template_a_view_names_exists(self):
        names = set()
        for view in (TEMPLATES_DIR.parent / "views").glob("*.py"):
            names.update(re.findall(r"""["']([\w/]+\.html)["']""", view.read_text("utf-8")))

        self.assertTrue(names)
        self.assertEqual(sorted(name for name in names if not self.exists(name)), [])

    def exists(self, name):
        return (TEMPLATES_DIR / name).is_file()


class TemplateScriptTests(SimpleTestCase):
    """No page carries a script or an event handler of its own: the
    scripts are files in static/, and a page asks them for things with
    data- attributes. (A `json_script` block is data, and a template
    only names it, so it isn't found here.)"""

    INLINE_SCRIPT = re.compile(r"<script(?![^>]*\bsrc=)", re.IGNORECASE)
    EVENT_HANDLER = re.compile(r"\son[a-z]+\s*=\s*[\"']", re.IGNORECASE)

    def test_no_template_has_a_script_an_event_handler_or_a_javascript_link(self):
        found = {}
        for template in TEMPLATES_DIR.rglob("*.html"):
            text = template.read_text(encoding="utf-8")
            problems = [
                what
                for what, seen in (
                    ("an inline <script>", self.INLINE_SCRIPT.search(text)),
                    ("an on...= handler", self.EVENT_HANDLER.search(text)),
                    ("a javascript: link", "javascript:" in text),
                )
                if seen
            ]
            if problems:
                found[str(template.relative_to(TEMPLATES_DIR))] = problems

        self.assertEqual(found, {})


class TestSettingsTests(SimpleTestCase):
    def test_the_suite_runs_with_its_own_settings(self):
        self.assertEqual(settings.SETTINGS_MODULE, "stashy.settings.test")
        self.assertEqual(
            settings.PASSWORD_HASHERS, ["django.contrib.auth.hashers.MD5PasswordHasher"]
        )

    def test_the_suite_only_ever_sees_its_own_test_stash(self):
        self.assertNotEqual(Path(settings.STASHES_DIR), Path(base.STASHES_DIR))
        self.assertEqual(registry.list_stashes(), [settings.TEST_STASH])

    def test_the_app_code_never_asks_whether_it_is_under_test(self):
        # Plan 02, 7.1 (F19): tests run the same code paths as Stashy
        # itself.
        self.assertFalse(hasattr(base, "TESTING"))
        for folder in ("finance", "audit", "stashy"):
            for path in (Path(settings.BASE_DIR) / folder).rglob("*.py"):
                if (
                    "tests" in path.parts
                    or path.name.startswith("test")
                    or "migrations" in path.parts
                ):
                    continue
                with self.subTest(file=path.name):
                    self.assertNotIn("TESTING", path.read_text(encoding="utf-8"))

    def test_the_app_never_falls_back_to_debug_or_a_built_in_secret_key(self):
        source = (Path(base.__file__)).read_text(encoding="utf-8")

        self.assertIn('SECRET_KEY = config("SECRET_KEY")\n', source)
        self.assertIn('DEBUG = config("DEBUG", default=False, cast=bool)', source)
        self.assertFalse(hasattr(base, "AUTH_PASSWORD_VALIDATORS"))

    def test_an_empty_secret_key_stops_stashy_at_the_start(self):
        """Plan 03, S8: Django alone would start, then show an error
        page on the first visit. "" is the line .env.example ships; only
        spaces count as empty too. The last value is the placeholder the
        old .env.example shipped, public on GitHub."""
        for value in ("", " ", "change-me-to-a-long-random-string"):
            with (
                self.subTest(value=value),
                mock.patch.dict(os.environ, {"SECRET_KEY": value}),
                self.assertRaisesMessage(
                    ImproperlyConfigured, "SECRET_KEY in .env is empty or still the example's"
                ),
            ):
                runpy.run_path(base.__file__)


class DeployCheckTests(StashTestCase):
    """Django's checks ask every database whether it supports JSON
    fields. That is a query, so this test needs the databases the checks
    can reach (as PendingMigrationsTests does); in a SimpleTestCase it
    passed only when another test had already asked."""

    databases = {"default", settings.TEST_STASH}

    def test_the_deploy_check_only_finds_what_it_was_told_to_skip(self):
        """Plan 03, S10: the four HTTPS warnings can't apply to Stashy
        and are silenced by name, so a new warning fails this test."""
        with override_settings(SECRET_KEY=secrets.token_urlsafe(50)):
            call_command(
                "check", deploy=True, fail_level="WARNING", stdout=StringIO(), stderr=StringIO()
            )


class LoginCookieTests(StashTestCase):
    """Plan 03, Q4: a login lasts until the browser closes."""

    @classmethod
    def setUpTestData(cls):
        user = get_user_model().objects.create_user(settings.TEST_STASH, password="1234")
        Profile.objects.create(user=user, owner_name="Alex")

    def test_the_login_cookie_carries_no_expiry_date(self):
        """So the browser drops it when it closes. Django's default kept
        it for two weeks."""
        self.client.post(reverse("login"), {"username": settings.TEST_STASH, "password": "1234"})
        cookie = self.client.cookies[settings.SESSION_COOKIE_NAME]
        self.assertEqual(cookie["max-age"], "")
        self.assertEqual(cookie["expires"], "")


class ContentSecurityPolicyTests(LoggedInWithAccountTestCase):
    """Plan 03, S9: each page tells the browser to run only Stashy's own
    scripts, and the browser blocks the rest."""

    HEADER = "Content-Security-Policy"
    TRIAL_HEADER = "Content-Security-Policy-Report-Only"
    # The picker is served before a stash is chosen, so it uses default.
    databases = {"default", settings.TEST_STASH}

    def policy_for(self, url, status=200):
        """{directive: what it allows}, from the page's header."""
        response = self.client.get(url)
        self.assertEqual(response.status_code, status, url)
        directives = response.headers[self.HEADER].split("; ")
        return dict(directive.split(" ", 1) for directive in directives)

    def test_app_pages_and_error_pages_send_it(self):
        for url, status in ((reverse("finance:dashboard"), 200), ("/no-such-page/", 404)):
            with self.subTest(url=url):
                self.assertEqual(self.policy_for(url, status)["default-src"], "'self'")

    def test_the_pages_outside_the_app_send_it_too(self):
        # The picker sends a logged-in visitor on, so log out first.
        self.client.logout()

        policy = self.policy_for(reverse("stash_picker"))

        self.assertEqual(policy["default-src"], "'self'")

    def test_only_pictures_and_styles_are_allowed_anything_more(self):
        policy = self.policy_for(reverse("finance:dashboard"))

        # The whole list, so that no rule can be dropped or widened
        # unnoticed. Scripts have no line of their own: default-src
        # rules them.
        self.assertEqual(
            policy,
            {
                "default-src": "'self'",
                # Bootstrap's ticks and arrows are data: pictures.
                "img-src": "'self' data:",
                # The dashboard's savings bar has a style=.
                "style-src": "'self' 'unsafe-inline'",
                "object-src": "'none'",
                "base-uri": "'self'",
                "form-action": "'self'",
            },
        )

    def test_the_policy_blocks_and_is_not_a_trial_any_more(self):
        response = self.client.get(reverse("finance:dashboard"))

        # The trial header would only report, and a page with both
        # would have two policies to read.
        self.assertIn(self.HEADER, response.headers)
        self.assertNotIn(self.TRIAL_HEADER, response.headers)


class PendingMigrationsTests(StashTestCase):
    """A model change that never got its migration. The tests build
    their database from the migrations, so a change that adds no column
    (a default, a help text, an ordering) can be missing without any
    other test noticing; Stashy.bat would then keep asking for it, or a
    later `makemigrations` would quietly put it in an unrelated
    migration. `--dry-run` writes nothing, and under the test settings
    the only databases it can see are the throwaway ones.

    The migrations are not in git yet, so a fresh clone has none, and
    then every model would count as new: the test skips itself there."""

    # makemigrations looks at the migration history of every database
    # the router knows.
    databases = {"default", settings.TEST_STASH}

    def test_no_model_change_is_waiting_for_its_migration(self):
        for label in ("finance", "audit"):
            folder = Path(apps.get_app_config(label).path) / "migrations"
            if not any(folder.glob("0*.py")):
                self.skipTest(f"{label} has no migration files here (they are kept out of git)")
        output = StringIO()
        try:
            call_command("makemigrations", check=True, dry_run=True, stdout=output, stderr=output)
        except SystemExit:
            self.fail(f"A model changed without a migration:\n{output.getvalue()}")


class EnvFileTests(SimpleTestCase):
    """Plan 03, S8: .env.example ships no usable secret key, and
    Stashy.bat's first run (scripts/bootstrap.py) makes .env from it."""

    EXAMPLE = Path(settings.BASE_DIR) / ".env.example"

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name, value in [("ROOT", self.root), ("step", mock.Mock())]:
            patcher = mock.patch.object(bootstrap, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_the_example_leaves_the_secret_key_empty(self):
        lines = self.EXAMPLE.read_text(encoding="utf-8").splitlines()
        self.assertIn("SECRET_KEY=", lines)

    def test_the_first_run_copies_the_example_with_a_new_secret_key(self):
        shutil.copy(self.EXAMPLE, self.root / ".env.example")
        bootstrap.ensure_env_file()

        example = self.EXAMPLE.read_text(encoding="utf-8").splitlines()
        created = (self.root / ".env").read_text(encoding="utf-8").splitlines()
        key_line = example.index("SECRET_KEY=")
        self.assertRegex(created[key_line], r"^SECRET_KEY=[\w-]{60,}$")
        self.assertEqual(
            created[:key_line] + created[key_line + 1 :],
            example[:key_line] + example[key_line + 1 :],
        )

    def test_without_the_example_the_first_run_stops_with_a_message_and_makes_no_env(self):
        with self.assertRaisesMessage(bootstrap.SetupError, ".env.example is missing"):
            bootstrap.ensure_env_file()
        self.assertFalse((self.root / ".env").exists())

    def test_an_existing_env_file_is_never_touched(self):
        shutil.copy(self.EXAMPLE, self.root / ".env.example")
        (self.root / ".env").write_text("SECRET_KEY=mine\nPORT=8001\n", encoding="utf-8")
        bootstrap.ensure_env_file()
        self.assertEqual(
            (self.root / ".env").read_text(encoding="utf-8"), "SECRET_KEY=mine\nPORT=8001\n"
        )


class LaunchScriptFindsTheSameStashesTests(SimpleTestCase):
    """Plan 03, S110: scripts/bootstrap.py scans stashes/ while it is
    still setting things up (before Django is configured), so it must
    find the same folders the app's own scan does. Otherwise a reserved
    name would be migrated at launch as a database nothing has
    registered, and Stashy would refuse to start. Both go through
    folder_names.stash_folders(); these tests are what notices one of
    them going its own way again."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        patcher = mock.patch.object(bootstrap, "ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        # _stash_dirs() puts ROOT on the path; this keeps the temporary
        # folder out of it afterwards.
        patcher = mock.patch.object(sys, "path", [*sys.path])
        patcher.start()
        self.addCleanup(patcher.stop)

    def make_folder(self, name, *, database=True):
        folder = self.root / "stashes" / name
        folder.mkdir(parents=True)
        if database:
            (folder / "db.sqlite3").touch()

    def test_the_script_names_a_stashs_database_file_as_the_app_does(self):
        self.assertEqual(
            bootstrap._db_file(self.root / "stashes" / "alex").name,
            registry.stash_db_path("alex").name,
        )

    def test_the_script_follows_the_file_name_the_app_keeps_in_one_place(self):
        """Both sides spelling "db.sqlite3" themselves would also pass
        the test above. Renaming the file in `folder_names` shows that
        the script reads it from there: its path and scan both move."""
        self.make_folder("alex")
        stash = self.root / "stashes" / "alex"
        with mock.patch.object(folder_names, "DB_FILE_NAME", "renamed.sqlite3"):
            self.assertEqual(bootstrap._db_file(stash), stash / "renamed.sqlite3")
            self.assertEqual(bootstrap._stash_dirs(), [])  # alex holds the old name only
            (stash / "renamed.sqlite3").touch()
            self.assertEqual(bootstrap._stash_dirs(), [stash])

    def test_only_real_stashes_are_found(self):
        self.make_folder("alex")
        self.make_folder("default-dan")
        self.make_folder("default")
        self.make_folder("no-database-yet", database=False)
        (self.root / "stashes" / "notes.txt").write_text("not a stash", encoding="utf-8")

        self.assertEqual(
            [folder.name for folder in bootstrap._stash_dirs()], ["alex", "default-dan"]
        )

    def test_no_stashes_folder_means_no_stashes(self):
        self.assertEqual(bootstrap._stash_dirs(), [])

    def test_the_app_and_the_script_find_the_same_folders(self):
        """Each scan is checked against a fixed list above and in
        test_stashes.py. This one sets them against each other, so a
        rule added to only one of them (a new kind of folder to skip) is
        caught, whatever the fixed lists say."""
        for name in ("alex", "alex copy", "Default", "default-dan", "console", "com10"):
            self.make_folder(name)
        self.make_folder("no-database-yet", database=False)
        (self.root / "stashes" / "notes.txt").write_text("not a stash", encoding="utf-8")

        with mock.patch.object(registry, "stashes_dir", return_value=self.root / "stashes"):
            from_the_app = registry.list_stashes()

        self.assertEqual([folder.name for folder in bootstrap._stash_dirs()], from_the_app)
        self.assertEqual(from_the_app, ["alex", "alex copy", "com10", "console", "default-dan"])


class LaunchScriptImportsNeedNoDjangoTests(SimpleTestCase):
    """scripts/bootstrap.py takes a few modules from the app (the backup
    code, the reserved folder names) while it is still setting things
    up, before Django is configured, and each says it uses the standard
    library only. Nothing else checks that: the suite always has Django
    loaded, so an import of it added to one of them would pass here and
    break the launch."""

    @staticmethod
    def modules_the_script_takes_from_the_app():
        source = Path(bootstrap.__file__).read_text(encoding="utf-8")
        found, to_read = set(), imported_modules(source)
        while to_read:
            name = to_read.pop()
            path = Path(settings.BASE_DIR, *name.split(".")).with_suffix(".py")
            if name.split(".")[0] == "finance" and name not in found and path.is_file():
                found.add(name)
                to_read = [*to_read, *imported_modules(path.read_text(encoding="utf-8"))]
        return sorted(found)

    @staticmethod
    def files_loaded_by(module):
        """The module's own file and the `__init__.py` of every package
        above it, which Python runs first."""
        parts = module.split(".")
        root = Path(settings.BASE_DIR)
        packages = [root.joinpath(*parts[:depth], "__init__.py") for depth in range(1, len(parts))]
        return [*packages, root.joinpath(*parts[:-1], f"{parts[-1]}.py")]

    @staticmethod
    def imports_outside_the_standard_library(path):
        """Every import in the file, even one inside a function. A
        relative import counts: it names something of the app, which
        could be anything."""
        return [
            name
            for name in imported_modules(path.read_text(encoding="utf-8"))
            if name.startswith(".")
            or name.split(".")[0] not in {*sys.stdlib_module_names, "finance"}
        ]

    def test_what_the_script_takes_from_the_app_uses_the_standard_library_only(self):
        modules = self.modules_the_script_takes_from_the_app()
        # So that a change to how the script imports can't leave the
        # loop below with nothing to check.
        self.assertIn("finance.backup", modules)
        self.assertIn("finance.stashes.folder_names", modules)
        for module in modules:
            for path in self.files_loaded_by(module):
                with self.subTest(file=str(path.relative_to(settings.BASE_DIR))):
                    self.assertEqual(self.imports_outside_the_standard_library(path), [])

    def test_the_check_does_notice_an_import_of_django_or_of_the_app(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "not_standard_library_only.py"
        path.write_text(
            "import json\n"
            "from django.conf import settings\n\n\n"
            "def later():\n"
            "    from . import registry\n",
            encoding="utf-8",
        )
        self.assertEqual(
            self.imports_outside_the_standard_library(path), ["django.conf", ".registry"]
        )


class TestRunFolderIsRemovedAtExitTests(SimpleTestCase):
    """Plan 03, S72: the test settings make a temporary folder for each
    run. Left to Python's own safety net to delete it, a run with
    warnings switched on (python -Wa) ended with a ResourceWarning,
    which could hide a real one. What happens at exit can only be seen
    from outside, so this loads the settings in a Python of its own,
    with its temporary folder pointed at a scratch folder."""

    def test_the_folder_is_deleted_when_python_exits_and_no_warning_is_printed(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        result = subprocess.run(
            [
                sys.executable,
                "-W",
                "always",
                "-c",
                "import stashy.settings.test as s; print(s.STASHES_DIR)",
            ],
            cwd=settings.BASE_DIR,
            env={**os.environ, "TMP": scratch.name, "TEMP": scratch.name, "TMPDIR": scratch.name},
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("ResourceWarning", result.stderr)
        run_folder = Path(result.stdout.strip())
        # So that the test can't pass by the settings using some other
        # folder entirely.
        self.assertEqual(run_folder.parent.resolve(), Path(scratch.name).resolve())
        self.assertFalse(run_folder.exists())


class StashyLocalhostTests(StashTestCase):
    """Stashy.bat opens http://stashy.localhost:<port>/. Browsers send
    every *.localhost name to this computer, so the name needs no
    hosts-file entry."""

    def test_stashy_localhost_is_always_an_allowed_name(self):
        response = self.client.get("/no-such-page/", HTTP_HOST="stashy.localhost:8001")

        self.assertEqual(response.status_code, 404)
        self.assertIn("stashy.localhost", base.ALLOWED_HOSTS)

    def test_a_name_stashy_was_not_given_is_still_refused(self):
        response = self.client.get("/no-such-page/", HTTP_HOST="stashy.app")

        self.assertEqual(response.status_code, 400)


class AuditStandsAloneTests(SimpleTestCase):
    """6.8 (F36): the audit app imports nothing from the finance app."""

    def test_no_audit_module_imports_finance(self):
        audit_dir = Path(settings.BASE_DIR) / "audit"
        for path in audit_dir.rglob("*.py"):
            if path.name == "tests.py" or "migrations" in path.parts:
                continue
            for name in imported_modules(path.read_text(encoding="utf-8")):
                with self.subTest(file=path.name, module=name):
                    self.assertFalse(name == "finance" or name.startswith("finance."))


class CurrencyStandsAloneTests(SimpleTestCase):
    """Plan 03, S17: currency.py is plain data and formatting. `models`
    imports it for its currency choices, so it must never import
    `models`, the services or Django in return (that was the import
    cycle that needed two "Imported here" workarounds)."""

    FORBIDDEN_FIRST_PARTS = {"models", "services", "django"}

    @classmethod
    def is_forbidden(cls, name):
        """Whether an imported name is `models`, a service or Django,
        spelled relative (`.models`) or in full (`finance.models`)."""
        first_part = name.lstrip(".").removeprefix("finance.").split(".")[0]
        return first_part in cls.FORBIDDEN_FIRST_PARTS

    def test_currency_imports_no_models_services_or_django(self):
        source = (Path(settings.BASE_DIR) / "finance" / "currency.py").read_text(encoding="utf-8")
        for name in imported_modules(source):
            with self.subTest(imported=name):
                self.assertFalse(self.is_forbidden(name))

    def test_the_check_does_notice_each_way_of_importing_them(self):
        names = imported_modules(
            "from .models import Account\n"
            "from . import models\n"
            "from .services.rates import RateTable\n"
            "from finance.models import Account\n"
            "from django.db import router\n"
            "import django\n"
            "from decimal import Decimal\n"
        )
        flagged = [n for n in names if self.is_forbidden(n)]
        self.assertEqual(
            flagged,
            [".models", ".models", ".services.rates", "finance.models", "django.db", "django"],
        )


class PackagesReExportNothingTests(SimpleTestCase):
    """`finance/views/` and `finance/forms/` have one module per area,
    and every import names the real one (`from ..forms.accounts import
    AccountForm`). Their `__init__.py` is a docstring and nothing else:
    an import or an `__all__` there would bring back a second way to
    reach the same form or view."""

    def test_the_init_files_hold_only_their_docstring(self):
        root = Path(settings.BASE_DIR) / "finance"
        for package in ("forms", "views"):
            path = root / package / "__init__.py"
            tree = ast.parse(path.read_text(encoding="utf-8"))
            with self.subTest(package=package):
                self.assertIsNotNone(ast.get_docstring(tree), "a package starts with a docstring")
                self.assertEqual(len(tree.body), 1)


class OneTodayTests(SimpleTestCase):
    """8.1 (F8): "today" is the stash's own date (its time zone
    preference), so app code asks timezone.localdate(), never the
    computer's clock. backup.py is the one exception: it runs before
    Django is set up, and a backup's name records when the file was made
    here."""

    def test_app_code_never_reads_the_computer_clock_for_today(self):
        root = Path(settings.BASE_DIR)
        for folder in ("finance", "audit", "stashy"):
            for path in (root / folder).rglob("*.py"):
                if (
                    "tests" in path.parts
                    or path.name.startswith("test")
                    or "migrations" in path.parts
                ):
                    continue
                if path.name == "backup.py":
                    continue
                with self.subTest(file=str(path.relative_to(root))):
                    self.assertNotRegex(
                        path.read_text(encoding="utf-8"),
                        r"\bdate\.today\(|\bdatetime\.(today|now)\(",
                    )


def function_level_imports(tree):
    """Every import statement that sits inside a function, however
    deeply (in an `if`, `try` or `with`, or in a function inside a
    function), once each."""
    found = []

    def visit(node, inside_function):
        for child in ast.iter_child_nodes(node):
            if inside_function and isinstance(child, (ast.Import, ast.ImportFrom)):
                found.append(child)
            visit(
                child,
                inside_function or isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)),
            )

    visit(tree, False)
    return found


class OnePlaceSavesAPinTests(SimpleTestCase):
    """S82: Change PIN, the recovery-code reset and the reset_pin
    command all save a PIN through security.set_pin(), which holds the
    rule and the one-column save."""

    def test_only_set_pin_sets_a_password_in_app_code(self):
        root = Path(settings.BASE_DIR)
        for folder in ("finance", "audit", "stashy"):
            for path in (root / folder).rglob("*.py"):
                if "tests" in path.parts or "migrations" in path.parts:
                    continue
                if path.name.startswith("test") or path.name == "security.py":
                    continue
                with self.subTest(file=str(path.relative_to(root))):
                    self.assertNotIn(".set_password(", path.read_text(encoding="utf-8"))


class BootstrapNamesTheSameStashesFolderTests(SimpleTestCase):
    """The launch script runs before Django, so it can't read the
    settings and repeats the folder's name: this keeps the two equal."""

    def test_the_launch_script_scans_the_folder_the_settings_name(self):
        self.assertEqual(bootstrap.ROOT / "stashes", Path(base.STASHES_DIR))


def code_spellings(source, text):
    """How many times `source` writes the string `text` as code. A
    comment, or a docstring that merely mentions it, doesn't count."""
    tree = ast.parse(source)
    return sum(1 for n in ast.walk(tree) if isinstance(n, ast.Constant) and n.value == text)


class SharedFactsHaveOneHomeTests(SimpleTestCase):
    """S116, S124 and S141: a fact the code states in one place stays
    in one place. A copy elsewhere drifts the day the first one
    changes."""

    def app_code(self):
        root = Path(settings.BASE_DIR)
        for folder in ("finance", "audit", "stashy"):
            for path in (root / folder).rglob("*.py"):
                if "tests" in path.parts or "migrations" in path.parts:
                    continue
                if path.name.startswith("test"):
                    continue
                yield path, path.read_text(encoding="utf-8")

    def test_only_key_range_asks_the_database_how_big_a_key_can_be(self):
        for path, text in self.app_code():
            if path.name == "key_range.py":
                continue
            with self.subTest(file=path.name):
                self.assertNotIn("integer_field_range", text)

    def test_no_column_or_box_spells_out_how_many_digits_a_number_has(self):
        """The money and rate columns read their sizes from limits."""
        for path, text in self.app_code():
            with self.subTest(file=path.name):
                self.assertNotRegex(text, r"max_digits=\d|decimal_places=\d")

    def test_the_range_key_for_typed_dates_is_written_out_once(self):
        """`reporting.CUSTOM_RANGE_KEY` names it, beside the other range
        keys, so the form, the filters and the maths can't disagree."""
        for path, text in self.app_code():
            expected = 1 if path.name == "reporting.py" else 0
            with self.subTest(file=path.name):
                self.assertEqual(code_spellings(text, "custom"), expected)

    def test_the_check_counts_code_and_leaves_comments_and_docstrings_alone(self):
        good = '"""The custom range."""\nkey = CUSTOM_RANGE_KEY  # "custom", in words\n'
        bad = 'if range_key == "custom":\n    pass\n'
        self.assertEqual(code_spellings(good, "custom"), 0)
        self.assertEqual(code_spellings(bad, "custom"), 1)


class ReportTablesStayOffTheRequestTests(SimpleTestCase):
    """S14: report_tables.py is what the Reports page and the exports
    share, so it must import neither of their views, nor a form, nor
    Django: it takes filters in and gives tables back."""

    FORBIDDEN_FIRST_PARTS = {"views", "forms", "django"}

    @classmethod
    def is_forbidden(cls, name):
        first_part = name.lstrip(".").removeprefix("finance.").split(".")[0]
        return first_part in cls.FORBIDDEN_FIRST_PARTS

    def test_it_imports_no_view_form_or_django(self):
        source = (Path(settings.BASE_DIR) / "finance" / "report_tables.py").read_text(
            encoding="utf-8"
        )
        for name in imported_modules(source):
            with self.subTest(imported=name):
                self.assertFalse(self.is_forbidden(name))

    def test_the_check_does_notice_each_way_of_importing_them(self):
        names = imported_modules(
            "from .views.reports import reports_view\n"
            "from ..forms.filters import DateRangeFilterForm\n"
            "from finance.views import exports\n"
            "from django.http import HttpResponse\n"
            "from functools import cached_property\n"
            "from .reporting import savings_rate\n"
        )
        flagged = [n for n in names if self.is_forbidden(n)]
        self.assertEqual(
            flagged,
            [".views.reports", "..forms.filters", "finance.views", "django.http"],
        )


class RuffReadsTheCodeTests(SimpleTestCase):
    """S133: a bare name in ruff's `extend-exclude` skips a folder of
    that name at any depth, so `stashes` hid the code in
    `finance/stashes/` for as long as it was there. The data folder is
    named with a leading slash instead."""

    def test_no_bare_exclude_name_hides_a_folder_of_code(self):
        root = Path(settings.BASE_DIR)
        config = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
        bare = {
            pattern
            for pattern in config["tool"]["ruff"]["extend-exclude"]
            if "/" not in pattern and "*" not in pattern
        }
        for folder in ("finance", "audit", "stashy", "scripts"):
            for path in (root / folder).rglob("*.py"):
                hidden = set(path.relative_to(root).parts[:-1]) & bare - {"migrations"}
                with self.subTest(file=str(path.relative_to(root))):
                    self.assertFalse(hidden, "ruff never reads this file")


class OneSiteCheckTests(SimpleTestCase):
    """S89: "does this link stay on this site?" is answered in
    same_site.py only, so the middleware and the views can't drift
    apart."""

    def test_only_same_site_asks_django_whether_a_url_is_allowed(self):
        root = Path(settings.BASE_DIR)
        for folder in ("finance", "audit", "stashy"):
            for path in (root / folder).rglob("*.py"):
                if "tests" in path.parts or "migrations" in path.parts:
                    continue
                if path.name == "same_site.py":
                    continue
                with self.subTest(file=str(path.relative_to(root))):
                    self.assertNotIn(
                        "url_has_allowed_host_and_scheme", path.read_text(encoding="utf-8")
                    )

    def test_the_middleware_imports_nothing_from_the_views(self):
        path = Path(settings.BASE_DIR) / "finance" / "middleware.py"
        imported = imported_modules(path.read_text(encoding="utf-8"))
        self.assertFalse([name for name in imported if name.startswith(".views")], imported)


class NoHiddenImportCyclesTests(SimpleTestCase):
    """6.10 (F50): an import inside a function always says why."""

    def test_every_function_level_import_has_a_reason(self):
        root = Path(settings.BASE_DIR)
        paths = [root / "manage.py"]
        for folder in ("finance", "audit", "stashy", "scripts"):
            paths += (root / folder).rglob("*.py")
        for path in paths:
            if path.name.startswith("test") or "migrations" in path.parts:
                continue
            lines = path.read_text(encoding="utf-8").splitlines()
            for node in function_level_imports(ast.parse("\n".join(lines))):
                comments_above = []
                index = node.lineno - 2
                while index >= 0 and lines[index].strip().startswith("#"):
                    comments_above.append(lines[index].strip())
                    index -= 1
                with self.subTest(file=str(path.relative_to(root)), line=node.lineno):
                    self.assertTrue(any(c.startswith("# Imported here") for c in comments_above))

    def test_the_search_finds_imports_nested_in_blocks_and_inner_functions(self):
        source = "\n".join(
            [
                "import at_the_top",
                "def outer():",
                "    import direct",
                "    if True:",
                "        from . import in_an_if",
                "    try:",
                "        import in_a_try",
                "    except ImportError:",
                "        pass",
                "    def inner():",
                "        with open('x'):",
                "            import in_an_inner_function",
                "class Holder:",
                "    import in_a_class_body",
            ]
        )
        names = [
            alias.name
            for node in function_level_imports(ast.parse(source))
            for alias in node.names
        ]
        self.assertEqual(names, ["direct", "in_an_if", "in_a_try", "in_an_inner_function"])


class ImportedModulesTests(SimpleTestCase):
    def test_every_way_of_importing_is_named_with_its_dots(self):
        lines = [
            "import a.b",
            "from c import d",
            "from . import e",
            "from .. import f",
            "from .g import h",
            "from ..i.j import k",
        ]
        names = imported_modules("\n".join(lines))
        self.assertEqual(names, ["a.b", "c", ".e", "..f", ".g", "..i.j"])


class FormsPackageReExportsNothingTests(SimpleTestCase):
    """Every import of a form names the module that defines it, as the
    views do: the package file holds its docstring and nothing else."""

    def test_the_package_file_is_only_its_docstring(self):
        path = Path(settings.BASE_DIR) / "finance" / "forms" / "__init__.py"
        body = ast.parse(path.read_text(encoding="utf-8")).body
        self.assertEqual(len(body), 1)
        self.assertIsInstance(body[0], ast.Expr)


class FunctionViewsBuildTheirContextFirstTests(SimpleTestCase):
    """S42: a function view builds `context` and ends with
    `render(request, "<template>", context)`, so the return line looks
    the same everywhere and the context reads as its own block."""

    def renders_without_context(self, source):
        """(the line of every `render()` call that doesn't end with a
        variable called `context`, how many calls there were)."""
        calls = [
            node
            for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "render"
        ]
        offenders = [
            call.lineno
            for call in calls
            if not (
                len(call.args) == 3
                and isinstance(call.args[2], ast.Name)
                and call.args[2].id == "context"
            )
        ]
        return offenders, len(calls)

    def test_every_render_call_in_the_views_passes_a_variable_called_context(self):
        views = Path(settings.BASE_DIR) / "finance" / "views"
        total = 0
        for path in sorted(views.glob("*.py")):
            offenders, count = self.renders_without_context(path.read_text(encoding="utf-8"))
            total += count
            with self.subTest(file=path.name):
                self.assertEqual(offenders, [], "build `context` above the render() call")
        self.assertGreater(total, 25, "the walk should have found the views' renders")

    def test_the_check_accepts_a_context_variable(self):
        source = 'def view(request):\n    return render(request, "a.html", context)\n'
        self.assertEqual(self.renders_without_context(source), ([], 1))

    def test_the_check_catches_a_dictionary_written_inside_the_call(self):
        source = 'def view(request):\n    return render(request, "a.html", {"x": 1})\n'
        self.assertEqual(self.renders_without_context(source), ([2], 1))
