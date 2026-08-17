from pathlib import Path
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from imports.models import ImportRun

FIXTURES = Path(__file__).parent / "fixtures"


def _sample_upload() -> SimpleUploadedFile:
    return SimpleUploadedFile(
        "sample_hris.csv", (FIXTURES / "sample_hris.csv").read_bytes(), content_type="text/csv"
    )


class ImportRunPersistenceTests(TestCase):
    @override_settings(PERSIST_IMPORT_RUNS=True)
    def test_successful_analysis_records_metadata_only(self):
        response = self.client.post("/", {"file": _sample_upload()})

        self.assertEqual(response.status_code, 200)
        run = ImportRun.objects.get()
        self.assertEqual(run.filename, "sample_hris.csv")
        self.assertEqual(run.source_row_count, 25)
        self.assertEqual(run.accepted_count, 25)
        self.assertEqual(run.error_count, 2)
        self.assertEqual(run.root_count, 1)
        self.assertEqual(run.manager_count, 13)
        self.assertEqual(run.cycle_member_count, 3)
        self.assertEqual(len(run.request_id), 32)

    @override_settings(PERSIST_IMPORT_RUNS=True)
    def test_malformed_upload_is_not_recorded(self):
        self.client.post("/", {"file": SimpleUploadedFile("bad.csv", b"a,b\n1,2\n")})

        self.assertEqual(ImportRun.objects.count(), 0)

    def test_persistence_is_off_by_default(self):
        self.client.post("/", {"file": _sample_upload()})

        self.assertEqual(ImportRun.objects.count(), 0)

    @override_settings(PERSIST_IMPORT_RUNS=True)
    def test_database_failure_does_not_break_the_preview(self):
        with mock.patch(
            "imports.repositories.import_run_repository.ImportRun.objects.create",
            side_effect=RuntimeError("db down"),
        ), self.assertLogs("imports.repositories", level="ERROR") as logs:
            response = self.client.post("/", {"file": _sample_upload()})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<strong>25</strong> source rows")
        self.assertTrue(any("persistence_failed" in line for line in logs.output))
