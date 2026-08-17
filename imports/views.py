import logging
import time
import uuid

from django.shortcuts import render

from imports.domain.codes import MalformedUpload
from imports.forms import UploadForm
from imports.repositories.import_run_repository import save_import_run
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
    # One id per upload so every log line for this analysis can be grouped.
    # The filename is deliberately not logged; it may contain a client name.
    request_id = uuid.uuid4().hex
    logger.info("import_started request_id=%s size_bytes=%d", request_id, upload.size)

    started = time.perf_counter()
    try:
        preview = analyze_import(upload.read(), request_id=request_id)
    except MalformedUpload as exc:
        # The file itself is unusable. Tell the user what to fix; no traceback.
        logger.warning("malformed_upload request_id=%s code=%s", request_id, exc.code)
        context["upload_error"] = exc.message
        return render(request, TEMPLATE, context, status=400)
    except Exception:
        logger.exception("import_failed request_id=%s", request_id)
        context["upload_error"] = (
            "Something went wrong while analysing the file. Please try again."
        )
        return render(request, TEMPLATE, context, status=500)

    # Analysis is complete before anything touches the database, and a
    # failed save only logs; the preview below renders either way.
    save_import_run(
        preview,
        request_id=request_id,
        filename=upload.name,
        file_size_bytes=upload.size,
        duration_ms=int((time.perf_counter() - started) * 1000),
    )
    context["preview"] = preview
    return render(request, TEMPLATE, context)
