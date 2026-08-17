"""
CSV parsing and normalization.

Turns uploaded bytes into NormalizedRow objects. Nothing here knows about
identity or manager rules; it only makes the file's contents uniform.
"""

import csv
import io

from .types import NormalizedRow

REQUIRED_HEADERS = (
    "employee_id",
    "employee_name",
    "email",
    "manager_id",
    "manager_email",
    "department",
)


class MalformedUpload(Exception):
    """The file cannot be analysed at all (as opposed to a bad row)."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def parse_csv(data: bytes) -> tuple[NormalizedRow, ...]:
    # utf-8-sig accepts files with or without a byte-order mark and strips it,
    # so the first header never comes back as "﻿employee_id".
    text = data.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text, newline=""))

    header = reader.fieldnames or []
    reader.fieldnames = [name.strip().lower() for name in header]
    missing = [name for name in REQUIRED_HEADERS if name not in reader.fieldnames]
    if missing:
        raise MalformedUpload(
            "missing_headers",
            "Missing required column(s): "
            + ", ".join(missing)
            + ". Expected: "
            + ", ".join(REQUIRED_HEADERS)
            + ".",
        )

    rows = []
    for record in reader:
        # line_num is the physical line just consumed, with the header on
        # line 1, which is what a person sees in a text editor or spreadsheet.
        rows.append(normalize_row(record, reader.line_num))
    return tuple(rows)


def normalize_row(record: dict, source_row: int) -> NormalizedRow:
    return NormalizedRow(
        source_row=source_row,
        employee_id=record["employee_id"].strip(),
        employee_name=record["employee_name"].strip(),
        email=record["email"].strip().lower(),
        manager_id=record["manager_id"].strip(),
        manager_email=record["manager_email"].strip().lower(),
        department=record["department"].strip(),
    )
