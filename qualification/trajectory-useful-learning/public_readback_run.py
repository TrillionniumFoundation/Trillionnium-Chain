"""Local commissioning exercise for readback. No wallet, tool invocation or owner writes."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys

import public_cost_run as cpu
import public_readback as read
from public_readback import NS, digest, history, panel_io, require


HERE = Path(__file__).resolve().parent
WORKER = HERE / "public_readback_worker.py"
HEPTA_FILES = {
    **cpu.SOURCES, **history.FILES,
    "meter.py": read.METER,
    "METER_PROTOCOL.md": "a00af2cb017aaf361b4fce612456e615ac776d70deeedb32be1c2efd94b749d9",
    "meter_results.json": "4d9cd53b4ec9bc44685a66d81126ebd6c41ea2cbc29944bd1f4a83f3a1c3632d",
    "local_limits.json": read.LIMITS,
    "native_route.rs": "66ffd531bb8ac7a4fa38f8b8b09a82e51828bfee48b4b1786ab3b6611b0fc9de",
    "discover.py": "ace6226321a56cf4c2f271d9632323af6a60f78beda0f1b5febcce2a1141483c",
    "route_study.py": "88927ab0e9fc43648ed78ac8c846557f2b6b0d8aa6fd457ec4f3553876bd4d6e",
    "route_results.json": "8fe070cd3bcf0c46b01965d2b5ffc2c2fe3d493a26efb37f243e2bc091849c29",
    "outcomes.py": "96ee95932744c4a1366a4447312d16d3e488a85166d87d482d391985a0ed99b5",
    "transfer_results.json": "dc7d8e08ba0c78a471c53ab49eaf3e88744bad875134fa3b48b88df0aaea9d2f",
    "federation/results.json": "a828f3c6986538df2a85da199c60f02ddcea93fa1faa67a521411a1e670ddc4b",
    "federation/registration.json": "5f73895f3b84a11900d997ef08bc50f817a8f9b6139d8093ae091732e6be092f",
    "federation/consumer.py": "2f3320c806bf80ee01d43e30b45b6ed79d97ff8caa3ad5e96d0b393ecf92f1db",
}
CHAIN_FILES = {
    "public_readback_worker.py": read.WORKER,
    "public_readback_protocol.md": read.PROTOCOL,
    "useful_learning_gate.py": "2aad0fd4532a2f78104b417feab281e1cd4da9252a07e2fa336999ad3b40bede",
    "replay_cell_panel.py": "e12ee73a002b27157e22e15ad1342bab5e639577691034ebfe46fddd2ff11ebb",
    "hepta_g4_trial_bridge.py": "339261a6b922a51edce7848a2abfebe6be36bd9fb3a4d3393605c9c6c767ca8b",
    "public_cost_run.py": "846020b933f5c35178669688498189bf3726dc2b64f00cf57e0cd0ccf5c2cb3e",
}


def validate_files(source, build):
    # Compare every input to a frozen tree, even when HEAD has advanced.
    listing = subprocess.check_output(["git", "-C", source, "ls-tree", read.TREE, "--", *HEPTA_FILES],
                                      timeout=30).decode().splitlines()
    objects = {line.split("\t")[1]: line.split()[2] for line in listing}
    require(set(objects) == set(HEPTA_FILES), "incomplete pinned tree")
    for key, expected in HEPTA_FILES.items():
        path = source / key
        require(not path.is_symlink() and cpu.digest(path) == expected, "changed upstream dependency")
        actual = subprocess.check_output(["git", "-C", source, "hash-object", "--no-filters", key],
                                         timeout=15).decode().strip()
        require(actual == objects[key], "tree mismatch")
    for base, pins in ((HERE, CHAIN_FILES), (build, read.BINS)):
        for key, expected in pins.items():
            require(cpu.digest(base / key) == expected, "wrong gate, collector or native binary")
    history.review(source, history.Scope())


def reconstruct(source, archive, build):
    """Different process, different inference executable, same host and frozen input."""
    sys.path.insert(0, str(source.resolve()))
    from attribution import study
    require(study.HERE.parent == source.resolve(), "wrong native evaluator")
    frozen = json.loads((source / "freeze.json").read_bytes(), object_pairs_hook=panel_io._unique)
    panel = dict(schema=panel_io.SCHEMA, models=frozen["models"], **frozen["exposure"],
                 costs=dict.fromkeys(read.COST_FIELDS), groups=[])
    for context, name in zip(study.prepare(archive, build), ("gain", "retain"), strict=True):
        engine, _, _, _, test, predictions, target, groups = context
        require(engine.work["original_stat_calls"] == engine.work["original_replay_calls"] == 4,
                "coverage drift")
        for ids in groups:
            panel["groups"].append(dict(source=test[ids[0]].source, stratum=name, target=target[ids].tolist(),
                                        **{k: predictions[k][ids].tolist() for k in panel_io.ROLES}))
    require(panel_io.sha256_json(panel) == read.PINS["panel"], "independent predictions changed")
    return panel


def incompatible_consumer(source, panel, records):
    manifest = json.loads((source/"federation/registration.json").read_bytes())
    consumer = json.loads((source/"federation/results.json").read_bytes())
    require(panel_io.sha256_json(manifest) == consumer["pin"] and consumer["split"] == "A",
            "unrecognized development consumer")
    require(all(r["summary"]["tasks"] == 2156 and r["rust"]["calls"] == 3
                for r in consumer["results"].values()), "wrong consumer panel")
    require(panel_io.sha256_json(manifest["models"]) != read.PINS["models"]
            and len(panel["groups"]) == 55 and set(manifest["models"]) != set(panel["models"]),
            "cross-profile control did not separate")
    # The original consumer context verifier takes three completed, bound
    # generations. This profile has no consumer contexts or attestations.
    sys.path.insert(0, str(history.prior.FORMAL))
    try:
        import model_consumer_context as consumer_v2
    finally:
        sys.path.pop(0)
    rejected = 0
    for record in records:
        try:
            consumer_v2.context_signing_message(record["packet"])
        except ValueError as error:
            require(str(error) == "CONSUMER_CONTEXT_FIELDS", "unexpected meter refusal")
            rejected += 1
    require(rejected == 3, "cost measurements are not completed consumer windows")
    try:
        consumer_v2.verify_context_bound_prospective_decisions(None, None, None, None, None, None)
    except ValueError as error:
        require(str(error) == "CONSUMER_CONTEXT_COUNT", "unexpected consumer refusal")
    else:
        raise ValueError("missing consumer evidence accepted")
    return dict(registered_tasks=2156, current_tasks=55, different_model_schema=True,
                consumer_context_refusal="CONSUMER_CONTEXT_COUNT", meter_as_context_rejections=rejected,
                independent_control_proven=False, transferable=False)


def negative(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except ValueError:
        return True
    raise ValueError("negative control accepted")


def exercise(packet, capture, index, panel, caps):
    view = read.View(read.context(index), 1, False)
    args = dict(index=index, capture=capture, read_current=lambda: view)
    no_budget = read.review(packet, panel, **args)
    external = dict(caps=caps, cap_pin=digest([NS, "external-limits", caps]))
    illustrative = read.review(packet, panel, **external, **args)
    claimed = packet["payload"]["report"]["costs"]
    tight = {}
    for k in read.COST_FIELDS:
        limits = dict(caps, **{k: claimed[k]-1})
        pin = digest([NS, "external-limits", limits])
        tightened = read.review(packet, panel, caps=limits, cap_pin=pin, **args)
        actual = [name for name in read.COST_FIELDS if claimed[name] > limits[name]]
        require(k in actual and tightened["resource_failures"] == actual, "missed cap breach")
        tight[k] = actual
    controls = {}
    for label, start, finish in (
            ("stale", read.View(view.work, 0, False), view),
            ("withdrawn", read.View(view.work, 1, True), view),
            ("withdrawn_at_readback", view, read.View(view.work, 1, True)),
            ("version_changed", view, read.View(view.work, 2, False))):
        states = iter((start, finish))
        controls[label] = negative(read.review, packet, panel, **external,
                                   **dict(args, read_current=lambda: next(states)))
    bad_limits = dict(caps, retained_byte_seconds=0)
    controls["budget_changed"] = negative(read.review, packet, panel, **args, caps=bad_limits,
                                          cap_pin=external["cap_pin"])
    crossed = deepcopy(packet)
    crossed["meters"]["training_cpu_ns"]["work_context_root"] = read.context(index % 3 + 1)
    controls["cross_context"] = negative(read.verify, crossed, index, capture)
    bad = deepcopy(packet)
    del bad["meters"]["resident_bytes"]
    controls["missing_field"] = negative(read.verify, bad, index, capture)
    return dict(no_budget=no_budget, illustrative=illustrative, resource_controls=tight,
                refusals=controls)


def parse(raw):
    require(len(raw) <= 262144, "oversize collector output")
    return json.loads(raw.decode(), object_pairs_hook=panel_io._unique,
                      parse_float=panel_io._refuse, parse_constant=panel_io._refuse)


def run(source, archive, build, captured=None):
    validate_files(source, build)
    caps = panel_io.load_json(source / "local_limits.json")
    require(panel_io.sha256_json(caps) == read.LIMIT_VALUES, "unknown illustrative caps")
    # The trusted local collector takes each snapshot before launching the reader.
    records = []
    for index in read.ROUNDS:
        if captured is None:
            raw = subprocess.check_output([sys.executable, "-B", WORKER, source, archive, build],
                                          timeout=300)
        else:
            with (captured/f"{index}.json").open("rb") as f:
                raw = f.read(262145)
        payload = parse(raw)
        capture = digest([NS, "capture", read.context(index), payload])
        records.append(dict(capture=capture, packet=read.bind(index, payload)))
    # This reader receives counters and summaries, never model bytes or predictions.
    args = [sys.executable, "-B", Path(__file__), source, archive, build, "--reader"]
    return parse(subprocess.check_output(args, input=json.dumps(records).encode(), timeout=300))


def reader(source, archive, build, records):
    validate_files(source, build)
    caps = panel_io.load_json(source / "local_limits.json")
    require(panel_io.sha256_json(caps) == read.LIMIT_VALUES, "independent budget file")
    summary = read.summarize(records)
    panel = reconstruct(source, archive, build)
    legacy = panel_io.replay(panel, read.PINS)
    require(legacy["gate_decision"] == "Aborted" and len(legacy["missing_costs"]) == 6, "old decision")
    for i, record in zip(read.ROUNDS, records, strict=True):
        read.closed(record, ("packet", "capture"))
        record["diagnostics"] = exercise(record["packet"], record["capture"], i, panel, caps)
    validate_files(source, build)
    result = read.scope("historical_diagnostic_only")
    result.update(schema=NS, plan=read.PLAN, protocol_sha256=read.PROTOCOL, hepta_remote=read.HEPTA,
                  hepta_local=read.LOCAL, hepta_tree=read.TREE, binaries=read.BINS,
                  sources=HEPTA_FILES, gate_files=CHAIN_FILES, meter_schema=read.schema(),
                  illustrative_caps=caps, old_pins=read.PINS, old_decision=legacy["gate_decision"],
                  costs=dict.fromkeys(read.COST_FIELDS), known_excluded=358, new_independent_groups=0,
                  additional_alpha_ppm=0, new_trial_attempts=0, net_benefit=None,
                  local_only=True, different_process=True, different_controller_authenticated=False,
                  consumer_counterexample=incompatible_consumer(source, panel, records), records=records,
                  local_diagnostic_costs=summary)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "archive", "build"):
        parser.add_argument(name, type=Path)
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--reader", action="store_true", help=argparse.SUPPRESS)
    flags.add_argument("--captured", type=Path, help="recheck previously collected local payloads only")
    args = parser.parse_args()
    paths = (args.source, args.archive, args.build)
    output = (reader(*paths, parse(sys.stdin.buffer.read(262145))) if args.reader
              else run(*paths, args.captured))
    print(json.dumps(output, sort_keys=True, indent=2))
