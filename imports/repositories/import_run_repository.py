"""
Persistence for ImportRun metadata.

Called only after analysis has fully succeeded. Persistence is an audit
convenience, so a database problem is logged and swallowed; it must never
change what the user sees.
"""

import logging

from django.conf import settings

from imports.domain.types import ImportPreview
from imports.models import ImportRun

logger = logging.getLogger(__name__)


def save_import_run(
    preview: ImportPreview,
    *,
    request_id: str,
    filename: str,
    file_size_bytes: int,
    duration_ms: int,
) -> ImportRun | None:
    if not settings.PERSIST_IMPORT_RUNS:
        return None
    try:
        run = ImportRun.objects.create(
            request_id=request_id,
            filename=filename[:255],
            file_size_bytes=file_size_bytes,
            source_row_count=preview.source_row_count,
            accepted_count=len(preview.employees),
            error_count=preview.error_count,
            root_count=len(preview.roots),
            manager_count=len(preview.managers),
            cycle_member_count=len(preview.cycle_members),
            duration_ms=duration_ms,
        )
    except Exception as exc:  # noqa: BLE001 - any DB failure is non-fatal here by design
        logger.exception(
            "persistence_failed request_id=%s error_type=%s", request_id, type(exc).__name__
        )
        return None
    logger.info("import_run_persisted request_id=%s import_run_id=%s", request_id, run.id)
    return run
