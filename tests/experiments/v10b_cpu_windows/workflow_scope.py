"""Read the two CPU matrices and the distinct release workloads from the public V10b tree."""
import ast
from hashlib import sha256
import itertools
import os
import re
import subprocess
from window_math import check

REV = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
W = ".github/workflows/"
C = "scripts/ci/"
S = "trillionnium/crates/trnm-pon-node/src/"
BASE = W+"pon-original-large-state-cpu.yml"
WIDE = W+"pon-original-workspace-large-state-cpu.yml"
PRIORITY = W+"pon-priority-acceptance.yml"
RUST = W+"trnm-required-baseline.yml"
CHECK = C+"check_ci_contract.py"
SHARDS = C+"rust_baseline_shards.py"
RUN = C+"ci_job.sh"
CPU = S+"ingress/public_v3/scalar_cpu.rs"
OWNER = S+"store/detached_admission/tests.rs"
CAPACITY = S+"account_archive_prototype/native_store_batch_tests.rs"
GROW = S+"store/growth_reference_tests.rs"
SOURCES = {
    BASE:"5771fc278efd8b0305132be09d55f37dcb45b6a6", WIDE:"0d005faed561dbd2e328438530bcaf21467a7bc7",
    PRIORITY:"08db8ba655d375f7e773f77e151d83cfde0c664f", RUST:"30c8b3f2c3f1e4880dee279d15d2b0ae659fe527",
    CHECK:"4c6ff6ad7cb00a01ab5622826ceae318690a6d6e", RUN:"ad582851d4f3cf5c6f329752f5273198afd75454",
    SHARDS:"a0849ab91b97334e8909f04c973ecfd209a2e8df", CAPACITY:"e8e120ce340e3af4917188c797667a8e2b1fffa0",
    CPU:"1d3c2bf8d79782e4f239fab1779d235ad8ec9e54", OWNER:"95dce38cbcf750f71d03faf71d45de566c914e01",
    GROW:"4892ba9b7ba1abdc9a7d528831e6f2ddf845d4cf",
}


def inspect(repo, selectors):
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_NO_REPLACE_OBJECTS="1")
    def git(*cmd):
        return subprocess.check_output(["git","-C",str(repo),*cmd],env=env).decode()
    roster = {}
    for line in git("ls-tree","-r",REV,"--",*SOURCES).splitlines():
        stamp,name = line.split("\t")
        roster[name] = stamp.split()[2]
    check(roster == SOURCES, "source blobs")
    docs = {k:git("show", REV+":"+k) for k in SOURCES}
    runners = ["ubuntu-24.04","ubuntu-24.04-arm"]
    roles = ["head","prospective-merge"]
    matrices = {}
    for path, minutes, builds in [(BASE,60,["test","release"]),(WIDE,180,["workspace-test"])]:
        text = docs[path].replace('"','')
        check("timeout-minutes: "+str(minutes)+"\n" in text and "fail-fast: false" in text, path)
        axes = text.split("matrix:\n",1)[1].split("env:\n",1)[0]
        items = re.findall(r"^\s*- (\S+)\s*$", axes, re.M)
        check(items == runners+roles+(builds if path==BASE else []), "axes "+path)
        check("source-before.json" in text and "source-after.json" in text and
              all(name in text for name in selectors[:4]), "workflow evidence "+path)
        matrices[path] = dict(minutes=minutes, cells=list(itertools.product(runners, roles, builds)))
    check("--workspace --all-targets --all-features --no-run" in docs[WIDE], "workspace graph")
    master = docs[PRIORITY].split("  native-priorities:\n",1)[1]
    check(all(item in master for item in ["timeout-minutes: 180","runner: [ubuntu-24.04, ubuntu-24.04-arm]",
          "source: [head, prospective-merge]","campaign: [service-model, state, history]",
          "matrix.campaign == 'state'", selectors[4]]), "priority state")
    check(selectors[5] not in master, "separate growth test")
    for key in ["rust-baseline-shards","prospective-rust-shards"]:
        job = re.split(r"\n  [\w-]+:\n",docs[RUST].split("  "+key+":\n",1)[1])[0]
        check(all(x in job for x in ["timeout-minutes: 180","runs-on: ubuntu-24.04",
              "shard: [runtime, quality]", "rust_baseline_shards.py run"]), "shards "+key)
    check("'quality': header + prefix + suffix + NATIVE_RELEASE_BLOCK" in docs[SHARDS],
          "quality block")
    nodes = {x.targets[0].id:x.value for x in ast.parse(docs[CHECK]).body
             if isinstance(x,ast.Assign) and isinstance(x.targets[0],ast.Name)}
    def literal(node):
        if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Add):
            return literal(node.left)+literal(node.right)
        if isinstance(node,ast.Name):
            return literal(nodes[node.id])
        check(isinstance(node,ast.Constant) and type(node.value) is str,"block literal")
        return node.value
    block = literal(nodes["NATIVE_RELEASE_BLOCK"])
    check(block in docs[RUN] and block.index(selectors[4]) < block.index(selectors[5])
          < block.index("check_gsc2_native_readback.py"),"retained order")
    for line in ["MUTATION_CPU_BURST_NS: u64 = 2_000_000_000",
                 "MUTATION_CPU_REFILL_NS_PER_SECOND: u64 = 250_000_000",
                 "MUTATION_CPU_START_RESERVE_NS: u64 = 100_000_000",
                 "MUTATION_CPU_WORKERS: usize = 2","budget.credit_ns = 0;",
                 "budget.credit_ns >= i128::from(MUTATION_CPU_BURST_NS)",
                 ".map(|n| n / 1_000_000_000)"]:
        check(line in docs[CPU], "meter "+line)
    markers = ["ServiceMutationCpuDomain::standalone()", "let end = Instant::now() + std::time::Duration::from_secs(10);",
               "let cpu_budget_before = original.observe()", "let dispatch_start = Instant::now();",
               "let elapsed_ns = dispatch_start.elapsed()", "let cpu_budget_after = original.observe()"]
    cursor = 0
    for marker in markers:
        cursor = docs[OWNER].index(marker,cursor) + len(marker)
    check("for height in 1..=20u64" in docs[CAPACITY] and "actual admitted height" in docs[CAPACITY]
          and "height.is_multiple_of(16)" in docs[GROW] and "native-growth-progress" in docs[GROW],
          "progress granularity")
    return dict(revision=REV,blobs=roster,matrices=matrices,
                quality_release_sha256=sha256(block.encode()).hexdigest(),qualified=False)
