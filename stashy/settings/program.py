"""The installed Windows program's settings: the app's own, with every
folder it writes to moved out of the program's folder, which an update
replaces. installer/launcher.py sets the environment variables.
"""

import os
from pathlib import Path

from .base import *  # noqa: F403
from .base import DATABASES, LOGGING


# The user's own data: a folder per stash, holding database and backups.
STASHES_DIR = Path(os.environ["STASHY_HOME"]) / "stashes"
# What Stashy keeps for itself.
APP_DATA_DIR = Path(os.environ["STASHY_APPDATA"])
LOG_DIR = APP_DATA_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
# The program's folder, and the files packed inside it.
PROGRAM_DIR = Path(os.environ["STASHY_PROGRAM_DIR"])
STATIC_ROOT = Path(os.environ["STASHY_PACKED"]) / "staticfiles"

DATABASES["default"]["NAME"] = APP_DATA_DIR / "_picker.sqlite3"
LOGGING["handlers"]["file"]["filename"] = LOG_DIR / "stashy.log"
