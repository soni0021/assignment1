"""
Manager resolution and reporting hierarchy.

Lookups are built only from employees that passed identity validation, so a
row that was rejected for a duplicate ID or email can never be resolved as
somebody's manager.
"""

from collections import Counter

from .types import Employee, NormalizedRow, ReportingRelationship, ValidationIssue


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


def build_reporting_relationships(
    rows_by_source_row: dict[int, NormalizedRow],
    employees: list[Employee],
    by_id: dict[str, Employee],
    by_email: dict[str, Employee],
) -> tuple[list[ReportingRelationship], list[Employee], list[ValidationIssue]]:
    """
    Resolve every accepted employee's manager.

    Employees with a manager error are neither roots nor part of an edge, but
    they stay accepted; the caller keeps them in the employee list.
    """
    relationships = []
    roots = []
    issues = []
    for employee in employees:
        row = rows_by_source_row[employee.source_row]
        manager, issue = resolve_manager(row, employee, by_id, by_email)
        if issue is not None:
            issues.append(issue)
        elif manager is None:
            roots.append(employee)
        else:
            relationships.append(
                ReportingRelationship(
                    employee_id=employee.employee_id, manager_id=manager.employee_id
                )
            )
    return relationships, roots, issues


def count_direct_reports(relationships: list[ReportingRelationship]) -> Counter:
    """Direct-report counts come from valid edges only."""
    return Counter(relationship.manager_id for relationship in relationships)


_VISITING = 1
_DONE = 2


def find_cycle_members(manager_of: dict[str, str]) -> frozenset[str]:
    """
    Return the employees that sit on a reporting cycle.

    Every employee has at most one manager, so the edge map is a functional
    graph and each walk from an unvisited node follows a single path. State is
    tracked per node (absent = unvisited, VISITING = on the current path,
    DONE = fully classified). If a walk reaches a node that is VISITING, the
    path closed on itself and only the slice from that node's first
    appearance onward is cyclic; anything before it merely reports into the
    cycle. Reaching a DONE node or the end of the chain adds nothing.

    Iterative rather than recursive so a very long chain cannot hit the
    interpreter's recursion limit. Each node is entered and walked once, so
    the whole pass is O(n) time and O(n) space.
    """
    state: dict[str, int] = {}
    cyclic: set[str] = set()

    for start in manager_of:
        if start in state:
            continue
        path: list[str] = []
        position_in_path: dict[str, int] = {}
        node: str | None = start
        while node is not None and node not in state:
            state[node] = _VISITING
            position_in_path[node] = len(path)
            path.append(node)
            node = manager_of.get(node)
        if node is not None and state[node] == _VISITING:
            cyclic.update(path[position_in_path[node]:])
        for visited in path:
            state[visited] = _DONE

    return frozenset(cyclic)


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
