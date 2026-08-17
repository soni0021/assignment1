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


class MalformedFileTests(SimpleTestCase):
    def test_empty_and_whitespace_only_files(self):
        for data in (b"", b"   \n\n"):
            with self.assertRaises(MalformedUpload) as ctx:
                parse_csv(data)
            self.assertEqual(ctx.exception.code, "empty_file")

    def test_non_utf8_bytes(self):
        data = (HEADER + "DIV-1,Ren\u00e9e,r@x.com,,,Ops\n").encode("latin-1")

        with self.assertRaises(MalformedUpload) as ctx:
            parse_csv(data)

        self.assertEqual(ctx.exception.code, "invalid_encoding")
        self.assertIn("UTF-8", ctx.exception.message)

    def test_binary_garbage(self):
        with self.assertRaises(MalformedUpload) as ctx:
            parse_csv(b"\xff\xfe\x00PK\x03\x04")

        self.assertEqual(ctx.exception.code, "invalid_encoding")

    def test_duplicate_header_names(self):
        data = "employee_id,employee_name,email,manager_id,manager_email,department,email\n".encode()

        with self.assertRaises(MalformedUpload) as ctx:
            parse_csv(data)

        self.assertEqual(ctx.exception.code, "duplicate_headers")
        self.assertIn("email", ctx.exception.message)

    def test_header_only_file_is_a_valid_empty_preview(self):
        self.assertEqual(parse_csv(HEADER.encode()), ())

    def test_oversized_field_is_a_parse_error(self):
        data = (HEADER + "DIV-1," + "x" * 200_000 + ",a@x.com,,,Ops\n").encode()

        with self.assertRaises(MalformedUpload) as ctx:
            parse_csv(data)

        self.assertEqual(ctx.exception.code, "csv_parse_error")
