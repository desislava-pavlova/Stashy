"""Builds the Windows program into dist/: Stashy.zip, and the file that
installs or updates it. Run it with installer\\build.bat.

The program packs what is on this disk, the migrations included, so it
must be built from a folder that has them.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "installer"
BUILD = HERE / "build"
DIST = ROOT / "dist"
INSTALLER_NAME = "Install or update Stashy.bat"

# The lines that turn install.ps1 into a file you can double-click: they
# have PowerShell run everything after the marker line.
BAT_HEADER = """@echo off
set "STASHY_FOLDER=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
 "iex (((Get-Content -Raw -LiteralPath '%~f0') -split ('#' + 'POWERSHELL#'), 2)[1])"
pause
exit /b
#POWERSHELL#
"""


def installer_text(script):
    """The .bat: the header and install.ps1, with Windows line ends."""
    return (BAT_HEADER + script).replace("\r\n", "\n").replace("\n", "\r\n")


def collect_static_files():
    """The pages' files under their fingerprinted names, once, here."""
    work = BUILD / "settings"
    environment = os.environ | {
        "DJANGO_SETTINGS_MODULE": "stashy.settings.program",
        "STASHY_HOME": str(work),
        "STASHY_APPDATA": str(work),
        "STASHY_PROGRAM_DIR": str(work),
        "STASHY_PACKED": str(BUILD),
        "SECRET_KEY": "only-for-collecting-static-files",
        "DEBUG": "False",
    }
    subprocess.run(
        [sys.executable, "manage.py", "collectstatic", "--noinput", "--clear", "-v0"],
        cwd=ROOT,
        env=environment,
        check=True,
    )


def pack():
    images = ROOT / "finance" / "static" / "finance" / "img"
    command = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir",
        "--windowed", "--name", "Stashy",
        "--paths", str(ROOT), "--paths", str(HERE),
        "--workpath", str(BUILD / "work"), "--specpath", str(BUILD),
        "--distpath", str(BUILD / "program"),
        "--add-data", f"{BUILD / 'staticfiles'};staticfiles",
        "--add-data", f"{ROOT / 'finance' / 'starter_categories.xlsx'};finance",
        "--icon", str(images / "mascot-face-96.png"),
        "--exclude-module", "finance.tests", "--exclude-module", "audit.tests",
        "--exclude-module", "PIL",
    ]  # fmt: skip
    for module in ("stashy", "finance", "audit", "django.contrib", "whitenoise"):
        command += ["--collect-submodules", module]
    for module in ("django", "finance", "audit", "stashy", "tzdata"):
        command += ["--collect-data", module]
    subprocess.run([*command, str(HERE / "launcher.py")], cwd=ROOT, check=True)


def main():
    if not list((ROOT / "finance" / "migrations").glob("0001_*.py")):
        sys.exit("The migrations are missing: the program couldn't create a stash.")
    collect_static_files()
    pack()
    DIST.mkdir(exist_ok=True)
    shutil.make_archive(str(DIST / "Stashy"), "zip", BUILD / "program", "Stashy")
    script = (HERE / "install.ps1").read_text(encoding="utf-8")
    (DIST / INSTALLER_NAME).write_bytes(installer_text(script).encode("utf-8"))
    print(f"\nBuilt {DIST / 'Stashy.zip'} and {DIST / INSTALLER_NAME}")


if __name__ == "__main__":
    main()
