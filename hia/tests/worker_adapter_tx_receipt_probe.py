"""Bounded native receipt parsing vs the exact active Worker binary."""
from hashlib import sha256
from io import BytesIO
import ast
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

from hia.tests.worker_retry_main_original import read_original_main
from hia.tests.native_support import NativeModule
from hia.tests.test_da_cell_adoption_transition import ROOT, RUST_TREE, run

WORKER = Path("trillionnium/crates/trnm-worker-agent/src")
MAIN = WORKER / "main.rs"
TESTS = WORKER / "tests.rs"
SOURCE = ROOT / "hia/src/worker_agent/adapter_tx_receipt.hepta"
RUST = Path(__file__).with_name("rust_worker_adapter_tx_receipt.rs")
ORIGINAL_SITE = b"fn parse_tx_hash(text: &str) -> Option<String> {\n"
RENAMED_SITE = b"fn parse_tx_hash_original(text: &str) -> Option<String> {\n"
CASE = "HIA_WORKER_TX_RECEIPT "
OLD = (
    "tests::parse_tx_hash_accepts_fullwidth_delimiter_receipts",
    "tests::parse_tx_hash_ignores_invisible_fillers_inside_receipt_key",
    "tests::parse_tx_hash_accepts_nested_shell_escaped_and_localized_quote_wrapped_receipts",
    "tests::parse_tx_hash_accepts_128_char_receipts_for_real_cli_compat",
    "tests::parse_tx_hash_rejects_receipts_over_128_chars",
    "tests::persisted_ack_hashes_for_task_extracts_tx_hash_from_receipt_blob_entries",
    "tests::persisted_ack_hashes_for_task_canonicalizes_legacy_wrapped_hex_receipts",
    "tests::persisted_ack_hashes_for_task_canonicalizes_shell_escaped_quote_wrapped_hex_receipts",
)
DIRECT = {"f0","wr_bracket","wr_hex","wr_quote","wr_space","wr_punct","wr_control",
          "wr_filler","wr_dash","wr_trim_wrapper"}


def prepare(root, attempt_matrix=b"", *, ack_spans=False, frozen_candidate_head=None):
    git = ["git","--no-replace-objects","-C",ROOT]
    binding = None
    if frozen_candidate_head is None:
        if run([*git,"rev-parse","HEAD:trillionnium"]).stdout.decode().strip() != RUST_TREE:
            raise ValueError("retained Worker Rust tree changed")
        run([*git,"diff","--quiet","HEAD","--","trillionnium"])
    else:
        from hia.tests.worker_frozen_original import RUST_TREE as frozen_tree, bind_candidate
        if RUST_TREE != frozen_tree:
            raise ValueError("immutable original Worker oracle pin changed")
        binding = bind_candidate(ROOT, frozen_candidate_head)
    raw = run([*git,"archive","--format=tar",RUST_TREE],timeout=45).stdout
    (root/"trillionnium").mkdir()
    with tarfile.open(fileobj=BytesIO(raw),mode="r:") as archive:
        archive.extractall(root/"trillionnium",filter="data")
    main, tests = (root/MAIN).read_bytes(), (root/TESTS).read_bytes()
    if (sha256(main).hexdigest(), sha256(tests).hexdigest()) != (
        "479ab60a325fa99e7eb4d4f3c7355ca5cd9aa4f6342443add1ac1ecedf88349d",
        "aef3b81062ae91a50353b145fe9db0f7954e0f69b0332999ab67a4719940ecb8",
    ) or (main,tests)!=(read_original_main(ROOT/MAIN),(ROOT/TESTS).read_bytes()):
        raise ValueError("not the active original Worker parser and tests")
    if main.count(ORIGINAL_SITE)!=1 or b"parse_tx_hash(&stdout).or_else(|| parse_tx_hash(&stderr))" not in main:
        raise ValueError("active old consumer/receipt parser changed")
    leaf = RUST.read_bytes()
    overlay = main.replace(ORIGINAL_SITE,RENAMED_SITE) + leaf
    if overlay.removesuffix(leaf).replace(RENAMED_SITE,ORIGINAL_SITE)!=main:
        raise ValueError("non-observer old source change")
    if ack_spans:
        from hia.tests import worker_persisted_ack_span as ack
        from hia.tests import worker_persisted_ack_slots as slots
        overlay = slots.overlay(ack.overlay(overlay))
        from hia.tests import worker_persisted_ack_frame as frame
        overlay = frame.overlay(overlay, root)
        overlay += Path(__file__).with_name("rust_worker_persisted_ack_live.rs").read_bytes()
        from hia.tests import worker_ack_publish_receipt as publish
        publish.prepare(root)
    (root/MAIN).write_bytes(overlay + attempt_matrix)
    if binding is not None:
        with (root/"frozen-worker-binding.json").open("x") as stream:
            json.dump(binding, stream, sort_keys=True)
            stream.write("\n")
    return main.decode(),overlay + attempt_matrix,tests


def compile_worker(root):
    rustc = os.environ.get("TRNM_HIA_RUSTC",os.environ.get("RUSTC","rustc"))
    version = run([rustc,"--version"]).stdout
    tool = Path(run([rustc,"--print","sysroot"]).stdout.decode().strip())/"bin"
    if not version.startswith(b"rustc 1.95.0 (59807616e ") or run([tool/"rustc","--version"]).stdout!=version:
        raise ValueError("wrong original locked Worker compiler")
    cargo = tool/"cargo"
    if run([cargo,"--version"]).stdout.split()[:2]!=[b"cargo",b"1.95.0"]:
        raise ValueError("wrong original locked Worker cargo")
    args = [cargo,"test","--locked","--offline","-p","trnm-worker-agent","--bin","trnm-worker-agent",
            "--no-run","--manifest-path",root/"trillionnium/Cargo.toml","--target-dir",root/"target",
            "--message-format=json"]
    result = subprocess.run(args,cwd=root,capture_output=True,timeout=240,
        env={**os.environ,"RUSTC":str(tool/"rustc"),"CARGO_BUILD_JOBS":"2","CARGO_INCREMENTAL":"0",
             "CARGO_PROFILE_DEV_DEBUG":"0","LD_LIBRARY_PATH":str(tool.parent/"lib")})
    events = [json.loads(line) for line in result.stdout.splitlines()]
    if result.returncode:
        errors = "".join(e["message"].get("rendered","") or "" for e in events
                         if e.get("reason")=="compiler-message")
        raise ValueError(result.stderr.decode(errors="replace")+errors[-12000:])
    [target] = [e for e in events if e.get("reason")=="compiler-artifact" and e["profile"]["test"]
                and e["target"]["name"]=="trnm-worker-agent"]
    binary = Path(target["executable"])
    if (events[-1] != {"reason":"build-finished","success":True} or target["fresh"]
        or Path(target["target"]["src_path"])!=root/MAIN
        or not binary.resolve(strict=True).is_relative_to(root/"target")):
        raise ValueError("unverified original Worker artifact")
    return binary


def corpus(main):
    block = main.split("fn parse_tx_hash(",1)[1].split("    ];",1)[0].split("= &[",1)[1]
    prefixes = [ast.literal_eval(q) for q in re.findall(r'^\s+(".*"),$',block,re.M)]
    if len(prefixes)!=144 or len(set(prefixes))!=144:
        raise ValueError("old Worker prefix literal table changed")
    originals = [item.encode() for item in prefixes]
    packed = b"".join(bytes([len(b)])+b for b in originals)+b"\0"
    native = SOURCE.read_text().split("fn wr_table(",1)[1].split("\nend",1)[0]
    words = re.findall(r'^  p(\d+):u64 = const\(\) \{"value":(\d+)\}\n'
                       r'  w\1:u64 = const\(\) \{"value":(\d+)\}$',native,re.M)
    expected_words = list(range(0,len(packed),8))
    if [(int(k),int(at)) for k,at,_ in words] != [(k,32768+k) for k in expected_words]:
        raise ValueError("native literal table missing, duplicated or out of order")
    if b"".join(int(word).to_bytes(8,"little") for _,_,word in words) != packed.ljust(len(words)*8,b"\0"):
        raise ValueError("native literal bytes differ from the original table")
    rows = [f"{prefix}0XABcd0123" for prefix in prefixes]
    rows += [
        "", "ordinary adapter log", "tx_hash=ABC1234", "tx_hash=0XAbCdEf12",
        "tx_hash="+("A"*128), "tx_hash="+("B"*129),
        "tx_hash=0xABCD1234; tx_hash:0xAAAA8888",
        "tx_hash:0xABCD1234; tx_hash=0xAAAA8888",
        "TX_HASH=0xABCD1234; tx_hash=0xAAAA8888",
        "tx_hash=bad-value; tx_hash=0xAAAA8888",
        "tx_hash=(0XFACE1234)", "tx_hash=【0XFACE1234】",
        "“tx–hash” ： 「0XBeEf5678」", "“tx–hash” ： 「ＢＥＥＦ５６７８」",
        "tx\u200b_hash = 0Xbeef0011", "tx\u061c_hash = 0Xbeef0011",
        "tx_hash=\ufeff\u2060\u034fXAbcd1234", "tx_hash=\u00a00XAbcd1234",
        "tx_hash=（\u00a00XAbcd1234）", "ｔｘ_hash:abcd1234",
        'log {"tx_hash"\u2028:\u202f"0XFFFFAC02"}', "log 🐙 tx_hash:0XFFFFAC02",
        "tx_hash=0xabcd1234X", "tx_hash=abcd1234\u2028detail",
        "tx_hash=<<\u00a0abcd1234>>", "tx_hash=‘abcd’1234",
        "tx_hash=abcd1234。", "tx_hash=abcd1234；",
        "x"*(8192-len(" tx_hash=ABCD1234"))+" tx_hash=ABCD1234",
        "k"*8192,
    ]
    return [s.encode() for s in rows]


def records(binary, root, name, frames=None):
    payload = None if frames is None else b"".join(raw.hex().encode()+b"\n" for raw in frames)
    got = subprocess.run([binary,"--exact",name,"--nocapture","--test-threads=1"],input=payload,
        cwd=root,env={**os.environ,"TRNM_TEST_CAPTURE_TX_RECEIPT":"1"},
        capture_output=True,timeout=45)
    if got.returncode or got.stderr or b"1 passed; 0 failed" not in got.stdout:
        raise ValueError((got.stdout+got.stderr).decode(errors="replace")[-18000:])
    prefix = CASE.encode()
    return [tuple(bytes.fromhex(token.decode()) for token in line.split(prefix,1)[1].split(b" ",1))
            for line in got.stdout.splitlines() if prefix in line]


def verify(test):
    from hia.tests import worker_attempt_transition_matrix as attempts
    from hia.tests import worker_persisted_ack_span as ack
    from hia.tests import worker_persisted_ack_slots as slots
    from hia.tests import worker_persisted_ack_live as live
    from hia.tests import worker_persisted_ack_frame as frame
    from hia.tests import worker_persisted_ack_typed as typed
    from hia.tests import worker_ack_publish_receipt as publish

    with tempfile.TemporaryDirectory(prefix="trnm-original-worker-tx-") as tmp:
        root = Path(tmp)
        main, overlay, unmodified_tests = prepare(root, attempts.LEAF.read_bytes(), ack_spans=True)
        binary = compile_worker(root)
        old_binary = sha256(binary.read_bytes()).hexdigest()
        vectors = corpus(main)
        generated = records(binary,root,"hia_worker_original_bounded_receipt_vectors",vectors)
        test.assertEqual([raw for raw,_ in generated],vectors)
        test.assertTrue(all(value == b"abcd0123" for _,value in generated[:144]))
        actual = []
        for name in OLD:
            traces = records(binary,root,name)
            test.assertTrue(traces)
            if name.startswith("tests::persisted_ack_"):
                test.assertGreaterEqual(len(traces),2)
            actual.extend(traces)
        test.assertTrue(any(b'"status": "accepted"' in raw and value==b"abcd1234" for raw,value in actual))
        test.assertTrue(any(b"'status': 'accepted'" in raw and value==b"facebeef" for raw,value in actual))
        attempts.verify(binary, root)
        ack.verify(binary, root)
        slots.verify(binary, root)
        live.verify(binary, root)
        frame.verify(binary, root)
        typed.verify(binary, root)
        publish.verify(binary, root)
        test.assertEqual((root/MAIN).read_bytes(),overlay)
        test.assertEqual((root/TESTS).read_bytes(),unmodified_tests)
        test.assertEqual(sha256(binary.read_bytes()).hexdigest(),old_binary)
    rows = generated + actual
    out = b"\xa5"*137
    scratch = b"\xc7"*36224
    compiled = {}
    for stock in ("direct","selfhost"):
        with NativeModule(SOURCE,byte_exports=("f0",),backend=stock) as native:
            test.assertEqual(native.exports,frozenset(DIRECT if stock=="direct" else {"f0"}))
            compiled[stock]=native.artifact_sha256
            specs = [("f0",(raw,out,scratch)) for raw,_ in rows]
            for result,(raw,receipt) in zip(native.call_many(specs,timeout=40),rows,strict=True):
                result.require_returned()
                expected=(len(receipt).to_bytes(2,"little")+receipt+out[2+len(receipt):]) if receipt else out
                test.assertEqual((result.value,result.arguments[:2]),
                                 (int(not receipt),[raw,expected]),repr(raw[:160]))
            for raw,output,arena in ((b"x"*8193,out,scratch),(b"\xff",out,scratch),
                                     (b"tx_hash=abcdef01",out[:129],scratch),
                                     (b"tx_hash=abcdef01",out,scratch[:-1])):
                declined = native.call("f0",(raw,output,arena)).require_returned()
                test.assertEqual((declined.value,declined.arguments),(2,[raw,output,arena]))
            test.assertEqual(sha256(native.library.read_bytes()).hexdigest(),native.artifact_sha256)
    print(json.dumps({"original_worker_receipt_oracle_sha256":old_binary,
        "original_worker_receipt_prefix_count":144,"worker_receipt_vectors_per_stock":len(generated),
        "worker_receipt_real_existing_capture_rows_per_stock":len(actual),
        "worker_receipt_existing_original_tests":len(OLD),"worker_receipt_stock_dso_sha256":compiled},
        sort_keys=True),flush=True)
