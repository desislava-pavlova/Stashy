"""The categories pages: the grouped list, add/edit/delete, and a
category's usage (the transactions filed under it). The one-level rule
and the duplicate-name checks live on `Category.clean()`, not here.
"""

from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.html import format_html
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from ..forms.categories import CategoryForm
from ..ids import as_id, as_ids
from ..markup import item_name
from ..models import Category, Transaction, category_name_order, grouped_categories, name_key
from ..tips import CATEGORY_TIPS
from ._helpers import CancelLinkMixin, plural


class CategoryListView(ListView):
    model = Category
    template_name = "finance/categories/category_list.html"
    context_object_name = "categories"

    def get_queryset(self):
        qs = Category.objects.select_related("parent", "account").annotate(
            usage_count=Count("transactions")
        )
        search = self.request.GET.get("q", "").strip()
        if search:
            key = name_key(search)
            qs = qs.filter(Q(name_key__contains=key) | Q(parent__name_key__contains=key))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["groups"] = grouped_categories(ctx["categories"])
        ctx["search"] = self.request.GET.get("q", "").strip()
        return ctx


class CategoryCreateView(CancelLinkMixin, CreateView):
    model = Category
    form_class = CategoryForm
    template_name = "finance/form_page.html"
    success_url = reverse_lazy("finance:category_list")
    extra_context = {"title": "Add category", "tips": CATEGORY_TIPS}


class SystemManagedCategoryGuard:
    """Blocks edit/delete of an account's own transfer category — it's
    managed automatically (D7)."""

    _category = None

    def get_object(self, queryset=None):
        """The category, read once per request: dispatch() needs it for
        the guard, and the edit or delete view asks for it again. Django
        makes a new view object for every request, which is what makes
        keeping it on the object safe."""
        if self._category is None:
            self._category = super().get_object(queryset)
        return self._category

    def dispatch(self, request, *args, **kwargs):
        category = self.get_object()
        if category.is_system_managed:
            messages.error(
                request,
                f"'{category.full_name}' belongs to the {category.account.name} account"
                " and is managed automatically.",
            )
            return redirect("finance:category_list")
        return super().dispatch(request, *args, **kwargs)


class CategoryUpdateView(CancelLinkMixin, SystemManagedCategoryGuard, UpdateView):
    model = Category
    form_class = CategoryForm
    template_name = "finance/form_page.html"
    success_url = reverse_lazy("finance:category_list")
    extra_context = {"title": "Edit category", "tips": CATEGORY_TIPS}


class CategoryDeleteView(CancelLinkMixin, SystemManagedCategoryGuard, DeleteView):
    model = Category
    template_name = "finance/categories/category_confirm_delete.html"
    success_url = reverse_lazy("finance:category_list")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        descendants = self.object.descendants()
        ctx["descendants"] = sorted(descendants, key=category_name_order)
        ctx["affected_transaction_count"] = Transaction.objects.filter(
            category__in=[self.object, *descendants]
        ).count()
        return ctx


def category_usage(request, pk):
    """A category's own transactions (not its subcategories'), with a
    mass re-categorize tool."""
    category = get_object_or_404(Category, pk=pk)
    transactions = category.transactions.select_related("account", "payee")

    if request.method == "POST":
        selected_ids = as_ids(request.POST.getlist("transaction_id"))
        target = (
            Category.objects.filter(pk=as_id(request.POST.get("move_to")))
            .exclude(Q(pk=category.pk) | Q(account__isnull=False))
            .first()
        )

        if not selected_ids:
            messages.error(request, "Select at least one transaction to move.")
        elif not target:
            messages.error(request, "Choose a category to move the selected transactions to.")
        else:
            moved = 0
            for transaction in transactions.filter(pk__in=selected_ids):
                # One save() per row (never queryset.update()) so each
                # move is audited on its own.
                transaction.category = target
                transaction.save(update_fields=["category"])
                moved += 1
            message = format_html(
                "Moved {} to {}.", plural(moved, "transaction"), item_name(target.full_name)
            )
            messages.success(request, message)

        return redirect("finance:category_usage", pk=category.pk)

    other_categories = sorted(
        Category.objects.exclude(Q(pk=category.pk) | Q(account__isnull=False)).select_related(
            "parent"
        ),
        key=category_name_order,
    )

    context = {
        "category": category,
        "transactions": transactions,
        "other_categories": other_categories,
    }
    return render(request, "finance/categories/category_usage.html", context)
