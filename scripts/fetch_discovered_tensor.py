#!/usr/bin/env python3
"""Fill one pinned tensor cache via finite local discovery, then verify offline.

Use only trusted operator files, binaries and directories. This development
adapter grants no selection, signing, custody, payment or execution authority.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time

CONTEXT = ("family", "base", "parent", "tokenizer", "layout", "runtime")
ROLES = ("base", "tokenizer", "preprocessor", "adapter", "router", "configuration")
CACHE = ("cache_max_bytes", "cache_max_chunks", "cache_max_manifests", "cache_max_db_bytes")
NETWORK = ("namespace", "network", "parameters", "genesis")
PROFILES = ("cell-provider-discovery-dev-v1", "cell-provider-discovery-pq-v2")
MISSING = b"cell: no configured peer supplied the pinned bytes"
MAX_TMA = 2 * 1024 * 1024 + 565


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def unique_fields(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON field")
    return result


def bounded(path, limit):
    require(stat.S_ISREG(path.lstat().st_mode), "regular file required")
    with path.open("rb") as source:
        data = source.read(limit + 1)
    require(0 < len(data) <= limit, "metadata length")
    return data


def identity(kind, wire):
    return hashlib.sha256(b"trnm.cell-" + kind.encode() + b".v1\0" + wire).hexdigest()


class Reader(io.BytesIO):
    """Extract routing inputs only. The Rust CLI checks the actual wire formats."""

    def take(self, size):
        data = self.read(size)
        require(len(data) == size, "short metadata")
        return data

    def number(self, size):
        return int.from_bytes(self.take(size), "big")


def parse_members(closure, pins):
    data = Reader(closure)
    require(data.take(4) == b"TCD1" and data.number(8) == pins["loader_generation"]
            and data.take(32).hex() == pins["loader_profile"], "loader context")
    release = Reader(data.take(data.number(4)))
    require(release.take(4) == b"TCR1" and release.take(release.number(1)).decode("ascii") == pins["family"],
            "release family")
    for key in CONTEXT[1:]:
        require(release.take(32).hex() == pins[key], "context mismatch: " + key)
    count = release.number(4)
    require(1 <= count <= 256 and count == len(pins["members"]), "release member count")
    ids = [release.take(32).hex() for _ in range(count)]
    require(not release.read() and ids == sorted(set(pins["members"])), "explicit member set")
    data.take(2 * data.number(2))
    require(data.number(2) == count, "closure member count")
    members = {}
    roles = set()
    for _ in range(count):
        data.take(data.number(2))  # No local path comes from the release.
        role = data.number(1)
        require(1 <= role <= len(ROLES), "closure role")
        roles.add(ROLES[role - 1])
        manifest = data.take(32).hex()
        members[manifest] = (data.take(32).hex(), data.number(8))
        data.take(2 * data.number(2))
    require(not data.read() and sorted(members) == ids, "closure membership")
    require(set(pins["required_roles"]) <= roles, "missing owner role")
    return members


class Budget:
    def __init__(self, options):
        self.deadline = time.monotonic() + options.overall_ms / 1000
        self.connections = options.max_connections
        self.response = options.max_response_bytes

    def remaining(self):
        ms = int(1000 * (self.deadline - time.monotonic()))
        require(ms >= 10, "overall deadline reached")
        return ms

    def call(self, executable, command, **options):
        argv = [executable, command]
        for key, value in options.items():
            argv.extend(["--" + key.replace("_", "-"), str(value)])
        result = subprocess.run(argv, capture_output=True, timeout=self.remaining() / 1000)
        if result.returncode:
            if command == "verify" and result.returncode == 1 and result.stderr.strip() == MISSING:
                return None
            raise ValueError(f"{command} failed with status {result.returncode}")
        doc = json.loads(result.stdout, object_pairs_hook=unique_fields)
        for key in ("selection_authority", "use_authority", "payment_authority", "custody_authority"):
            require(doc.get(key, False) is False, "unexpected authority")
        return doc

    def charge(self, receipt):
        attempts = receipt["connection_attempts"]
        received = receipt["received_response_bytes"]
        require(0 <= attempts <= self.connections and 0 <= received <= self.response, "aggregate budget")
        self.connections -= attempts
        self.response -= received


def prepare(args, pins, work, budget):
    raw = bounded(args.tensor_model_file, MAX_TMA)
    require(identity("tensor-model-manifest", raw) == pins["tensor_model"], "owner TMA1 pin")
    data = Reader(raw)
    require(data.take(4) == b"TMA1", "tensor wire format")
    root = data.take(data.number(4))
    contract = data.take(data.number(4))
    require(not data.read(), "trailing metadata")
    r = Reader(root)
    require(r.take(4) == b"TMR1", "model wire format")
    closure = r.take(r.number(4))
    require(identity("dependency-closure", closure) == pins["closure"], "owner closure pin")
    members = parse_members(closure, pins)
    require(sum(n for _, n in members.values()) <= args.max_bytes, "aggregate declared payload")
    require(len(members) <= args.max_chunks, "at least one chunk required per member")
    tmr, tmt, tma = (work / name for name in ("root", "contract", "model"))
    tmr.write_bytes(root)
    tmt.write_bytes(contract)
    receipt = budget.call(args.cell, "prepare-tensor-model", model_root_file=tmr,
                          model_root=identity("model-release-root", root), tensor_contract_file=tmt,
                          tensor_contract=identity("tensor-contract", contract), output=tma)
    require(receipt["tensor_model"] == pins["tensor_model"] and tma.read_bytes() == raw,
            "native metadata reconstruction")
    return members, tma


def acquire(args, budget, pins, members, cache, work):
    context = {key: pins[key] for key in CONTEXT}
    profile = args.discovery_profile
    cell_context = None
    accounting = []
    for manifest, (payload, size) in members.items():
        present = budget.call(args.cell, "verify", store=args.store, manifest=manifest, **cache)
        if present is not None:
            require((present["manifest"], present["payload_sha256"], present["bytes"]) ==
                    (manifest, payload, size), "cached member identity")
            accounting.append(dict(manifest=manifest, cached=True))
            continue
        require(not args.offline, "member unavailable offline")
        require(budget.connections > 0 and budget.response > 0, "aggregate discovery budget exhausted")
        if cell_context is None:
            cell_context = budget.call(args.discovery, "context-digest", profile=profile,
                                       **context)["cell_context"]
        extra = {"pq_keys_file": args.pq_keys_file} if args.pq_keys_file else {}
        network = {k: getattr(args, k) for k in NETWORK}
        dest = work / "member"
        left = budget.remaining()
        fetched = budget.call(
            args.discovery, "fetch", profile=profile, store=args.store, directory=args.directory,
            manifest=manifest, cell_context=cell_context, bootstraps=args.bootstraps,
            scope="loopback-dev", ports=args.ports, overall_ms=left, request_ms=min(args.request_ms, left),
            parallelism=args.parallelism, max_bytes=size, max_connections=budget.connections,
            max_response_bytes=budget.response, output=dest, **cache, **network, **extra)
        budget.charge(fetched)  # Already includes discovery. No retry on failed CLI calls.
        require(fetched["manifest"] == manifest and fetched["bytes"] == dest.stat().st_size == size,
                "fetched member identity")
        hasher = hashlib.sha256()
        with dest.open("rb") as file:
            while chunk := file.read(1024 * 1024):
                budget.remaining()
                hasher.update(chunk)
        require(hasher.hexdigest() == payload, "materialized member digest")
        dest.unlink()
        accounting.append(dict(manifest=manifest, cached=False, providers=len(fetched["discovered_providers"]),
                               connections=fetched["connection_attempts"], responses=fetched["received_response_bytes"],
                               directory_responses=fetched["discovery"]["received_response_bytes"]))
    return accounting


def fetch(args):
    budget = Budget(args)
    pins = json.loads(bounded(args.pins, 65536), object_pairs_hook=unique_fields)
    require(isinstance(pins, dict) and set(pins) == set(CONTEXT) | {"tensor_model", "closure", "loader_generation", "loader_profile",
                                        "required_roles", "members"}, "exact operator pin fields required")
    require(isinstance(pins["members"], list) and isinstance(pins["required_roles"], list)
            and 0 < len(pins["required_roles"]) == len(set(pins["required_roles"]))
            and type(pins["loader_generation"]) is int, "operator list or generation format")
    cache = {k: getattr(args, k) for k in CACHE}
    require(not os.path.lexists(args.output), "output must be absent")
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        work = Path(tmp)
        members, model = prepare(args, pins, work, budget)
        reports = acquire(args, budget, pins, members, cache, work)
        marker = work / "complete"
        expected = {k: v for k, v in pins.items() if k not in ("members", "required_roles")}
        left = budget.remaining()
        final = budget.call(
            args.cell, "fetch-tensor-model", tensor_model_file=model, authentication_profile=args.authentication_profile,
            store=args.store, required_roles=",".join(pins["required_roles"]), peers="", output=marker,
            overall_ms=left, request_ms=min(left, args.request_ms), max_bytes=args.max_bytes,
            max_chunks=args.max_chunks, max_connections=1, max_response_bytes=0, parallelism=1, **expected, **cache)
        require(final["received_response_bytes"] == final["connection_attempts"] == final["downloaded_bytes"] == 0,
                "final step must be cache only")
        require(final["tensor_model"] == pins["tensor_model"] and marker.read_bytes() == model.read_bytes()
                and final["selection_authority"] is final["use_authority"] is False, "completion marker")
        budget.remaining()
        os.link(marker, args.output)  # Same filesystem, create only. Never selects CURRENT.
    return dict(schema="trnm.experimental.discovery_tensor.v1", members=reports,
                total_connections=args.max_connections - budget.connections,
                total_response_bytes=args.max_response_bytes - budget.response, final=final)


def arguments():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for key in ("cell", "pins", "tensor-model-file", "store", "output"):
        p.add_argument("--" + key, type=Path, required=True)
    for key in (*CACHE, "max_bytes", "max_chunks", "overall_ms"):
        p.add_argument("--" + key.replace("_", "-"), type=int, required=True)
    p.add_argument("--request-ms", type=int, default=1500)
    p.add_argument("--parallelism", type=int, choices=range(1, 5), default=2)
    p.add_argument("--authentication-profile", choices=["content-cache-v1"], required=True)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--offline", action="store_true")
    mode.add_argument("--loopback-dev", action="store_true")
    p.add_argument("--discovery-profile", choices=PROFILES)
    for key in ("discovery", "directory", "pq-keys-file"):
        p.add_argument("--" + key, type=Path)
    for key in (*NETWORK, "bootstraps", "ports"):
        p.add_argument("--" + key)
    p.add_argument("--max-connections", type=int, default=0)
    p.add_argument("--max-response-bytes", type=int, default=0)
    a = p.parse_args()
    require(10 <= a.request_ms <= 30000 and 10 <= a.overall_ms <= 86400000, "time limits")
    require(all(0 < getattr(a, k) < 2**64 for k in (*CACHE, "max_bytes", "max_chunks")), "cache or release limits")
    fields = [a.discovery, a.discovery_profile, a.directory, a.bootstraps, a.ports,
              *(getattr(a, k) for k in NETWORK)]
    if a.offline:
        require(not any([*fields, a.pq_keys_file, a.max_connections, a.max_response_bytes]),
                "offline mode takes no network options")
    else:
        require(all(fields) and 1 <= a.max_connections <= 100000 and 1 <= a.max_response_bytes <= 512 * 2**30,
                "explicit discovery settings and aggregate budgets required")
        require(all(re.fullmatch("[a-f0-9]{64}", getattr(a, k)) for k in NETWORK), "lowercase network pins")
        require(bool(a.pq_keys_file) == (a.discovery_profile == PROFILES[1]), "explicit roster only for pq-v2")
        a.discovery = a.discovery.resolve(strict=True)
    a.cell = a.cell.resolve(strict=True)
    return a


if __name__ == "__main__":
    try:
        print(json.dumps(fetch(arguments()), sort_keys=True))
    except subprocess.TimeoutExpired:
        print("discovered tensor: command deadline reached", file=sys.stderr)
        sys.exit(1)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(f"discovered tensor: {exc}", file=sys.stderr)
        sys.exit(1)
