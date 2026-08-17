"""
CSV parsing and normalization.

Turns uploaded bytes into NormalizedRow objects. Nothing here knows about
identity or manager rules; it only makes the file's contents uniform.
"""

import csv
import io

from . import codes
from .codes import MalformedUpload
from .types import NormalizedRow

REQUIRED_HEADERS = (
    "employee_id",
    "employee_name",
    "email",
    "manager_id",
    "manager_email",
    "department",
)


def parse_csv(data: bytes) -> tuple[NormalizedRow, ...]:
    # utf-8-sig accepts files with or without a byte-order mark and strips it,
    # so the first header never comes back as "﻿employee_id".
    text = data.decode("utf-8-sig")
    # restval="" makes a short row read as blank cells instead of None, so a
    # missing trailing manager_email means "no manager email", not a crash.
    reader = csv.DictReader(io.StringIO(text, newline=""), restval="")

    header = reader.fieldnames or []
    reader.fieldnames = [name.strip().lower() for name in header]
    missing = [name for name in REQUIRED_HEADERS if name not in reader.fieldnames]
    if missing:
        raise MalformedUpload(
            codes.MISSING_HEADERS,
            missing=", ".join(missing),
            expected=", ".join(REQUIRED_HEADERS),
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
        employee_id=_clean(record.get("employee_id")),
        employee_name=_clean(record.get("employee_name")),
        email=_clean(record.get("email")).lower(),
        manager_id=_clean(record.get("manager_id")),
        manager_email=_clean(record.get("manager_email")).lower(),
        department=_clean(record.get("department")),
    )


def _clean(value) -> str:
    # A missing or whitespace-only cell is treated as blank everywhere.
    if value is None:
        return ""
    return value.strip()
