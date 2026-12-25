"""Keeps requests away from a stash while its files are moved.

A request holds its stash open from start to end. A move waits for the
others to finish and makes new ones wait, so nothing can be saved to a
database that is about to be left behind. Stashy is one process, so
this lives in memory.
"""

import threading
from collections import Counter
from contextlib import contextmanager

from . import StashError


WAIT_SECONDS = 30
_changed = threading.Condition()
_in_use = Counter()
_closed = set()
_mine = threading.local()


def _held_here():
    if not hasattr(_mine, "held"):
        _mine.held = Counter()
    return _mine.held


@contextmanager
def using(name):
    """Holds stash `name` open. Waits while it is being moved."""
    held = _held_here()
    with _changed:
        if not held[name]:
            _changed.wait_for(lambda: name not in _closed)
        _in_use[name] += 1
        held[name] += 1
    try:
        yield
    finally:
        with _changed:
            _in_use[name] -= 1
            held[name] -= 1
            _changed.notify_all()


@contextmanager
def closed(name):
    """Waits until nobody else is using stash `name` and keeps it that
    way. Raises StashError if the others don't finish in time."""
    with _changed:
        _closed.add(name)
        if not _changed.wait_for(
            lambda: _in_use[name] == _held_here()[name], timeout=WAIT_SECONDS
        ):
            _closed.discard(name)
            _changed.notify_all()
            raise StashError("Stashy is busy with this stash. Try again in a moment.")
    try:
        yield
    finally:
        with _changed:
            _closed.discard(name)
            _changed.notify_all()
