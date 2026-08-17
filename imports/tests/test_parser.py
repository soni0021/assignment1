from django.test import SimpleTestCase

from imports.domain.codes import MalformedUpload
from imports.domain.parser import parse_csv

HEADER = "employee_id,employee_name,email,manager_id,manager_email,department\n"


class ParseCsvTests(SimpleTestCase):
    def test_bom_quoted_comma_and_whitespace_are_normalized(self):
        data = (
            "﻿" + HEADER
            + ' DIV-1 ,"Alvarez, Renée", Renee.Alvarez@Example.com ,DIV-2,DEMO.LEAD@Example.com,Ops\n'
        ).encode("utf-8")

        rows = parse_csv(data)

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row.employee_id, "DIV-1")
        self.assertEqual(row.employee_name, "Alvarez, Renée")
        self.assertEqual(row.email, "renee.alvarez@example.com")
        self.assertEqual(row.manager_id, "DIV-2")
        self.assertEqual(row.manager_email, "demo.lead@example.com")
        self.assertEqual(row.department, "Ops")

    def test_headers_may_appear_in_any_order(self):
        data = (
            "department,Manager_Email,employee_name,MANAGER_ID,email,employee_id\n"
            "Ops,,Sam,DIV-9,sam@example.com,DIV-1\n"
        ).encode("utf-8")

        row = parse_csv(data)[0]

        self.assertEqual(row.employee_id, "DIV-1")
        self.assertEqual(row.manager_id, "DIV-9")
        self.assertEqual(row.email, "sam@example.com")

    def test_source_row_counts_header_as_line_one(self):
        data = (HEADER + "DIV-1,A,a@x.com,,,Ops\nDIV-2,B,b@x.com,,,Ops\n").encode("utf-8")

        rows = parse_csv(data)

        self.assertEqual([r.source_row for r in rows], [2, 3])

    def test_employee_ids_keep_their_case(self):
        data = (HEADER + "div-1,A,a@x.com,DIV-2,,Ops\n").encode("utf-8")

        row = parse_csv(data)[0]

        self.assertEqual(row.employee_id, "div-1")
        self.assertEqual(row.manager_id, "DIV-2")

    def test_missing_header_is_a_malformed_upload(self):
        data = "employee_id,employee_name,email\nDIV-1,A,a@x.com\n".encode("utf-8")

        with self.assertRaises(MalformedUpload) as ctx:
            parse_csv(data)

        self.assertEqual(ctx.exception.code, "missing_headers")
        self.assertIn("manager_id", ctx.exception.message)

    def test_short_row_treats_missing_cells_as_blank(self):
        data = (HEADER + "DIV-1,A,a@x.com\n").encode("utf-8")

        row = parse_csv(data)[0]

        self.assertEqual(row.manager_id, "")
        self.assertEqual(row.manager_email, "")
        self.assertEqual(row.department, "")

    def test_extra_columns_are_ignored(self):
        data = (
            "employee_id,employee_name,email,manager_id,manager_email,department,notes\n"
            "DIV-1,A,a@x.com,,,Ops,hello\n"
        ).encode("utf-8")

        row = parse_csv(data)[0]

        self.assertEqual(row.department, "Ops")
