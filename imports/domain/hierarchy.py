"""
Manager resolution and reporting hierarchy.

Lookups are built only from employees that passed identity validation, so a
row that was rejected for a duplicate ID or email can never be resolved as
somebody's manager.
"""

from .types import Employee, NormalizedRow, ValidationIssue


def build_employee_indexes(
    employees: list[Employee],
) -> tuple[dict[str, Employee], dict[str, Employee]]:
    by_id = {employee.employee_id: employee for employee in employees}
    by_email = {employee.email: employee for employee in employees}
    return by_id, by_email


def resolve_manager(
    row: NormalizedRow,
    employee: Employee,
    by_id: dict[str, Employee],
    by_email: dict[str, Employee],
) -> tuple[Employee | None, ValidationIssue | None]:
    """
    Apply the manager rules to one accepted employee.

    Returns (None, None) for a root, (manager, None) for a valid reporting
    relationship, and (None, issue) when the manager reference is unusable.
    """
    if not row.manager_id and not row.manager_email:
        return None, None

    by_id_match = by_id.get(row.manager_id) if row.manager_id else None
    by_email_match = by_email.get(row.manager_email) if row.manager_email else None

    if row.manager_id and row.manager_email:
        if by_id_match is None and by_email_match is None:
            return None, _issue(
                row,
                "manager_not_found",
                f"manager_id '{row.manager_id}' and manager_email '{row.manager_email}' "
                "do not match any accepted employee.",
            )
        if by_id_match is None:
            return None, _not_found(row, "manager_id", row.manager_id)
        if by_email_match is None:
            return None, _not_found(row, "manager_email", row.manager_email)
        if by_id_match.employee_id != by_email_match.employee_id:
            return None, _issue(
                row,
                "manager_reference_conflict",
                f"manager_id '{row.manager_id}' refers to {by_id_match.employee_id} but "
                f"manager_email '{row.manager_email}' refers to {by_email_match.employee_id}.",
            )
        manager = by_id_match
    elif row.manager_id:
        if by_id_match is None:
            return None, _not_found(row, "manager_id", row.manager_id)
        manager = by_id_match
    else:
        if by_email_match is None:
            return None, _not_found(row, "manager_email", row.manager_email)
        manager = by_email_match

    if manager.employee_id == employee.employee_id:
        return None, _issue(row, "self_manager", "Employee lists themselves as their manager.")
    return manager, None


def _not_found(row: NormalizedRow, field: str, value: str) -> ValidationIssue:
    return _issue(
        row,
        "manager_not_found",
        f"{field} '{value}' does not match any accepted employee.",
    )


def _issue(row: NormalizedRow, code: str, message: str) -> ValidationIssue:
    return ValidationIssue(
        source_row=row.source_row, employee_id=row.employee_id, code=code, message=message
    )
