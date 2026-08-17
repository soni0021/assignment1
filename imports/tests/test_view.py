from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings

FIXTURES = Path(__file__).parent / "fixtures"
HEADER = "employee_id,employee_name,email,manager_id,manager_email,department\n"


def _upload(name: str, payload: bytes) -> SimpleUploadedFile:
    return SimpleUploadedFile(name, payload, content_type="text/csv")


class UploadPreviewViewTests(SimpleTestCase):
    # SimpleTestCase forbids database access, which doubles as a check that
    # the upload-to-preview path never touches the DB.

    def test_get_shows_the_upload_form(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'enctype="multipart/form-data"')
        self.assertContains(response, 'name="file"')

    def test_sample_file_renders_every_section_with_expected_numbers(self):
        response = self.client.post(
            "/", {"file": _upload("sample_hris.csv", (FIXTURES / "sample_hris.csv").read_bytes())}
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<strong>25</strong> source rows", html=False)
        self.assertContains(response, "<strong>25</strong> employees accepted")
        self.assertContains(response, "<strong>2</strong> validation errors")
        self.assertContains(response, "<strong>1</strong> roots")
        self.assertContains(response, "<strong>13</strong> managers")
        self.assertContains(response, "<strong>3</strong> in a reporting cycle")
        for heading in (
            "Validation errors",
            "Root employees (no manager)",
            "Managers and direct reports",
            "Employees in a reporting cycle",
            "Accepted employees",
        ):
            self.assertContains(response, heading)
        self.assertContains(response, "<td>10</td>")
        self.assertContains(response, "<td>21</td>")
        self.assertContains(response, "manager_not_found")
        self.assertContains(response, "manager_reference_conflict")
        self.assertContains(response, "DIV-1701")
        self.assertContains(response, "Alvarez, Renée")

    def test_missing_file_shows_a_form_error(self):
        response = self.client.post("/", {})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This field is required.")

    def test_empty_file_shows_a_form_error(self):
        response = self.client.post("/", {"file": _upload("empty.csv", b"")})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "The submitted file is empty.")

    def test_non_utf8_file_gets_a_clear_400(self):
        response = self.client.post("/", {"file": _upload("latin1.csv", "é".encode("latin-1"))})

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "not valid UTF-8", status_code=400)
        self.assertNotContains(response, "Traceback", status_code=400)

    def test_missing_headers_get_a_clear_400(self):
        response = self.client.post("/", {"file": _upload("bad.csv", b"a,b\n1,2\n")})

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Missing required column(s)", status_code=400)

    @override_settings(MAX_UPLOAD_BYTES=1024)
    def test_oversized_file_is_rejected_by_the_form(self):
        response = self.client.post("/", {"file": _upload("big.csv", b"x" * 2048)})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "larger than the")

    def test_header_only_file_renders_an_empty_preview(self):
        response = self.client.post("/", {"file": _upload("only_header.csv", HEADER.encode())})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<strong>0</strong> source rows")
        self.assertContains(response, "No employees were accepted.")
