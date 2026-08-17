from django.shortcuts import render

from imports.forms import UploadForm
from imports.services.import_preview import analyze_import


def upload_preview(request):
    """Accept an HRIS CSV upload and render the import preview for it."""
    context = {"form": UploadForm(), "preview": None}
    if request.method != "POST":
        return render(request, "imports/preview.html", context)

    form = UploadForm(request.POST, request.FILES)
    context["form"] = form
    if not form.is_valid():
        return render(request, "imports/preview.html", context)

    upload = form.cleaned_data["file"]
    context["preview"] = analyze_import(upload.read())
    context["filename"] = upload.name
    return render(request, "imports/preview.html", context)
