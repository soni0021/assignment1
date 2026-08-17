"""
Immutable value objects passed between the analysis passes.

Everything here is plain Python so the parsing and hierarchy logic can be
tested without Django.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class NormalizedRow:
    """One CSV record after trimming and email lowercasing."""

    source_row: int
    employee_id: str
    employee_name: str
    email: str
    manager_id: str
    manager_email: str
    department: str


@dataclass(frozen=True, slots=True)
class Employee:
    """A row that passed identity validation."""

    employee_id: str
    employee_name: str
    email: str
    department: str
    source_row: int


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """A row-level problem, addressed by source row number and stable code."""

    source_row: int
    employee_id: str
    code: str
    message: str


@dataclass(frozen=True, slots=True)
class ReportingRelationship:
    employee_id: str
    manager_id: str


@dataclass(frozen=True, slots=True)
class ManagerSummary:
    employee: Employee
    direct_report_count: int


@dataclass(frozen=True, slots=True)
class ImportPreview:
    """Everything the preview page needs, computed before any persistence."""

    source_row_count: int
    employees: tuple[Employee, ...]
    issues: tuple[ValidationIssue, ...]
    relationships: tuple[ReportingRelationship, ...]
    roots: tuple[Employee, ...]
    managers: tuple[ManagerSummary, ...]
    cycle_members: tuple[Employee, ...]

    @property
    def error_count(self) -> int:
        return len(self.issues)
