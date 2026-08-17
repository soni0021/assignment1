"""
Stable error codes and the user-facing message for each.

Code is what tests and logs refer to; the message is what the page shows.
Keeping them together means a wording change never touches business logic.
"""

# File-level: the upload cannot be analysed at all.
EMPTY_FILE = "empty_file"
INVALID_ENCODING = "invalid_encoding"
MISSING_HEADERS = "missing_headers"
DUPLICATE_HEADERS = "duplicate_headers"
CSV_PARSE_ERROR = "csv_parse_error"

# Row-level: identity rules.
MISSING_EMPLOYEE_ID = "missing_employee_id"
MISSING_EMAIL = "missing_email"
DUPLICATE_EMPLOYEE_ID = "duplicate_employee_id"
DUPLICATE_EMAIL = "duplicate_email"

# Row-level: manager rules.
MANAGER_NOT_FOUND = "manager_not_found"
MANAGER_REFERENCE_CONFLICT = "manager_reference_conflict"
SELF_MANAGER = "self_manager"

MESSAGES = {
    EMPTY_FILE: "The file is empty.",
    INVALID_ENCODING: "The file is not valid UTF-8 text. Save it as UTF-8 CSV and try again.",
    MISSING_HEADERS: "Missing required column(s): {missing}. Expected: {expected}.",
    DUPLICATE_HEADERS: "Duplicate column name(s): {duplicates}.",
    CSV_PARSE_ERROR: "The file could not be parsed as CSV: {detail}",
    MISSING_EMPLOYEE_ID: "employee_id is required.",
    MISSING_EMAIL: "email is required.",
    DUPLICATE_EMPLOYEE_ID: (
        "employee_id '{value}' appears {count} times; all of those rows are rejected."
    ),
    DUPLICATE_EMAIL: "email '{value}' appears {count} times; all of those rows are rejected.",
    MANAGER_NOT_FOUND: "{reference} does not match any accepted employee.",
    MANAGER_REFERENCE_CONFLICT: (
        "manager_id '{manager_id}' refers to {by_id} but "
        "manager_email '{manager_email}' refers to {by_email}."
    ),
    SELF_MANAGER: "Employee lists themselves as their manager.",
}


def message(code: str, **values) -> str:
    return MESSAGES[code].format(**values)


class MalformedUpload(Exception):
    """The whole file is unusable, as opposed to a problem with one row."""

    def __init__(self, code: str, **values):
        self.code = code
        self.message = message(code, **values)
        super().__init__(self.message)
