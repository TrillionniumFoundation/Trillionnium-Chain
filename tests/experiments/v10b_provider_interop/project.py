"""Project original native integration harnesses and keep nonterminal attempts distinct."""
import json
from pathlib import Path
import sys
D = Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/"v10b_workspace_cpu"))
import capture as c

KEYS = ("backend_exported","cli_sha256","exit_code","independent_cryptographic_implementation_claim",
        "last_stage","ml_dsa_65_sign_verify_and_wrong_message_rejection",
        "native_rust_pq_tests_run_by_preparation","preparation_script_sha256","production_activation",
        "result","schema","source_archive_sha256_expected","source_digest_verified","static_build",
        "version","whole_chain_quantum_security_qualified")


def collect(root):
    base = root/"protocol-interop"
    reg = base/"registries"
    index = c.read(reg/"index.json")
    old = c.read(base/"observations.json")
    c.need(len(index)==23 and len(old)==19,"initial denominator")
    rows = {}
    for i,name in enumerate(sorted(index)):
        profile = index[name]
        run = base if i < 19 else root/("interop-supplement-"+str(i))
        if i < 19:
            obs = old[i]
        else:
            obs, = c.read(run/"observations.json")
        c.need(obs["test"] == name and obs["crate"] == profile["crate"] and
               obs["binary_sha256"] == profile["binary"] and obs["features"] == profile["features"],
               "ELF and feature identity")
        log = c.seal(run/(name+".log"))
        c.need(obs["sha256"] == log["sha256"], "run log")
        rows[name] = dict(profile=profile, registry=c.seal(reg/(name+".log")),execution=log,
                          exit=obs["exit"], elapsed_ns=obs["elapsed_ns"], summary=obs["summary"],
                          immediate_status_matches=len(obs["names"]))
    provider = c.read(root/"pq-provider/provider.json")
    export = root/"paired-preparation"
    prepare = c.read(export/"projected.json")
    prepare["log"] = c.seal(export/"native.log")
    return dict(commit=c.REV,provider={k:provider[k] for k in KEYS},targets=rows,
                first_timeout=dict(target=sorted(index)[19],driver_limit_s=460,
                                   data=c.seal(base/(sorted(index)[19]+".log")),terminal=False),
                preparation=prepare, hosted=False, deployment=False, coverage_complete=False,
                whole_chain_pq_qualified=False)


if __name__ == "__main__":
    print(json.dumps(collect(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
