
from pathlib import Path
import json,sys,unittest
tree=Path(sys.argv[1]).resolve(strict=True)
roster=json.loads(Path(sys.argv[2]).read_text())
sys.path.insert(0,str(tree/'scripts/ci'))
suite=unittest.defaultTestLoader.loadTestsFromNames(roster['selectors'])
def flatten(current):
    for test in current:
        if isinstance(test,unittest.TestSuite):yield from flatten(test)
        else:yield test
methods=[test.id()for test in flatten(suite)]
if methods!=roster['selectors'] or len(methods)!=14 or len(set(methods))!=14:
    raise RuntimeError('Actual selected test roster differs')
modules={}
for name in ('test_pq_research_integration','check_pq_research_integration',
             'pq_source_reader','test_pq_chain_claim_guard','pq_chain_claim_guard',
             'pq_lifetime_budget','pq_lifetime_current_v2'):
    actual=Path(sys.modules[name].__file__).resolve(strict=True)
    if actual!=tree/'scripts/ci'/f'{name}.py':
        raise RuntimeError('Module escaped exact isolated source: '+name)
    modules[name]=str(actual)
result=unittest.TextTestRunner(stream=sys.stderr,verbosity=2).run(suite)
record={'schema':'ordinary-bep52-source-controls-actual-roster.v1',
        'methods':methods,'method_count':len(methods),'tests_run':result.testsRun,
        'failures':len(result.failures),'errors':len(result.errors),
        'skipped':len(result.skipped),'expected_failures':len(result.expectedFailures),
        'unexpected_successes':len(result.unexpectedSuccesses),
        'successful':result.wasSuccessful(),'loaded_modules':modules,
        'no_discovery':True,'product_runtime_executed':False,'research_executed':False}
print(json.dumps(record,sort_keys=True))
sys.exit(0 if result.wasSuccessful() and result.testsRun==14 and not result.skipped
         and not result.expectedFailures and not result.unexpectedSuccesses else 1)
