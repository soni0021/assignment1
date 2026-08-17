from pathlib import Path

from django.test import SimpleTestCase

from imports.services.import_preview import analyze_import

FIXTURES = Path(__file__).parent / "fixtures"


class SampleFileTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.preview = analyze_import((FIXTURES / "sample_hris.csv").read_bytes())

    def test_counts(self):
        self.assertEqual(self.preview.source_row_count, 25)
        self.assertEqual(len(self.preview.employees), 25)
        self.assertEqual(self.preview.error_count, 2)
        self.assertEqual(len(self.preview.relationships), 22)

    def test_errors_carry_source_rows_and_codes(self):
        self.assertEqual(
            [(i.source_row, i.employee_id, i.code) for i in self.preview.issues],
            [
                (10, "DIV-1600", "manager_not_found"),
                (21, "DIV-1601", "manager_reference_conflict"),
            ],
        )

    def test_single_root(self):
        self.assertEqual([r.employee_id for r in self.preview.roots], ["DIV-1001"])

    def test_managers_and_direct_report_counts(self):
        counts = {m.employee.employee_id: m.direct_report_count for m in self.preview.managers}

        self.assertEqual(len(counts), 13)
        self.assertEqual(counts["DIV-1001"], 4)
        self.assertEqual(counts["DIV-1110"], 3)
        self.assertEqual(counts["DIV-1400"], 3)
        self.assertEqual(self.preview.managers[0].employee.employee_id, "DIV-1001")

    def test_cycle_members(self):
        self.assertEqual(
            [e.employee_id for e in self.preview.cycle_members],
            ["DIV-1701", "DIV-1702", "DIV-1703"],
        )

    def test_manager_error_employees_are_accepted_but_not_roots_or_edges(self):
        accepted_ids = {e.employee_id for e in self.preview.employees}
        edge_ids = {r.employee_id for r in self.preview.relationships}
        root_ids = {r.employee_id for r in self.preview.roots}

        for employee_id in ("DIV-1600", "DIV-1601"):
            self.assertIn(employee_id, accepted_ids)
            self.assertNotIn(employee_id, edge_ids)
            self.assertNotIn(employee_id, root_ids)


class IssueOrderingTests(SimpleTestCase):
    def test_identity_and_manager_errors_are_listed_in_row_order(self):
        data = (
            "employee_id,employee_name,email,manager_id,manager_email,department\n"
            "DIV-1,A,a@x.com,,,Ops\n"
            "DIV-1,B,b@x.com,,,Ops\n"
            "DIV-3,C,c@x.com,DIV-9,,Ops\n"
            "DIV-4,D,d@x.com,,,Ops\n"
            "DIV-4,E,e@x.com,,,Ops\n"
        ).encode("utf-8")

        preview = analyze_import(data)

        self.assertEqual([i.source_row for i in preview.issues], [2, 3, 4, 5, 6])
