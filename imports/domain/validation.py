"""
Identity rules: employee_id and email are required and must be unique.

Duplicates are counted across the whole file first, because every row that
shares a duplicated value is invalid, not just the second occurrence.
"""

from collections import Counter

from .types import Employee, NormalizedRow, ValidationIssue


def find_identity_errors(rows: tuple[NormalizedRow, ...]) -> tuple[ValidationIssue, ...]:
    id_counts = Counter(row.employee_id for row in rows if row.employee_id)
    email_counts = Counter(row.email for row in rows if row.email)

    issues = []
    for row in rows:
        if not row.employee_id:
            issues.append(_issue(row, "missing_employee_id", "employee_id is required."))
        elif id_counts[row.employee_id] > 1:
            issues.append(
                _issue(
                    row,
                    "duplicate_employee_id",
                    f"employee_id '{row.employee_id}' appears {id_counts[row.employee_id]} times; "
                    "all of those rows are rejected.",
                )
            )

        if not row.email:
            issues.append(_issue(row, "missing_email", "email is required."))
        elif email_counts[row.email] > 1:
            issues.append(
                _issue(
                    row,
                    "duplicate_email",
                    f"email '{row.email}' appears {email_counts[row.email]} times; "
                    "all of those rows are rejected.",
                )
            )
    return tuple(issues)


def partition_rows(
    rows: tuple[NormalizedRow, ...], issues: tuple[ValidationIssue, ...]
) -> tuple[list[Employee], set[int]]:
    """Split rows into accepted employees and the set of rejected source rows."""
    rejected = {issue.source_row for issue in issues}
    accepted = [
        Employee(
            employee_id=row.employee_id,
            employee_name=row.employee_name,
            email=row.email,
            department=row.department,
            source_row=row.source_row,
        )
        for row in rows
        if row.source_row not in rejected
    ]
    return accepted, rejected


def _issue(row: NormalizedRow, code: str, message: str) -> ValidationIssue:
    return ValidationIssue(
        source_row=row.source_row, employee_id=row.employee_id, code=code, message=message
    )
