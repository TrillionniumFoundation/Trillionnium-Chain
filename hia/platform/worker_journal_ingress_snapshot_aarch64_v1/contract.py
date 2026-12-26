"""Fixed Linux AArch64 Ingress Snapshot v3 callable composition.

The five business programs retain their complete original Core. The explicit
borrowed entry uses actual slice extents; the compiler and shared bounded API
remain unchanged. This module authenticates artifacts, not test execution.
"""
from pathlib import Path
import hashlib
import json
import stat
import struct

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
OWNER = {"bytes": 68952, "sha256": "6f7b76222bd9d1dd9ef573ce24ededa3e89bfc9cbb981d0d3ec3774b0a424ce9"}
READER = {"bytes": 61440, "sha256": "fd8188e7e3ff1c70b32eb39a4aed9efe0073dabaf53ccf882438418ee7fc1e41"}
VALIDATOR = {"bytes": 33712, "sha256": "d48c7d6df4ac714f580aa4966bfbef187244731a08ac2adaa5b02c7ddc450c19"}
ENTRY_MODULE = "hia/platform/worker_decisions_aarch64_v1/borrowed_extents.py"
ENTRY_IDENTITY = {"bytes": 20094, "sha256": "6ba169855e08db6c51dbc893cb87799e9e0965427aa4dd3963076ffc5d2a7e15"}
ENTRY_PROFILE = "trnm.worker-decisions.aarch64-rust-slice-extent.v1"
REFERENCE_PROFILE = "hepta.hia.program.direct-linux-aarch64-borrowed-bytes-main-reference.v1"
OPERATIONS = {
    "wjt_plan": {
        "source": "hia/src/worker_agent/journal_lines_plan.hepta",
        "source_identity": {
            "bytes": 12008,
            "sha256": "5e54a2c124e9a9bd2e68a18e33245d4bb345b07ec6866e01b3ec45647a810612"
        },
        "object": {
            "bytes": 22880,
            "sha256": "e67e876370de1777f88ddea21556495db5c4f68c385639fe499d6c8967031ff9"
        },
        "bounded_object": {
            "bytes": 22856,
            "sha256": "48fe81b910c6caac4df16277ba869732c3f7a3d82568d3a8e9d24a3f913b7f35"
        },
        "core_file": {
            "bytes": 142745,
            "sha256": "d0631860e4deecf10763aa305cea49b55ac883a5095256bc0f1203c19c9bc08f"
        },
        "defined": [
            "f0"
        ],
        "undefined": [
            "abort"
        ]
    },
    "wjt_ack": {
        "source": "hia/src/worker_agent/journal_ack_record_decode.hepta",
        "source_identity": {
            "bytes": 71098,
            "sha256": "b41135f5f0b7f95e807df2a6492d82f5191d21c5dc7af771e7a886761922bde1"
        },
        "object": {
            "bytes": 347544,
            "sha256": "342335bf186f57139bdcc865a16066991dbd792515997de7b7be0396da745e5a"
        },
        "bounded_object": {
            "bytes": 347520,
            "sha256": "60c36d9e7d71ee01f6f2d73b02e50c1ccb1ba1c635cd85d6b8a1ba96238c3667"
        },
        "core_file": {
            "bytes": 1719391,
            "sha256": "432219121d9ae989ae08d7a351cb6a413d421d1af65d4c53531c1047cb6ba00a"
        },
        "defined": [
            "f0",
            "fp64_div",
            "fp64_exponent",
            "fp64_from_u64",
            "fp64_jam",
            "fp64_mantissa",
            "fp64_mul",
            "fp64_pack",
            "fp64_product_high",
            "fp64_product_low",
            "jf_fixup",
            "jf_pow10_hi",
            "jf_pow10_lo",
            "jf_pow10_m"
        ],
        "undefined": [
            "abort",
            "memcpy"
        ]
    },
    "wjt_ingress": {
        "source": "hia/src/worker_agent/journal_ingress_record_decode.hepta",
        "source_identity": {
            "bytes": 209607,
            "sha256": "b38b44d071ca78d6a015b07cdd67c6d9c8cb10a8298d5dea025c5e1ed849ca14"
        },
        "object": {
            "bytes": 547032,
            "sha256": "0bf5e7b4ed7157174b5b13af4d6040b64ac8cb360f882d58e6932a268054146a"
        },
        "bounded_object": {
            "bytes": 547008,
            "sha256": "128b396a57eb2a4d160746f104b612dfde5d252371fe5cd7b0cdaad2e536c7af"
        },
        "core_file": {
            "bytes": 2910353,
            "sha256": "fc4fa0fd5c3b02abd1c8c358e957d2682d0a6f26d7ce9a9c6aa370ec4af61784"
        },
        "defined": [
            "f0",
            "fp64_div",
            "fp64_exponent",
            "fp64_from_u64",
            "fp64_jam",
            "fp64_mantissa",
            "fp64_mul",
            "fp64_pack",
            "fp64_product_high",
            "fp64_product_low",
            "jf_fixup",
            "jf_pow10_hi",
            "jf_pow10_lo",
            "jf_pow10_m"
        ],
        "undefined": [
            "abort",
            "memcpy"
        ]
    },
    "wjt_digest": {
        "source": "hia/src/worker_agent/journal_snapshot_digest.hepta",
        "source_identity": {
            "bytes": 2717,
            "sha256": "8dcb64fbb26a3a8bb3ee052b5fd830718608fa795f5eb706cde5840f9505a9ad"
        },
        "object": {
            "bytes": 106752,
            "sha256": "57290f62a2af75b612b9aa50a018e4e0e84c350e3845de7dc941aaf7f4ca5770"
        },
        "bounded_object": {
            "bytes": 106728,
            "sha256": "d64c98d490b2f1e4d7a03ddc110aa8990ed5bae84998b167bbf9406814ecc400"
        },
        "core_file": {
            "bytes": 726156,
            "sha256": "79f034b52f7cfc1f317f517a97c261fa89e5af148071f693d81171a2678989e1"
        },
        "defined": [
            "f0",
            "tr_sha_rotr"
        ],
        "undefined": [
            "abort",
            "memset"
        ]
    },
    "wjt_capture": {
        "source": "hia/platform/worker_journal_ingress_snapshot_v2/capture.hepta",
        "source_identity": {
            "bytes": 8711,
            "sha256": "eb6fb01a9d60ef3695fb13421b1e08df6981f6d631a96fd51497f6362f0f1edc"
        },
        "object": {
            "bytes": 10376,
            "sha256": "e33f695d709c2cef269c9d19676e5f90dfca83a3fee130e82a87fa219dd5fcb2"
        },
        "bounded_object": {
            "bytes": 10352,
            "sha256": "8f992267301bc2b58349d982ebdb62ed42a61bfb37a20a77c4fa08bd78e9c76a"
        },
        "core_file": {
            "bytes": 74469,
            "sha256": "53d38d68f551a7f54c121a345670c8c082186b9b218228d959072a67abc0e842"
        },
        "defined": [
            "f0"
        ],
        "undefined": [
            "abort",
            "memcpy"
        ]
    }
}
PUBLIC_SYMBOLS = [
    "trnm_worker_journal_ingress_snapshot_diagnostic_context_v3",
    "trnm_worker_journal_ingress_snapshot_diagnostic_release_v3",
    "trnm_worker_journal_ingress_snapshot_diagnostic_view_v3",
    "trnm_worker_journal_ingress_snapshot_digest_v3",
    "trnm_worker_journal_ingress_snapshot_metadata_v3",
    "trnm_worker_journal_ingress_snapshot_read_v3",
    "trnm_worker_journal_ingress_snapshot_record_v3",
    "trnm_worker_journal_ingress_snapshot_release_v3",
    "trnm_worker_journal_ingress_snapshot_utf8_context_v3",
    "trnm_worker_journal_ingress_snapshot_utf8_release_v3",
    "trnm_worker_journal_ingress_snapshot_utf8_view_v3",
    "trnm_worker_journal_ingress_snapshot_view_v3"
]
RX_BYTES, RW_BYTES = 57344, 4096
MAX_RAW_BYTES = 64 * 1024 * 1024
MAX_RECORDS = 100000


def need(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def jb(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def read(path):
    path = Path(path)
    before = path.lstat()
    need(path.is_absolute() and path.resolve() == path and stat.S_ISREG(before.st_mode)
         and before.st_nlink == 1, "Independent canonical regular input required")
    raw = path.read_bytes()
    after = path.lstat()
    need(all(getattr(before, name) == getattr(after, name)
             for name in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")),
         "Input changed during complete read")
    return raw


def exact(raw, expected, name):
    need(identity(raw) == expected, "Complete artifact differs: " + name)
    return raw


def sources():
    paths = {row["source"] for row in OPERATIONS.values()} | {ENTRY_MODULE}
    paths.update(p.relative_to(ROOT).as_posix() for p in HERE.rglob("*") if p.is_file())
    result = {}
    for name in sorted(paths):
        path = ROOT / name
        result[name] = {"identity": identity(read(path)), "mode": stat.S_IMODE(path.stat().st_mode)}
    for row in OPERATIONS.values():
        need(result[row["source"]] == {"identity": row["source_identity"], "mode": 0o644},
             "Original business source changed")
    need(result[ENTRY_MODULE] == {"identity": ENTRY_IDENTITY, "mode": 0o644},
         "Explicitly reused entry implementation changed")
    return result


def inspect_reader(raw):
    exact(raw, READER, "actual HIA reader image")
    h = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    need(h == (b"\x7fELF\x02\x01\x01" + bytes(9), 3, 183, 1, 0, 64, 0, 0, 64, 56, 3, 0, 0, 0),
         "Callable reader ELF header")
    segments = [struct.unpack_from("<IIQQQQQQ", raw, 64 + 56*i) for i in range(3)]
    need(segments == [(1, 5, 0, 0, 0, RX_BYTES, RX_BYTES, 4096),
                      (1, 6, RX_BYTES, RX_BYTES, RX_BYTES, RW_BYTES, RW_BYTES, 4096),
                      (0x6474E551, 6, 0, 0, 0, 0, 0, 16)] and not any(raw[RX_BYTES:]),
         "Reader RX/RW geometry and non-executable stack")
    exact(raw[8192:8192+VALIDATOR["bytes"]], VALIDATOR, "complete original reader validator")
    return {"image": READER, "rx_bytes": RX_BYTES, "rw_bytes": RW_BYTES, "entry": 0}


def inspect_owner(raw, reader):
    from .elf_binding import elf
    exact(raw, OWNER, "actual HIA owner object")
    inspect_reader(reader)
    h, sections, symbols, relocations = elf(raw)
    need(h[1] == 1 and h[4] == 0, "Relocatable owner object")
    rx, rw = sections[".wjt_read_rx"], sections[".wjt_read_rw"]
    need(rx["flags"] == 6 and rw["flags"] == 3
         and rx["size"] == RX_BYTES and rw["size"] == RW_BYTES,
         "Owner embedded reader geometry")
    need(raw[rx["offset"]:rx["offset"]+RX_BYTES]
         + raw[rw["offset"]:rw["offset"]+RW_BYTES] == reader,
         "Complete actual HIA reader embedded in actual HIA owner")
    return {"owner": OWNER, "reader": READER, "relocation_count": len(relocations)}


def verify_operation(role, raw, receipt, core_raw, reference, reference_receipt):
    from hia.platform.worker_decisions_aarch64_v1 import borrowed_extents as entry
    need(role in OPERATIONS, "Unknown Ingress operation")
    expected = OPERATIONS[role]
    exact(read(ROOT / expected["source"]), expected["source_identity"], "original business source")
    exact(read(ROOT / ENTRY_MODULE), ENTRY_IDENTITY, "explicit actual-slice entry")
    exact(raw, expected["object"], role)
    exact(reference, expected["bounded_object"], role + " original bounded reference")
    exact(core_raw, expected["core_file"], role + " original Core")
    need(receipt["profile"] == ENTRY_PROFILE == entry.PROFILE
         and reference_receipt["profile"] == REFERENCE_PROFILE
         and reference_receipt["foreign_buffer_exports"] == [["f0", 1 << 20]]
         and receipt["foreign_buffer_exports"] == [["f0", "actual Rust slice extents"]]
         and receipt["entry_contract"] == entry.entry_contract(), "Explicit entry contracts differ")
    need({"bytes": receipt["artifact_bytes"], "sha256": receipt["artifact_sha256"]} == expected["object"]
         and {"bytes": reference_receipt["artifact_bytes"], "sha256": reference_receipt["artifact_sha256"]} == expected["bounded_object"],
         "Complete receipt/artifact identities differ")
    core = json.loads(core_raw)
    canonical = json.dumps(core, sort_keys=True, separators=(",", ":")).encode()
    need(identity(canonical)["sha256"] == receipt["core_sha256"] == reference_receipt["core_sha256"],
         "Complete original Core identity differs")
    need(receipt["chain_migration"]["source_sha256"] == expected["source_identity"]["sha256"]
         and receipt["binary_inventory"] == {"defined": expected["defined"], "undefined": expected["undefined"]},
         "Original business source and full symbol inventory differ")
    need(receipt["bounded_reference"]["object"] == expected["bounded_object"]
         and receipt["bounded_reference"]["receipt"] == identity(jb(reference_receipt)),
         "Entire original reference receipt differs")
    proof = entry.preserve_core_and_helpers(reference, raw)
    need(proof == receipt["entry_preservation"]
         and receipt["claims"]["original_core_and_other_wrappers_preserved"] is True
         and receipt["claims"]["shared_bounded_api_modified"] is False,
         "Every unchanged original Core/helper instruction and relocation must match")
    return proof
