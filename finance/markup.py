"""Small pieces of HTML that views and templates share. No queries and
no models."""

from django.utils.html import format_html


def item_name(name):
    """An item's name inside a sentence, set apart in italics. The name
    is escaped, and the result is safe to put into a message."""
    return format_html('<em class="item-name">{}</em>', name)
