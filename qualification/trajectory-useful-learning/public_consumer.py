"""Local observer of a pinned host and actual native parsers. No cross-owner authorization."""
import argparse
from contextlib import closing
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import re
from secrets import token_hex
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import public_readback as read
import public_readback_run as audit
from useful_learning_gate import require


HERE = Path(__file__).resolve().parent
CHAIN = HERE.parents[1]
PLAN = "601dfe371e58339a9b7f591de9576dd10e54c216"
FIXED = "d5a5bf1022fbac224599fbf21e2bdbfa3532af14"
FIXED_TREE = "4270a0c10f1773d1cb64a09f3d27d1c094b3a8a5"
PROTOCOL = "04af7c71413b31697b1fffe74f5b3f3a61791c43172d7a1518418082d27132f9"
FINAL_USE = "codex-rs/hepta-contracts/src/final_use.rs"
BINDING = "760d6745e47b3bc6ee50b40b389e61cc6709feebc0ba622acdcb42711021fa60"
OWNER = "trillionnium/crates/trnm-pon-node/src/cell_native_v1.rs"
HANDOFF = "trillionnium/crates/trnm-research-protocol/src/hepta_handoff.rs"
CONTRACTS = {
    OWNER: "d807c924d7e9657d4126d9092d32585427fccba8144133066deb3ea7db54fe26",
    HANDOFF: "921349f9d07f8c4a904ec7eb8bc9b091275a7c7d3da345d25e9e241e12155973",
    "trillionnium/crates/trnm-data-availability/src/cell/version.rs":
        "e0d11e7cddbb670af8411bed97612e738edf9a7c89b161e1ee4cdd9178cda832",
    "trillionnium/crates/trnm-data-availability/src/cell/tensor.rs":
        "73499faf43769355947c598040ddedf9139341bb1a1745924425cd5f11f6c5e8",
}
VECTORS = {
    "formal/pon-nakamoto-v1/vectors/cell-complete-version-v1.json":
        "12be018a805506efc4f8dc9ba47186f7c95a67565e29d1f611429d6b199e0bc1",
    "trillionnium/crates/trnm-pon-node/tests/data/cell_native_v1_oracle.json":
        "adbae626bb6d7ca0581ce31ea4438e2abe8c2dd711a2d6cc8da140cdd87ca438",
}
HOST_FILES = ("host/__init__.py", "host/controller.py", "host/replay.py", "host/replay_results.json",
              "host/adapter/__init__.py", "host/adapter/receiver.py", "host/adapter/projection.py",
              "host/adapter/demo.py", "host/adapter/replay.py", "host/adapter/results.json", "replay.rs")
NATIVE = "pon-cell-stateful-native-int257-v1"
LOCKS = {"original": "be7d5521b370a9417e52359c31cced04b0cbc1a004e06030cad5fb6141f8baa8",
         "compatibility": "a502db1b61b7318ed9619890be2acae2b53aedd4539a7e9770d9849bb5921d4e"}


def git_bytes(root, tree, name):
    return subprocess.check_output(["git", "-C", root, "show", tree+":"+name], timeout=60)


def fields(raw, name):
    # Inventory only, on pinned sources with one public field per line.
    match = re.search(r"pub struct "+name+r" \{\n(.*?)\n\}", raw.decode(), re.S)
    require(match, "missing type")
    keys = re.findall(r"^    pub ([a-z_0-9]+): ", match[1], re.M)
    require(len(set(keys)) == len(keys) > 0, "missing keys")
    return keys


def validate(source, build, tree=read.TREE):
    require(tree in (read.TREE, FIXED_TREE), "unregistered host")
    require(audit.cpu.digest(HERE/"public_consumer_protocol.md") == PROTOCOL, "wrong plan")
    audit.validate_files(source, build)
    for name, expected in CONTRACTS.items():
        require(audit.cpu.digest(CHAIN/name) == expected, "wrong native consumer")
    original = source.resolve().parents[1]
    files = {}
    for name in HOST_FILES:
        frozen = git_bytes(original, tree, "research/cell_utility/"+name)
        require(not (source/name).is_symlink() and (source/name).read_bytes() == frozen, "host changed")
        files[name] = sha256(frozen).hexdigest()
    contract = git_bytes(original, tree, FINAL_USE)
    require(sha256(contract).hexdigest() == BINDING, "wrong final-use contract")
    missing = {k: fields(contract, k) for k in ("FinalUseBinding", "FinalUseGrant")}
    missing["OwnerAdmission"] = fields((CHAIN/OWNER).read_bytes(), "OwnerAdmission")
    missing["HeptaArtifactAdmissionV1"] = fields((CHAIN/HANDOFF).read_bytes(), "HeptaArtifactAdmissionV1")
    return files, missing


def expected_failure(fn, error, reason):
    try:
        fn()
    except error as exc:
        require(reason in str(exc), "wrong reason")
        return True
    raise ValueError("expected rejection")


def raw_user(channel):
    from prefix import encoded
    return encoded(dict(v=1, run=channel.run, seq=0, turn=0, kind="user", mask=0))


def learn(endpoint, source, label):
    from host import LEARN
    from prefix import encoded
    token = endpoint.grant(source, LEARN, until=90, approved=True)
    ch = endpoint.start(source, token_hex(32), 0, learn=token)
    require(ch.accept(raw_user(ch)) is None, "unexpected training proposal")
    for turn, body in [(0, dict(kind="calls", first=label, count=1)),
                       (0, dict(kind="result", slot=0)), (1, dict(kind="reply"))]:
        frame = encoded(dict(v=1, run=ch.run, seq=ch.seq, turn=turn, **body))
        require(ch.accept(frame) is None, "unexpected training proposal")
    require(ch.finish(success=True) == "learned", "learning failed")


def native_compare(ch, suggestion, build, temp, tied, before_final):
    """Use the shadow input and same host snapshot. No result released here."""
    import moments
    import stream_owner as stream
    from prefix import ACTIONS, Prefix, Q, encoded
    from route_study import packet

    host, domain = ch.endpoint.host, ch.endpoint.domain
    ch.check()
    with host._transaction():
        _, _, total, version = host._store._read()
        require(ch._session._version == version, "stale shadow")
        if suggestion is None:
            require(tied, "unexpected abstention")
        else:
            require(suggestion.version == version and suggestion.after_seq == 0, "stale local suggestion")
        w = stream.heads(total)
    x = Prefix().before("user")
    request = dict(encoder=moments.contract(domain)["encoder_digest"], rows=w["after_user"],
                   features=[[v*Q for v in x]])
    logits = moments.native(build/"replay", request)["logits"][0]
    require(logits.count(max(logits)) == (2 if tied else 1), "unexpected score multiplicity")
    choice = logits.index(max(logits))
    if suggestion is not None:
        require(ACTIONS[domain][choice] == suggestion.label, "local rule drift")
    model = dict(gates=[[0, 0]], weights=[w["after_user"], w["after_tool"]])
    route = packet(domain, model, [SimpleNamespace(x=x)])
    output = subprocess.run([build/"native_route", temp/token_hex(16)], input=encoded(route),
                            capture_output=True, timeout=60)
    if tied:
        require(output.returncode != 0 and b"ambiguous child action" in output.stderr,
                "expected router refusal")
    else:
        require(output.returncode == 0 and json.loads(output.stdout)["results"] == [["edge-0", choice]],
                "router mismatch")
    before_final()
    ch.check()
    return "reject_tie" if tied else "numeric_match_only"


def host_case(domain, build, temp, fixed=False):
    from host import Controller, SHADOW
    from host.adapter.receiver import Endpoint
    from prefix import ACTIONS, encoded
    import stream_owner as stream

    now = 10
    left, right, reader = [token_hex(32) for _ in range(3)]
    with closing(Controller(temp/domain, domain, create=True, clock=lambda: now)) as host:
        ep = Endpoint(host, {str(i): ACTIONS[domain][i] for i in (1, 2)})
        learn(ep, left, 1)
        token = ep.grant(reader, SHADOW, until=30, approved=True)

        def start(version):
            return ep.start(reader, token_hex(32), 0, shadow=token, expected=version)

        def snapshot(abstain=False):
            version = host.version(reader, token)
            channel = start(version)
            item = channel.accept(raw_user(channel))
            require((item is None) == abstain, "wrong abstention")
            if item is not None:
                require(item.version == version, "wrong version")
            require(channel.accept(raw_user(channel)) == item, "retry drift")
            return channel, item

        initial, suggestion = snapshot()
        original = stream.heads(host._store._read()[2])
        require(native_compare(initial, suggestion, build, temp, False, lambda: None) == "numeric_match_only",
                "missing native match")
        learn(ep, right, 2)
        stale = expected_failure(lambda: initial.accept(raw_user(initial)), ValueError, "stale model")
        second, ambiguous = snapshot(abstain=fixed)
        require(native_compare(second, ambiguous, build, temp, True, lambda: None) == "reject_tie",
                "ambiguous proposal")
        if fixed:
            before = host.version(reader, token)
            for turn, frame in [(0, dict(kind="calls", first=1, count=1)),
                                (0, dict(kind="result", slot=0)), (1, dict(kind="reply"))]:
                item = second.accept(encoded(dict(v=1, run=second.run, seq=second.seq, turn=turn, **frame)))
                if frame["kind"] == "result":
                    require(item is not None and item.label == "reply" and item.version == before,
                            "missing later suggestion")
                else:
                    require(item is None, "unexpected suggestion")
            require(second.finish(success=True) == "observed" and host.version(reader, token) == before,
                    "abstention broke observation")
            second, _ = snapshot(abstain=True)
        require(host.withdraw(right) == 1, "fit removal")
        revoked_fit = expected_failure(second.check, ValueError, "stale model")
        restored, same = snapshot()
        require(stream.heads(host._store._read()[2]) == original and same.label == suggestion.label
                and same.version != suggestion.version, "model ABA")
        old = expected_failure(lambda: start(suggestion.version), ValueError, "stale model")

        def revoke_reader():
            require(host.withdraw(reader) == 1, "reader removal")

        interrupted = expected_failure(
            lambda: native_compare(restored, same, build, temp, False, revoke_reader),
            PermissionError, "missing local profile grant")
        revoked_read = expected_failure(lambda: restored.accept(raw_user(restored)),
                                        PermissionError, "missing local profile grant")
        token = ep.grant(reader, SHADOW, until=20, approved=True)
        timed, _ = snapshot()
        now = 20
        expired = expected_failure(timed.check, PermissionError, "missing local profile grant")
        require(host.withdraw(left) == 1 and not host._store._read()[2].any()
                and not any(x[-1] for x in ep.ledger()), "final cleanup")
        report = dict(duplicate_single_result=True, unique_native_match=True,
                      local_tie_first=not fixed, native_tie_refused=True, stale_retry_refused=stale,
                      training_withdrawal_refused=revoked_fit, restored_old_version_refused=old,
                      withdrawn_during_replay_refused=interrupted, reader_retry_refused=revoked_read,
                      expired_refused=expired, empty_after_withdrawal=True)
        if fixed:
            report.update(local_tie_abstained=True, later_unique_suggested=True, observation_continued=True)
        return report, [asdict(suggestion), asdict(same if fixed else ambiguous)]


def sealed(value):
    """Local byte check to isolate parser failures. No owner or signature is implied."""
    data = json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()
    return dict(payload=value, sha256=list(sha256(data).digest()))


def fixtures():
    values = []
    for path, expected in VECTORS.items():
        raw = git_bytes(CHAIN, "HEAD", path)
        require(sha256(raw).hexdigest() == expected, "wrong native fixture")
        values.append(json.loads(raw))
    vector, cases = values
    request = cases["cases"][0]["admission"]
    require(request["schema"] == NATIVE+"/owner-admission", "wrong admission oracle")
    wrong_pin = sealed(request)
    wrong_pin["sha256"][0] ^= 1
    return dict(tcv=list(bytes.fromhex(vector["wire_hex"])),
                commitment=list(bytes.fromhex(vector["commitment_sha512"])),
                fixture=sealed(request), wrong_pin=wrong_pin,
                wrong_profile=sealed(dict(request, schema="unregistered")))


def probe(path, binary, weights, suggestions):
    heads = [weights[d][key] for d in ("airline", "retail")
             for key in ("parent", "reference", "after_user", "after_tool")]
    versions = [r["version"] for r in suggestions]
    require(len(heads) == 8 and len(versions) == 4, "incomplete parser inputs")
    packets = [sealed(x) for x in heads+suggestions+versions]
    data = dict(**fixtures(), heads=heads, versions=versions, packets=packets)
    command = subprocess.run([binary, path/"node"], input=json.dumps(data).encode(),
                             capture_output=True, timeout=120)
    require(command.returncode == 0 and not command.stderr, "native contract check failed")
    return checked_controls(command.stdout)


def checked_controls(raw):
    report = audit.parse(raw)
    expected = dict(native_profile=NATIVE, width=257, classes=["M00", "M04", "M10"],
                    fixture_admitted=True, version_fixture_parsed=True, wrong_profile_refused=True,
                    wrong_pin_refused=True, wrong_version_refused=True, wrong_loader_commitment_refused=True,
                    matrix_refusals=8, heads_with_out_of_range_values=8, ascii_version_refusals=4,
                    model_refusals=16, admission_refusals=16, version_refusals=16, tensor_refusals=16,
                    handoff_refusals=16)
    require(type(report) is dict and set(report) == set(expected) and
            all(type(report[k]) is type(value) and report[k] == value for k, value in expected.items()),
            "unexpected native controls")
    return report


def run(source, archive, trial, build, binary, lock, fixed=False):
    tree = FIXED_TREE if fixed else read.TREE
    files, missing = validate(source, build, tree)
    fingerprint = audit.cpu.digest(lock)
    require(fingerprint in LOCKS.values(), "unregistered dependency graph")
    sys.path.insert(0, str(source.resolve()))
    from host.adapter import replay
    from prefix import DOMAINS, root
    require(replay.HERE.parent == source.resolve(), "wrong source")
    frozen = replay.run(archive, trial)
    require(frozen == json.loads((source/"host/adapter/results.json").read_bytes()),
            "registered simulation mismatch")
    checks, proposals = {}, []
    with TemporaryDirectory() as temp:
        for domain in DOMAINS:
            controls, actual = host_case(domain, build, Path(temp), fixed)
            checks[domain] = controls
            proposals.extend(actual)
        for item in proposals:
            require(set(item) == {"label", "after_seq", "version"}
                    and all(not set(item).intersection(names) for names in missing.values()),
                    "changed shadow fields")
        weights = read.panel_io.load_json(trial/"weights.json")
        require(root(weights) == json.loads((source/"freeze.json").read_bytes())["weights"],
                "changed weights")
        native = probe(Path(temp), binary, weights, proposals)
    report = read.scope("incompatible_model_and_missing_external_owners")
    report.update(schema="trajectory-useful-learning/public-native-consumer-v1", plan=PLAN,
                  protocol_sha256=PROTOCOL, hepta=FIXED if fixed else read.HEPTA, tree=tree, host_files=files,
                  supplemental_recheck=fixed, second_sample="restored_unique" if fixed else "tied",
                  native_executables=read.BINS, contracts=CONTRACTS, final_use_source=BINDING,
                  dependency_lock=fingerprint, original_lock=(fingerprint == LOCKS["original"]),
                  probe_source=audit.cpu.digest(HERE/"public_consumer_probe.rs"),
                  probe_binary=audit.cpu.digest(binary), vectors=VECTORS,
                  simulation=frozen, host_controls=checks, native_controls=native,
                  suggestion_fields=["label", "after_seq", "version"], missing_struct_fields=missing,
                  model_conversion=False, signatures_created=0, new_independent_groups=0,
                  deployed=False, historical_decision="Aborted", hidden_user_data_collected=False)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "archive", "trial", "build", "binary", "lock"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--fixed", action="store_true", help="supplementary tie-abstention recheck")
    args = parser.parse_args()
    print(json.dumps(run(**vars(args)), sort_keys=True, indent=2))
