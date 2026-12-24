"""Ordinary typed requests; complete expected outputs come from the old object.

These routines marshal input only. They do not implement state transitions or
construct the output/error used by the C and C++ comparison clients.
"""
import struct


def string(value):
    raw = value.encode("utf-8")
    return struct.pack("<Q", len(raw)) + raw


def option(value, encode=string):
    return b"\0" if value is None else b"\1" + encode(value)


def record(value):
    raw = string(value["request_id"]) + struct.pack("<Q", value["task_id"])
    raw += b"".join(string(value[name]) for name in
                    ("channel", "user_id", "session_id", "text", "idempotency_key", "status"))
    raw += value["created_at_unix_ms"].to_bytes(16, "little")
    raw += option(value["assigned_worker"])
    raw += option(value["assigned_at_unix_ms"], lambda number: number.to_bytes(16, "little"))
    raw += b"".join(option(value[name]) for name in
                    ("model_output", "provider_request_id", "provenance_schema_version"))
    raw += option(value["llm_provenance"],
                  lambda provenance: b"".join(option(provenance[name]) for name in
                    ("provider", "model", "adapter", "agent_protocol", "compliance_profile")))
    raw += b"".join(option(value[name]) for name in
                    ("result_hash", "verifier_status", "resolution_code", "commit_tx_hash",
                     "reveal_tx_hash", "adapter_error"))
    return raw + option(value["reputation_delta"], lambda number: struct.pack("<i", number))


def sentinel(status="COMMIT_QUEUED", task=17):
    return {"request_id": "request\0链", "task_id": task, "channel": "fixture",
            "user_id": "user", "session_id": "session", "text": "text\n\r\t\"\\链",
            "idempotency_key": "once", "status": status, "created_at_unix_ms": (1 << 128) - 1,
            "assigned_worker": "worker", "assigned_at_unix_ms": 1 << 127,
            "model_output": "output\0", "provider_request_id": "provider",
            "provenance_schema_version": "v1", "llm_provenance": {
                "provider": "p", "model": "m", "adapter": "a", "agent_protocol": "proto",
                "compliance_profile": "policy"}, "result_hash": "result", "verifier_status": "old",
            "resolution_code": "old-reason", "commit_tx_hash": "old-commit",
            "reveal_tx_hash": "old-reveal", "adapter_error": "old-error", "reputation_delta": -(1 << 31)}


def request(records, target, commit, reveal, reason, task):
    wire = b"WJINGE01" + struct.pack("<Q", len(records)) + b"".join(record(row) for row in records)
    commit_raw = b"" if commit is None else commit.encode()
    reveal_raw = b"" if reveal is None else reveal.encode()
    reason_raw = reason.encode()
    flags = int(commit is not None) | (int(reveal is not None) << 1)
    return struct.pack("<8s11Q", b"WJIGFU01", 96, task, target, flags,
                       len(commit_raw), len(reveal_raw), len(reason_raw), len(wire), 0, 0, 0) \
        + commit_raw + reveal_raw + reason_raw + wire


def cases():
    rows = []

    def add(name, records, target=3, commit="commit\0链", reveal="reveal", reason="reason", task=17):
        rows.append({"name": name, "request": request(records, target, commit, reveal, reason, task),
                     "record_count": len(records),
                     "matching": sum(row["task_id"] == task for row in records), "target": target})

    for target in (3, 4, 6):
        for state in ("OPEN", "ASSIGNED", "COMMIT_QUEUED", "REVEAL_SUBMITTED", "REJECTED",
                      "FAILED_ADAPTER", "FAILED_SUBMISSION"):
            add("state-" + state + "-" + str(target), [sentinel(state)], target)
        add("empty-" + str(target), [], target)
        add("no-match-" + str(target), [sentinel("unknown", task=18)], target)
        add("unknown-" + str(target), [sentinel("unknown\0链")], target)
        add("duplicate-" + str(target), [sentinel(), sentinel("not-a-state", task=18), sentinel()], target)
        add("first-error-" + str(target), [sentinel("unknown"), sentinel("OPEN"), sentinel()], target)
    for bits in range(32):
        row = sentinel(" \u2000commit-queued\u202f ")
        for index, key in enumerate(row["llm_provenance"]):
            row["llm_provenance"][key] = "" if bits & (1 << index) else None
        add("provenance-" + str(bits), [row], (3, 4, 6)[bits % 3],
            None if bits & 1 else "", None if bits & 2 else "")
    absent = sentinel()
    for name in ("assigned_worker", "assigned_at_unix_ms", "model_output", "provider_request_id",
                 "provenance_schema_version", "llm_provenance", "result_hash", "verifier_status",
                 "resolution_code", "commit_tx_hash", "reveal_tx_hash", "adapter_error", "reputation_delta"):
        absent[name] = None
    add("all-absent", [absent], commit=None, reveal=None)
    add("full-task-id", [sentinel(task=(1 << 64) - 1)], task=(1 << 64) - 1)
    add("long-state", [sentinel("链" * 8192 + "\0unknown")])
    add("long-replacements", [sentinel()], commit="链" * 4096, reveal="r" * 4096, reason="why" * 8192)
    return rows


def write(path):
    rows = cases()
    raw = b"WIGTEST1" + struct.pack("<Q", len(rows))
    raw += b"".join(struct.pack("<4Q", len(row["request"]), row["record_count"],
                                row["matching"], row["target"]) + row["request"] for row in rows)
    path.write_bytes(raw)
    return [{key: value for key, value in row.items() if key != "request"}
            | {"request_bytes": len(row["request"])} for row in rows]
