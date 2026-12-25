"""Moving a stash's database and backups to another folder, and saying
whether OneDrive syncs a folder.

A move copies and never deletes. The stash's folder under stashes/ stays
and remembers where the data went (folder_names.data_folder()). The old
database is renamed, so it can't be mistaken for the live one.
"""

import contextlib
import os
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

from django.conf import settings
from django.db import connections

from .. import backup
from . import StashError, folder_names, gate, registry


ONEDRIVE_WARNING = (
    "OneDrive is syncing that folder. Syncing a database while Stashy writes to it can damage "
    "it, and it copies your records to the cloud. A folder outside OneDrive is safer."
)
_LOCK_TIMEOUT_SECONDS = 20


def is_synced_by_onedrive(folder):
    """Whether `folder` lies inside a OneDrive folder of this user."""
    folder = Path(folder).resolve()
    roots = (os.environ.get(name) for name in ("OneDrive", "OneDriveConsumer",
                                               "OneDriveCommercial"))  # fmt: skip
    return any(folder.is_relative_to(Path(root).resolve()) for root in roots if root)


def _refuse_network(path):
    """SQLite over a share can be damaged. A mapped drive resolves to
    its share's name."""
    if str(path).startswith(("\\\\", "//")):
        raise StashError("Choose a folder on this computer, not a network one.")


def _target_folder(name, chosen):
    """The stash's own folder inside the chosen one, after refusing a
    choice that would lose or hide data."""
    chosen = chosen.strip().strip('"')
    _refuse_network(chosen)
    if not Path(chosen).is_absolute():
        raise StashError("Enter the full path of a folder, starting with the drive.")
    entry = registry.stash_entry(name)
    target = Path(chosen).resolve()
    _refuse_network(target)
    if target.name.casefold() != name.casefold():
        target = target / name
    # "Back where it started" is the one choice inside stashes/.
    if target == registry.stashes_dir().resolve() / name:
        target = entry
    elif target.is_relative_to(registry.stashes_dir().resolve()):
        raise StashError("Choose a folder outside Stashy's own list of stashes.")
    program = getattr(settings, "PROGRAM_DIR", None)
    if program and target.is_relative_to(Path(program).resolve()):
        raise StashError("Not inside the program's folder: an update replaces it.")
    if target.resolve() == registry.stash_path(name).resolve():
        raise StashError("Your data is already there.")
    if (target / folder_names.DB_FILE_NAME).exists():
        raise StashError(f"{target} already holds a database. Choose another folder.")
    return target


def _table_counts(path):
    with closing(sqlite3.connect(f"{Path(path).as_uri()}?mode=ro", uri=True)) as connection:
        if connection.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise StashError("The copy didn't check out, so nothing was moved.")
        tables = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        return {
            table: connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            for (table,) in tables.fetchall()
        }


def _copy_backups(source, target):
    backups = backup.backups_folder(target)
    backups.mkdir(exist_ok=True)
    for file in backup.backups_folder(source).glob("*.sqlite3"):
        if not (backups / file.name).exists():
            # Under another name until it is whole.
            partial = backups / f"{file.name}.part"
            try:
                shutil.copy2(file, partial)
                partial.replace(backups / file.name)
            finally:
                partial.unlink(missing_ok=True)


def _point_at(name, target):
    """Writes down where the data is, in one step."""
    pointer = registry.stash_entry(name) / folder_names.LOCATION_FILE_NAME
    if target == registry.stash_entry(name):
        pointer.unlink(missing_ok=True)
        return
    new = pointer.with_suffix(".new")
    new.write_text(str(target), encoding="utf-8")
    new.replace(pointer)


def _set_aside(database):
    """Renames the database left behind, if nothing still holds it."""
    stamp = backup.time_stamp()
    # If it is still open somewhere, it stays as it was, unused.
    with contextlib.suppress(OSError):
        database.rename(database.with_name(f"old-copy_{stamp}.sqlite3"))


def _copy_and_switch(name, target):
    source = registry.stash_path(name)
    database = registry.stash_db_path(name)
    copy = target / folder_names.DB_FILE_NAME
    # The write lock keeps out anything outside this process, such as a
    # command run by hand, until the switch.
    lock = sqlite3.connect(database, timeout=_LOCK_TIMEOUT_SECONDS, isolation_level=None)
    with closing(lock):
        lock.execute("BEGIN IMMEDIATE")
        try:
            target.mkdir(parents=True, exist_ok=True)
            backup.copy_database(database, copy)
            if _table_counts(copy) != _table_counts(database):
                raise StashError("The copy didn't check out, so nothing was moved.")
            _copy_backups(source, target)
            _point_at(name, target)
        except BaseException:
            with contextlib.suppress(OSError):
                copy.unlink(missing_ok=True)
            raise
        finally:
            lock.execute("ROLLBACK")
    return database, copy


def _move(name, target):
    try:
        database, copy = _copy_and_switch(name, target)
    except (OSError, sqlite3.Error) as error:
        raise StashError(f"That folder couldn't be used: {error}") from error
    registry.ensure_registered(name)
    # The same dictionary every thread's connection reads.
    connections.databases[name]["NAME"] = str(copy)
    connections[name].close()
    _set_aside(database)


def move_stash(name, chosen):
    """Moves stash `name`'s data into a folder for it inside `chosen`,
    and returns that folder. Raises StashError, leaving everything as it
    was, if it can't be done safely. The caller must not hold a
    transaction on this stash."""
    registry.ensure_registered(name)
    if connections[name].in_atomic_block:
        raise RuntimeError("move_stash() must not run inside a transaction on the stash.")
    with registry.changing_stash_files(), gate.closed(name):
        target = _target_folder(name, chosen)
        _move(name, target)
    return target
