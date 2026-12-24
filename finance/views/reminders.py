"""The reminders pages: the list with its date window, add/edit/delete
(editing a recurring reminder asks whether to change one occurrence or
the whole series) and Skip. The schedule rules live on `Reminder` in
models.py; entering a reminder as a transaction happens on the
Transactions form.
"""

from datetime import date, timedelta

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.html import format_html
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView

from dateutil.relativedelta import relativedelta

from .. import regional
from ..forms.reminders import ReminderForm
from ..markup import item_name
from ..models import Reminder
from ..tips import REMINDER_TIPS
from ._helpers import CancelLinkMixin, safe_next


def _reminder_window_cutoff(window, today):
    """Same "yearly = through 31 December" meaning as
    Reminder.default_generation_horizon. None means no cutoff at all
    (the explicit "All" choice)."""
    if window == "month":
        return date(today.year, today.month, 1) + relativedelta(months=1, days=-1)
    if window in ("15", "30", "90"):
        return today + timedelta(days=int(window))
    if window == "yearly":
        return date(today.year, 12, 31)
    return None


def reminder_list(request):
    today = timezone.localdate()

    # A fresh visit (no "window" param at all) defaults to this calendar
    # month; once anything's been picked - including "All"
    # (window=all) - that stays sticky rather than snapping back, same
    # "unset vs. explicitly chosen" pattern the transaction list uses
    # for its default range.
    window = request.GET.get("window")
    if window is None:
        window = "month"

    # Paid/skipped rows show by default on "This month" (the whole
    # month's picture) and stay hidden by default elsewhere; the form
    # always sends an explicit 0/1 once it's used.
    show_done_param = request.GET.get("show_done")
    show_done = (window == "month") if show_done_param is None else show_done_param == "1"

    reminders = Reminder.objects.select_related("account", "payee", "category__parent")
    cutoff = _reminder_window_cutoff(window, today)
    if cutoff is not None:
        reminders = reminders.filter(next_due_date__lte=cutoff)
    if window == "month":
        reminders = reminders.filter(next_due_date__gte=today.replace(day=1))
    if not show_done:
        reminders = reminders.not_done()
    reminders = list(reminders)

    context = {
        "reminders": reminders,
        "window": window,
        "show_done": show_done,
        "today": today,
    }
    return render(request, "finance/reminders/reminder_list.html", context)


def _list_url(request):
    """The Reminders list the page was opened from, with the filter it
    had (`?next=`), else the plain list."""
    opened_from = safe_next(request, request.GET.get("next", ""))
    return opened_from or reverse("finance:reminder_list")


class BackToListMixin(CancelLinkMixin):
    """Saving, deleting and Cancel return to the list as it was. The
    page's form posts to its own address, so `?next=` comes along."""

    success_url = reverse_lazy("finance:reminder_list")

    def get_success_url(self):
        return _list_url(self.request)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["cancel_url"] = self.get_success_url()
        return context


class ReminderCreateView(BackToListMixin, CreateView):
    model = Reminder
    form_class = ReminderForm
    template_name = "finance/reminders/reminder_form.html"
    extra_context = {"title": "Add reminder", "tips": REMINDER_TIPS}


def reminder_edit(request, pk):
    """Edit a reminder - if it's connected to a series (it's a series
    head with occurrences, or it's an occurrence itself), ask whether
    the edit applies to just this one or the whole series before showing
    the form."""
    reminder = get_object_or_404(Reminder, pk=pk)
    cancel_url = _list_url(request)
    root = reminder.series if reminder.series_id else reminder
    has_connection = bool(reminder.series_id) or root.occurrences.exists()
    scope = request.POST.get("scope") or request.GET.get("scope")
    if has_connection and scope not in ("this", "series"):
        context = {"reminder": reminder, "cancel_url": cancel_url}
        return render(request, "finance/reminders/reminder_edit_scope.html", context)

    if request.method == "POST":
        form = ReminderForm(request.POST, instance=reminder)
        if form.is_valid():
            saved = form.save()
            if has_connection and scope == "series":
                saved.apply_to_series()
                updated = item_name(saved.series_name)
            else:
                updated = format_html("the {}", item_name(saved.readable_name))
            messages.success(request, format_html("Updated {}.", updated))
            return redirect(cancel_url)
    else:
        form = ReminderForm(instance=reminder)

    context = {
        "reminder": reminder,
        "form": form,
        "title": "Edit reminder",
        "scope": scope if has_connection else None,
        "cancel_url": cancel_url,
        "tips": REMINDER_TIPS,
    }
    return render(request, "finance/reminders/reminder_form.html", context)


class ReminderDeleteView(BackToListMixin, DeleteView):
    model = Reminder
    template_name = "finance/reminders/reminder_confirm_delete.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Only the ones that would actually be deleted - a paid/skipped
        # occurrence is detached and kept, not removed
        # (Reminder.delete()).
        ctx["occurrence_count"] = self.object.occurrences.unresolved().count()
        return ctx


@require_POST
def reminder_skip(request, pk):
    """Move a reminder past its current occurrence without creating a
    transaction (D6)."""
    reminder = get_object_or_404(Reminder, pk=pk)
    # Named before skip(), which moves the due date on.
    skipped = item_name(reminder.readable_name)
    reminder.skip()
    message = format_html("Skipped the {}.", skipped)
    if reminder.frequency != Reminder.Frequency.ONE_TIME:
        next_date = regional.format_date(reminder.next_due_date)
        message = format_html("{} The next one is on {}.", message, next_date)
    messages.success(request, message)
    return redirect(_list_url(request))
