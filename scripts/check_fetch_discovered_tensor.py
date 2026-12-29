#!/usr/bin/env python3
"""Positive, loopback-only two-file check. Pass trnm-cell and trnm-cell-discovery paths."""
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
from struct import pack
import subprocess
import sys
import tempfile
import time

PROFILE = "cell-provider-discovery-dev-v1"
TOOL = Path(__file__).with_name("fetch_discovered_tensor.py")
CACHE = dict(cache_max_bytes=1048576, cache_max_chunks=16, cache_max_manifests=8,
             cache_max_db_bytes=8388608)
NETWORK = {k: sha256(k.encode()).hexdigest() for k in ("namespace", "network", "parameters", "genesis")}
CONTEXT = {k: sha256(k.encode()).hexdigest() for k in ("base", "parent", "tokenizer", "layout", "runtime")}
CONTEXT["family"] = "float-fixture"


def check(value, label):
    if not value:
        raise ValueError(label)


def flags(opts):
    return [arg for name, value in opts.items() for arg in ("--" + name.replace("_", "-"), str(value))]


def execute(argv):
    p = subprocess.run(argv, capture_output=True, timeout=10)
    check(p.returncode == 0, f"failed: {Path(argv[0]).name}, status {p.returncode}")
    return json.loads(p.stdout)


def cli(program, cmd, **opts):
    return execute([program, cmd, *flags(opts)])


def prepare(base, cell, source):
    packed = []
    for idx, value in enumerate((1.0, 2.0)):
        header = json.dumps({f"w{idx}": {"dtype": "F32", "shape": [1], "data_offsets": [0, 4]}},
                            separators=(",", ":")).encode()
        header += b" " * (-len(header) % 8)
        raw = base / "tensor"
        raw.write_bytes(pack("<Q", len(header)) + header + pack("<f", value))
        packed.append(cli(cell, "pack", store=source, input=raw, chunk_bytes=16384, **CACHE, **CONTEXT))
        raw.unlink()
    members = [r["manifest"] for r in packed]
    size = sum(r["bytes"] for r in packed)
    tcr = base / "release"
    cli(cell, "prepare-release", store=source, manifests=",".join(members), output=tcr,
        overall_ms=5000, max_chunks=2, max_bytes=size, **CACHE)
    tcd, tmr, tmt, tma = (base / name for name in ("closure", "root", "contract", "model"))
    profile = sha256(b"fixture-layout").digest()
    wire = b"TCD1" + pack(">Q32sI", 1, profile, tcr.stat().st_size) + tcr.read_bytes()
    wire += pack(">HHHH", 2, 0, 1, 2)
    for idx, r in enumerate(packed):
        name = f"base/w{idx}.safetensors".encode()
        wire += pack(">H", len(name)) + name
        wire += pack(">B32s32sQH", 1, bytes.fromhex(r["manifest"]), bytes.fromhex(r["payload_sha256"]),
                     r["bytes"], 0)
    tcd.write_bytes(wire)
    closure = sha256(b"trnm.cell-dependency-closure.v1\0" + wire).hexdigest()
    root = cli(cell, "prepare-model-root", closure_file=tcd, closure=closure, parent_root_files="",
               output=tmr)["model_root"]
    contract = b"TMT1" + pack(">BB32sH", 1, 1, bytes.fromhex(root), 2)
    for idx in range(2):
        contract += pack(">HHH2sBBQ", idx, 1, 2, f"w{idx}".encode(), 1, 1, 1)
    tmt.write_bytes(contract)
    pin = sha256(b"trnm.cell-tensor-contract.v1\0" + contract).hexdigest()
    model = cli(cell, "prepare-tensor-model", model_root_file=tmr, model_root=root,
                tensor_contract_file=tmt, tensor_contract=pin, output=tma)["tensor_model"]
    pins = base / "pins.json"
    pins.write_text(json.dumps(dict(tensor_model=model, closure=closure, loader_profile=profile.hex(),
                                    loader_generation=1, required_roles=["base"], members=members, **CONTEXT)))
    return pins, tma, members, size


def listen(stack, program, **opts):
    cmd = [program, "serve", "--bind", "127.0.0.1:0", "--seconds", "5",
           "--max-connections", "4", "--request-ms", "1500", *flags(opts)]
    proc = stack.enter_context(subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE))
    address = json.loads(proc.stdout.readline())["address"]
    check(address.startswith("127.0.0.1:"), "loopback endpoint")
    return address, proc


def exercise(cell, discovery, base):
    source = base / "source"
    pins, tma, members, size = prepare(base, cell, source)
    common = dict(cell=cell, store=base / "destination", pins=pins, tensor_model_file=tma,
                  authentication_profile="content-cache-v1", overall_ms=5000, max_chunks=2, max_bytes=size, **CACHE)
    ctx = cli(discovery, "context-digest", profile=PROFILE, **CONTEXT)["cell_context"]
    key = base / "temporary-test-key"
    with os.fdopen(os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(os.urandom(32))
    owner = cli(discovery, "key-public", profile=PROFILE, secret_key_file=key)["owner"]
    with ExitStack() as stack:
        peer, server = listen(stack, cell, store=source, bounded_workers=2, announce_ready="true",
                              max_served_bytes=65536)
        check(json.loads(server.stdout.readline())["address"] == peer, "provider ready")
        port = peer.split(":")[1]
        seed, directory = listen(stack, discovery, profile=PROFILE, directory=base / "directory",
                                 scope="loopback-dev", ports=port, **NETWORK)
        ports = ",".join(sorted({port, seed.split(":")[1]}))
        for idx, manifest in enumerate(members):
            now = int(time.time())
            request = dict(profile=PROFILE, manifest=manifest, cell_context=ctx, owner=owner, **NETWORK)
            ad = base / "advertisement"
            cli(discovery, "sign", secret_key_file=key, endpoint=peer, sequence=idx + 1,
                issued_unix_seconds=now - 1, expires_unix_seconds=now + 120, record_output=ad, **request)
            cli(discovery, "announce", record=ad, bootstrap=seed, scope="loopback-dev", ports=ports,
                overall_ms=5000, request_ms=1500, parallelism=1, max_connections=4, max_bytes=65536,
                max_response_bytes=65536, **request)
            ad.unlink()
        key.unlink()
        # Single TCM1 per file, one query, one manifest and one chunk per member.
        # Give the two members exactly the connection and response limits they need.
        limit = size + 2 * (345 + 213 + len(CONTEXT["family"]) + 36 + 18)
        online = dict(discovery=discovery, discovery_profile=PROFILE, directory=base / "client",
                      bootstraps=seed, ports=ports, max_connections=6, max_response_bytes=limit, **NETWORK)
        marker = base / "online"
        first = execute([sys.executable, "-B", TOOL, "--loopback-dev", "--output", marker,
                         *flags(common), *flags(online)])
        check(marker.read_bytes() == tma.read_bytes() and first["total_connections"] == 6
              and first["total_response_bytes"] == limit and first["final"]["connection_attempts"] == 0,
              "single acquisition")
        check(all(not e["cached"] and e["providers"] == 1 for e in first["members"]), "both discovered")
        sent, _ = server.communicate(timeout=6)
        seed_report, _ = directory.communicate(timeout=6)
        check(server.returncode == directory.returncode == 0 and json.loads(seed_report)["connections"] == 4
              and json.loads(sent)["sent_response_bytes"] + 690 == limit, "both servers finished")
    reopened = base / "reopened"
    last = execute([sys.executable, "-B", TOOL, "--offline", "--output", reopened, *flags(common)])
    check(reopened.read_bytes() == tma.read_bytes() and all(e["cached"] for e in last["members"])
          and last["total_connections"] == last["total_response_bytes"] == last["final"]["downloaded_bytes"] == 0,
          "offline complete")
    return dict(members=len(members), payload=size, response_bytes=limit, online_connections=6,
                final_connections=0, offline_connections=0, output_matches=True)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: check_fetch_discovered_tensor.py TRNM_CELL TRNM_CELL_DISCOVERY")
    with tempfile.TemporaryDirectory() as workspace:
        print(json.dumps(exercise(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(workspace))))
