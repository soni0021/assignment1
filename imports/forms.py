from django import forms
from django.conf import settings


class UploadForm(forms.Form):
    file = forms.FileField(label="HRIS CSV file")

    def clean_file(self):
        upload = self.cleaned_data["file"]
        limit = settings.MAX_UPLOAD_BYTES
        if upload.size > limit:
            raise forms.ValidationError(
                f"File is larger than the {limit // (1024 * 1024)} MB limit.",
                code="file_too_large",
            )
        return upload
