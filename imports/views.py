import logging

from django.shortcuts import render

from imports.domain.codes import MalformedUpload
from imports.forms import UploadForm
from imports.services.import_preview import analyze_import

logger = logging.getLogger(__name__)

TEMPLATE = "imports/preview.html"


def upload_preview(request):
    """Accept an HRIS CSV upload and render the import preview for it."""
    context = {"form": UploadForm(), "preview": None, "upload_error": None}
    if request.method != "POST":
        return render(request, TEMPLATE, context)

    form = UploadForm(request.POST, request.FILES)
    context["form"] = form
    if not form.is_valid():
        return render(request, TEMPLATE, context)

    upload = form.cleaned_data["file"]
    context["filename"] = upload.name
    try:
        context["preview"] = analyze_import(upload.read())
    except MalformedUpload as exc:
        # The file itself is unusable. Tell the user what to fix; no traceback.
        context["upload_error"] = exc.message
        return render(request, TEMPLATE, context, status=400)
    except Exception:
        logger.exception("import_failed")
        context["upload_error"] = (
            "Something went wrong while analysing the file. Please try again."
        )
        return render(request, TEMPLATE, context, status=500)
    return render(request, TEMPLATE, context)
