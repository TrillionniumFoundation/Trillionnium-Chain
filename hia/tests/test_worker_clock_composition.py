"""Retained original test identities, executed in the exact published eighth context.

Each method runs its unchanged original in a separate child process. The ninth
profile is checked independently by test_worker_numeric_clock_composition.
"""
import unittest

from hia.tests import worker_clock_composition_context as original


def setUpModule():
    original.begin()


def tearDownModule():
    original.finish()


class WorkerClockCompositionSources(unittest.TestCase):
    def test_retained_fifth_roster_verifier_and_cli_sources_are_unchanged(self):
        original.run_retained_case(self.id())

    def test_reference_structure_retains_the_complete_fifth_roster(self):
        original.run_retained_case(self.id())

    def test_reference_refuses_partial_failed_filtered_or_inconsistent_execution(self):
        original.run_retained_case(self.id())

    def test_reference_clock_roster_requires_every_input_and_exact_single_acquisition(self):
        original.run_retained_case(self.id())

    def test_composed_clock_must_equal_both_formal_profiles_for_all_fifty_two_inputs(self):
        original.run_retained_case(self.id())



class WorkerClockCompositionCargoEvents(unittest.TestCase):
    def test_exact_three_archives_and_cfgs_are_required_in_actual_package_events(self):
        original.run_retained_case(self.id())

    def test_decisions_refuses_legacy_or_another_identity_link_name(self):
        original.run_retained_case(self.id())

    def test_clock_cannot_be_omitted_from_the_declared_archive_set(self):
        original.run_retained_case(self.id())

    def test_staged_archive_bytes_and_private_output_path_are_bound(self):
        original.run_retained_case(self.id())


if __name__ == "__main__":
    unittest.main()
