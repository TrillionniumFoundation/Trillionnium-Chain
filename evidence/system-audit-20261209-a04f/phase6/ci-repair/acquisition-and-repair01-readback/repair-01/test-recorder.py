
import json,pathlib,sys,unittest
import test_repository
suite=unittest.defaultTestLoader.loadTestsFromModule(test_repository)
def ids(node):
    for item in node:
        if isinstance(item,unittest.TestSuite):yield from ids(item)
        else:yield item.id()
planned=list(ids(suite));assert len(planned)==70 and len(set(planned))==70
class Result(unittest.TextTestResult):
    def __init__(self,*a,**k):super().__init__(*a,**k);self.started=[]
    def startTest(self,test):self.started.append(test.id());super().startTest(test)
result=unittest.TextTestRunner(verbosity=2,resultclass=Result).run(suite)
report=dict(planned_test_ids=planned,started_test_ids=result.started,tests_run=result.testsRun,
            failures=[x.id() for x,_ in result.failures],errors=[x.id() for x,_ in result.errors],
            skipped=[x.id() for x,_ in result.skipped],success=result.wasSuccessful())
report["passed"]=report["success"] and result.testsRun==70 and not result.skipped and sorted(result.started)==sorted(planned)
pathlib.Path(sys.argv[1]).write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
print(json.dumps(report,sort_keys=True))
sys.exit(0 if report["passed"] else 1)
