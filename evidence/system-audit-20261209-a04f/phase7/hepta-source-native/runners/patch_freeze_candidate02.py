#!/usr/bin/env python3
"""Apply reviewed fixture-only public API correction; preserve original failure."""
import importlib.util
import json
import os
from pathlib import Path
import hashlib
import sys
import time
import traceback

ROOT = Path('/home/qian-qi/trnm-6e512-integration-bridge-01')
INPUTS = Path('/home/qian-qi/trnm-6e512-integration-inputs-01')
REL = 'checkout/integrations/hepta-selected-cell-source-v1/tests/common/mod.rs'
OLD_FREEZE = 'cfb0569b31cfc6eb18f479e5ccff01bb205082279a5b9e5a4c01c11f99627aa4'
LOCK = 'abae3c91c4ec1a498ead142b8afa925ef5a14ed0c6eaf9971e6910ff2bf1d350'


def main():
    helper = INPUTS/'prepare_base.py'
    assert hashlib.sha256(helper.read_bytes()).hexdigest() == '480853be1ad3655a5cab112d1f7ef5443063b09b13137764c1d17d963b344c0c'
    spec=importlib.util.spec_from_file_location('prepare_base',helper)
    base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
    base.PROCESS_DEADLINE=time.monotonic()+100
    evidence=ROOT/'candidate02-freeze-evidence';evidence.mkdir(exist_ok=False)
    manifest=json.loads((ROOT/'source-manifest.json').read_text())
    freeze=ROOT/'final-freeze-evidence/formatted-input-readback.json'
    result={'status':'RUNNING','tests_executed':0,'qualification':False,'permitted_change':REL,'prior_native_failure_retained':True}
    try:
        assert base.digest(freeze)['sha256']==OLD_FREEZE
        expected=json.loads(freeze.read_text())
        before=base.input_inventory(ROOT,manifest)
        assert before==expected
        base.save(evidence/'initial-source-readback.json',before)
        checkout=ROOT/'checkout';integration=checkout/'integrations/hepta-selected-cell-source-v1'
        env=os.environ.copy();env['PATH']='/usr/bin:/bin'
        base.run(evidence,'project-preflight',['bash','scripts/project-preflight.sh'],checkout,env,30)
        payload=INPUTS/'candidate02-common.rs'
        proposed=json.loads((INPUTS/'candidate02-input-identity.json').read_text())
        assert base.digest(payload)==proposed
        assert base.digest(integration/'Cargo.lock')['sha256']==LOCK
        (evidence/'prior-common.rs').write_bytes((ROOT/REL).read_bytes())
        (ROOT/REL).write_bytes(payload.read_bytes())
        tools=json.loads((ROOT/'prepare-evidence/toolchain-binary-identities.json').read_text())
        fmt=tools['rustfmt'];assert base.digest(Path(fmt['path']))=={k:fmt[k] for k in ('bytes','sha256')}
        base.run(evidence,'candidate-format',[fmt['path'],'--edition','2024','tests/source_root.rs'],integration,env,30)
        after=base.input_inventory(ROOT,manifest)
        changes=[p for p in before if before[p]!=after[p]]
        assert changes==[REL]
        base.save(evidence/'frozen-input-readback.json',after)
        (evidence/'common.rs').write_bytes((ROOT/REL).read_bytes())
        result.update(status='PREPARED_PENDING_NATIVE',changes=changes,frozen_source=base.digest(evidence/'frozen-input-readback.json'),candidate_file=base.digest(ROOT/REL),lock=base.digest(integration/'Cargo.lock'))
    except Exception as exc:
        result.update(status='FAILED',error=repr(exc));(evidence/'exception.txt').write_text(traceback.format_exc())
    base.save(evidence/'result.json',result)
    print(json.dumps(result))
    return 0 if result['status']=='PREPARED_PENDING_NATIVE' else 2


if __name__=='__main__':sys.exit(main())
