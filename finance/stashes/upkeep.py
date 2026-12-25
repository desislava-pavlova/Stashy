"""What every launch does to each stash: back up and migrate the ones an
update changed, and take the quarterly backup when due. Stashy.bat and
the installed program both use this; each says how a migration is run.

Standard library only, because scripts/bootstrap.py loads it before
Django is configured.
"""

from finance.backup import backup_now, quarterly_backup_if_due
from finance.stashes.folder_names import DB_FILE_NAME, data_folder, stash_folders


def _reachable(stashes_dir, say):
    """(name, data folder, database) of each reachable stash."""
    for entry in stash_folders(stashes_dir):
        folder = data_folder(entry)
        database = folder / DB_FILE_NAME
        if database.exists():
            yield entry.name, folder, database
        else:
            say(f"'{entry.name}' is skipped: its data folder {folder} can't be reached.")


def upgrade_stashes(stashes_dir, *, is_pending, migrate, say):
    """`is_pending(name)` says whether a stash's database is behind,
    `migrate(name)` brings it up to date, after a backup."""
    for name, folder, database in _reachable(stashes_dir, say):
        if is_pending(name):
            copy = backup_now(database, folder, tag="before_update")
            say(f"'{name}' was backed up first to {copy}")
            migrate(name)


def quarterly_backups(stashes_dir, *, say):
    for name, folder, database in _reachable(stashes_dir, lambda message: None):
        copy = quarterly_backup_if_due(database, folder)
        if copy:
            say(f"Quarterly backup for '{name}' saved to {copy}")
