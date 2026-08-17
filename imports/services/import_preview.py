"""
Orchestrates the analysis passes into one ImportPreview.

This module knows the order of the passes and nothing else. It has no Django
imports so the whole pipeline can be exercised from a plain test.
"""

import logging
import time
import uuid

from imports.domain.hierarchy import (
    build_employee_indexes,
    build_reporting_relationships,
    count_direct_reports,
    find_cycle_members,
)
from imports.domain.parser import parse_csv
from imports.domain.types import ImportPreview, ManagerSummary
from imports.domain.validation import find_identity_errors, partition_rows

logger = logging.getLogger(__name__)


def analyze_import(data: bytes, request_id: str | None = None) -> ImportPreview:
    """
    Run the full analysis on uploaded bytes.

    request_id ties the log lines for one upload together; the view passes
    the one it generated, tests can leave it out. Log lines carry counts and
    timings only, never names, emails or row contents.
    """
    request_id = request_id or uuid.uuid4().hex
    started = time.perf_counter()

    rows = parse_csv(data)
    logger.info(
        "csv_parsed request_id=%s source_rows=%d duration_ms=%d",
        request_id, len(rows), _elapsed_ms(started),
    )

    identity_issues = find_identity_errors(rows)
    employees, rejected_rows = partition_rows(rows, identity_issues)
    logger.info(
        "identity_validation_complete request_id=%s accepted=%d rejected=%d",
        request_id, len(employees), len(rejected_rows),
    )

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
    logger.info(
        "hierarchy_analysis_complete request_id=%s roots=%d edges=%d managers=%d "
        "cycle_members=%d manager_errors=%d",
        request_id, len(roots), len(relationships), len(managers),
        len(cycle_members), len(manager_issues),
    )

    # Identity and manager issues are found in separate passes; the errors
    # table should still read top to bottom in file order.
    issues = sorted(
        (*identity_issues, *manager_issues),
        key=lambda issue: (issue.source_row, issue.code),
    )

    preview = ImportPreview(
        source_row_count=len(rows),
        employees=tuple(employees),
        issues=tuple(issues),
        relationships=tuple(relationships),
        roots=tuple(roots),
        managers=tuple(managers),
        cycle_members=tuple(cycle_members),
    )
    logger.info(
        "import_analysis_complete request_id=%s duration_ms=%d",
        request_id, _elapsed_ms(started),
    )
    return preview


def _elapsed_ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)
