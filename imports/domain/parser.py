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
    """
    Parse uploaded bytes into normalized rows.

    Raises MalformedUpload when the file as a whole cannot be used; problems
    with individual rows are left to the validation passes.
    """
    # utf-8-sig accepts files with or without a byte-order mark and strips it,
    # so the first header never comes back as "﻿employee_id". Decoding the
    # whole payload up front means a bad byte anywhere in the file surfaces
    # here, before any row has been handed on.
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise MalformedUpload(codes.INVALID_ENCODING) from None
    if not text.strip():
        raise MalformedUpload(codes.EMPTY_FILE)

    # restval="" makes a short row read as blank cells instead of None, so a
    # missing trailing manager_email means "no manager email", not a crash.
    reader = csv.DictReader(io.StringIO(text, newline=""), restval="")

    try:
        header = [name.strip().lower() for name in reader.fieldnames or []]
        _check_headers(header)
        reader.fieldnames = header

        rows = []
        for record in reader:
            # line_num is the physical line just consumed, with the header on
            # line 1, which is what a person sees in a text editor or spreadsheet.
            rows.append(normalize_row(record, reader.line_num))
    except csv.Error as exc:
        raise MalformedUpload(codes.CSV_PARSE_ERROR, detail=str(exc)) from None
    return tuple(rows)


def _check_headers(header: list[str]) -> None:
    seen = set()
    duplicates = []
    for name in header:
        if name in seen and name not in duplicates:
            duplicates.append(name)
        seen.add(name)
    if duplicates:
        raise MalformedUpload(codes.DUPLICATE_HEADERS, duplicates=", ".join(duplicates))

    missing = [name for name in REQUIRED_HEADERS if name not in seen]
    if missing:
        raise MalformedUpload(
            codes.MISSING_HEADERS,
            missing=", ".join(missing),
            expected=", ".join(REQUIRED_HEADERS),
        )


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
