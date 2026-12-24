"""Strict, research-only validation of a pinned Linux replay. Never issues FinalUse."""
from dataclasses import dataclass
from statistics import median

import hepta_g4_trial_bridge as bridge
import public_observed as history
import replay_cell_panel as panel_io
import useful_learning_gate as gate
from useful_learning_gate import COST_FIELDS, digest, require


NS = "trajectory-useful-learning/local-meter-readback-v1"
PLAN = "cbe3ef325a8b5443cd3ac1f220fa081de4009317"
PROTOCOL = "bce45f0a9c2fb64ee5e9e23fd7a2d2fe34244da76ffb8d531006d6e3c574eeb7"
HEPTA = "b1fc655aa2f0371196f6ce69c39ca9456bae032e"
LOCAL = "86e4a5879c919439d6a83f80d860f0c80129e750"
TREE = "3854755a404e966fd20cb74f3993aa2122d23724"
LIMITS = "2b360cbb06735b98e89cffba779c44ce6c9f3f12e96925e22206b0d70ffe6c9d"
METER = "6908e6a956a835f2acf295041267ba6f1b4a0b3c9598783fdcf0c3d126e3c85c"
WORKER = "1cc83929586d4cb9cf0fd97ce5cd839b01be4250e4e101dc752ea239812c6c01"
BINS = {
    "head_contract_merge": "1f5098568cffbb3c0de96063686229b9d1fd921517a3d015c1584b7f943e84fe",
    "native_route": "1d1f75b7f22a2d3803104dc6d5ad85cd743cf9edb0f9ef79fcc4e5b6bca2b1fe",
    "replay": "08938b55fdc4cd150ac7282fdc2bee10c6bd20c74a0484af0afcdd3072855b35",
}
PINS = history.prior.PINS
LIMIT = 2**63-1
ROUNDS = (1, 2, 3)
COVERAGE = ("read-and-fit-eight-heads", "read-back-six-routes-and-check",
            "max-of-two-routed-p95-with-sync", "fourteen-pipe-pairs",
            "sum-of-self-and-largest-waited-child-linux-peaks", "seven-file-payloads-ceil-total")
REQUEST_BYTES = (222754, 539420, 229086, 311259, 911868, 2146931, 989043, 1158868,
                 90938, 91391, 96197, 252245, 252237, 257188)
REPLY_BYTES = (52468, 58116, 42206, 53128, 63535, 66899, 49133, 60531)
FILES = [(d+"-"+k, 32*n) for d, n in (("airline",649), ("retail",1881))
         for k in ("parent","reference","candidate")] + [("weights", 50916)]


def closed(v, names):
    require(type(v) is dict and set(v) == set(names), "unexpected or missing fields")


def vector(v, size):
    require(type(v) is list and len(v) == size, "incomplete observations")


def number(v, floor=1):
    gate.integer(v, floor, LIMIT, "expected bounded integer")


def totals(payload):
    """Reprice the observations. A digest alone does not validate their arithmetic."""
    closed(payload, ("usage", "report"))
    r, usage = payload["report"], payload["usage"]
    closed(r, ("calls", "retained", "local_p95_ns", "original", "measured", "checks",
               "costs", "externally_authenticated", "limits_sha256"))
    require(r["original"] == PINS and r["externally_authenticated"] is False
            and r["limits_sha256"] == LIMITS, "unrelated panel, budget or authority claim")
    closed(r["measured"], PINS)
    for k in PINS:
        gate.root(r["measured"][k])
        if k != "panel":
            require(r["measured"][k] == PINS[k], "changed model, exposure or challenge")
    closed(usage, ("cpu_ns", "peak_kib"))
    samples = usage["cpu_ns"]
    vector(samples, 3)
    for pair in samples:
        vector(pair, 2)
        for value in pair:
            number(value, 0)
    for lane in zip(*samples, strict=True):
        require(lane[0] <= lane[1] <= lane[2], "CPU counter rewind")
    vector(usage["peak_kib"], 2)
    for n in usage["peak_kib"]:
        number(n)
    closed(r["local_p95_ns"], ("airline", "retail"))
    for value in r["local_p95_ns"].values():
        number(value)
    traffic = 0
    vector(r["calls"], len(REQUEST_BYTES))
    for i, call in enumerate(r["calls"]):
        vector(call, 3)
        name, sent, received = call
        number(sent)
        number(received)
        require(sent == REQUEST_BYTES[i], "request size")
        if i < 8:
            require(name == "head_contract_merge" and received == REPLY_BYTES[i], "merge bytes")
        else:
            # The two serialized integer latency fields change length between runs.
            require(name == "native_route" and received <= 65536, "router bytes")
        traffic += sent+received
    byte_ns = 0
    vector(r["retained"], len(FILES))
    for item, expected in zip(r["retained"], FILES, strict=True):
        vector(item, 3)
        name, size, duration = item
        number(size)
        number(duration)
        require((name, size) == expected, "retained file coverage")
        byte_ns += size*duration
    values = dict(training_cpu_ns=sum(samples[1])-sum(samples[0]),
                  evaluation_cpu_ns=sum(samples[2])-sum(samples[1]),
                  transferred_bytes=traffic, serving_p95_ns=max(r["local_p95_ns"].values()),
                  resident_bytes=1024*sum(usage["peak_kib"]),
                  retained_byte_seconds=(byte_ns+999999999)//10**9)
    closed(r["costs"], COST_FIELDS)
    for v in r["costs"].values():
        number(v)
    require(r["costs"] == values, "six-meter arithmetic")
    return values


def schema():
    fields = {}
    for k, coverage in zip(COST_FIELDS, COVERAGE, strict=True):
        fields[k] = dict(unit=bridge.UNITS[k], phase=bridge.PHASES[k],
                         method_root=digest([NS, PROTOCOL, METER, WORKER, BINS, k]),
                         coverage_root=digest([NS, PINS, coverage]))
    return bridge.checked_measurement_schema(dict(schema=bridge.MEASUREMENT_SCHEMA, fields=fields))


def context(index):
    gate.integer(index, 1, 3, "unregistered repetition")
    return digest([NS, PLAN, HEPTA, TREE, PINS, LIMITS, schema(), index])


def bind(index, payload):
    work = context(index)
    values = totals(payload)
    capture = digest([NS, "capture", work, payload])
    meters = {k: dict(**field, value=values[k], work_context_root=work,
                      receipt_root=digest([NS, "field", capture, k]))
              for k, field in schema()["fields"].items()}
    return dict(schema=NS, index=index, payload=payload, meters=meters)


def verify(packet, index, capture):
    """Expected capture is independently passed by the local collector."""
    closed(packet, ("schema", "index", "payload", "meters"))
    work = context(index)
    gate.root(capture)
    require(packet["schema"] == NS and context(packet["index"]) == work, "wrong readback version")
    require(capture == digest([NS, "capture", work, packet["payload"]]), "wrong collector snapshot")
    values = bridge.measured_costs(schema(), packet["meters"], work)
    require(packet == bind(index, packet["payload"]) and values == totals(packet["payload"]),
            "unbound field or receipt")
    return values


@dataclass(frozen=True)
class View:
    work: str
    generation: int
    withdrawn: bool


def _live(view, work):
    require(type(view) is View and view.work == work and type(view.generation) is int
            and view.generation == 1 and view.withdrawn is False, "missing, stale or withdrawn")


def scope(reason):
    result = history.prior._scope()
    result.update(schema=NS+"/review", disposition="Refused", reason=reason, final_use_granted=False,
                  installed=False, independent_consumer_verified=False, actual_benefit_verified=False,
                  committed=False, gate_decision=None, resource_failures=None)
    return result


def review(packet, panel, *, index=None, capture=None, read_current=None, caps=None, cap_pin=None):
    """No external effect. A current local snapshot is needed even to display a diagnostic."""
    if read_current is None or capture is None or index is None:
        return scope("missing_external_context")
    work = context(index)
    _live(read_current(), work)
    values = verify(packet, index, capture)
    require(panel_io.sha256_json(panel) == PINS["panel"], "historical panel mismatch")
    if caps is not None:
        closed(caps, COST_FIELDS)
        for cap in caps.values():
            number(cap, 0)
        require(cap_pin == digest([NS, "external-limits", caps]), "missing or changed budget")
    else:
        require(cap_pin is None, "missing budget body")
    measured = dict(panel, costs=values)
    pins = dict(PINS, panel=panel_io.sha256_json(measured))
    require(pins == packet["payload"]["report"]["measured"], "measured panel mismatch")
    decision = panel_io.replay(measured, pins, caps)
    require(len(decision["checks"]) == 4 and all(c["passes"] is False for c in decision["checks"])
            and decision["gate_decision"] == ("Aborted" if caps is None else "NoUpdate"),
            "historical diagnostic drift")
    fields = ("gate_decision", "resource_failures", "blocked", "receipt_digest")
    record = {k: decision[k] for k in fields}
    if caps is None or panel_io.sha256_json(caps) == LIMIT_VALUES:
        key = "no_owner_limits" if caps is None else "illustrative_limits"
        checks = packet["payload"]["report"]["checks"]
        closed(checks, ("no_owner_limits", "illustrative_limits"))
        require(checks[key] == record, "producer gate mismatch")
    _live(read_current(), work)
    result = scope("no_external_caps" if caps is None else "historical_diagnostic_only")
    result.update(record, passed_checks=0)
    return result


LIMIT_VALUES = panel_io.sha256_json(dict(zip(COST_FIELDS,
    (10000000000, 10000000000, 2000000, 33554432, 536870912, 1048576), strict=True)))


def summarize(records):
    require([r["packet"]["index"] for r in records] == list(ROUNDS), "three ordered runs required")
    costs = [verify(r["packet"], i, r["capture"]) for i, r in zip(ROUNDS, records, strict=True)]
    return {k: dict(low=min(c[k] for c in costs), median=median(c[k] for c in costs),
                    high=max(c[k] for c in costs)) for k in COST_FIELDS}
