from django.test import SimpleTestCase

from imports.domain.parser import parse_csv
from imports.domain.validation import find_identity_errors, partition_rows

HEADER = "employee_id,employee_name,email,manager_id,manager_email,department\n"


def _analyse(body: str):
    rows = parse_csv((HEADER + body).encode("utf-8"))
    issues = find_identity_errors(rows)
    accepted, rejected = partition_rows(rows, issues)
    return issues, accepted, rejected


class IdentityValidationTests(SimpleTestCase):
    def test_duplicate_id_rejects_every_row_sharing_it(self):
        issues, accepted, rejected = _analyse(
            "DIV-1,A,a@x.com,,,Ops\n"
            "DIV-1,B,b@x.com,,,Ops\n"
            "DIV-2,C,c@x.com,,,Ops\n"
        )

        self.assertEqual([(i.source_row, i.code) for i in issues],
                         [(2, "duplicate_employee_id"), (3, "duplicate_employee_id")])
        self.assertEqual([e.employee_id for e in accepted], ["DIV-2"])
        self.assertEqual(rejected, {2, 3})

    def test_duplicate_email_is_case_insensitive_and_rejects_all(self):
        issues, accepted, _ = _analyse(
            "DIV-1,A,Same@X.com,,,Ops\n"
            "DIV-2,B,same@x.com,,,Ops\n"
            "DIV-3,C,SAME@x.com,,,Ops\n"
        )

        self.assertEqual({i.code for i in issues}, {"duplicate_email"})
        self.assertEqual(len(issues), 3)
        self.assertEqual(accepted, [])

    def test_missing_id_and_email_each_produce_an_issue(self):
        issues, accepted, _ = _analyse(" ,A,,,,Ops\n")

        self.assertEqual([i.code for i in issues], ["missing_employee_id", "missing_email"])
        self.assertEqual(issues[0].source_row, 2)
        self.assertEqual(accepted, [])

    def test_blank_values_are_not_treated_as_duplicates_of_each_other(self):
        issues, _, _ = _analyse(
            ",A,a@x.com,,,Ops\n"
            ",B,b@x.com,,,Ops\n"
        )

        self.assertEqual([i.code for i in issues], ["missing_employee_id", "missing_employee_id"])

    def test_row_with_duplicate_id_and_email_is_rejected_once(self):
        issues, accepted, rejected = _analyse(
            "DIV-1,A,a@x.com,,,Ops\n"
            "DIV-1,B,a@x.com,,,Ops\n"
        )

        self.assertEqual(len(issues), 4)
        self.assertEqual(rejected, {2, 3})
        self.assertEqual(accepted, [])

    def test_clean_rows_are_accepted_with_their_source_row(self):
        issues, accepted, _ = _analyse("DIV-1,A,a@x.com,,,Ops\nDIV-2,B,b@x.com,DIV-1,,Ops\n")

        self.assertEqual(issues, ())
        self.assertEqual([(e.employee_id, e.source_row) for e in accepted],
                         [("DIV-1", 2), ("DIV-2", 3)])
