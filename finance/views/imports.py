"""The Import page: upload a file, hand it to `services/importing.py`
and show what came in. The reading, matching and de-duplicating are all
in the service.

When rows lack a payee, category or amount, the page asks first. The
file waits in the local-memory cache for the answer, never on disk, so
no bank data is left lying around.
"""

import secrets

from django.contrib import messages
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.html import format_html, format_html_join
from django.views.decorators.http import require_POST

from .. import regional
from ..forms.imports import ImportUploadForm
from ..ids import as_id
from ..markup import item_name
from ..models import Account, ImportBatch
from ..services import importing
from ..tips import IMPORT_TIPS
from ._helpers import plural


# How long an uploaded file waits for "Import anyway?".
_WAIT_SECONDS = 30 * 60
_GONE_MESSAGE = "That upload isn't waiting any more. Choose the file again."


def import_transactions(request):
    account = _page_account(request)
    if request.method == "POST":
        form = ImportUploadForm(request.POST, request.FILES)
        if form.is_valid():
            upload = form.cleaned_data["file"]
            date_format = form.cleaned_data.get("date_format") or "auto"
            content = upload.read()
            upload.seek(0)

            try:
                pending = importing.read_file(upload, account, date_format)
            except importing.ImportFileError as error:
                messages.error(request, str(error))
                return redirect(request.get_full_path())

            if pending.question:
                waiting = {
                    "stash": request.session["stash"],
                    "name": upload.name,
                    "content": content,
                    "date_format": date_format,
                    "account": account.pk if account else None,
                }
                return _ask(request, pending, waiting)
            return _save(request, pending)
    else:
        form = ImportUploadForm()

    recent_batches = ImportBatch.objects.select_related("account")[:15]

    context = {
        "form": form,
        "account": account,
        "recent_batches": recent_batches,
        "tips": IMPORT_TIPS,
    }
    return render(request, "finance/imports/import_form.html", context)


@require_POST
def import_confirm(request):
    """The "Yes" to the question: read the waiting file again and save
    it."""
    key = _waiting_key(request.POST.get("token", ""))
    waiting = cache.get(key)
    # delete() is True for one request only, so a double click can't
    # import twice.
    if not waiting or not cache.delete(key) or waiting["stash"] != request.session["stash"]:
        messages.error(request, _GONE_MESSAGE)
        return redirect("finance:import_transactions")

    account = None
    if waiting["account"]:
        account = get_object_or_404(Account, pk=waiting["account"])
    upload = SimpleUploadedFile(waiting["name"], waiting["content"])
    try:
        pending = importing.read_file(upload, account, waiting["date_format"])
    except importing.ImportFileError as error:
        messages.error(request, str(error))
        return redirect("finance:import_transactions")
    return _save(request, pending)


def _page_account(request):
    """The account whose "Import file" button led here, or None."""
    raw = request.GET.get("account")
    if raw is None:
        return None
    return get_object_or_404(Account, pk=as_id(raw))


def _waiting_key(token):
    return f"import:{token}"


def _ask(request, pending, waiting):
    token = secrets.token_urlsafe(16)
    cache.set(_waiting_key(token), waiting, _WAIT_SECONDS)
    cancel_url = reverse("finance:import_transactions")
    if pending.account:
        cancel_url = pending.account.get_absolute_url()

    context = {"pending": pending, "token": token, "cancel_url": cancel_url}
    return render(request, "finance/imports/import_confirm.html", context)


def _save(request, pending):
    result = importing.save_import(pending)
    message = _import_summary(result)
    if len(result.accounts) > 1:
        names = format_html_join(", ", "{}", ((item_name(a.name),) for a in result.accounts))
        message = format_html("{} Into {}.", message, names)
    messages.success(request, message)

    if len(result.accounts) == 1:
        return redirect(result.accounts[0])
    return redirect("finance:import_transactions")


def _import_summary(result):
    transactions = plural(result.created, "transaction")
    duplicates = plural(result.duplicates, "duplicate")
    summary = f"Imported {transactions} ({duplicates} skipped)."
    if result.unreadable:
        rows = plural(result.unreadable, "row")
        summary += f" {rows} skipped - an amount that couldn't be read, or too big."
    if result.date_format:
        label = dict(regional.DATE_FORMAT_CHOICES).get(result.date_format, result.date_format)
        summary += f" Read dates as {label}."
    if result.encoding_note:
        summary += f" {result.encoding_note}"
    return summary
