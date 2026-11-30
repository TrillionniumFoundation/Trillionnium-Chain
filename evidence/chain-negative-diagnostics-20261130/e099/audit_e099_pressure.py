#!/usr/bin/env python3
"""Recompute exact e099 retained pressure facts; no native gate is rerun."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import tarfile
if not __debug__:
    raise RuntimeError("optimized mode is unsupported")
HEAD = "e0991042067e775e90ad9604a4bf1890b8cdc754"
TREE = "0c46be992070170f9f40d12832287591eceeb163"
PINS = {
    "x64": {
        "report": "68014b47323d415de8cf5ec58392bc3b457f8c66cd10978f8fedf3c46ded2a63",
        "manifest": "85b6ebc8074d72c8e39bec10a896e52737bedf0ec27fad50c02e3731c83e49d2",
        "accepted_pages": 1, "cached_refusals": 386,
    },
    "arm64": {
        "report": "b85870c7e1d9291a88088e1a8a65a4087ba137631717fb1fb070446285ccac07",
        "manifest": "31834b49aa7449ce7bb3dea8457ab8f8f3be88469b7158b40fb1e0b964be1458",
        "accepted_pages": 5, "cached_refusals": 461,
    },
}
def need(value, message):
    if not value:
        raise ValueError(message)
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", type=Path, default=Path(__file__).with_name("E099_RAW_MANIFEST.json"))
    args = p.parse_args()
    declaration = json.loads(args.manifest.read_bytes())
    need(declaration["schema"] == "e099-pressure-retained-raw-v1", "manifest schema")
    name = declaration["archive"]["path"]
    need(Path(name).name == name, "archive basename")
    raw = (args.manifest.parent / name).read_bytes()
    need(len(raw) == declaration["archive"]["bytes"] and sha(raw) == declaration["archive"]["sha256"], "archive identity")
    expected = {r["path"]: r for r in declaration["archive"]["members"]}
    need(len(expected) == len(declaration["archive"]["members"]) <= 32, "member roster")
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tar:
        for item in tar:
            need(item.isfile() and Path(item.name).name == item.name and item.name in expected
                 and item.name not in files, "unreviewed archive member")
            need(item.size == expected[item.name]["bytes"] and item.size <= 128 * 1024 * 1024, "raw member size")
            data = tar.extractfile(item).read(item.size + 1)
            need(len(data) == item.size and sha(data) == expected[item.name]["sha256"], "raw member identity")
            files[item.name] = data
    need(set(files) == set(expected), "missing archive member")
    results = []
    for arch, pin in PINS.items():
        rb, mb = files[arch + "_confirmation_report.json"], files[arch + "_manifest.json"]
        need(sha(rb) == pin["report"] and sha(mb) == pin["manifest"], "independent exact report pins")
        m, r = json.loads(mb), json.loads(rb)
        need(m["source_before"] == m["source_after"] and m["source_before"]["commit"] == HEAD
             and m["source_before"]["tree"] == TREE, "source epoch")
        need(m["files"]["confirmation/report.json"] == sha(rb)
             and m["confirmation_observation"]["sha256"] == sha(rb), "source/report binding")
        modes = {x["mode"]: x for x in r["phases"]}
        need(len(modes) == 2, "phase roster")
        baseline, pressure = modes["attack-free-baseline"], modes["from-zero-pressure"]
        need(baseline["client_confirmed_transactions"] == 1 and pressure["client_confirmed_transactions"] == 0,
             "original confirmation outcomes")
        need(type(pressure["workers"]) is int and pressure["workers"] == 16
             and type(pressure["requested_window_ns"]) is int
             and pressure["requested_window_ns"] == 4_000_000_000, "unchanged pressure/window")
        pages = pressure["independent_history_page_replay"]
        need(len(pages) == pin["accepted_pages"] + 1
             and sum(x["replay_accepted"] is True for x in pages) == pin["accepted_pages"], "page outcomes")
        last = pages[-1]["native_import_observation"]
        phases = {x["phase"]: x for x in last["packets"][0]["phases"]}
        need(phases["work"]["started"] is True and phases["work"]["accepted"] is False
             and phases["work"]["error_code"] == "PUBLIC_REQUEST_DEADLINE"
             and phases["commit"]["started"] is False, "actual failed Work before Commit")
        obs = pressure["observations"]
        need(obs["records_not_retained"] == 0 and obs["measurement_failures"] == 0
             and obs["counter_overflow"] is False, "request observation coverage")
        cached = sum(((x.get("work_rejection") or {}).get("cache") or {}).get("cached_rejection_returned") is True
                     for x in obs["records"])
        need(cached == pin["cached_refusals"], "actual cache hit count")
        table = []
        for page in pages:
            value = page["native_import_observation"]
            w = next(x for x in value["packets"][0]["phases"] if x["phase"] == "work")
            h = next(x["calls"] for x in value["host_checkpoint_attribution"]["buckets"] if x["owner_phase"] == "work")
            table.append({"history_call_index": page["history_call_index"], "accepted": page["replay_accepted"],
                          "work_wall_ns": w["wall_ns"], "work_calling_thread_cpu_ns": w["thread_cpu_ns"],
                          "nested_host_calls": h["calls_started"], "nested_host_calling_thread_cpu_ns": h["thread_cpu_ns"]})
        results.append({"arch": arch, "report_sha256": sha(rb), "baseline_confirmed": 1, "pressure_confirmed": 0,
                        "accepted_pages": pin["accepted_pages"], "cached_refusals": cached,
                        "failed_phase": "work", "failed_commit_not_entered": True, "work_and_nested_host": table})
    print(json.dumps({"schema": "e099-pressure-retained-audit-v1", "source": HEAD, "tree": TREE,
                      "archive_members_rehashed": len(files), "architectures": results,
                      "native_gate_reexecuted": False, "original_pressure_gate_closed": False,
                      "remote_execution_authenticated_by_this_parser": False,
                      "cpu_scope_note": "Work/Host intervals are nested; parent kernel counters and client CPU are separate scopes, never summed here."},
                     indent=2))
if __name__ == "__main__":
    main()
