"""Fixed offline wrong-image refusal in a separate ordinary Auth Node example."""
import json
import mmap
from pathlib import Path
import sys
import tempfile

from .build import PARTS, STOCKS, binding, clean, git, need
from .prepare_node import BASE, STORE
from .run_signed_h1 import EXAMPLE, call, sha, toolchain

POSITIVE_COMMIT = "db2f1264c0e92f0a10cc996fc8a6771811c697a7"
POSITIVE_BLOCK = "ceef9761279438104e669e8e54fe3458efd2c80417c96706fe4952692d9ce40c"
POSITIVE_TRANSCRIPT = "b56bd832aa039fa2ea02c87ff722a0b9d52211ebc4166d7e7ce840b2b7991f10"


def run():
    args = sys.argv[1:]
    need(args in ([], ["--selfhost"]), "the wrong-image qualification only accepts the fixed Selfhost flag")
    stock = "selfhost" if args else "direct"
    pin = binding()
    start = clean(pin)
    git("merge-base", "--is-ancestor", POSITIVE_COMMIT, start[0])
    need(pin["original_qualification"] == BASE, "wrong frozen original qualification")
    for path in ("node_publish.rs", "prepare_node.py", "build.py", "run_signed_h1.py"):
        body = "hia/platform/auth_delta_candidate/" + path
        need(git("show", f"{POSITIVE_COMMIT}:{body}") == git("show", f"{start[0]}:{body}"),
             "the normal candidate or positive driver drifted")
    cargo, build_env, runtime = toolchain()
    prep_raw = call([sys.executable, "-B", "-m", "hia.platform.auth_delta_candidate.prepare_node", stock],
                    env=build_env).stdout
    prep = json.loads(prep_raw)
    need(prep["preset"] == stock and (prep["package"]["head"], prep["package"]["tree"]) == start
         and prep["production"] is False, "wrong isolated generated candidate")
    splice = json.loads(call([sys.executable, "-B", "-m", "hia.platform.auth_delta_candidate.qualify_signed_h1",
                              "--bad-embedded-dtr2"], data=prep_raw, env=build_env).stdout)
    need(set(splice) == {"candidate"} and len(splice["candidate"]) == 5, "wrong private bad-image splice")
    root = Path(prep["candidate"])
    inputs = {**prep["candidate_inputs"], **splice["candidate"]}
    for rel, expected in inputs.items():
        need(sha((root / rel).read_bytes()) == expected, "candidate source drift")
    package = root.parent / "pair"
    images = {(piece, stock): (package / f"{piece}-{stock}.so").read_bytes()
              for piece in PARTS for stock in STOCKS}
    for (piece, image_stock), raw in images.items():
        need(sha(raw) == pin["pieces"][piece][image_stock]["sha256"], "wrong source package bytes")
    rel = STORE / "candidate-dtr2.so"
    image = root / rel
    good = image.read_bytes()
    need(good == images["dtr2",stock], "wrong prestaged DTR2")
    bad = good[:-1] + bytes([good[-1] ^ 1])
    need(len(good) == len(bad) and good[:-1] == bad[:-1] and bad not in images.values(),
         "unexpected controlled one-byte mutation")
    image.write_bytes(bad)
    need(image.read_bytes() == bad, "bad embedded image readback differs")
    inputs[str(rel)] = sha(bad)
    manifest = root / "trillionnium/Cargo.toml"
    with tempfile.TemporaryDirectory(prefix="trnm-auth-normal-bad-image-target-", dir="/tmp") as d:
        target = Path(d)
        compiled = call([cargo, "build", "--offline", "--locked", "--manifest-path", manifest,
                         "-p", "trnm-pon-node", "--example", EXAMPLE, "--target-dir", target,
                         "--features", "auth-delta-candidate", "--message-format=json"], env=build_env)
        events = [json.loads(line) for line in compiled.stdout.splitlines()]
        need(events[-1] == {"reason":"build-finished","success":True}, "incomplete fresh Cargo build")
        [a] = [row for row in events if row.get("reason") == "compiler-artifact"
               and row["target"]["kind"] == ["example"] and row["target"]["name"] == EXAMPLE]
        exe = Path(a["executable"])
        need(not a["fresh"] and not a["profile"]["test"] and "auth-delta-candidate" in a["features"]
             and exe.resolve(strict=True).is_relative_to(target) and
             Path(a["target"]["src_path"]) == manifest.parent / f"crates/trnm-pon-node/examples/{EXAMPLE}.rs",
             "not the fresh ordinary candidate")
        with exe.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as view:
            need(view.find(bad) >= 0 and view.find(images["adf",stock]) >= 0
                 and all(view.find(raw) < 0 for key, raw in images.items() if key != ("adf",stock)),
                 "wrong non-test candidate's embedded pair")
            binary_sha256 = sha(view)
        p = call([exe], env=runtime, timeout=90)
        need(not p.stderr and sha(exe.read_bytes()) == binary_sha256, "changed executable or noisy output")
        r = json.loads(p.stdout)
        need(r["schema"] == "trnm.auth-node-signed-h1-bad-embedded-dtr2.v1" and r["block"] == POSITIVE_BLOCK
             and r["cancel"] == "PUBLIC_REQUEST_CANCELLED" and r["cancel_delta_pulses"] == 1
             and r["refusal"] == "NATIVE_AUTH_DELTA_CANDIDATE_INTEGRITY" and r["refuse_delta_pulses"] == 1
             and r["owner_stop"] is True and len(r["initial"]) == 12
             and r["initial"] == r["cancel_cold"] == r["refuse_warm"] == r["refuse_cold"],
             "wrong first-cancel precedence or changed isolated state")
    for rel, expected in inputs.items():
        need(sha((root / rel).read_bytes()) == expected, "isolated candidate source drift")
    need(clean(pin) == start, "qualification checkout drifted")
    return {"schema":"trnm.auth-node-normal-bad-dtr2-run.v1","head":start[0],"tree":start[1],
            "source_original":BASE,"positive_commit":POSITIVE_COMMIT,"positive_stdout_sha256":POSITIVE_TRANSCRIPT,
            "actual_positive_row_extent":4752,"preset":stock,"negative_normal_executable_sha256":binary_sha256,
            "good_dtr2_sha256":sha(good),"one_byte_bad_dtr2_sha256":sha(bad),"byte_offset":len(bad)-1,
            "stdout_sha256":sha(p.stdout),"negative_receipt":r,"production":False}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True))
