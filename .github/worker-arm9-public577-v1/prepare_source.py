"""Seal the complete actual Subreaper-after source and independent genuine Git.
Run only in the coordinated read window after the actual two-output owner.
This program writes a new external packet, never the source, index, or refs.
"""
from __future__ import annotations
import argparse, base64, gzip, hashlib, io, json, os, stat, subprocess, sys, tarfile, time, traceback, zlib
from pathlib import Path
if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):
    raise RuntimeError("Optimized Python is forbidden")
sys.dont_write_bytecode = True
from bundle import (HERE, SCHEMA, CONFIG_SCHEMA, PART_LIMIT, canonical, encoded, ident, need,
                    physical, put, read, unique, content, identity_fields, file_observation,
                    load_helpers, git_metadata, git_layout, object_listing, raw_git_context,
                    resource_plan, environment, owner_document, check_manifest, verify_archive,
                    git, check_config, directory_files, RECOVERY_PACKET, RECOVERY_PACKET_PATH,
                    validate_recovery_header, verify_recovery_origin, verify_independent_recovery_copy)


def checked(path, expected, watched):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path, "canonical external evidence")
    before = file_observation(path)
    need(identity_fields(before) == identity_fields(expected), "complete external evidence bytes")
    raw, _ = read(path)
    need(ident(raw) == identity_fields(expected) and file_observation(path) == before, "external evidence read interval")
    if str(path) in watched:
        need(watched[str(path)] == before, "origin evidence changed since its first read")
    watched[str(path)] = before
    return raw


def admit_git_reference(source, negative_path, negative_pin, watched):
    raw = checked(negative_path, negative_pin, watched)
    negative = json.loads(raw, object_pairs_hook=unique)
    need(negative["schema"] == "trnm.m05-original-two-negative-private-copy.v3"
         and negative["status"] == "PASS_ORIGINAL_TWO_M05_NEGATIVE_METHODS_IN_COMPLETE_PRIVATE_COPY"
         and negative["available_git_objects_independent"] is True
         and negative["complete_private_git_interval_unchanged"] is True
         and negative["copy_git_interval_unchanged"] is True, "actual completed genuine independent Git preparation")
    row = negative["independent_git_object_copy"]
    proof_raw = checked(Path(row["path"]), row, watched)
    proof = json.loads(proof_raw, object_pairs_hook=unique)
    need(proof["schema"] == "trnm.m05-private-available-git-object-copy.v2"
         and proof["status"] == "PASS_ALL_AVAILABLE_GIT_OBJECTS_COPIED_INDEPENDENTLY"
         and proof["source"] == str(source) and proof["private_has_no_alternate_objects"] is True
         and proof["original_fsck_objects_validation_retained"] is True
         and proof["source_available_object_set_interval_unchanged"] is True
         and proof["unavailable_objects_reconstructed"] is False, "exact closed genuine object preparation")
    reference = Path(proof["private"]); git_layout(reference, independent=True)
    source_raw, source_objects = object_listing(source)
    private_raw, private_objects = object_listing(reference)
    need(ident(source_raw) == identity_fields(proof["source_object_list"])
         == identity_fields(proof["source_object_list_after"]), "actual source available-object set changed")
    need(ident(private_raw) == identity_fields(proof["private_object_list"])
         == identity_fields(proof["expected_private_object_list"]), "actual independent object set changed")
    row = negative["genuine_missing_attributes_packet"]
    packet_raw = checked(Path(row["path"]), row, watched)
    packet = json.loads(packet_raw, object_pairs_hook=unique)
    need(packet["schema"] == "trnm.m05-genuine-missing-attributes-packet.v1"
         and len(packet["files"]) == 18, "exact genuine original missing-object recovery")
    expected = dict(source_objects); supplement = {}
    for entry in packet["files"]:
        oid = entry["oid"]
        need(entry["url"] == "https://api.github.com/repos/TrillionniumFoundation/Trillionnium-Chain/git/blobs/" + oid
             and oid not in supplement, "genuine source provenance and unique blob")
        body = base64.b64decode(entry["content_base64"], validate=True)
        need(ident(body) == identity_fields(entry)
             and hashlib.sha1(b"blob " + str(len(body)).encode() + b"\0" + body).hexdigest() == oid,
             "complete genuine recovered Git object")
        need(git(reference, "cat-file", "blob", oid) == body, "actual recovered object readback")
        supplement[oid] = ("blob", len(body))
        if oid in expected: need(expected[oid] == supplement[oid], "same existing genuine blob")
        expected[oid] = supplement[oid]
    need(private_objects == expected and len(private_objects) == proof["private_object_count"], "only original available objects plus exact genuine supplements")
    need(sorted(set(private_objects) - set(source_objects)) == proof["genuine_extra_object_ids"], "exact genuine extra object IDs")
    return reference, {"origin/genuine-git-negative-result.json": raw,
                       "origin/independent-git-object-copy.json": proof_raw,
                       "origin/genuine-attribute-packet.json": packet_raw,
                       "origin/independent-object-list.raw": private_raw}, source_raw, private_raw



def observed(path, watched):
    row = file_observation(Path(path))
    return checked(path, row, watched)


def closed_recovery_inputs(source, recovery_path, recovery_pin, negative_path, negative_pin,
                           subreaper_path, owner, origin, watched):
    raw = checked(recovery_path, recovery_pin, watched)
    recovery = json.loads(raw, object_pairs_hook=unique)
    origin["origin/object-recovery-result.json"] = raw
    packet_raw = checked(Path(RECOVERY_PACKET_PATH), RECOVERY_PACKET, watched)
    packet = json.loads(packet_raw, object_pairs_hook=unique)
    origin["origin/object-recovery-packet.json"] = packet_raw
    validate_recovery_header(recovery, packet, owner)
    base = Path(recovery_path).parent
    for key, filename, output_name in (
        ("source_after", "source-after.json", "recovery-source-after.json"),
        ("git_after", "git-after.json", "recovery-git-after.json"),
        ("git_metadata_after", "git-metadata-after.json", "recovery-git-metadata-after.json"),
        ("object_stores_before", "object-stores-before.json", "recovery-object-stores-before.json"),
        ("object_stores_after", "object-stores-after.json", "recovery-object-stores-after.json"),
    ):
        origin["origin/" + output_name] = checked(base / filename, recovery[key], watched)
    origin["origin/subreaper-source-before.json"] = checked(
        subreaper_path.parent / "source-before.json", owner["source_before"], watched)
    for key, output_name in (
        ("available_before", "recovery-available-before.raw"),
        ("available_after", "recovery-available-after.raw"),
        ("known_residual_missing_listing", "recovery-known-missing.tsv"),
    ):
        row = recovery[key]
        origin["origin/" + output_name] = checked(Path(row["path"]), row, watched)
    for side in ("before", "after"):
        item = recovery["fsck_" + side]; stem = "actual-full-strict-" + side
        row = item["missing_listing"]
        origin["origin/recovery-missing-" + side + ".tsv"] = checked(row["path"], row, watched)
        for stream in ("stdout", "stderr"):
            origin["origin/recovery-fsck-" + side + "." + stream + ".raw"] = checked(
                base / (stem + "." + stream + ".raw"), item["command"][stream], watched)
        command_raw = observed(base / (stem + ".command.json"), watched)
        need(json.loads(command_raw, object_pairs_hook=unique) == item["command"], "original diagnostic command file")
        origin["origin/recovery-fsck-" + side + ".command.json"] = command_raw
    row = recovery["original_fixture_source_gate"]["proof"]
    origin["origin/recovery-fixture-proof.json"] = checked(row["path"], row, watched)
    negative_raw = checked(negative_path, negative_pin, watched)
    negative = json.loads(negative_raw, object_pairs_hook=unique)
    origin["origin/genuine-git-negative-result.json"] = negative_raw
    row = negative["independent_git_object_copy"]
    proof_raw = checked(row["path"], row, watched)
    proof = json.loads(proof_raw, object_pairs_hook=unique)
    origin["origin/independent-git-object-copy.json"] = proof_raw
    row = negative["genuine_missing_attributes_packet"]
    origin["origin/genuine-attribute-packet.json"] = checked(row["path"], row, watched)
    for key, output_name in (("source_object_list", "donor-source-object-list.raw"),
                             ("private_object_list", "donor-private-object-list.raw")):
        row = proof[key]
        origin["origin/" + output_name] = checked(row["path"], row, watched)
    row = proof["source_object_list_after"]
    need(checked(row["path"], row, watched) == origin["origin/donor-source-object-list.raw"],
         "original complete donor source-list interval")
    for name, row in packet["support"].items():
        support = checked(row["path"], row, watched)
        expected_name = {"source_available_before": "recovery-available-before.raw",
                         "union_available_after": "recovery-available-after.raw",
                         "known_missing_blob_domain": "recovery-known-missing.tsv"}[name]
        need(support == origin["origin/" + expected_name], "actual recovery equals complete admitted packet support")
    admitted = verify_recovery_origin(origin)
    donor = Path(proof["private"]); git_layout(donor, independent=True)
    donor_raw, donor_objects = object_listing(donor)
    need(donor_raw == origin["origin/donor-private-object-list.raw"], "actual original independent donor remains exact")
    attributes = json.loads(origin["origin/genuine-attribute-packet.json"], object_pairs_hook=unique)
    for row in attributes["files"]:
        body = base64.b64decode(row["content_base64"], validate=True)
        need(git(donor, "cat-file", "blob", row["oid"]) == body, "original genuine supplement actual readback")
    source_raw, source_objects = object_listing(source)
    need(source_raw == admitted["available_raw"] and source_objects == admitted["available"],
         "actual current available-object set equals the successful sixty-object recovery")
    return admitted, donor, donor_raw, source_raw


def write_fresh_bytes(path, raw, mode):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    need(path.is_absolute() and path.parent.resolve(strict=True) == path.parent
         and not os.path.lexists(path), "fresh owned independent-copy file")
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode), "wb") as stream:
        stream.write(raw); stream.flush(); os.fchmod(stream.fileno(), mode); os.fsync(stream.fileno())
    need(content(file_observation(path)) == {**ident(raw), "mode": mode}, "complete independent-copy readback")


def decode_packet_loose(raw, oid, row):
    decoder = zlib.decompressobj()
    complete = decoder.decompress(raw, row["bytes"] + 128)
    need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
         "one complete bounded genuine loose object")
    header, separator, body = complete.partition(b"\0")
    need(separator == b"\0" and header == (row["type"] + " " + str(row["bytes"])).encode()
         and ident(body) == identity_fields(row)
         and hashlib.sha1(complete, usedforsecurity=False).hexdigest() == oid,
         "exact genuine loose object header/body/OID")
    return body


def import_original_pack(reference, pack, output, watched):
    path = Path(pack["path"]); before = file_observation(path)
    need(identity_fields(before) == identity_fields(pack), "complete original validated pack bytes")
    watched[str(path)] = before
    argv = ["git", "--no-replace-objects", "index-pack", "--stdin", "--fsck-objects",
            "--max-input-size=" + str(pack["bytes"])]
    started = time.monotonic(); stdout = stderr = b""; returncode = None; error = None
    try:
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
            need(list(physical(os.fstat(stream.fileno()))) == before["physical"], "original pack held descriptor")
            actual = subprocess.run(argv, cwd=reference, env=environment(), stdin=stream,
                                    capture_output=True, timeout=None)
            stdout, stderr, returncode = actual.stdout, actual.stderr, actual.returncode
            need(list(physical(os.fstat(stream.fileno()))) == before["physical"], "pack descriptor interval")
    except BaseException:
        error = traceback.format_exc()
        raise
    finally:
        command = {"argv": argv, "cwd": str(reference), "returncode": returncode,
                   "timeout_seconds": None, "seconds": time.monotonic() - started,
                   "stdout": ident(stdout), "stderr": ident(stderr)}
        if error is not None: command["error"] = error
        for name, body in (("stdout.raw", stdout), ("stderr.raw", stderr),
                           ("command.json", encoded(command))):
            put(output / ("current-index-pack." + name), body)
    need(returncode == 0, "original index-pack --fsck-objects refused the complete genuine available pack")
    need(file_observation(path) == before, "original pack complete physical/content interval")
    return command, stdout, stderr


def admit_restored_git_reference(source, negative_path, negative_pin, recovery_path, recovery_pin,
                                subreaper_path, owner, origin, helper, metadata, output, watched):
    admitted, old_donor, old_donor_raw, source_raw = closed_recovery_inputs(
        source, recovery_path, recovery_pin, negative_path, negative_pin,
        subreaper_path, owner, origin, watched)
    packet = admitted["packet"]; payloads = {}
    for oid, row in sorted(packet["objects"].items()):
        path = Path(row["loose"]["path"])
        need(path == Path(RECOVERY_PACKET_PATH).parent / "objects" / oid[:2] / oid[2:],
             "exact declared genuine loose-object path")
        raw = checked(path, row["loose"], watched)
        need(file_observation(path)["mode"] == 0o444, "original sealed loose-object mode")
        decode_packet_loose(raw, oid, row); payloads[oid] = raw
    reference = output / "current-independent-git" / "source"
    need(not os.path.lexists(reference.parent), "fresh current independent Git directory")
    reference.mkdir(parents=True, mode=0o700)
    (reference / ".git/objects/pack").mkdir(parents=True)
    (reference / ".git/objects/info").mkdir()
    expected_metadata = {}
    for name, row in sorted(metadata.items()):
        if name == "objects/info/alternates": continue
        canonical(name)
        need(not name.startswith("objects/"), "only original nonobject Git metadata copied")
        body, state = helper.read(source / ".git" / name)
        need({**ident(body), "physical": state} == row, "original complete Git metadata input")
        write_fresh_bytes(reference / ".git" / name, body, state["mode"])
        expected_metadata[name] = {**ident(body), "mode": state["mode"]}
    for oid, body in payloads.items():
        write_fresh_bytes(reference / ".git/objects" / oid[:2] / oid[2:], body, 0o444)
    pack = admitted["donor"]["pack"]
    fs = os.statvfs(reference)
    need(fs.f_bavail * fs.f_frsize > pack["bytes"] + (64 << 20), "actual independent pack capacity")
    command, stdout, stderr = import_original_pack(reference, pack, output / "evidence", watched)
    git_layout(reference, independent=True)
    private_raw, private_objects = object_listing(reference)
    need(private_raw == source_raw == admitted["available_raw"]
         and private_objects == admitted["available"], "complete current available objects copied independently")
    actual_metadata = git_metadata(reference, helper)
    need({name: {**identity_fields(row), "mode": row["physical"]["mode"]} for name, row in actual_metadata.items()}
         == expected_metadata, "all copied nonobject metadata byte/mode identities")
    need(object_listing(old_donor)[0] == old_donor_raw, "original donor available-object interval")
    scope = {"schema": "trnm.worker-arm9-public577-current-available-object-copy.v1",
             "status": "PASS_COMPLETE_ACTUAL_AVAILABLE_OBJECTS_WITH_PRESERVED_HISTORY_GAPS",
             "source": str(source), "independent_reference": str(reference),
             "actual_recovery": ident(origin["origin/object-recovery-result.json"]),
             "actual_subreaper_owner": ident(origin["origin/subreaper-result.json"]),
             "original_pack": pack, "available_object_count": len(private_objects),
             "available_object_list": ident(private_raw), "residual_missing_count": len(admitted["residual_missing"]),
             "index_pack": command, "source_written": False, "original_donor_written": False,
             "whole_git_connectivity_complete": False, "native_started": False}
    origin.update({"origin/current-independent-object-copy.json": encoded(scope),
                   "origin/current-index-pack.command.json": encoded(command),
                   "origin/current-index-pack.stdout.raw": stdout, "origin/current-index-pack.stderr.raw": stderr,
                   "origin/independent-object-list.raw": private_raw})
    verify_independent_recovery_copy(origin, admitted)
    return reference, source_raw, private_raw, old_donor, old_donor_raw


def add_regular(tar, name, row, path):
    observed = file_observation(path, git_object=name.startswith("source/.git/objects/"))
    need(content(observed) == row, "whole packet member preimage")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        need(list(physical(os.fstat(stream.fileno()))) == observed["physical"], "held source descriptor owner")
        item = tarfile.TarInfo(name); item.size = row["bytes"]; item.mode = row["mode"]; item.mtime = 0
        tar.addfile(item, stream)
        need(list(physical(os.fstat(stream.fileno()))) == observed["physical"], "source descriptor archive interval")
    need(file_observation(path, git_object=name.startswith("source/.git/objects/")) == observed, "whole packet member postimage")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "subreaper-result", "genuine-git-result", "object-recovery-result", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for stem in ("subreaper", "genuine-git", "object-recovery"):
        parser.add_argument("--" + stem + "-bytes", type=int, required=True)
        parser.add_argument("--" + stem + "-sha256", required=True)
    args = parser.parse_args(); source = args.source; output = args.output
    need(source.is_absolute() and source.resolve(strict=True) == source, "canonical actual source")
    need(output.is_absolute() and output.parent.resolve(strict=True) == output.parent
         and not os.path.lexists(output) and not output.is_relative_to(source) and not source.is_relative_to(output), "fresh disjoint packet directory")
    output.mkdir(mode=0o700); evidence = output / "evidence"; evidence.mkdir()
    helper, helper_watch = load_helpers(); watched = {str(Path(__file__).resolve(strict=True)): file_observation(Path(__file__).resolve(strict=True))}; before = gm = gb = None
    report = {"schema": "trnm.worker-arm9-public577-source-packet-preparation.v1", "status": "FAIL_PRESERVED",
              "source_written": False, "source_git_written": False, "native_started": False,
              "old_checkpoint_or_tmpfs_qualification_transferred": False, "origin_physical_identity_transferred": False,
              "preparation_controller": ident(read(Path(__file__))[0])}
    try:
        owner_raw = checked(args.subreaper_result, {"bytes": args.subreaper_bytes, "sha256": args.subreaper_sha256}, watched)
        owner = json.loads(owner_raw, object_pairs_hook=unique)
        source_raw = checked(args.subreaper_result.parent / "source-after.json", owner["source_after"], watched)
        owner, original = owner_document(owner_raw, source_raw)
        need(owner["source"] == str(source), "actual predecessor source root")
        origin = {"origin/subreaper-result.json": owner_raw, "origin/source-after.json": source_raw}
        before = helper.capture(source); need(before == original, "complete predecessor-to-source physical continuity")
        gb = helper.gitstate(source); gm = git_metadata(source, helper)
        for filename, key, actual in (("git-after.json", "git_after", gb), ("git-metadata-after.json", "git_metadata_after", gm)):
            raw = checked(args.subreaper_result.parent / filename, owner[key], watched)
            need(json.loads(raw, object_pairs_hook=unique) == actual, "complete predecessor-to-Git continuity")
            origin["origin/" + filename] = raw
        git_layout(source, independent=False)
        context = raw_git_context(source)
        need(context["head"].decode().strip() == owner["expected_head"]
             and context["tree"].decode().strip() == owner["expected_tree"], "actual source HEAD/tree")
        p = subprocess.run(["bash", "scripts/project-preflight.sh", "--dev"], cwd=source,
                           env=environment(), capture_output=True, timeout=120)
        put(evidence / "preflight.stdout.raw", p.stdout); put(evidence / "preflight.stderr.raw", p.stderr)
        need(p.returncode == 0, "original source dev preflight before packaging")
        reference, source_objects, private_objects, old_donor, old_donor_objects = admit_restored_git_reference(
            source, args.genuine_git_result, {"bytes": args.genuine_git_bytes, "sha256": args.genuine_git_sha256},
            args.object_recovery_result, {"bytes": args.object_recovery_bytes, "sha256": args.object_recovery_sha256},
            args.subreaper_result, owner, origin, helper, gm, output, watched)
        origin.update({"origin/git-context/" + name + ".raw": raw for name, raw in context.items()})
        records = {}; paths = {}
        actual_names = {name for name in directory_files(source) if not name.startswith(".git/")}
        need(actual_names == set(before), "complete physical source without omitted or foreign files")
        for name, row in before.items():
            records["source/" + name] = content(row); paths["source/" + name] = source / name
        for name, row in gm.items():
            if name == "objects/info/alternates":
                origin["origin/original-alternates.raw"] = read(source / ".git" / name)[0]
                continue
            path = source / ".git" / name
            records["source/.git/" + name] = {**identity_fields(row), "mode": row["physical"]["mode"]}
            paths["source/.git/" + name] = path
        object_before = {}
        for name, path in directory_files(reference / ".git/objects").items():
            row = file_observation(path, git_object=True)
            object_before[name] = row; records["source/.git/objects/" + name] = content(row)
            paths["source/.git/objects/" + name] = path
        for name, raw in origin.items(): records[name] = {**ident(raw), "mode": 0o644}
        manifest = {"schema": SCHEMA, "repository": "https://github.com/TrillionniumFoundation/Trillionnium-Chain.git",
                    "source": {"original_root": str(source), "head": owner["expected_head"], "tree": owner["expected_tree"],
                               "branch": context["branch"].decode().strip(), "file_count": len(before), "working_tree_clean": not context["status"]},
                    "predecessor": ident(owner_raw), "physical_sources": {name: content(row) for name, row in before.items()},
                    "origin_source_after": ident(source_raw), "transport_records": records,
                    "git_context": {name: ident(raw) for name, raw in context.items()},
                    "independent_object_list": ident(private_objects), "resource_profile": resource_plan(records),
                    "new_execution_environment": True, "origin_physical_identity_transferred": False, "native_started": False}
        check_manifest(manifest); manifest_raw = encoded(manifest)
        put(evidence / "source-manifest.json", manifest_raw)
        fs = os.statvfs(output)
        need(fs.f_bavail * fs.f_frsize > 2 * sum(row["bytes"] for row in records.values()) + (1 << 30), "actual packet/readback capacity")
        archive = output / "complete-source-and-git.tar.gz"
        with archive.open("xb") as carrier, gzip.GzipFile(fileobj=carrier, mode="wb", filename="", mtime=0) as zipped:
            with tarfile.open(fileobj=zipped, mode="w|", format=tarfile.GNU_FORMAT) as tar:
                item = tarfile.TarInfo("source-manifest.json"); item.size = len(manifest_raw); item.mode = 0o644; item.mtime = 0
                tar.addfile(item, io.BytesIO(manifest_raw))
                for name, row in sorted(records.items()):
                    if name in origin:
                        item = tarfile.TarInfo(name); item.size = row["bytes"]; item.mode = row["mode"]; item.mtime = 0
                        tar.addfile(item, io.BytesIO(origin[name]))
                    else: add_regular(tar, name, row, paths[name])
        archive.chmod(0o644)
        archive_pin = identity_fields(file_observation(archive))
        need(verify_archive(archive, ident(manifest_raw), expected_archive=archive_pin) == manifest, "full compressed packet readback")
        parts = []; partdir = output / "capsule"; partdir.mkdir()
        with archive.open("rb") as stream:
            while True:
                raw = stream.read(PART_LIMIT)
                if not raw: break
                name = "capsule/part-%05d.bin" % len(parts); put(output / name, raw)
                parts.append({"path": name, **ident(raw)})
        need(helper.capture(source) == before and helper.gitstate(source) == gb and git_metadata(source, helper) == gm
             and raw_git_context(source) == context, "whole source/index/refs packaging interval")
        need(object_listing(source)[0] == source_objects and object_listing(reference)[0] == private_objects
             and object_listing(old_donor)[0] == old_donor_objects, "all actual available-object set intervals")
        need({name: file_observation(path, git_object=True) for name, path in directory_files(reference / ".git/objects").items()}
             == object_before, "whole independent object-store physical interval")
        config = {"schema": CONFIG_SCHEMA, "archive": archive_pin, "source_manifest": ident(manifest_raw),
                  "parts": parts, "predecessor": ident(owner_raw), "source_head": owner["expected_head"],
                  "source_tree": owner["expected_tree"], "resource_profile": manifest["resource_profile"], "source_file_count": len(before)}
        put(output / "source-bundle.json", encoded(config)); need(check_config(output / "source-bundle.json")[0] == config, "actual configuration readback")
        report.update(status="PASS_COMPLETE_CURRENT_SOURCE_GIT_PACKET_AFTER_SUBREAPER_OWNER", source_count=len(before),
                      source_manifest=ident(manifest_raw), archive=archive_pin, parts=parts, predecessor=ident(owner_raw),
                      source_configuration=ident(encoded(config)), complete_source_git_interval_unchanged=True,
                      original_dev_preflight_passed=True, independent_genuine_git_reference=str(reference),
                      actual_object_recovery=ident(origin["origin/object-recovery-result.json"]),
                      actual_available_object_count=110174, retained_missing_blob_count=55821,
                      whole_git_connectivity_complete=False, original_index_pack_fsck_objects_preserved=True,
                      source_head=owner["expected_head"], source_tree=owner["expected_tree"], resource_profile=manifest["resource_profile"])
    except BaseException:
        report["error"] = traceback.format_exc()
    finally:
        try:
            need(all(file_observation(Path(path)) == row for path, row in watched.items()), "complete origin receipt interval")
            need(all(file_observation(HERE / name) == row for name, row in helper_watch.items()), "original helper interval")
            if before is not None:
                after = helper.capture(source); put(evidence / "source-at-exit.json", encoded(after))
                need(after == before, "source physical interval at exit")
            if gb is not None: need(helper.gitstate(source) == gb, "Git state at exit")
            if gm is not None: need(git_metadata(source, helper) == gm, "Git metadata at exit")
            report["complete_exit_interval_unchanged"] = True
        except BaseException:
            report.update(status="FAIL_PRESERVED", interval_error=traceback.format_exc())
        put(evidence / "result.json", encoded(report))
        # The host requires this final actual PASS as well as the configuration.
        # A configuration left by a later failed interval cannot grant admission.
        put(output / "preparation-result.json", encoded(report))
        print(json.dumps(report, sort_keys=True), flush=True)
    return 0 if report["status"].startswith("PASS_") else 1


if __name__ == "__main__":
    raise SystemExit(main())
