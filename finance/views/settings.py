"""The Settings page and everything reached from it.

The page holds several separate forms. Each one posts to its own URL
(preferences to the page itself, the others to check_rates,
create_backup and save_watched_expenses), and each redirects back to the
page when it succeeds.
"""

import secrets
from pathlib import Path

from django.contrib import messages
from django.contrib.auth import logout, update_session_auth_hash
from django.core.cache import cache
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .. import backup as finance_backup
from ..forms.auth import ChangePinForm, CurrentPinForm, DataFolderForm
from ..forms.settings import ProfileForm, WatchedExpensesForm
from ..models import Account
from ..services.rates import RateFetchError, RateTable, fetch_latest_rates
from ..stashes import StashError, location, registry, security
from ._helpers import plural, watched_expenses_picker_context


def _stash_backup_root(request):
    """The folder of this session's stash, which holds its backups/
    folder. The session always names a stash here:
    finance.middleware.RequireStashMiddleware lets no finance page open
    until one is chosen."""
    return registry.stash_path(request.session["stash"])


def _current_stash_db_path(request):
    """The db.sqlite3 file behind this session's stash - never
    `default`'s, which is only the picker's empty placeholder."""
    return registry.stash_db_path(request.session["stash"])


def _rate_currencies(profile):
    """The currencies Stashy needs rates for: the ones accounts use, or
    just the main currency before there is an account."""
    in_use = set(Account.objects.values_list("currency", flat=True))
    return sorted(in_use) or [profile.main_currency]


def _render_settings(request, profile, form=None, watched_form=None):
    """The Settings page. A form that failed validation is passed in, so
    its errors show; every other form starts fresh."""
    rates = RateTable(profile.main_currency)
    known_rates = [
        (code, rates.known(code))
        for code in _rate_currencies(profile)
        if code != profile.main_currency
    ]

    backup_files = finance_backup.list_backups(_stash_backup_root(request), limit=5)
    recent_backups = [
        {"name": path.name, "size_kb": path.stat().st_size // 1024} for path in backup_files
    ]

    context = {
        "form": form or ProfileForm(instance=profile),
        "watched_form": watched_form or WatchedExpensesForm(instance=profile),
        **watched_expenses_picker_context(profile),
        "profile": profile,
        "known_rates": known_rates,
        "recent_backups": recent_backups,
        "data_folder": _stash_backup_root(request),
        "data_folder_synced": location.is_synced_by_onedrive(_stash_backup_root(request)),
    }
    return render(request, "finance/settings/settings.html", context)


def settings_view(request):
    """Shows the page; a POST saves the currency and regional
    preferences."""
    profile = request.stashy_profile
    form = None
    if request.method == "POST":
        form = ProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Preferences saved.")
            return redirect("finance:settings")
    return _render_settings(request, profile, form=form)


@require_POST
@transaction.non_atomic_requests
def check_rates(request):
    """Runs without the per-request transaction so it never holds the
    stash's write lock while it waits on the internet.
    fetch_latest_rates() takes its own short one for the writes."""
    profile = request.stashy_profile

    try:
        stored, unavailable = fetch_latest_rates(profile.main_currency, _rate_currencies(profile))
    except RateFetchError as error:
        messages.error(request, str(error))
    else:
        if stored:
            messages.success(request, f"Updated {plural(len(stored), 'exchange rate')}.")
        if unavailable:
            messages.warning(
                request,
                f"No rate available for: {', '.join(unavailable)}. "
                "Enter it by hand in the admin if you need one.",
            )

    return redirect("finance:settings")


@require_POST
@transaction.non_atomic_requests
def create_backup(request):
    """Runs without the per-request transaction: the backup reads the
    database through its own connection, and nothing here writes to it.
    """
    backup_root = _stash_backup_root(request)
    backup = finance_backup.backup_now(_current_stash_db_path(request), backup_root)
    if backup:
        messages.success(request, f"Backed up to {backup.relative_to(backup_root)}.")
    else:
        messages.error(request, "Nothing to back up yet - there's no database file.")
    return redirect("finance:settings")


@require_POST
def save_watched_expenses(request):
    profile = request.stashy_profile
    watched_form = WatchedExpensesForm(request.POST, instance=profile)
    if watched_form.is_valid():
        watched_form.save()
        messages.success(request, "Watched expenses saved.")
        return redirect("finance:settings")
    messages.error(request, "Watched expenses weren't saved - see the errors below.")
    return _render_settings(request, profile, watched_form=watched_form)


@transaction.non_atomic_requests
def data_folder(request):
    """Moving the stash's database and backups. Asks for the PIN, like a
    restore. Runs without the per-request transaction: the move takes
    the stash's write lock itself."""
    profile = request.stashy_profile
    stash = request.session["stash"]

    if request.method == "POST":
        form = DataFolderForm(request.POST, profile=profile)
        if form.is_valid():
            try:
                moved_to = location.move_stash(stash, form.cleaned_data["folder"])
            except StashError as error:
                form.add_error("folder", str(error))
            else:
                messages.success(request, f"Your stash's data is now in {moved_to}.")
                if location.is_synced_by_onedrive(moved_to):
                    messages.warning(request, location.ONEDRIVE_WARNING)
                return redirect("finance:settings")
        elif security.is_locked_out(profile):
            return _log_out_after_lockout(request)
    else:
        form = DataFolderForm(profile=profile)

    context = {"form": form, "data_folder": registry.stash_path(stash)}
    return render(request, "finance/settings/data_folder.html", context)


def _log_out_after_lockout(request):
    """Too many wrong PINs on a page that asks for it again: out to the
    PIN screen, which says how long the lockout lasts. logout() empties
    the session, so the stash's name goes back in for the PIN screen to
    know which stash it is."""
    stash = request.session["stash"]
    logout(request)
    request.session["stash"] = stash
    return redirect("login")


def change_pin_view(request):
    """Its own page, reached from Settings: current PIN, new PIN,
    confirm."""
    profile = request.stashy_profile

    if request.method == "POST":
        form = ChangePinForm(request.POST, profile=profile)
        if form.is_valid():
            security.set_pin(request.user, form.cleaned_data["new_pin"])
            update_session_auth_hash(request, request.user)
            messages.success(request, "PIN changed.")
            return redirect("finance:settings")
        if security.is_locked_out(profile):
            return _log_out_after_lockout(request)
    else:
        form = ChangePinForm(profile=profile)

    context = {"form": form}
    return render(request, "finance/settings/change_pin.html", context)


RECOVERY_CODE_CACHE_SECONDS = 5 * 60


def _recovery_code_cache_key(token):
    return f"stashy:new-recovery-code:{token}"


def _take_new_recovery_code(request):
    """The code `recovery_code_view` made a moment ago, or None. It is
    taken: read from the cache and deleted, so a reload shows none."""
    token = request.session.pop("new_recovery_code_token", None)
    if not token:
        return None

    key = _recovery_code_cache_key(token)
    new_code = cache.get(key)
    cache.delete(key)
    return new_code


@never_cache
def recovery_code_view(request):
    """Its own page: a warning, the current PIN, and Generate/Back.
    Generate mints a new code and redirects back to this same URL - a
    real page reload, so refreshing afterward can't regenerate a second
    code by resubmitting a form.

    The code itself waits in the server's memory cache, and the session
    (a signed but readable cookie) only carries a random one-time key to
    it. The page shows it once and deletes it. Stashy is one process, so
    the local-memory cache is shared by every request."""
    profile = request.stashy_profile

    if request.method == "POST":
        form = CurrentPinForm(request.POST, profile=profile)
        if form.is_valid():
            token = secrets.token_urlsafe(16)
            cache.set(
                _recovery_code_cache_key(token),
                security.regenerate_recovery_code(profile),
                RECOVERY_CODE_CACHE_SECONDS,
            )
            request.session["new_recovery_code_token"] = token
            return redirect("finance:recovery_code")

        if security.is_locked_out(profile):
            return _log_out_after_lockout(request)

        context = {"form": form}
        return render(request, "finance/settings/recovery_code.html", context)

    # Taking the code changes the session and the cache, so it is done
    # here, not inside the dictionary below.
    new_code = _take_new_recovery_code(request)

    context = {"new_code": new_code, "form": CurrentPinForm(profile=profile)}
    return render(request, "finance/settings/recovery_code.html", context)


def _backup_path_or_404(request, name):
    """Only ever resolves to a file that's actually inside the current
    stash's own backups/ - `name` comes straight off the querystring, so
    this guards against it smuggling in a path (e.g.
    "../../other-stash/db.sqlite3")."""
    backup_root = _stash_backup_root(request)
    candidate = finance_backup.backups_folder(backup_root) / Path(name).name
    if candidate not in finance_backup.list_backups(backup_root):
        raise Http404("No such backup.")
    return candidate


@transaction.non_atomic_requests
def backup_restore(request):
    """Restoring overwrites the live database, so this is a
    confirm-then-act page (like a delete) rather than a one-click button
    on Settings - a wrong pick here is far more costly than a wrong pick
    almost anywhere else in the app. It asks for the PIN first, like
    Change PIN. Runs without the per-request transaction: the restore
    needs the stash's write lock itself."""
    name = request.POST.get("name") or request.GET.get("name", "")
    backup_path = _backup_path_or_404(request, name)
    stash = request.session["stash"]
    profile = request.stashy_profile

    if request.method == "POST":
        form = CurrentPinForm(request.POST, profile=profile)

        # This view runs without the request's transaction, but the PIN
        # check takes its own lock (security.check_pin), so the wrong
        # try is counted either way.
        if form.is_valid():
            try:
                registry.restore_stash(stash, backup_path)
            except StashError as error:
                messages.error(request, str(error))
            else:
                messages.success(
                    request,
                    f"Restored from {backup_path.name}. A safety backup of what was there "
                    "before is in backups/ too.",
                )
            return redirect("finance:settings")

        if security.is_locked_out(profile):
            return _log_out_after_lockout(request)
    else:
        form = CurrentPinForm(profile=profile)

    context = {
        "backup": backup_path.name,
        "made_at": finance_backup.backup_time(backup_path),
        "form": form,
    }
    return render(request, "finance/settings/backup_restore_confirm.html", context)
