"""Checks the installer file with a made-up program: a first install, an
update, and the two times it must change nothing.

    .venv\\Scripts\\python.exe installer\\checks\\check_install.py
"""

import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


INSTALLER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(INSTALLER))

import build  # noqa: E402


class InstallTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.program = self.folder / "Stashy"
        script = (INSTALLER / "install.ps1").read_text(encoding="utf-8")
        self.bat = self.folder / build.INSTALLER_NAME
        self.bat.write_bytes(build.installer_text(script).encode("utf-8"))

    def put_zip(self, version):
        with zipfile.ZipFile(self.folder / "Stashy.zip", "w") as archive:
            archive.writestr("Stashy/Stashy.exe", version)
            archive.writestr("Stashy/_internal/part.txt", version)

    def run_installer(self):
        run = subprocess.run(
            ["cmd", "/c", str(self.bat)],
            input="\n",
            capture_output=True,
            text=True,
            env={k: v for k, v in os.environ.items() if k != "STASHY_FOLDER"},
            timeout=120,
        )
        return run.stdout + run.stderr

    def version(self):
        return (self.program / "Stashy.exe").read_text()

    def test_a_first_install(self):
        self.put_zip("one")
        self.assertIn("installed", self.run_installer())
        self.assertEqual(self.version(), "one")

    def test_an_update_replaces_the_program_only(self):
        self.put_zip("one")
        self.run_installer()
        (self.program / "_internal" / "gone-in-two.txt").write_text("old")
        (self.folder / "my-notes.txt").write_text("keep")

        self.put_zip("two")
        self.assertIn("updated", self.run_installer())

        self.assertEqual(self.version(), "two")
        self.assertFalse((self.program / "_internal" / "gone-in-two.txt").exists())
        self.assertEqual((self.folder / "my-notes.txt").read_text(), "keep")
        self.assertFalse((self.folder / "Stashy.old").exists())
        self.assertFalse((self.folder / "Stashy.new").exists())

    def test_another_folder_called_stashy_is_left_alone(self):
        self.program.mkdir()
        (self.program / "letter.txt").write_text("mine")
        self.put_zip("one")

        self.assertIn("isn't the Stashy program", self.run_installer())
        self.assertEqual([p.name for p in self.program.iterdir()], ["letter.txt"])

    def test_the_data_beside_the_program_is_never_touched(self):
        data = self.folder / "Stashy data"
        data.mkdir()
        (data / "db.sqlite3").write_text("records")
        self.put_zip("one")
        self.run_installer()
        self.put_zip("two")
        self.run_installer()
        self.assertEqual((data / "db.sqlite3").read_text(), "records")

    def test_a_leftover_holding_a_database_is_not_deleted(self):
        for name in ("Stashy.new", "Stashy.old"):
            with self.subTest(leftover=name):
                leftover = self.folder / name
                leftover.mkdir()
                (leftover / "db.sqlite3").write_text("records")
                self.put_zip("one")

                self.assertIn("wasn't installed", self.run_installer())
                self.assertEqual((leftover / "db.sqlite3").read_text(), "records")
                (leftover / "db.sqlite3").unlink()
                leftover.rmdir()

    def test_a_program_folder_holding_a_database_is_left_alone(self):
        self.put_zip("one")
        self.run_installer()
        (self.program / "db.sqlite3").write_text("records")

        self.put_zip("two")
        self.assertIn("holds a database", self.run_installer())
        self.assertEqual(self.version(), "one")
        self.assertEqual((self.program / "db.sqlite3").read_text(), "records")


if __name__ == "__main__":
    unittest.main()
