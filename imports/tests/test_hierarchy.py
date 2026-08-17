from django.test import SimpleTestCase

from imports.domain.hierarchy import (
    build_employee_indexes,
    build_reporting_relationships,
    count_direct_reports,
    find_cycle_members,
)
from imports.domain.parser import parse_csv
from imports.domain.validation import find_identity_errors, partition_rows

HEADER = "employee_id,employee_name,email,manager_id,manager_email,department\n"


def _hierarchy(body: str):
    rows = parse_csv((HEADER + body).encode("utf-8"))
    accepted, _ = partition_rows(rows, find_identity_errors(rows))
    by_id, by_email = build_employee_indexes(accepted)
    relationships, roots, issues = build_reporting_relationships(
        {row.source_row: row for row in rows}, accepted, by_id, by_email
    )
    return accepted, relationships, roots, issues


class ManagerResolutionTests(SimpleTestCase):
    def test_conflicting_references_are_an_error_but_employee_stays_accepted(self):
        accepted, relationships, roots, issues = _hierarchy(
            "DIV-1,Boss,boss@x.com,,,Ops\n"
            "DIV-2,Lead,lead@x.com,,,Ops\n"
            "DIV-3,Dev,dev@x.com,DIV-1,lead@x.com,Ops\n"
        )

        self.assertEqual([(i.source_row, i.code) for i in issues],
                         [(4, "manager_reference_conflict")])
        self.assertIn("DIV-3", [e.employee_id for e in accepted])
        self.assertEqual([r.employee_id for r in roots], ["DIV-1", "DIV-2"])
        self.assertEqual(relationships, [])

    def test_unknown_manager_is_reported_and_employee_is_not_a_root(self):
        accepted, relationships, roots, issues = _hierarchy(
            "DIV-1,Dev,dev@x.com,DIV-9,,Ops\n"
        )

        self.assertEqual(issues[0].code, "manager_not_found")
        self.assertIn("DIV-9", issues[0].message)
        self.assertEqual(len(accepted), 1)
        self.assertEqual(roots, [])
        self.assertEqual(relationships, [])

    def test_manager_email_lookup_ignores_case(self):
        _, relationships, _, issues = _hierarchy(
            "DIV-1,Boss,Boss@X.com,,,Ops\n"
            "DIV-2,Dev,dev@x.com,,BOSS@x.com,Ops\n"
        )

        self.assertEqual(issues, [])
        self.assertEqual([(r.employee_id, r.manager_id) for r in relationships],
                         [("DIV-2", "DIV-1")])

    def test_manager_id_lookup_is_case_sensitive(self):
        _, _, _, issues = _hierarchy(
            "DIV-1,Boss,boss@x.com,,,Ops\n"
            "DIV-2,Dev,dev@x.com,div-1,,Ops\n"
        )

        self.assertEqual([i.code for i in issues], ["manager_not_found"])

    def test_both_references_to_the_same_manager_are_fine(self):
        _, relationships, _, issues = _hierarchy(
            "DIV-1,Boss,boss@x.com,,,Ops\n"
            "DIV-2,Dev,dev@x.com,DIV-1,boss@x.com,Ops\n"
        )

        self.assertEqual(issues, [])
        self.assertEqual(len(relationships), 1)

    def test_one_reference_resolving_and_one_not_names_the_failing_field(self):
        _, _, _, issues = _hierarchy(
            "DIV-1,Boss,boss@x.com,,,Ops\n"
            "DIV-2,Dev,dev@x.com,DIV-1,nobody@x.com,Ops\n"
        )

        self.assertEqual(issues[0].code, "manager_not_found")
        self.assertIn("manager_email", issues[0].message)

    def test_self_manager_is_an_error(self):
        _, relationships, roots, issues = _hierarchy(
            "DIV-1,Solo,solo@x.com,,solo@x.com,Ops\n"
        )

        self.assertEqual([i.code for i in issues], ["self_manager"])
        self.assertEqual(roots, [])
        self.assertEqual(relationships, [])

    def test_identity_invalid_row_cannot_be_used_as_a_manager(self):
        accepted, relationships, _, issues = _hierarchy(
            "DIV-1,Dup,dup@x.com,,,Ops\n"
            "DIV-1,Dup2,dup2@x.com,,,Ops\n"
            "DIV-3,Dev,dev@x.com,DIV-1,,Ops\n"
        )

        self.assertEqual([e.employee_id for e in accepted], ["DIV-3"])
        self.assertEqual([i.code for i in issues], ["manager_not_found"])
        self.assertEqual(relationships, [])

    def test_direct_reports_come_from_valid_edges_only(self):
        _, relationships, _, _ = _hierarchy(
            "DIV-1,Boss,boss@x.com,,,Ops\n"
            "DIV-2,A,a@x.com,DIV-1,,Ops\n"
            "DIV-3,B,b@x.com,DIV-1,,Ops\n"
            "DIV-4,C,c@x.com,DIV-1,other@x.com,Ops\n"
        )

        self.assertEqual(count_direct_reports(relationships), {"DIV-1": 2})


class CycleDetectionTests(SimpleTestCase):
    def test_only_members_of_the_cycle_are_reported(self):
        cyclic = find_cycle_members({"A": "B", "B": "C", "C": "A", "D": "B"})

        self.assertEqual(cyclic, {"A", "B", "C"})

    def test_two_person_cycle(self):
        self.assertEqual(find_cycle_members({"A": "B", "B": "A"}), {"A", "B"})

    def test_chain_ending_at_a_root_has_no_cycle(self):
        self.assertEqual(find_cycle_members({"A": "B", "B": "C"}), frozenset())

    def test_multiple_disjoint_cycles_and_feeders(self):
        cyclic = find_cycle_members(
            {"A": "B", "B": "A", "P": "Q", "Q": "P", "R": "P", "S": "R"}
        )

        self.assertEqual(cyclic, {"A", "B", "P", "Q"})

    def test_long_chain_does_not_recurse(self):
        chain = {str(i): str(i + 1) for i in range(50_000)}

        self.assertEqual(find_cycle_members(chain), frozenset())
