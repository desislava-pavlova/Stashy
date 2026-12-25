"""Plan 06: moving a stash's database and backups to another folder, and
the launch steps that must follow a moved stash."""

import shutil
import tempfile
import threading
import time
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from .. import db_router
from ..models import Payee
from ..stashes import StashError, folder_names, gate, location, registry, upkeep
from .base import AlexsStashTestCase, TemporaryStashesMixin


class MoveStashTests(TemporaryStashesMixin, SimpleTestCase):
    def setUp(self):
        self.make_stashes()
        self.name, _ = self.create_stash("Alex", "1234")
        with db_router.use_stash(self.name):
            Payee.objects.create(name="Lidl")
        temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temporary.cleanup)
        self.elsewhere = Path(temporary.name)
        self.entry = registry.stash_entry(self.name)

    def move(self, folder=None):
        return location.move_stash(self.name, str(folder or self.elsewhere))

    def test_the_data_moves_and_the_stash_keeps_working(self):
        registry.backup.backup_now(registry.stash_db_path(self.name), self.entry)
        target = self.move()

        self.assertEqual(target, self.elsewhere.resolve() / self.name)
        self.assertEqual(registry.stash_path(self.name), target)
        self.assertEqual(registry.list_stashes(), [self.name])
        self.assertTrue(Payee.objects.using(self.name).filter(name="Lidl").exists())
        self.assertEqual(len(list((target / "backups").iterdir())), 1)

    def test_the_old_database_is_kept_under_another_name(self):
        self.move()
        self.assertFalse((self.entry / folder_names.DB_FILE_NAME).exists())
        self.assertEqual(len(list(self.entry.glob("old-copy_*.sqlite3"))), 1)

    def test_it_can_move_back(self):
        self.move()
        self.move(registry.stashes_dir())

        self.assertEqual(registry.stash_path(self.name), self.entry)
        self.assertFalse((self.entry / folder_names.LOCATION_FILE_NAME).exists())
        self.assertTrue(Payee.objects.using(self.name).filter(name="Lidl").exists())

    def test_unsafe_choices_are_refused(self):
        taken = self.elsewhere / "taken"
        (taken / self.name).mkdir(parents=True)
        (taken / self.name / folder_names.DB_FILE_NAME).write_bytes(b"someone else's")
        choices = {
            "relative/folder": "full path",
            r"\\server\share": "network",
            str(taken): "already holds a database",
            str(registry.stashes_dir() / "other"): "list of stashes",
        }
        for choice, message in choices.items():
            with self.subTest(choice=choice), self.assertRaisesMessage(StashError, message):
                location.move_stash(self.name, choice)
        self.assertEqual(registry.stash_path(self.name), self.entry)
        self.assertEqual(
            (taken / self.name / folder_names.DB_FILE_NAME).read_bytes(), b"someone else's"
        )

    def test_the_program_folder_is_refused(self):
        with (
            override_settings(PROGRAM_DIR=self.elsewhere),
            self.assertRaisesMessage(StashError, "program's folder"),
        ):
            self.move()

    def test_a_copy_that_does_not_check_out_changes_nothing(self):
        with (
            mock.patch.object(location, "_table_counts", side_effect=[{"a": 1}, {"a": 2}]),
            self.assertRaisesMessage(StashError, "didn't check out"),
        ):
            self.move()
        self.assertEqual(registry.stash_path(self.name), self.entry)
        self.assertFalse((self.elsewhere / self.name / folder_names.DB_FILE_NAME).exists())

    def test_a_move_waits_for_a_request_that_is_still_saving(self):
        holding, saved = threading.Event(), []

        def request():
            with gate.using(self.name):
                holding.set()
                time.sleep(0.3)
                with db_router.use_stash(self.name):
                    Payee.objects.create(name="Late")
                    saved.append(True)
                registry.connections[self.name].close()

        thread = threading.Thread(target=request)
        thread.start()
        holding.wait()
        self.move()
        thread.join()

        self.assertEqual(saved, [True])
        self.assertTrue(Payee.objects.using(self.name).filter(name="Late").exists())

    def test_a_move_gives_up_on_a_stash_that_stays_busy(self):
        holding, release = threading.Event(), threading.Event()

        def request():
            with gate.using(self.name):
                holding.set()
                release.wait()

        thread = threading.Thread(target=request)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(release.set)
        holding.wait()
        with (
            mock.patch.object(gate, "WAIT_SECONDS", 0.1),
            self.assertRaisesMessage(StashError, "busy"),
        ):
            self.move()
        self.assertEqual(registry.stash_path(self.name), self.entry)

    def test_a_stash_absent_at_the_start_stays_closed(self):
        self.addCleanup(registry._absent_at_start.discard, self.name)
        registry.note_absent_at_start(self.name)
        self.assertTrue(registry.data_is_missing(self.name))

    def test_a_missing_stash_keeps_its_name_and_its_pin(self):
        target = self.move()
        registry.connections[self.name].close()
        shutil.rmtree(target)

        with self.assertRaisesMessage(StashError, "may be on a drive"):
            registry.validate_owner_name("Alex")
        with self.assertRaisesMessage(StashError, "can't be reached"):
            registry.reset_pin_directly(self.name, "4321")
        self.assertFalse(target.exists())

    def test_an_unreachable_folder_is_reported_and_never_created_empty(self):
        target = self.move()
        registry.connections[self.name].close()
        shutil.rmtree(target)

        self.assertEqual(registry.list_stashes(), [self.name])
        self.assertTrue(registry.data_is_missing(self.name))
        self.assertEqual(
            registry.stash_choices(), [(self.name, f"{self.name} (data folder not found)")]
        )
        self.assertFalse(target.exists())

    def test_the_launch_steps_follow_the_move(self):
        target = self.move()
        migrated, said = [], []
        upkeep.upgrade_stashes(
            registry.stashes_dir(),
            is_pending=lambda name: True,
            migrate=migrated.append,
            say=said.append,
        )
        self.assertEqual(migrated, [self.name])
        self.assertEqual(len(list((target / "backups").glob("*before_update*"))), 1)

        registry.connections[self.name].close()
        shutil.rmtree(target)
        upkeep.upgrade_stashes(
            registry.stashes_dir(), is_pending=None, migrate=None, say=said.append
        )
        self.assertIn("can't be reached", said[-1])


class OneDriveTests(SimpleTestCase):
    def test_a_folder_inside_onedrive_counts_as_synced(self):
        root = Path(settings.BASE_DIR) / "OneDrive"
        with mock.patch.dict("os.environ", {"OneDrive": str(root)}):
            self.assertTrue(location.is_synced_by_onedrive(root / "Money"))
            self.assertFalse(location.is_synced_by_onedrive(root.parent / "Money"))


class DataFolderPageTests(AlexsStashTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.user.set_password("1234")
        cls.user.save()

    def post(self, pin):
        return self.client.post(
            reverse("finance:data_folder"), {"folder": r"D:\Money", "current_pin": pin}
        )

    def test_settings_shows_where_the_data_is(self):
        response = self.client.get(reverse("finance:settings"))
        self.assertContains(response, str(registry.stash_path(settings.TEST_STASH)))

    def test_a_wrong_pin_moves_nothing(self):
        with mock.patch.object(location, "move_stash") as move:
            response = self.post("0000")
        move.assert_not_called()
        self.assertContains(response, "not your current PIN")

    def test_the_right_pin_moves(self):
        with mock.patch.object(location, "move_stash", return_value=Path(r"D:\Money")) as move:
            response = self.post("1234")
        move.assert_called_once_with(settings.TEST_STASH, r"D:\Money")
        self.assertRedirects(response, reverse("finance:settings"))

    def test_a_refusal_is_shown_on_the_form(self):
        with mock.patch.object(location, "move_stash", side_effect=StashError("Not there.")):
            response = self.post("1234")
        self.assertContains(response, "Not there.")
