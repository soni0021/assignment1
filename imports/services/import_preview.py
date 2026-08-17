"""
Orchestrates the analysis passes into one ImportPreview.

This module knows the order of the passes and nothing else. It has no Django
imports so the whole pipeline can be exercised from a plain test.
"""

from imports.domain.hierarchy import (
    build_employee_indexes,
    build_reporting_relationships,
    count_direct_reports,
    find_cycle_members,
)
from imports.domain.parser import parse_csv
from imports.domain.types import ImportPreview, ManagerSummary
from imports.domain.validation import find_identity_errors, partition_rows


def analyze_import(data: bytes) -> ImportPreview:
    rows = parse_csv(data)

    identity_issues = find_identity_errors(rows)
    employees, _ = partition_rows(rows, identity_issues)

    # Lookups are built after identity validation on purpose: a rejected row
    # must never be resolvable as somebody's manager.
    by_id, by_email = build_employee_indexes(employees)
    relationships, roots, manager_issues = build_reporting_relationships(
        {row.source_row: row for row in rows}, employees, by_id, by_email
    )

    report_counts = count_direct_reports(relationships)
    managers = sorted(
        (
            ManagerSummary(employee=by_id[manager_id], direct_report_count=count)
            for manager_id, count in report_counts.items()
        ),
        key=lambda summary: (-summary.direct_report_count, summary.employee.employee_id),
    )

    cyclic_ids = find_cycle_members(
        {relationship.employee_id: relationship.manager_id for relationship in relationships}
    )
    cycle_members = sorted(
        (by_id[employee_id] for employee_id in cyclic_ids),
        key=lambda employee: employee.employee_id,
    )

    # Identity and manager issues are found in separate passes; the errors
    # table should still read top to bottom in file order.
    issues = sorted(
        (*identity_issues, *manager_issues),
        key=lambda issue: (issue.source_row, issue.code),
    )

    return ImportPreview(
        source_row_count=len(rows),
        employees=tuple(employees),
        issues=tuple(issues),
        relationships=tuple(relationships),
        roots=tuple(roots),
        managers=tuple(managers),
        cycle_members=tuple(cycle_members),
    )
