"""Fresh real HIA binding images versus the unchanged original Rust oracle."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from hia.platform.generation_witness_binding_v15.qualify import qualify


class GenerationWitnessBindingV15Tests(unittest.TestCase):
    def test_actual_original_binding_and_owned_writer_pin(self):
        selected = os.environ.get("HIA_GENERATION_WITNESS_BINDING_V15_EVIDENCE")
        runner = os.environ.get("RUNNER_TEMP")
        output = (Path(selected) if selected else
                  Path(runner) / "hia-observations" / "generation-witness-binding-v15" if runner else
                  Path(tempfile.mkdtemp(prefix="trnm-witness-binding-v15-")) / "normal")
        if not output.is_absolute():
            raise ValueError("HIA_GENERATION_WITNESS_BINDING_V15_EVIDENCE must be absolute")
        print("Retained generation binding semantic evidence: " + str(output), file=sys.stderr, flush=True)
        result = qualify(output)
        self.assertEqual(result["status"], "SEMANTIC_DOMAIN_PASS")
        self.assertEqual(result["source_layout"], "repository")
        self.assertEqual(set(result["builds"]), {"direct", "selfhost"})
        self.assertEqual(set(result["comparisons"]), {"direct", "selfhost"})
        for field, expected in (
            ("actual_original_cases", 27), ("actual_native_calls", 54),
            ("actual_native_binding_calls", 46), ("actual_native_writer_pin_calls", 8),
            ("actual_original_persisted_canonical_rows", 8),
            ("actual_original_owned_client_constructors", 4),
            ("actual_native_successful_canonical_outputs", 16),
        ):
            self.assertEqual(result[field], expected, field)
        for field in ("semantic_binding_qualified", "fresh_native_builds",
                      "qualified_hia_program_preserved", "original_oracle_source_unchanged",
                      "source_interval_unchanged", "both_native_observations_before_original",
                      "verifier_expansion_and_custody_retained", "runtime_hashes_in_hia"):
            self.assertTrue(result[field], field)
        for field in ("previous_native_images_reused", "previous_results_reused",
                      "original_oracle_results_supplied_to_native", "full_constructor_retired",
                      "native_constructor_authentication_retired", "whole_chain_native",
                      "production_authority_pins", "production_activation", "all_input_domains_proven"):
            self.assertFalse(result[field], field)


if __name__ == "__main__":
    unittest.main()
