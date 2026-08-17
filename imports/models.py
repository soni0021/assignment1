import uuid

from django.db import models


class ImportRun(models.Model):
    """
    Metadata about one completed analysis.

    Deliberately holds counts and timings only. Employee rows, names and
    emails are never written; the preview is not an import.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request_id = models.CharField(max_length=32, db_index=True)
    filename = models.CharField(max_length=255)
    file_size_bytes = models.PositiveBigIntegerField()
    source_row_count = models.PositiveIntegerField()
    accepted_count = models.PositiveIntegerField()
    error_count = models.PositiveIntegerField()
    root_count = models.PositiveIntegerField()
    manager_count = models.PositiveIntegerField()
    cycle_member_count = models.PositiveIntegerField()
    duration_ms = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"ImportRun {self.id} ({self.source_row_count} rows)"
