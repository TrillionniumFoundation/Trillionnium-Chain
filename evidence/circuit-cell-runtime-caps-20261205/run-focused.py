"""Run the bounded Circuit trace regression scope; no models or ledger execute."""
import pathlib
import sys
import unittest

root = pathlib.Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root / "scripts"))
import test_dev_circuit_evaluation as tests

names = ("CircuitWorkReadbackTests", "CircuitDataflowReadbackTests",
         "CircuitRouterReadbackTests", "FrozenCellModelContractTests")
suite = unittest.TestSuite(
    unittest.defaultTestLoader.loadTestsFromTestCase(getattr(tests, name)) for name in names)
positive = tests.PairedExecutePublicationTests("test_original_circuit_and_plain_rows_reach_publication")
positive.captures = (tests.CAPTURE,)
suite.addTest(positive)
for name in ("test_rehashed_cell_input_cap_refuses_before_cost_or_delivery",
             "test_existing_publication_is_preserved_and_refused_before_worker"):
    suite.addTest(tests.PairedExecutePublicationTests(name))
print("Scope: four named trace classes, original Circuit publication only, new refusal and publication preservation.")
print("Worker policy/cost are explicit mocks; no model or settlement executes.")
result = unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(not result.wasSuccessful())
