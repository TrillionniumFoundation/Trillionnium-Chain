"""V9 Worker historical publication retention; current selected-owner admission remains HOLD."""
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v8 import worker_admission as w8
from hia.platform.node_initialization_successor_v8 import admission as a8
from hia.platform.node_initialization_successor_v7 import baseline as b7

LOCK = "trillionnium/Cargo.lock"
OLD_LOCK = {"bytes": 42774, "sha256": "1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2"}
CURRENT_LOCK = {"bytes": 42774, "sha256": "7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae"}
PURE_REPORT = "hia/qualification/worker-journal-value-serde157-current-v2/observation.json"
PURE_REPORT_ID = {"bytes":5081,"sha256":"2104a2588a6697a61d24d558b5767a5c0e64f154026f9e2e2d3a4fec8d5cf641"}
PURE_SOURCES = {
    "hia/platform/worker_journal_value_validate_current_v2/compose.py",
    "hia/platform/worker_journal_value_validate_current_v2/composed.hepta",
    "hia/src/worker_agent/journal_value_validate_current_v2.hepta",
    "hia/tests/test_worker_journal_value_validate_current_v2.py",
}
V8_REVIEW = "hia/qualification/node-init-successor-rebind-v8-20261224-dot/review.json"

def exact_drift(old_sources, current_sources, review):
    a.require(set(old_sources)<=set(current_sources),"historic Worker exact source roster lost")
    drift={n:{"before":old_sources[n],"after":current_sources[n]}
           for n in old_sources if old_sources[n]!=current_sources[n]}
    expected={LOCK:{"before":OLD_LOCK,"after":CURRENT_LOCK}}
    a.require(drift==expected,"unexpected historical Worker current source drift")
    a.require(review["modified"].get(LOCK)==expected[LOCK],
              "historical Worker reviewed lock transition differs")
    return drift

def verify_pure(root, expected):
    row=a.read_regular(root,PURE_REPORT)[0];j=a.json_exact(row)
    a.require(a.identity(row)==PURE_REPORT_ID==expected[PURE_REPORT],
              "exact current pure Worker report differs")
    a.require(j["schema"]=="trnm.worker-journal-value-serde157-current-dot.v1"
              and j["actual_tests"]=={"backends":["direct","selfhost"],"count":7,"passed":7}
              and j["node_integration_complete"] is False
              and j["production_activation"] is False and j["retirement_accepted"] is False,
              "pure Worker report overclaims current selected owner")
    a.require(set(j["source_identities"])==PURE_SOURCES,"current pure Worker exact source roster differs")
    for n,identity in j["source_identities"].items():
        a.require(a.identity(a.read_regular(root,n)[0])==identity==expected[n],
                  "exact current pure Worker source differs "+n)
    return PURE_SOURCES|{PURE_REPORT}

def verify(root,history,proof,expected,review):
    # Run the immutable predecessor's current validation against the actual
    # predecessor ONLY. Its exact lock/role is never substituted into the
    # current source tree and is not an independent current proof.
    oldscope=proof["scope"];oldmap=proof["sources"]
    oldv7=a.json_exact(proof["records"]["v7"]["hia/platform/node_initialization_successor_v7/scope.json"][0])
    oldreview=a.json_exact(proof["records"]["v8"][V8_REVIEW][0])
    historical=w8.verify_worker(history,oldscope["worker"],oldmap,oldv7["worker"])
    historical.update(w8.verify_cli(history,oldscope["worker_cli"],oldscope["parent"],oldmap,oldreview))
    lock_record=oldscope["worker_cli"]["lock"]
    lock_raw=a.read_regular(history,lock_record["path"])[0]
    lock=a.json_exact(lock_raw)
    old_sources=lock["sources"]
    a.require(len(old_sources)==1197 and old_sources[LOCK]==OLD_LOCK
              and all(oldmap[n]==x for n,x in old_sources.items()),
              "historical Worker source map authority differs")
    current_sources={n:a.identity(a.read_regular(root,n)[0]) for n in old_sources}
    a.require(all(expected[n]==x for n,x in current_sources.items()),
              "actual reviewed current Worker source differs")
    drift=exact_drift(old_sources,current_sources,review)
    # Decode/verify exact archived machine bytes in candidate, but do NOT
    # validate historical manifest source pins against today's lock.
    artifacts=set()
    for label,record in oldscope["worker"].items():
        a.verify_artifact(root,record)
        artifacts.add(record["path"])
        for item in (record["receipt"],record["binding"]):
            n=item["path"]
            a.require(a.identity(a.read_regular(root,n)[0])==item["identity"]==oldmap[n]==expected[n],
                      "historical Worker archive metadata changed "+label)
            artifacts.add(n)
    for n in w8.LINKERS.values():
        a.require(a.identity(a.read_regular(root,n)[0])==oldmap[n]==expected[n],
                  "historical Worker linker bytes changed")
        artifacts.add(n)
    for label in ("lock","binding","report"):
        item=oldscope["worker_cli"][label];n=item["path"]
        a.require(a.identity(a.read_regular(root,n)[0])==item["identity"]==oldmap[n]==expected[n],
                  "historical Worker CLI publication changed")
        artifacts.add(n)
    pure=verify_pure(root,expected)
    a.require(historical<=set(oldmap) and artifacts<=set(oldmap),"historical Worker role escaped predecessor proof")
    result={"schema":"trnm.worker-current-role-hold.v1",
            "historical_archive_count":len(oldscope["worker"]),
            "historical_source_count":len(old_sources),
            "historical_source_reviewed_current_drift":drift,
            "historical_cli_lock":lock_record["identity"],
            "historical_report":oldscope["worker_cli"]["report"]["identity"],
            "historical_machine_bytes_retained":True,
            "current_pure_report":PURE_REPORT_ID,
            "current_pure_tests_passed":7,
            "current_pure_backends":["direct","selfhost"],
            "current_selected_owner_qualified":False,
            "current_selected_cli_qualified":False,
            "historical_worker_source_map_current":False,
            "current_role_status":"HOLD_SELECTED_OWNER_SERDE157_UNRESOLVED"}
    return artifacts|set(old_sources)|pure,result
