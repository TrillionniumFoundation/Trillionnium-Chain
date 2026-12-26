"""Bounded, independent bidirectional observations against genuine libtorrent."""
import argparse
import gc
import hashlib
import json
import pathlib
import shutil
import subprocess
import time

import libtorrent as lt

PAYLOAD_BYTES = 8 * 1024 * 1024 + 252
CHUNK_BYTES = [4 << 20, 4 << 20, 252]
# Public libtorrent file_storage::flag_pad_file is bit 0. The pinned 2.0.12
# Python binding exposes file_flags(), but not the C++ pad_file_at() method.
PAD_FILE_FLAG = 1
CASES = ("native_to_libtorrent", "libtorrent_to_native", "wrong_torrent_refused")
SETTINGS = {
    "listen_interfaces": "127.0.0.1:0", "outgoing_interfaces": "127.0.0.1",
    "enable_dht": False, "enable_lsd": False, "enable_upnp": False, "enable_natpmp": False,
    # Fixed loopback endpoints never need host-address change notifications.
    # Keep that unrelated OS facility off on restricted test hosts.
    "enable_ip_notifier": False,
    "enable_outgoing_utp": False, "enable_incoming_utp": False,
    "enable_outgoing_tcp": True, "enable_incoming_tcp": True,
    "allow_multiple_connections_per_ip": True, "in_enc_policy": 2, "out_enc_policy": 2,
    "alert_mask": int(lt.alert.category_t.all_categories),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--native", type=pathlib.Path, required=True)
    parser.add_argument("--output", type=pathlib.Path, required=True)
    args = parser.parse_args()
    native_path = args.native.resolve(strict=True)
    output = args.output.resolve()
    output.mkdir(exist_ok=False)
    deadline = time.monotonic() + 260
    events = (output / "third-party-events.jsonl").open("w")
    module = pathlib.Path(lt.__file__).resolve(strict=True)
    identities_before = {"native_sha256": digest(native_path), "module_sha256": digest(module)}
    launched, commands, cases = [], [], []
    exported = output / "export"
    expected = None

    def emit(event):
        events.write(json.dumps(event, sort_keys=True) + "\n")
        events.flush()

    def remaining(seconds):
        result = min(seconds, deadline - time.monotonic())
        if result <= 0:
            raise TimeoutError("original suite deadline")
        return result

    def alerts(session, phase):
        for alert in session.pop_alerts():
            emit({"event": "libtorrent_alert", "phase": phase, "at_monotonic": time.monotonic(),
                  "type": type(alert).__name__, "message": str(alert)})

    def launch(label, arguments):
        remaining(1)
        so = (output / (label + ".stdout.log")).open("wb")
        se = (output / (label + ".stderr.log")).open("wb")
        argv = [str(native_path)] + arguments
        row = {"label": label, "argv": argv, "start_unix_seconds": time.time(),
               "started_monotonic": time.monotonic(), "stdout_file": so, "stderr_file": se,
               "process": subprocess.Popen(argv, stdout=so, stderr=se)}
        launched.append(row)
        return row

    def complete(row, seconds=100, abort=False):
        if "receipt" in row:
            return row["receipt"]["exit_code"]
        process = row["process"]
        if abort and process.poll() is None:
            row["parent_aborted"] = True
            process.terminate()
        try:
            code = process.wait(timeout=max(0, min(seconds, deadline - time.monotonic())))
        except subprocess.TimeoutExpired:
            row["parent_timeout"] = True
            process.terminate()
            try:
                code = process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                code = process.wait(timeout=5)
        row["stdout_file"].close()
        row["stderr_file"].close()
        receipt = {key: value for key, value in row.items()
                   if key not in ("process", "stdout_file", "stderr_file")}
        receipt.update({"exit_code": code, "end_unix_seconds": time.time(),
                        "ended_monotonic": time.monotonic()})
        for stream in ("stdout", "stderr"):
            path = output / (row["label"] + "." + stream + ".log")
            receipt[stream + "_sha256"] = digest(path)
            receipt[stream + "_bytes"] = path.stat().st_size
        row["receipt"] = receipt
        commands.append(receipt)
        emit({"event": "native_command", **receipt})
        return code

    def wait_until(predicate, session, phase, seconds=70):
        end = time.monotonic() + remaining(seconds)
        while time.monotonic() < end:
            alerts(session, phase)
            if predicate():
                return
            time.sleep(0.025)
        raise TimeoutError(phase + " fixed deadline")

    def engine(torrent, folder):
        info = lt.torrent_info(str(torrent))
        session = lt.session(SETTINGS)
        params = lt.add_torrent_params()
        params.ti, params.save_path = info, str(folder)
        params.flags &= ~(lt.torrent_flags.paused | lt.torrent_flags.auto_managed)
        params.flags |= lt.torrent_flags.disable_dht | lt.torrent_flags.disable_lsd | lt.torrent_flags.disable_pex
        return session, session.add_torrent(params), info

    def geometry(info):
        files = info.files()
        entries = [{"index": index, "path": files.file_path(index),
                    "bytes": files.file_size(index), "offset": files.file_offset(index),
                    "flags": int(files.file_flags(index))}
                   for index in range(files.num_files())]
        real = [row for row in entries if not row["flags"] & PAD_FILE_FLAG]
        pad = [row for row in entries if row["flags"] & PAD_FILE_FLAG]
        padding_bytes = (-PAYLOAD_BYTES) % (4 << 20)
        if (len(real) != 1 or len(pad) != 1 or len(entries) != 2
                or real[0]["flags"] != 0 or real[0]["offset"] != 0
                or real[0]["bytes"] != PAYLOAD_BYTES
                or pad[0]["flags"] != PAD_FILE_FLAG or pad[0]["offset"] != PAYLOAD_BYTES
                or pad[0]["bytes"] != padding_bytes
                or info.total_size() != PAYLOAD_BYTES + padding_bytes
                or info.piece_length() != 4 << 20 or info.num_pieces() != len(CHUNK_BYTES)):
            raise ValueError("third-party payload and virtual alignment padding differ from fixed geometry")
        return {"files": entries, "logical_payload_bytes": PAYLOAD_BYTES,
                "virtual_padding_bytes": padding_bytes, "piece_address_space_bytes": info.total_size(),
                "data_file_index": real[0]["index"]}

    def layout(info, folder):
        observed = geometry(info)
        relative = pathlib.Path(info.files().file_path(observed["data_file_index"]))
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("unsafe third-party interpreted file path")
        path = folder / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def status(handle):
        current = handle.status()
        return {key: getattr(current, key) for key in
                ("is_seeding", "total_done", "total_wanted_done", "total_payload_download",
                 "total_payload_upload", "num_peers")}

    def close(session, handle, phase):
        session.remove_torrent(handle)
        alerts(session, phase)
        session.pause()

    def native_to_libtorrent():
        endpoint = output / "native-source-ready.json"
        server = launch("native-source", ["serve", str(exported), str(endpoint)])
        session = handle = None
        try:
            end = time.monotonic() + remaining(20)
            while not endpoint.exists() and time.monotonic() < end:
                if server["process"].poll() is not None:
                    break
                time.sleep(0.025)
            ready = json.loads(endpoint.read_text())
            if ready["identity"] != expected:
                raise ValueError("source original binding differs")
            emit({"event": "native_source_ready", "ready": ready})
            destination = output / "libtorrent-destination"
            destination.mkdir()
            session, handle, info = engine(exported / "cell.torrent", destination)
            address, port = ready["endpoint"].rsplit(":", 1)
            handle.connect_peer((address, int(port)))
            wait_until(lambda: handle.status().is_seeding, session, "native_to_libtorrent")
            path = layout(info, destination)
            observed = digest(path)
            if path.stat().st_size != PAYLOAD_BYTES or observed != expected["payload_sha256"]:
                raise ValueError("third-party reconstructed payload mismatch")
            client_status = status(handle)
            close(session, handle, "native_to_libtorrent_close")
            session = handle = None
            gc.collect()
            code = complete(server, 15)
            return {"passed": code == 0, "full_payload_sha256": observed,
                    "client_status": client_status, "native_source_exit": code}
        finally:
            if session is not None:
                close(session, handle, "native_to_libtorrent_cleanup")
                session = handle = None
                gc.collect()
            complete(server, 5, abort="receipt" not in server)

    def libtorrent_to_native(wrong):
        label = CASES[2] if wrong else CASES[1]
        torrent = exported / "cell.torrent"
        if wrong:
            decoded = lt.bdecode(torrent.read_bytes())
            decoded[b"info"][b"name"] = b"other-cell.bin"
            torrent = output / "different-info-hash.torrent"
            torrent.write_bytes(lt.bencode(decoded))
        folder = output / (label + "-seed")
        folder.mkdir()
        info = lt.torrent_info(str(torrent))
        shutil.copyfile(exported / "payload/cell.bin", layout(info, folder))
        session, handle, info = engine(torrent, folder)
        receiver = None
        try:
            wait_until(lambda: handle.status().is_seeding and session.listen_port() != 0,
                       session, label + "_seed_check", 20)
            observed = str(info.info_hashes().v2)
            if (observed != expected["full_v2_info_hash"]) != wrong:
                raise ValueError("third-party control torrent identity mismatch")
            destination = output / (label + "-native-destination")
            receiver = launch(label, ["fetch", str(exported),
                                     "127.0.0.1:" + str(session.listen_port()), str(destination)])
            end = time.monotonic() + remaining(100)
            while receiver["process"].poll() is None and time.monotonic() < end:
                alerts(session, label)
                time.sleep(0.025)
            code = complete(receiver, 5)
            rows = [json.loads(line) for line in (output / (label + ".stdout.log")).read_text().splitlines()]
            returned = next((row for row in rows if row.get("event") == "fetch_returned"), None)
            if wrong:
                passed = (code != 0 and returned is not None and returned["error"] is not None
                          and returned["verified_cached_objects_after"] == 0
                          and not (destination / "cell.bin").exists()
                          and not receiver["receipt"].get("parent_timeout", False))
            else:
                passed = (code == 0 and returned is not None
                          and digest(destination / "cell.bin") == expected["payload_sha256"]
                          and returned["report"]["downloaded_bytes"] == PAYLOAD_BYTES
                          and returned["report"]["downloaded_chunks"] == len(CHUNK_BYTES)
                          and returned["report"]["cached_chunks_at_entry"] == 0)
            return {"passed": passed, "native_exit": code, "seed_info_hash": observed,
                    "original_info_hash": expected["full_v2_info_hash"],
                    "seed_status": status(handle), "native_returned": returned}
        finally:
            if receiver is not None:
                complete(receiver, 5, abort="receipt" not in receiver)
            close(session, handle, label + "_close")
            session = handle = None
            gc.collect()

    def execute(name, action):
        start = time.time()
        try:
            remaining(1)
            detail = action()
            detail["outcome"] = "PASS_LOCAL_OBSERVATION" if detail["passed"] else "FAILED_OBSERVATION"
        except Exception as error:
            detail = {"passed": False, "outcome": "FAILED_OBSERVATION",
                      "error_type": type(error).__name__, "error": str(error)}
        row = {"case": name, "start_unix_seconds": start, "end_unix_seconds": time.time(), **detail}
        cases.append(row)
        emit({"event": "case_result", **row})

    emit({"event": "preregistered", "qualification": "HOLD_NO_GO", "production_activation": False,
          **identities_before, "native_path": str(native_path), "third_party_module": str(module),
          "libtorrent_version": lt.version, "settings": SETTINGS, "suite_limit_seconds": 260,
          "payload_bytes": PAYLOAD_BYTES, "original_chunk_bytes": CHUNK_BYTES, "cases": list(CASES),
          "scope": "same physical host; genuine independent engine; explicit loopback endpoints; plaintext TCP only"})
    try:
        if complete(launch("export", ["export", str(exported)]), 30) != 0:
            raise RuntimeError("native fixture export refused")
        expected = json.loads((exported / "fixture.json").read_text())
        if (expected["payload_bytes"] != PAYLOAD_BYTES
                or [chunk["bytes"] for chunk in expected["chunks"]] != CHUNK_BYTES
                or digest(exported / "payload/cell.bin") != expected["payload_sha256"]):
            raise ValueError("exported full payload geometry or digest mismatch")
        info = lt.torrent_info(str(exported / "cell.torrent"))
        observed_geometry = geometry(info)
        if (not info.info_hashes().has_v2()
                or str(info.info_hashes().v2) != expected["full_v2_info_hash"]):
            raise ValueError("third-party v2 interpretation differs from original binding")
        emit({"event": "third_party_metadata_verified", "identity": expected,
              "third_party_geometry": observed_geometry, "third_party_piece_count": info.num_pieces(),
              "third_party_has_v1": info.info_hashes().has_v1(),
              "exported_file_sha256": {str(path.relative_to(exported)): digest(path)
                                       for path in sorted(exported.rglob("*")) if path.is_file()}})
        execute(CASES[0], native_to_libtorrent)
        execute(CASES[1], lambda: libtorrent_to_native(False))
        execute(CASES[2], lambda: libtorrent_to_native(True))
    except Exception as error:
        emit({"event": "suite_failure", "type": type(error).__name__, "error": str(error)})
    finally:
        for row in launched:
            complete(row, 5, abort="receipt" not in row)
        for name in CASES:
            if not any(row["case"] == name for row in cases):
                cases.append({"case": name, "passed": False, "outcome": "NOT_EXECUTED",
                              "reason": "suite prerequisite or original suite deadline failed"})
        identities_after = {"native_sha256": digest(native_path), "module_sha256": digest(module)}
        result = {"schema": "trnm-libtorrent-native-interop-v1", "cases": cases,
                  "native_commands": commands, "identity": expected,
                  "passed": all(row["passed"] for row in cases) and identities_before == identities_after,
                  "qualification": "HOLD_NO_GO", "production_activation": False,
                  "identities_before": identities_before, "identities_after": identities_after}
        (output / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        emit({"event": "suite_result", **result})
        events.close()
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
