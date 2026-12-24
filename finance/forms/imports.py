"""The import page's upload form: which file and how its dates are
written. The file itself says which account each row is for. Reading
it is services/importing.py's job, so this form only checks what was
picked.
"""

from django import forms
from django.core.validators import FileExtensionValidator

from .. import regional
from ..services.importing import SUPPORTED_EXTENSIONS, UNSUPPORTED_FILE_MESSAGE
from ._base import BootstrapFormMixin


class ImportUploadForm(BootstrapFormMixin, forms.Form):
    DATE_FORMAT_CHOICES = [
        ("auto", "Detect automatically (recommended)"),
        *regional.DATE_FORMAT_CHOICES,
    ]

    file = forms.FileField(
        help_text="CSV, XLSX, OFX or QFX from your bank or another finance app.",
        validators=[
            FileExtensionValidator(SUPPORTED_EXTENSIONS, message=UNSUPPORTED_FILE_MESSAGE)
        ],
    )
    date_format = forms.ChoiceField(
        choices=DATE_FORMAT_CHOICES,
        required=False,
        initial="auto",
        help_text="Stashy checks the file's own dates first - override only if it guesses wrong.",
    )
