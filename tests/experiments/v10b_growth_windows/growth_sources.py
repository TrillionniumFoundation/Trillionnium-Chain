"""Bind release recipe lines, selector identities and the public development rules."""
import json
import os
from pathlib import Path
import shlex
import subprocess
from intervals import need

REV = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
TREE = "61d589a3f3803d3a5d2cf4dde7c6987d912e8c51"
PON = "config/pon/"
NODE = "trillionnium/crates/trnm-pon-node/src/"
ROOT = NODE + "account_archive_prototype/"
STORE = NODE + "store/"
EXEC = "trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs"
WIRE = "trillionnium/crates/trnm-protocol/src/pon_wire.rs"
CI = "scripts/ci/ci_job.sh"
READER = "scripts/ci/check_required_native_test.py"
ROOT_READER = "formal/pon-nakamoto-v1/check_gsc2_native_readback.py"
BLOBS = {
    PON+"applicability-v1.json": "11d4af4233fce82e9962bf98fe29aef0395b903d",
    PON+"devnet-v1.json": "a60f403b2f0e7343aed61170ca2aef875a787790",
    PON+"ledger-v1.json": "f7d8dba05cd0267b716834d76774a7ce94a1276b",
    PON+"module-maturity-v1.json": "06cc64fc6a3f7041d779e09fa73f5ef597ff528a",
    ROOT_READER: "9d858dd3223368ae759646011327059e96f16a9f",
    READER: "277137b9e6ced74e9ec81061040ebfbb3949ffaf",
    CI: "ad582851d4f3cf5c6f329752f5273198afd75454",
    EXEC: "612e56d7412c82c8d2538d7da31effef7740def0",
    ROOT+"native_primitive_tests.rs": "2a4cfe2dd66692cfd27bc99948ee1d509ebb9dbf",
    ROOT+"native_store_batch_tests.rs": "e8e120ce340e3af4917188c797667a8e2b1fffa0",
    NODE+"store.rs": "612177a24a61002a0d74426344811c5c8ac4824a",
    STORE+"growth/tests.rs": "166915e2e607e824ab3b9853824e1b8b8db57a86",
    STORE+"growth_reference_tests.rs": "4892ba9b7ba1abdc9a7d528831e6f2ddf845d4cf",
    WIRE: "a92d02b7e1edd316aba52cb1b2ff8b546e65c03d",
}
# (ci_job.sh line, zero-based selector union index or absent, source, starting line, export, log)
CASES = [
    (510, 463, ROOT+"native_store_batch_tests.rs", 381, None, "native-capacity-release"),
    (516, 539, STORE+"growth_reference_tests.rs", 241, "TRNM_NATIVE_GROWTH_EXPORT_DIRECTORY",
     "native-growth-reference-release"),
    (525, None, STORE+"growth/tests.rs", 1944, "TRNM_NATIVE_GROWTH_V2_EXPORT_DIR",
     "native-growth-v2-release"),
    (533, 454, ROOT+"native_primitive_tests.rs", 521, "TRNM_NATIVE_ACCOUNT_VERIFY_COST_DIRECTORY",
     "native-account-verification-cost"),
]


def inspect(repo):
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_NO_REPLACE_OBJECTS="1",
               GIT_OPTIONAL_LOCKS="0")
    def git(*args):
        return subprocess.check_output(["git", "-C", str(Path(repo)), *args], env=env).decode()
    need(git("rev-parse", REV+"^{tree}").strip() == TREE, "tree")
    roster = {}
    for entry in git("ls-tree", "-r", REV, "--", *BLOBS).splitlines():
        info, name = entry.split("\t")
        roster[name] = info.split()[-1]
    need(roster == BLOBS, "source blobs")
    raw = {k: git("cat-file", "blob", v) for k, v in BLOBS.items()}
    conf = {k: json.loads(raw[PON+k+"-v1.json"])
            for k in ("module-maturity", "applicability", "devnet", "ledger")}
    names = sorted({s for m in conf["module-maturity"]["modules"] for r in m["responsibilities"]
                    for s in r["evidence_selectors"]} |
                   {s for p in conf["applicability"]["profiles"] for s in p["tests"]})
    need(len(names) == 638, "registry union size")
    ci = [""] + raw[CI].splitlines()
    recipe = []
    for num, label, path, loc, export, log in CASES:
        words = shlex.split(ci[num])
        variable = words.pop(0) if export else None
        name = words[10]
        filename = "$trnm_native_receipt_root/" + log + ".log"
        need(words == ["cargo", "test", "--offline", "--locked", "--release", "--manifest-path",
                       "trillionnium/Cargo.toml", "-p", "trnm-pon-node", "--lib", name, "--",
                       "--exact", "--ignored", "--nocapture", "--test-threads=1", "2>&1", "|",
                       "tee", filename], "release gate")
        need(shlex.split(ci[num+1]) == ["python3", READER, filename, "--test", name], "reader")
        need(raw[path].splitlines()[loc-1] == "fn " + name.split("::")[-1] + "() {", "test line")
        selector = path + "::" + name.split("::")[-1]
        found = names.index(selector) if selector in names else None
        need(found == label, "selector mapping")
        required = [filename]
        if export:
            k, value = variable.split("=", 1)
            need(k == export, "export binding")
            required.append(value)
        checks = [shlex.split(x) for x in ci[num-2*len(required):num]]
        need(sorted(checks) == sorted(["test", "!", option, f] for f in required
                                      for option in ("-L", "-e")), "fresh log and export")
        recipe.append(dict(shell_line=num, reader_line=num+1, selector_index=found,
                           name=name, source=path, function_line=loc, export=variable,
                           preconditions=checks))
    f = "$trnm_native_receipt_root/native-growth-reference"
    need([shlex.split(ci[n]) for n in [518, 519, 520]] == [
        ["test", "!", "-e", f+"/readback.json"], ["test", "!", "-L", f+"/readback.json"],
        ["python3", "-B", ROOT_READER, "--artifact-dir", f, "--source-root", "$(pwd -P)",
         "--minimum-accounts", "65537", ">", f+"/readback.json"]], "readback")
    g = "$trnm_native_receipt_root/native-growth-v2/native.json"
    need([shlex.split(ci[n]) for n in [527, 528]] == [
        ["test", "-s", g], ["test", "!", "-L", g]], "bounded export")
    dev = conf["devnet"]
    params = dict(max_transactions=256, confirmation_depth=6, confirmation_work_multiplier=6,
                  genesis_accounts=4, genesis_funding_units_per_account=10000000,
                  byte_fee_units=1, block_subsidy_units=1000, reward_maturity_blocks=20,
                  subsidy_halving_interval=100000)
    need(all(dev[key] == value for key, value in params.items()), "devnet constants")
    cmd = conf["ledger"]["commands"][0]
    need((cmd["tag"], cmd["name"], cmd["base_fee_units"], cmd["fixed_payload_bytes"]) ==
         (1, "transfer", 100, 40), "transfer constants")
    for filename, tokens in [
        (STORE+"growth_reference_tests.rs", ["recipient % 4", "height.is_multiple_of(16)",
                                            "native-growth-reference {}", "before-publish"]),
        (EXEC, ['fees[tag] = field(c, "base_fee_units")?', "prepared.encoded_len as u64",
                "if maturity <= height", "add(fees,subsidy)?"]),
        (WIRE, ["159 + self.payload.len()", "o.extend(self.signature)"]),
        (NODE+"store.rs", ["confirmed: depth.is_some_and(|d| d >= depth_required)",
                           "delta.is_some_and(|w| w >= threshold)", "STALE_VIEW"])]:
        need(all(k in raw[filename] for k in tokens), "source expressions")
    return dict(sha=REV, tree=TREE, blobs=roster, registry_size=len(names),
                registry_index_525=names[525], recipe=recipe, development=params, transfer=cmd,
                further_postconditions={str(n): ci[n].strip() for n in [518,519,520,527,528]})
