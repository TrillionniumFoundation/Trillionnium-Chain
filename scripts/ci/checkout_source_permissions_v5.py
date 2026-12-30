#!/usr/bin/env python3
"""Materialize fixed C1 modes from explicit main v5 authorities and eleven true historical roots; never native qualification."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import posixpath
import signal
import stat
import subprocess
import sys
import time

MANIFEST_SHA256 = "UNFROZEN"
BASE_COMMIT = "bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48"
BASE_TREE = "7dcbaee45bb3e432ceb4c96816874d952a24fba4"
MANIFEST_NAME = "checkout-source-modes-v5.json"
GIT = "/usr/bin/git"
SCHEMA = "trnm.checked-checkout-permission-materialization.v5"
RELATIVE = "scripts/ci/checkout_source_permissions_v5.py"


class Refusal(RuntimeError):
    pass


def require(ok, reason):
    if not ok:
        raise Refusal(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def object_id(kind, data):
    return hashlib.sha1(kind.encode("ascii") + b" " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def exact_json(data):
    def pairs(values):
        result = {}
        for key, value in values:
            require(key not in result, "duplicate_json_key:" + key)
            result[key] = value
        return result
    return json.loads(data, object_pairs_hook=pairs)


def absolute(value):
    require(isinstance(value, str) and value.startswith("/") and value != "/", "absolute_path_required")
    require(posixpath.normpath(value) == value and not value.startswith("//"), "noncanonical_absolute_path")
    require(all(ord(c) >= 32 for c in value), "control_character_in_path")
    return value


def relative(value):
    require(isinstance(value, str) and value and not value.startswith("/"), "relative_path_required")
    require(posixpath.normpath(value) == value and all(p not in ("", ".", "..") for p in value.split("/")), "noncanonical_relative_path")
    require(all(ord(c) >= 32 for c in value), "control_character_in_path")
    return value


def stamp(s):
    return dict(device=s.st_dev, inode=s.st_ino, mode=stat.S_IMODE(s.st_mode),
                kind=stat.S_IFMT(s.st_mode), nlink=s.st_nlink, uid=s.st_uid,
                gid=s.st_gid, bytes=s.st_size, mtime_ns=s.st_mtime_ns,
                ctime_ns=s.st_ctime_ns, atime_ns=s.st_atime_ns)


def attributes(fd):
    return {name: {"bytes": len(value), "sha256": sha(value)}
            for name in sorted(os.listxattr(fd))
            for value in (os.getxattr(fd, name),)}


def stable(left, right, mode=None, permit_ctime=False):
    omitted = {"atime_ns"}
    if permit_ctime:
        omitted.add("ctime_ns")
    if mode is not None:
        omitted.add("mode")
    require({k: v for k, v in left.items() if k not in omitted}
            == {k: v for k, v in right.items() if k not in omitted}, "file_identity_or_content_changed")
    if mode is not None:
        require(right["mode"] == mode, "unexpected_file_mode")


def read_state(fd, expected_size=None):
    before = stamp(os.fstat(fd))
    require(before["kind"] == stat.S_IFREG and before["nlink"] == 1, "not_single_link_regular_file")
    if expected_size is not None:
        require(before["bytes"] == expected_size, "file_size_mismatch")
    attrs = attributes(fd)
    data = bytearray()
    while len(data) <= before["bytes"]:
        chunk = os.pread(fd, min(1024 * 1024, before["bytes"] + 1 - len(data)), len(data))
        if not chunk:
            break
        data.extend(chunk)
    after = stamp(os.fstat(fd))
    stable(before, after)
    require(len(data) == before["bytes"] and attributes(fd) == attrs, "file_changed_while_reading")
    after.update(sha256=sha(data), git_blob=object_id("blob", data), xattrs=attrs)
    return bytes(data), after


class Anchors:
    """Keep and revalidate every directory and regular-file descriptor."""
    def __init__(self):
        self.dirs = {}
        self.dir_inodes = {}
        self.files = {}
        self.file_inodes = {}

    def directory(self, path):
        if path in self.dirs:
            return self.dirs[path]["fd"]
        if path == "/":
            fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
            parent, name = None, None
        else:
            absolute(path)
            parent, name = posixpath.split(path)
            parent_fd = self.directory(parent)
            fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent_fd)
        try:
            s = os.fstat(fd)
            require(stat.S_ISDIR(s.st_mode), "parent_not_directory:" + path)
            key = (s.st_dev, s.st_ino)
            require(key not in self.dir_inodes, "aliased_parent_directory:" + path)
            self.dirs[path] = dict(fd=fd, parent=parent, name=name,
                identity=(s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid))
            self.dir_inodes[key] = path
            return fd
        except BaseException:
            os.close(fd)
            raise

    def regular(self, path, lock=False):
        absolute(path)
        require(path not in self.files, "duplicate_opened_path:" + path)
        parent, name = posixpath.split(path)
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
                     dir_fd=self.directory(parent))
        try:
            s = os.fstat(fd)
            require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1, "not_single_link_regular_file:" + path)
            key = (s.st_dev, s.st_ino)
            require(key not in self.file_inodes, "aliased_file_inode:" + path)
            if lock:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.files[path] = dict(fd=fd, parent=parent, name=name)
            self.file_inodes[key] = path
            self.verify_file(path)
            return fd
        except BaseException:
            if path not in self.files:
                os.close(fd)
            raise

    def verify_file(self, path):
        row = self.files[path]
        opened = os.fstat(row["fd"])
        named = os.stat(row["name"], dir_fd=self.dirs[row["parent"]]["fd"], follow_symlinks=False)
        require(stat.S_ISREG(named.st_mode) and named.st_nlink == 1 and opened.st_nlink == 1
                and (named.st_dev, named.st_ino) == (opened.st_dev, opened.st_ino),
                "file_path_identity_changed:" + path)

    def verify(self):
        for path, row in self.dirs.items():
            s = os.fstat(row["fd"])
            require((s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid) == row["identity"],
                    "parent_descriptor_changed:" + path)
            if row["parent"] is not None:
                named = os.stat(row["name"], dir_fd=self.dirs[row["parent"]]["fd"], follow_symlinks=False)
                require((named.st_dev, named.st_ino, named.st_mode, named.st_uid, named.st_gid)
                        == row["identity"], "parent_path_identity_changed:" + path)
        for path in self.files:
            self.verify_file(path)

    def close(self):
        for row in reversed(list(self.files.values())):
            os.close(row["fd"])
        for row in reversed(list(self.dirs.values())):
            os.close(row["fd"])


class Recorder:
    def __init__(self, anchors, output, root):
        absolute(output)
        require(output != root and not output.startswith(root + "/"), "evidence_directory_must_be_outside_root")
        parent, name = posixpath.split(output)
        parent_fd = anchors.directory(parent)
        os.mkdir(name, 0o700, dir_fd=parent_fd)
        self.fd = anchors.directory(output)
        self.log = os.open("events.jsonl", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_APPEND | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=self.fd)
        self.output = output
        self.event("started", root=root)

    def event(self, kind, **data):
        raw = (json.dumps(dict(time_ns=time.time_ns(), event=kind, **data), sort_keys=True) + "\n").encode()
        view = memoryview(raw)
        while view:
            n = os.write(self.log, view)
            require(n > 0, "short_event_write")
            view = view[n:]
        os.fsync(self.log)

    def report(self, value):
        raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
        fd = os.open("report.pending.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=self.fd)
        try:
            view = memoryview(raw)
            while view:
                n = os.write(fd, view)
                require(n > 0, "short_report_write")
                view = view[n:]
            os.fsync(fd)
        finally:
            os.close(fd)
        os.rename("report.pending.json", "report.json", src_dir_fd=self.fd, dst_dir_fd=self.fd)
        os.fsync(self.fd)
        return dict(path=self.output + "/report.json", bytes=len(raw), sha256=sha(raw))

    def close(self):
        os.close(self.log)


class Git:
    def __init__(self, root):
        self.root = root
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
                        GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0", LC_ALL="C")

    def run(self, *args):
        p = subprocess.run([GIT, "--no-replace-objects", "-c", "core.fsmonitor=false", "-C", self.root, *args],
                           env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        require(p.returncode == 0, "git_failed:" + " ".join(args) + ":" + p.stderr.decode(errors="replace"))
        return p.stdout

    def tree_entry(self, commit, path):
        raw = self.run("ls-tree", "-z", commit, "--", path)
        records = raw.split(b"\0")
        require(len(records) == 2 and records[-1] == b"", "git_path_missing_or_ambiguous:" + path)
        left, name = records[0].split(b"\t", 1)
        mode, kind, oid = left.decode("ascii").split(" ")
        require(name.decode("utf-8") == path and kind == "blob", "git_entry_not_exact_blob:" + path)
        return mode, oid

    def blob(self, oid):
        data = self.run("cat-file", "blob", oid)
        require(object_id("blob", data) == oid, "git_blob_object_mismatch")
        return data

    def verify(self, manifest):
        require(manifest["publication_authorities_frozen"] is True, "current_publication_authorities_unfrozen")
        require(self.run("rev-parse", "--show-toplevel").decode().strip() == self.root, "git_worktree_root_mismatch")
        require(self.run("rev-parse", "--show-object-format").strip() == b"sha1", "unsupported_git_object_format")
        graft = Path(self.run("rev-parse", "--git-path", "info/grafts").decode().strip())
        if not graft.is_absolute():
            graft = Path(self.root) / graft
        require(not graft.exists() and not graft.is_symlink(), "git_grafts_not_allowed")
        base_raw = self.run("cat-file", "commit", BASE_COMMIT)
        require(object_id("commit", base_raw) == BASE_COMMIT, "baseline_commit_object_mismatch")
        require(base_raw.splitlines()[0] == ("tree " + BASE_TREE).encode(), "baseline_tree_mismatch")
        head = self.run("rev-parse", "--verify", "HEAD^{commit}").decode().strip()
        require(object_id("commit", self.run("cat-file", "commit", head)) == head, "head_commit_object_mismatch")
        self.run("merge-base", "--is-ancestor", BASE_COMMIT, head)
        history = manifest["historical_manifest"]
        require(self.tree_entry(BASE_COMMIT, history["path"]) == ("100644", history["git_blob"]),
                "historical_manifest_baseline_entry_mismatch")
        require(self.tree_entry(head, history["path"]) == ("100644", history["git_blob"]),
                "historical_manifest_current_entry_mismatch")
        history_raw = self.blob(history["git_blob"])
        require(len(history_raw) == history["bytes"] and sha(history_raw) == history["sha256"],
                "historical_manifest_bytes_mismatch")
        historical = exact_json(history_raw)
        require(historical["schema"] == "trnm.checked-checkout-source-modes.v1"
                and set(historical["paths"]) == set(EXPECTED_PATHS), "historical_manifest_contract_mismatch")
        mode, manifest_blob = self.tree_entry(head, "config/hia/" + MANIFEST_NAME)
        require(mode == "100644" and sha(self.blob(manifest_blob)) == MANIFEST_SHA256,
                "current_git_permission_manifest_mismatch")
        authority_cache, history_cache = {}, {}
        for path, row in manifest["paths"].items():
            old = historical["paths"][path]
            require(json.dumps({k: v for k, v in row.items() if k != "authorities"}, sort_keys=True)
                    == json.dumps({k: v for k, v in old.items() if k != "authorities"}, sort_keys=True),
                    "historical_source_contract_changed:" + path)
            require(self.tree_entry(BASE_COMMIT, path) == ("100644", row["git_blob"]),
                    "baseline_git_source_mismatch:" + path)
            require(self.tree_entry(head, path) == ("100644", row["git_blob"]),
                    "current_git_source_mismatch:" + path)
            raw = self.blob(row["git_blob"])
            require(len(raw) == row["bytes"] and sha(raw) == row["sha256"], "baseline_source_bytes_mismatch:" + path)
            old_by_path = {item["path"]: item for item in old["authorities"]}
            require(len(old_by_path) == len(old["authorities"]), "duplicate_historical_authority")
            for authority in row["authorities"]:
                name = authority["path"]
                retained = old_by_path[name]
                require(authority["field"] == retained["field"], "authority_source_field_changed:" + name)
                require(authority["git_blob"] != retained["git_blob"],
                        "historical_authority_relabelled_as_current:" + name)
                if name not in history_cache:
                    require(self.tree_entry(BASE_COMMIT, name) == ("100644", retained["git_blob"]),
                            "historical_authority_entry_mismatch:" + name)
                    data = self.blob(retained["git_blob"])
                    require(len(data) == retained["bytes"] and sha(data) == retained["sha256"],
                            "historical_authority_bytes_mismatch:" + name)
                    history_cache[name] = exact_json(data)
                if name not in authority_cache:
                    require(self.tree_entry(head, name) == ("100644", authority["git_blob"]),
                            "current_git_authority_mismatch:" + name)
                    data = self.blob(authority["git_blob"])
                    require(len(data) == authority["bytes"] and sha(data) == authority["sha256"],
                            "current_authority_blob_bytes_mismatch:" + name)
                    authority_cache[name] = exact_json(data)
                for period, data in (("historical", history_cache[name]), ("current", authority_cache[name])):
                    pin = data[authority["field"]][path]
                    identity = pin["identity"] if "identity" in pin else pin
                    require(type(pin["mode"]) is int and pin["mode"] == row["materialized_mode"]
                            and type(identity["bytes"]) is int and identity["bytes"] == row["bytes"]
                            and identity["sha256"] == row["sha256"],
                            period + "_declared_source_pin_mismatch:" + path)
        require(len(authority_cache) == len(history_cache) == 10, "authority_count_mismatch")
        return dict(head=head, baseline_commit=BASE_COMMIT, baseline_tree=BASE_TREE,
                    source_count=18, original_authority_count=10, current_authority_count=10,
                    historical_manifest=history, publication_epoch="current-v5",
                    raw_git_permissions_claimed_compatible=False)

    def unchanged_head(self, head):
        require(self.run("rev-parse", "--verify", "HEAD^{commit}").decode().strip() == head, "git_head_changed_during_materialization")

EXPECTED_PATHS = (
    "hia/platform/mempool_durable_node_v1/publish.py",
    "hia/platform/mempool_terminal_gc_v1/original_oracle.py",
    "hia/platform/node_initialization_current_v1/install_publication.py",
    "hia/platform/node_integrated_source_v1/publish.py",
    "hia/platform/node_integrated_source_v2/publish.py",
    "hia/platform/tcp_frame_composition_v1/CONTRACT.md",
    "hia/platform/tcp_frame_composition_v1/linux_x64.S",
    "hia/platform/tcp_frame_composition_v1/static_build.py",
    "hia/platform/tcp_frame_io_v1/CONTRACT.md",
    "hia/platform/tcp_frame_io_v1/ingress-original-exact.rs",
    "hia/platform/tcp_frame_io_v1/step.hepta",
    "trillionnium/crates/trnm-pon-node/src/ingress.rs",
    "trillionnium/crates/trnm-pon-node/src/ingress_tcp_frame_original.rs",
    "trillionnium/crates/trnm-pon-node/src/ingress_tcp_frame_tests.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_tcp_frame.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/tcp_frame_io.rs",
)


HISTORICAL_MANIFEST = {'bytes': 21305,
 'git_blob': '887c2007b08abca7e7074f3164ad5d34f638d1fb',
 'path': 'config/hia/checkout-source-modes-v1.json',
 'sha256': '7bf64772079ec262b970d70a35ff536929cb9f6f6abf1a4525ad23e6f3719286'}

EXPECTED_SOURCE_CORE = {'hia/platform/mempool_durable_node_v1/publish.py': {'bytes': 15663,
                                                     'checkout_mode': 420,
                                                     'exec_class': 'non_executable',
                                                     'git_blob': '3867ae35e6661e0409ab273390e1bce4832d1da2',
                                                     'git_mode': '100644',
                                                     'materialized_mode': 384,
                                                     'sha256': '3dacd9699632ba2d34b6b20dab2be6f5d906a6a53d7909d2d18933e196c4c3fb'},
 'hia/platform/mempool_terminal_gc_v1/original_oracle.py': {'bytes': 8929,
                                                            'checkout_mode': 420,
                                                            'exec_class': 'non_executable',
                                                            'git_blob': 'd641b56520ec780462f6bbf23d3d6cde6a58d29a',
                                                            'git_mode': '100644',
                                                            'materialized_mode': 384,
                                                            'sha256': '21b1ba07ec831404990fb94e520d3fe4a0d41fe382c85fa62961dbab2e17621c'},
 'hia/platform/node_initialization_current_v1/install_publication.py': {'bytes': 113063,
                                                                        'checkout_mode': 420,
                                                                        'exec_class': 'non_executable',
                                                                        'git_blob': 'bcc7c0c04cc2a4d37c8027d61e290123fb59829c',
                                                                        'git_mode': '100644',
                                                                        'materialized_mode': 384,
                                                                        'sha256': '2ee7a6174a2d23ce2c8aa45456db2600c3d1cb2dda58446619d9ad07fb5d53f1'},
 'hia/platform/node_integrated_source_v1/publish.py': {'bytes': 20285,
                                                       'checkout_mode': 420,
                                                       'exec_class': 'non_executable',
                                                       'git_blob': '7ffc4fb58b14428b06139607bc332d9e9fed8ad4',
                                                       'git_mode': '100644',
                                                       'materialized_mode': 384,
                                                       'sha256': 'dbea6461387edd6dcc6692fc9dd8ac5b0ffaad9915f591272f79b38a6e42400b'},
 'hia/platform/node_integrated_source_v2/publish.py': {'bytes': 7847,
                                                       'checkout_mode': 420,
                                                       'exec_class': 'non_executable',
                                                       'git_blob': 'ea6574040b166643193c4e9f9d1a9b62988d4b0f',
                                                       'git_mode': '100644',
                                                       'materialized_mode': 384,
                                                       'sha256': '615b50616a8c6031f4f8a089211d7c0ba5f19bf439b7ba662df98eb769a9753d'},
 'hia/platform/tcp_frame_composition_v1/CONTRACT.md': {'bytes': 2432,
                                                       'checkout_mode': 420,
                                                       'exec_class': 'non_executable',
                                                       'git_blob': '28ae7403a3d44aa1828da0de25b25e4b7c30618c',
                                                       'git_mode': '100644',
                                                       'materialized_mode': 384,
                                                       'sha256': '8f5df3586d78f8b29ffadf1184d6c427edec68b806c81926a83fd08939ccc5d7'},
 'hia/platform/tcp_frame_composition_v1/linux_x64.S': {'bytes': 933,
                                                       'checkout_mode': 420,
                                                       'exec_class': 'non_executable',
                                                       'git_blob': '2f7176e269d26bc3cf7ecc7097b2bdae0c8123c6',
                                                       'git_mode': '100644',
                                                       'materialized_mode': 384,
                                                       'sha256': '1279c96fb081c59edaee492ebf649bbbb275909d837a49eccbcb7ceee4daebbc'},
 'hia/platform/tcp_frame_composition_v1/static_build.py': {'bytes': 8265,
                                                           'checkout_mode': 420,
                                                           'exec_class': 'non_executable',
                                                           'git_blob': '38d527a8894cc1e7bcc3ad1c3af81f9edb42bac4',
                                                           'git_mode': '100644',
                                                           'materialized_mode': 384,
                                                           'sha256': '450ab451f000bbbcbc8d495b2d94193b528cae3ece4a03fe89a0fde06ed5bdc4'},
 'hia/platform/tcp_frame_io_v1/CONTRACT.md': {'bytes': 3844,
                                              'checkout_mode': 420,
                                              'exec_class': 'non_executable',
                                              'git_blob': 'e1c5d284fff407098afdb0cf9d79d7d24ef01dcd',
                                              'git_mode': '100644',
                                              'materialized_mode': 384,
                                              'sha256': 'da52eb5568b723ede8a5e2f2c859e38fdd3e70df09012c5287101eb1c6d739aa'},
 'hia/platform/tcp_frame_io_v1/ingress-original-exact.rs': {'bytes': 2395,
                                                            'checkout_mode': 420,
                                                            'exec_class': 'non_executable',
                                                            'git_blob': '95b7902b5be76df83b684a3e43aaa48fb7f6d229',
                                                            'git_mode': '100644',
                                                            'materialized_mode': 384,
                                                            'sha256': 'f8086a181a335b4c1b76ae9738d88b396367601a165150ed1378cfa3d6cc1275'},
 'hia/platform/tcp_frame_io_v1/step.hepta': {'bytes': 13463,
                                             'checkout_mode': 420,
                                             'exec_class': 'non_executable',
                                             'git_blob': '12347f785f9711cf67bd100a1470f5f60e1691c4',
                                             'git_mode': '100644',
                                             'materialized_mode': 384,
                                             'sha256': '4473adf01143b4bbb620631bad8db669369e5821e4a74b8b26ea8976d134510a'},
 'trillionnium/crates/trnm-pon-node/src/ingress.rs': {'bytes': 252182,
                                                      'checkout_mode': 420,
                                                      'exec_class': 'non_executable',
                                                      'git_blob': 'ad12d048a2e70e39b45270c8e09a2a3a5e25837f',
                                                      'git_mode': '100644',
                                                      'materialized_mode': 384,
                                                      'sha256': '4f079dce7c4be987afd3dc17d70957fea0fd62b81e65f00ad864c1e37b8acc1f'},
 'trillionnium/crates/trnm-pon-node/src/ingress_tcp_frame_original.rs': {'bytes': 2395,
                                                                         'checkout_mode': 420,
                                                                         'exec_class': 'non_executable',
                                                                         'git_blob': '95b7902b5be76df83b684a3e43aaa48fb7f6d229',
                                                                         'git_mode': '100644',
                                                                         'materialized_mode': 384,
                                                                         'sha256': 'f8086a181a335b4c1b76ae9738d88b396367601a165150ed1378cfa3d6cc1275'},
 'trillionnium/crates/trnm-pon-node/src/ingress_tcp_frame_tests.rs': {'bytes': 9712,
                                                                      'checkout_mode': 420,
                                                                      'exec_class': 'non_executable',
                                                                      'git_blob': 'a3061a64d36c239e0a5181453ccceb80e86f5ac8',
                                                                      'git_mode': '100644',
                                                                      'materialized_mode': 384,
                                                                      'sha256': '5e6b669ca5a7d43195e674e75595f26438cb60220772ea5c1bd6c8cf697902d4'},
 'trillionnium/crates/trnm-sqlite-io-boundary/build.rs': {'bytes': 21389,
                                                          'checkout_mode': 420,
                                                          'exec_class': 'non_executable',
                                                          'git_blob': '4066594293f3be0189021c2fca18fa67bb4c5e9b',
                                                          'git_mode': '100644',
                                                          'materialized_mode': 384,
                                                          'sha256': '9deaf0b5d84716d0ea65b921c51dfe864d5ea07f7452d1758a375caf279d8a4f'},
 'trillionnium/crates/trnm-sqlite-io-boundary/build_tcp_frame.rs': {'bytes': 4671,
                                                                    'checkout_mode': 420,
                                                                    'exec_class': 'non_executable',
                                                                    'git_blob': '53ec455852e4023c0cb2891ab8b09fdcff932760',
                                                                    'git_mode': '100644',
                                                                    'materialized_mode': 384,
                                                                    'sha256': 'fd35e12133deaaf035712246c88f87863d9569e77f990db6778cd5df4e5b429f'},
 'trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs': {'bytes': 5991,
                                                            'checkout_mode': 420,
                                                            'exec_class': 'non_executable',
                                                            'git_blob': '01fad4ffc8f86b0f77aa3bb76c548ca7622b57cb',
                                                            'git_mode': '100644',
                                                            'materialized_mode': 384,
                                                            'sha256': '2dd19c8f595bc85c93af2828c06a280ff17ffd30d04cb34f89a9b10e2bf146c2'},
 'trillionnium/crates/trnm-sqlite-io-boundary/src/tcp_frame_io.rs': {'bytes': 6943,
                                                                     'checkout_mode': 420,
                                                                     'exec_class': 'non_executable',
                                                                     'git_blob': 'e662fa4de666ecd880f657e9cefe276694e4bed7',
                                                                     'git_mode': '100644',
                                                                     'materialized_mode': 384,
                                                                     'sha256': '2aa1d7ca5492eb3c0ce5dea5fc60ea3106af7ffd2a703d5576c0e8fbd2c6c6b6'}}

AUTHORITY_LOCATORS = {'hia/platform/mempool_durable_node_v1/publish.py': [{'field': 'sources',
                                                      'path': 'trillionnium/crates/trnm-worker-agent/native/worker_process_aarch64_manifest.json'},
                                                     {'field': 'sources',
                                                      'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_source.json'},
                                                     {'field': 'sources',
                                                      'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_flush_update_aarch64_v1/ingress_flush_update_source.json'},
                                                     {'field': 'sources',
                                                      'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_snapshot_aarch64_v1/ingress_snapshot_source.json'},
                                                     {'field': 'sources',
                                                      'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/log_append_aarch64_v1/log_append_source.json'},
                                                     {'field': 'sources',
                                                      'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_aarch64_v1/shell_leaf_manifest.json'},
                                                     {'field': 'sources',
                                                      'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_aarch64_v1/task_lock_source.json'},
                                                     {'field': 'sources',
                                                      'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_clock_aarch64_manifest.json'},
                                                     {'field': 'sources',
                                                      'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_decisions_aarch64_manifest.json'}],
 'hia/platform/mempool_terminal_gc_v1/original_oracle.py': [{'field': 'sources',
                                                             'path': 'trillionnium/crates/trnm-worker-agent/native/worker_process_aarch64_manifest.json'},
                                                            {'field': 'sources',
                                                             'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_source.json'},
                                                            {'field': 'sources',
                                                             'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_flush_update_aarch64_v1/ingress_flush_update_source.json'},
                                                            {'field': 'sources',
                                                             'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_snapshot_aarch64_v1/ingress_snapshot_source.json'},
                                                            {'field': 'sources',
                                                             'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/log_append_aarch64_v1/log_append_source.json'},
                                                            {'field': 'sources',
                                                             'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_aarch64_v1/shell_leaf_manifest.json'},
                                                            {'field': 'sources',
                                                             'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_aarch64_v1/task_lock_source.json'},
                                                            {'field': 'sources',
                                                             'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_clock_aarch64_manifest.json'},
                                                            {'field': 'sources',
                                                             'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_decisions_aarch64_manifest.json'}],
 'hia/platform/node_initialization_current_v1/install_publication.py': [{'field': 'sources',
                                                                         'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_source.json'},
                                                                        {'field': 'sources',
                                                                         'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_flush_update_aarch64_v1/ingress_flush_update_source.json'},
                                                                        {'field': 'sources',
                                                                         'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/log_append_aarch64_v1/log_append_source.json'}],
 'hia/platform/node_integrated_source_v1/publish.py': [{'field': 'sources',
                                                        'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_source.json'},
                                                       {'field': 'sources',
                                                        'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_flush_update_aarch64_v1/ingress_flush_update_source.json'},
                                                       {'field': 'sources',
                                                        'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/log_append_aarch64_v1/log_append_source.json'}],
 'hia/platform/node_integrated_source_v2/publish.py': [{'field': 'sources',
                                                        'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_source.json'},
                                                       {'field': 'sources',
                                                        'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_flush_update_aarch64_v1/ingress_flush_update_source.json'},
                                                       {'field': 'sources',
                                                        'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/log_append_aarch64_v1/log_append_source.json'}],
 'hia/platform/tcp_frame_composition_v1/CONTRACT.md': [{'field': 'source_map',
                                                        'path': 'trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_manifest.json'}],
 'hia/platform/tcp_frame_composition_v1/linux_x64.S': [{'field': 'source_map',
                                                        'path': 'trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_manifest.json'}],
 'hia/platform/tcp_frame_composition_v1/static_build.py': [{'field': 'source_map',
                                                            'path': 'trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_manifest.json'}],
 'hia/platform/tcp_frame_io_v1/CONTRACT.md': [{'field': 'source_map',
                                               'path': 'trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_manifest.json'}],
 'hia/platform/tcp_frame_io_v1/ingress-original-exact.rs': [{'field': 'source_map',
                                                             'path': 'trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_manifest.json'}],
 'hia/platform/tcp_frame_io_v1/step.hepta': [{'field': 'source_map',
                                              'path': 'trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_manifest.json'}],
 'trillionnium/crates/trnm-pon-node/src/ingress.rs': [{'field': 'source_map',
                                                       'path': 'trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_manifest.json'}],
 'trillionnium/crates/trnm-pon-node/src/ingress_tcp_frame_original.rs': [{'field': 'source_map',
                                                                          'path': 'trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_manifest.json'}],
 'trillionnium/crates/trnm-pon-node/src/ingress_tcp_frame_tests.rs': [{'field': 'source_map',
                                                                       'path': 'trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_manifest.json'}],
 'trillionnium/crates/trnm-sqlite-io-boundary/build.rs': [{'field': 'source_map',
                                                           'path': 'trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_manifest.json'}],
 'trillionnium/crates/trnm-sqlite-io-boundary/build_tcp_frame.rs': [{'field': 'source_map',
                                                                     'path': 'trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_manifest.json'}],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs': [{'field': 'source_map',
                                                             'path': 'trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_manifest.json'}],
 'trillionnium/crates/trnm-sqlite-io-boundary/src/tcp_frame_io.rs': [{'field': 'source_map',
                                                                      'path': 'trillionnium/crates/trnm-sqlite-io-boundary/native/tcp_frame_io_manifest.json'}]}


def validate_manifest(value, raw):
    require(type(value) is dict and set(value) == {
        "base_commit", "base_tree", "path_count", "paths", "current_authority_count",
        "historical_manifest", "publication_authorities_frozen",
        "raw_standard_modes_remain_distinct", "schema"}, "manifest_fields_mismatch")
    require(value["schema"] == "trnm.checked-checkout-source-modes.v5"
            and value["base_commit"] == BASE_COMMIT and value["base_tree"] == BASE_TREE
            and type(value["path_count"]) is int and value["path_count"] == 18
            and type(value["current_authority_count"]) is int and value["current_authority_count"] == 10
            and value["raw_standard_modes_remain_distinct"] is True, "manifest_contract_mismatch")
    require(type(value["publication_authorities_frozen"]) is bool
            and value["publication_authorities_frozen"] is True,
            "current_publication_authorities_unfrozen")
    require(json.dumps(value["historical_manifest"], sort_keys=True)
            == json.dumps(HISTORICAL_MANIFEST, sort_keys=True), "historical_manifest_identity_mismatch")
    require(type(value["paths"]) is dict and set(value["paths"]) == set(EXPECTED_PATHS), "unknown_or_missing_source_path")
    seen_authorities = {}
    for path, row in value["paths"].items():
        relative(path)
        require(type(row) is dict and set(row) == {
            "authorities", "bytes", "checkout_mode", "exec_class",
            "git_blob", "git_mode", "materialized_mode", "sha256"}, "source_fields_mismatch")
        require(type(row["bytes"]) is int and row["bytes"] > 0
                and type(row["checkout_mode"]) is int and row["checkout_mode"] == 0o644
                and type(row["materialized_mode"]) is int and row["materialized_mode"] == 0o600
                and row["git_mode"] == "100644" and row["exec_class"] == "non_executable", "source_permission_contract_mismatch")
        for key, length in (("git_blob", 40), ("sha256", 64)):
            require(type(row[key]) is str and len(row[key]) == length
                    and set(row[key]) <= set("0123456789abcdef"), "invalid_source_identity")
        require(json.dumps({k: v for k, v in row.items() if k != "authorities"}, sort_keys=True)
                == json.dumps(EXPECTED_SOURCE_CORE[path], sort_keys=True), "fixed_eighteen_source_identity_changed:" + path)
        require(type(row["authorities"]) is list and row["authorities"], "missing_current_authority")
        locators = []
        for authority in row["authorities"]:
            require(type(authority) is dict and set(authority) == {"path", "bytes", "sha256", "git_blob", "field"},
                    "authority_fields_mismatch")
            relative(authority["path"])
            require(authority["field"] in ("sources", "source_map")
                    and type(authority["bytes"]) is int and authority["bytes"] > 0,
                    "authority_contract_mismatch")
            for key, length in (("git_blob", 40), ("sha256", 64)):
                require(type(authority[key]) is str and len(authority[key]) == length
                        and set(authority[key]) <= set("0123456789abcdef"), "invalid_authority_identity")
            locators.append({"path": authority["path"], "field": authority["field"]})
            if authority["path"] in seen_authorities:
                require(json.dumps(seen_authorities[authority["path"]], sort_keys=True)
                        == json.dumps(authority, sort_keys=True), "inconsistent_current_authority_identity")
            else:
                seen_authorities[authority["path"]] = authority
        require(locators == AUTHORITY_LOCATORS[path], "current_authority_roster_changed:" + path)
    require(len(seen_authorities) == 10, "current_authority_count_mismatch")
    require(sha(raw) == MANIFEST_SHA256, "unrecognized_manifest_bytes")
    return value


def run(root, manifest_path, output, apply):
    root, manifest_path, output = absolute(root), absolute(manifest_path), absolute(output)
    require(type(apply) is bool, "explicit_action_required")
    anchors = Anchors()
    recorder = None
    opened = []
    attempted = []
    before = {}
    result = dict(schema=SCHEMA, root=root, action="apply" if apply else "check",
                  started_ns=time.time_ns(), source_count=18,
                  native_execution_qualified=False,
                  publication_reader_validation_executed=False,
                  global_open_file_quiescence_claimed=False,
                  content_replacement_performed=False,
                  operation_locks_created=False)
    try:
        require(sys.platform.startswith("linux"), "linux_descriptor_contract_required")
        anchors.directory(root)
        recorder = Recorder(anchors, output, root)
        manifest_fd = anchors.regular(manifest_path)
        raw, manifest_state = read_state(manifest_fd)
        manifest = validate_manifest(exact_json(raw), raw)
        result["manifest"] = dict(path=manifest_path, bytes=len(raw), sha256=sha(raw))
        git = Git(root)
        result["git"] = git.verify(manifest)
        source_path = str(Path(__file__).absolute())
        source_fd = anchors.regular(source_path, lock=True)
        source_raw, source_state = read_state(source_fd)
        require(source_state["mode"] in (0o600, 0o644), "tool_source_unsafe_mode")
        require(git.tree_entry(result["git"]["head"], RELATIVE) == ("100644", source_state["git_blob"]),
                "executing_tool_not_exact_current_git_source")
        require(git.blob(source_state["git_blob"]) == source_raw, "executing_tool_bytes_mismatch")
        result["executing_source"] = dict(path=source_path, git_path=RELATIVE,
                                           bytes=len(source_raw), sha256=sha(source_raw))
        authorities = {row["path"]: row for source in manifest["paths"].values() for row in source["authorities"]}
        authority_opened = []
        authority_before = {}
        for path, expected in sorted(authorities.items()):
            fd = anchors.regular(root + "/" + path, lock=True)
            _, state = read_state(fd, expected["bytes"])
            require(state["sha256"] == expected["sha256"] and state["git_blob"] == expected["git_blob"],
                    "current_authority_bytes_mismatch:" + path)
            authority_opened.append((path, fd))
            authority_before[path] = state
        result["authority_before"] = authority_before
        for path in EXPECTED_PATHS:
            expected = manifest["paths"][path]
            fd = anchors.regular(root + "/" + path, lock=True)
            _, state = read_state(fd, expected["bytes"])
            require(state["mode"] in (0o644, 0o600), "source_mode_not_0644_or_0600:" + path)
            require(state["sha256"] == expected["sha256"] and state["git_blob"] == expected["git_blob"], "working_source_bytes_mismatch:" + path)
            require(not (state["mode"] == 0o644 and "system.posix_acl_access" in state["xattrs"]), "access_acl_would_require_non_chmod_change:" + path)
            opened.append((path, fd))
            before[path] = state
        result["before"] = before
        planned = [path for path, _ in opened if before[path]["mode"] == 0o644]
        result["planned_paths"] = planned
        result["required_change_count"] = len(planned)

        def verify_sources(changed):
            anchors.verify()
            _, actual_manifest = read_state(manifest_fd)
            stable(manifest_state, actual_manifest)
            _, current_source = read_state(source_fd)
            stable(source_state, current_source)
            authority_after = {}
            for path, fd in authority_opened:
                _, actual = read_state(fd, authority_before[path]["bytes"])
                stable(authority_before[path], actual)
                authority_after[path] = actual
            result["authority_after"] = authority_after
            states = {}
            for path, fd in opened:
                _, current = read_state(fd, before[path]["bytes"])
                stable(before[path], current,
                       mode=(0o600 if path in changed else before[path]["mode"]),
                       permit_ctime=path in changed)
                states[path] = current
            git.unchanged_head(result["git"]["head"])
            return states

        verify_sources(set())
        recorder.event("all_preconditions_verified", git=result["git"], before=before,
                       authority_before=authority_before, planned_paths=planned)
        if apply:
            for path, fd in opened:
                if path not in planned:
                    continue
                anchors.verify()
                _, immediate = read_state(fd, before[path]["bytes"])
                stable(before[path], immediate)
                recorder.event("chmod_intent", path=path, before=before[path], target_mode=0o600)
                attempted.append((path, fd))
                os.fchmod(fd, 0o600)
                os.fsync(fd)
                _, current = read_state(fd, before[path]["bytes"])
                stable(before[path], current, mode=0o600, permit_ctime=True)
                recorder.event("chmod_verified", path=path, after=current)
        result["after"] = verify_sources(set(planned) if apply else set())
        result["changed_paths"] = [path for path, _ in attempted]
        result["changed_count"] = len(attempted)
        result["rollback_attempted"] = False
        result["permissions_materialized"] = apply or not planned
        result["source_bytes_inode_owner_mtime_xattrs_preserved"] = True
        result["ctime_changes_permitted_only_for_changed_files"] = True
        result["status"] = ("SOURCE_PERMISSIONS_MATERIALIZED" if apply or not planned
                            else "SOURCE_PERMISSION_MATERIALIZATION_REQUIRED")
        result["finished_ns"] = time.time_ns()
        recorder.event("completed", status=result["status"], changed_count=len(attempted))
        pin = recorder.report(result)
        return (0 if result["permissions_materialized"] else 3), dict(status=result["status"], report=pin)
    except BaseException as error:
        rollback_errors = []
        rollback_states = {}
        for path, fd in reversed(attempted):
            try:
                current = os.fstat(fd)
                require((current.st_dev, current.st_ino) == (before[path]["device"], before[path]["inode"]),
                        "rollback_descriptor_identity_changed:" + path)
                if stat.S_IMODE(current.st_mode) != before[path]["mode"]:
                    os.fchmod(fd, before[path]["mode"])
                    os.fsync(fd)
                _, restored = read_state(fd, before[path]["bytes"])
                stable(before[path], restored, mode=before[path]["mode"], permit_ctime=True)
                rollback_states[path] = restored
            except BaseException as rollback_error:
                rollback_errors.append(dict(path=path, type=type(rollback_error).__name__, message=str(rollback_error)))
        if attempted:
            try:
                anchors.verify()
                for path, fd in opened:
                    _, current = read_state(fd, before[path]["bytes"])
                    stable(before[path], current, mode=before[path]["mode"],
                           permit_ctime=path in {p for p, _ in attempted})
            except BaseException as interval_error:
                rollback_errors.append(dict(scope="source_interval", type=type(interval_error).__name__, message=str(interval_error)))
        result.update(status="REJECTED_AND_ROLLED_BACK" if attempted and not rollback_errors
                      else ("ROLLBACK_INCOMPLETE" if rollback_errors else "REJECTED_BEFORE_SOURCE_CHANGE"),
                      error=dict(type=type(error).__name__, message=str(error)),
                      changed_paths=[path for path, _ in attempted],
                      changed_count=len(attempted),
                      rollback_attempted=bool(attempted),
                      rollback_scope="18_source_permission_targets",
                      rollback_complete=not rollback_errors,
                      rollback_states=rollback_states, rollback_errors=rollback_errors,
                      permissions_materialized=False, finished_ns=time.time_ns())
        pin = None
        if recorder is not None:
            try:
                recorder.event("rejected", error=result["error"], rollback_complete=result["rollback_complete"],
                               rollback_states=rollback_states, rollback_errors=rollback_errors)
                try:
                    os.stat("report.pending.json", dir_fd=recorder.fd, follow_symlinks=False)
                except FileNotFoundError:
                    pass
                else:
                    os.rename("report.pending.json", "report.incomplete.json", src_dir_fd=recorder.fd, dst_dir_fd=recorder.fd)
                pin = recorder.report(result)
            except BaseException as record_error:
                result["record_error"] = dict(type=type(record_error).__name__, message=str(record_error))
        return (4 if rollback_errors else 2), dict(status=result["status"], error=result["error"], report=pin,
                                                 rollback_complete=result["rollback_complete"],
                                                 record_error=result.get("record_error"))
    finally:
        if recorder is not None:
            recorder.close()
        anchors.close()



# Mode-only historical policy; this does not execute a historical publication reader.
HISTORICAL_ROOTS = {'D': {'commit': '73dd84052af66917fa35d9e193fc95a748272200',
       'tree': '38c23052dad9aa621c67b777946bfa5b6c8c141f'},
 'N': {'commit': '825a83e79108ec509cdd21e20d318c9f91711945',
       'tree': 'ee389c1f8c3e0580cb474b3f5a94e75fe34ebf03'},
 'S': {'commit': '346c5b06f8ed9e6ca99beb10f70a17a974268c18',
       'tree': 'e8d6626edb10940d4a28f12824003cfbc33da4f8'},
 'T': {'commit': '2f608a091f3bdb7b4354d57871c59dd819b4c89c',
       'tree': '4328e20c9108d8fac38ab3d3b4ba92fcd3f745d8'},
 'baseline': {'commit': 'bbd2f1e239f81c5b33877b4ce293df7f6e6a2b48',
              'tree': '7dcbaee45bb3e432ceb4c96816874d952a24fba4'},
 'incoming': {'commit': 'ef8b3d4c758e222b0cc156601f94078e5a90ef65',
              'tree': 'bf32eda9cc5a185c8bc6ba7a595b228594a102cf'},
 'phase2': {'commit': '56eb81595334cead1980e5efc7a1370cd2175728',
            'tree': '1f4d01978d61d4f7d442bcbb8dd5e57d4aea6ab6'},
 'publication_parent': {'commit': 'c25420bb252970e1b00b7637c73fe3459746e36a',
                        'tree': '612397b7d267e180d8980b560047fbdf7ee34fe2'},
 'source_parent': {'commit': 'b2db49104fc746e3af1fffae045edd2bee45eb9d',
                   'tree': '64163625ddc886cb2c3fd95b36838887ec7174d2'},
 'subreaper': {'commit': '44e57314582ce9f48838fcda498a0435b8bb89e2',
               'tree': '35055da034968d267bc13e8ae982acd47c8640e5'}}
HISTORICAL_ROOTS['predecessor'] = {
    'commit': '059d803645cc4d5c5c185d654ce031dcdb662e48',
    'tree': '487a13061c8cecfd96cdad5b86c4937c5debf906',
}
HISTORICAL_ENTRY_OVERRIDES = {
 "incoming": {"trillionnium/crates/trnm-pon-node/src/ingress.rs": ("100644", "61493e42ca99a588037566fdc2d740c4d3caffaf")},
 "phase2": {"trillionnium/crates/trnm-pon-node/src/ingress.rs": ("100644", "61493e42ca99a588037566fdc2d740c4d3caffaf")},
}


def historical_policy(role):
    require(type(role) is str and role in HISTORICAL_ROOTS, "unknown_historical_mode_role")
    entries = {name: ("100644", EXPECTED_SOURCE_CORE[name]["git_blob"]) for name in EXPECTED_PATHS}
    entries.update(HISTORICAL_ENTRY_OVERRIDES.get(role, {}))
    selected = tuple(name for name in EXPECTED_PATHS if entries[name] == ("100644", EXPECTED_SOURCE_CORE[name]["git_blob"]))
    require(len(selected) == (17 if role in ("incoming", "phase2") else 18), "historical_mode_policy_count")
    return entries, selected



# The two existing historical roots share this exact original shallow boundary.
# This branch attests fixed commit/tree/body modes and makes no completeness claim
# about history before that boundary. Complete repositories are also accepted.
def historical_shallow_boundary(git, role):
    shallow = git.run("rev-parse", "--is-shallow-repository").strip()
    require(shallow in (b"true", b"false"), "historical_shallow_state_invalid")
    path = Path(git.run("rev-parse", "--path-format=absolute", "--git-path", "shallow").decode().strip())
    require(path.is_absolute() and path.resolve(strict=False) == path, "historical_shallow_path_noncanonical")
    if shallow == b"false":
        require(not path.exists() and not path.is_symlink(), "unexpected_historical_shallow_metadata")
        return {"shallow": False}
    require(role in ("baseline", "phase2"), "unsupported_historical_shallow_role")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        raw, state = read_state(fd, 41)
        require(raw == b"80aa0e0b54cf24f3862326341fdc16c6ad1c4d33\n"
                and sha(raw) == "1fb6124da2ea3b0b2dfcfa4e4c0eff39009991f4d762a77e9e2b793f23abda42",
                "historical_shallow_boundary_mismatch")
        state.pop("atime_ns")
        return {"shallow": True, "boundary": "80aa0e0b54cf24f3862326341fdc16c6ad1c4d33", "state": state}
    finally:
        os.close(fd)


def historical_state(git, role):
    expected = HISTORICAL_ROOTS[role] if type(role) is str and role in HISTORICAL_ROOTS else None
    require(expected is not None, "unknown_historical_mode_role")
    require(git.run("rev-parse", "--show-toplevel").decode().strip() == git.root, "historical_git_root_mismatch")
    require(git.run("rev-parse", "--show-object-format").strip() == b"sha1", "historical_git_object_format")
    graft = Path(git.run("rev-parse", "--git-path", "info/grafts").decode().strip())
    if not graft.is_absolute():
        graft = Path(git.root) / graft
    require(not graft.exists() and not graft.is_symlink(), "historical_grafts_not_allowed")
    head = git.run("rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    tree = git.run("rev-parse", "--verify", "HEAD^{tree}").decode().strip()
    require(head == expected["commit"] and tree == expected["tree"], "historical_commit_tree_mismatch")
    shallow_metadata = historical_shallow_boundary(git, role)
    commit = git.run("cat-file", "commit", head)
    require(object_id("commit", commit) == head and commit.splitlines()[0] == ("tree " + tree).encode(),
            "historical_actual_commit_object")
    policy, selected = historical_policy(role)
    entries = {name: git.tree_entry(head, name) for name in EXPECTED_PATHS}
    require(entries == policy, "historical_fixed_entry_policy_mismatch")
    return dict(role=role, head=head, tree=tree, entries=entries, selected_paths=list(selected), shallow_metadata=shallow_metadata,
                index_stage_sha256=sha(git.run("ls-files", "--stage", "-z")),
                index_flags_sha256=sha(git.run("ls-files", "-v", "-z")))


def historical_locations(root, historical_root, output, role):
    historical_policy(role)
    root, historical_root, output = absolute(root), absolute(historical_root), absolute(output)
    current, history, destination = Path(root), Path(historical_root), Path(output)
    require(current.resolve(strict=True) == current and history.resolve(strict=True) == history,
            "historical_roots_must_be_canonical")
    require(current != history and not current.is_relative_to(history) and not history.is_relative_to(current),
            "historical_root_must_be_independent")
    require(destination.resolve(strict=False) == destination, "historical_output_must_be_canonical")
    require(all(destination != source and not destination.is_relative_to(source) and not source.is_relative_to(destination)
                for source in (current, history)), "historical_output_overlaps_source")
    return root, historical_root, output

def historical_index_path(git):
    path = Path(git.run("rev-parse", "--git-path", "index").decode().strip())
    if not path.is_absolute():
        path = Path(git.root) / path
    require(path.is_absolute() and path.resolve(strict=True) == path,
            "historical_index_path_must_be_canonical")
    return path

def run_historical(root, historical_root, role, manifest_path, output, apply):
    root, historical_root, output = historical_locations(root, historical_root, output, role)
    manifest_path = absolute(manifest_path)
    require(type(apply) is bool, "explicit_action_required")
    anchors = Anchors()
    recorder = None
    opened = []
    attempted = []
    before = {}
    result = dict(schema=SCHEMA, root=root, action="apply" if apply else "check",
                  started_ns=time.time_ns(), source_count=18,
                  native_execution_qualified=False,
                  publication_reader_validation_executed=False,
                  global_open_file_quiescence_claimed=False,
                  content_replacement_performed=False,
                  operation_locks_created=False)
    try:
        require(sys.platform.startswith("linux"), "linux_descriptor_contract_required")
        anchors.directory(root)
        anchors.directory(historical_root)
        recorder = Recorder(anchors, output, root)
        manifest_fd = anchors.regular(manifest_path)
        raw, manifest_state = read_state(manifest_fd)
        manifest = validate_manifest(exact_json(raw), raw)
        result["manifest"] = dict(path=manifest_path, bytes=len(raw), sha256=sha(raw))
        git = Git(root)
        result["git"] = git.verify(manifest)
        historical_git = Git(historical_root)
        historical_before = historical_state(historical_git, role)
        result["historical_git"] = historical_before
        result["historical_root"] = historical_root
        result["historical_role"] = role
        result["source_count"] = len(historical_before["selected_paths"])
        result["fixed_source_universe_count"] = 18
        index_path = historical_index_path(historical_git)
        index_fd = anchors.regular(str(index_path), lock=True)
        _, index_before = read_state(index_fd)
        source_path = str(Path(__file__).absolute())
        source_fd = anchors.regular(source_path, lock=True)
        source_raw, source_state = read_state(source_fd)
        require(source_state["mode"] in (0o600, 0o644), "tool_source_unsafe_mode")
        require(git.tree_entry(result["git"]["head"], RELATIVE) == ("100644", source_state["git_blob"]),
                "executing_tool_not_exact_current_git_source")
        require(git.blob(source_state["git_blob"]) == source_raw, "executing_tool_bytes_mismatch")
        result["executing_source"] = dict(path=source_path, git_path=RELATIVE,
                                           bytes=len(source_raw), sha256=sha(source_raw))
        authorities = {row["path"]: row for source in manifest["paths"].values() for row in source["authorities"]}
        authority_opened = []
        authority_before = {}
        for path, expected in sorted(authorities.items()):
            fd = anchors.regular(root + "/" + path, lock=True)
            _, state = read_state(fd, expected["bytes"])
            require(state["sha256"] == expected["sha256"] and state["git_blob"] == expected["git_blob"],
                    "current_authority_bytes_mismatch:" + path)
            authority_opened.append((path, fd))
            authority_before[path] = state
        result["authority_before"] = authority_before
        for path in historical_before["selected_paths"]:
            expected = manifest["paths"][path]
            fd = anchors.regular(historical_root + "/" + path, lock=True)
            _, state = read_state(fd, expected["bytes"])
            require(state["mode"] in (0o644, 0o600), "source_mode_not_0644_or_0600:" + path)
            require(state["sha256"] == expected["sha256"] and state["git_blob"] == expected["git_blob"], "working_source_bytes_mismatch:" + path)
            require(not (state["mode"] == 0o644 and "system.posix_acl_access" in state["xattrs"]), "access_acl_would_require_non_chmod_change:" + path)
            opened.append((path, fd))
            before[path] = state
        passive_opened, passive_before = [], {}
        for path in EXPECTED_PATHS:
            if path in historical_before["selected_paths"]:
                continue
            fd = anchors.regular(historical_root + "/" + path, lock=True)
            data, state = read_state(fd)
            expected_entry = historical_before["entries"][path]
            require(state["mode"] in (0o644, 0o600) and state["git_blob"] == expected_entry[1]
                    and historical_git.blob(expected_entry[1]) == data,
                    "untouched_historical_entry_changed:" + path)
            passive_opened.append((path, fd))
            passive_before[path] = state
        result["untouched_historical_before"] = passive_before
        result["before"] = before
        planned = [path for path, _ in opened if before[path]["mode"] == 0o644]
        result["planned_paths"] = planned
        result["required_change_count"] = len(planned)

        def verify_sources(changed):
            anchors.verify()
            _, actual_manifest = read_state(manifest_fd)
            stable(manifest_state, actual_manifest)
            _, current_source = read_state(source_fd)
            stable(source_state, current_source)
            authority_after = {}
            for path, fd in authority_opened:
                _, actual = read_state(fd, authority_before[path]["bytes"])
                stable(authority_before[path], actual)
                authority_after[path] = actual
            result["authority_after"] = authority_after
            states = {}
            for path, fd in opened:
                _, current = read_state(fd, before[path]["bytes"])
                stable(before[path], current,
                       mode=(0o600 if path in changed else before[path]["mode"]),
                       permit_ctime=path in changed)
                states[path] = current
            git.unchanged_head(result["git"]["head"])
            require(historical_state(historical_git, role) == historical_before, "historical_git_interval_changed")
            _, index_after = read_state(index_fd)
            stable(index_before, index_after)
            for path, fd in passive_opened:
                _, state = read_state(fd, passive_before[path]["bytes"])
                stable(passive_before[path], state)
            return states

        verify_sources(set())
        recorder.event("all_preconditions_verified", git=result["git"], before=before,
                       authority_before=authority_before, planned_paths=planned)
        if apply:
            for path, fd in opened:
                if path not in planned:
                    continue
                anchors.verify()
                _, immediate = read_state(fd, before[path]["bytes"])
                stable(before[path], immediate)
                recorder.event("chmod_intent", path=path, before=before[path], target_mode=0o600)
                attempted.append((path, fd))
                os.fchmod(fd, 0o600)
                os.fsync(fd)
                _, current = read_state(fd, before[path]["bytes"])
                stable(before[path], current, mode=0o600, permit_ctime=True)
                recorder.event("chmod_verified", path=path, after=current)
        result["after"] = verify_sources(set(planned) if apply else set())
        result["changed_paths"] = [path for path, _ in attempted]
        result["changed_count"] = len(attempted)
        result["rollback_attempted"] = False
        result["historical_reader_executed"] = False
        result["permissions_materialized"] = apply or not planned
        result["source_bytes_inode_owner_mtime_xattrs_preserved"] = True
        result["ctime_changes_permitted_only_for_changed_files"] = True
        result["status"] = ("SOURCE_PERMISSIONS_MATERIALIZED" if apply or not planned
                            else "SOURCE_PERMISSION_MATERIALIZATION_REQUIRED")
        result["finished_ns"] = time.time_ns()
        recorder.event("completed", status=result["status"], changed_count=len(attempted))
        pin = recorder.report(result)
        return (0 if result["permissions_materialized"] else 3), dict(status=result["status"], report=pin)
    except BaseException as error:
        rollback_errors = []
        rollback_states = {}
        for path, fd in reversed(attempted):
            try:
                current = os.fstat(fd)
                require((current.st_dev, current.st_ino) == (before[path]["device"], before[path]["inode"]),
                        "rollback_descriptor_identity_changed:" + path)
                if stat.S_IMODE(current.st_mode) != before[path]["mode"]:
                    os.fchmod(fd, before[path]["mode"])
                    os.fsync(fd)
                _, restored = read_state(fd, before[path]["bytes"])
                stable(before[path], restored, mode=before[path]["mode"], permit_ctime=True)
                rollback_states[path] = restored
            except BaseException as rollback_error:
                rollback_errors.append(dict(path=path, type=type(rollback_error).__name__, message=str(rollback_error)))
        if attempted:
            try:
                anchors.verify()
                for path, fd in opened:
                    _, current = read_state(fd, before[path]["bytes"])
                    stable(before[path], current, mode=before[path]["mode"],
                           permit_ctime=path in {p for p, _ in attempted})
            except BaseException as interval_error:
                rollback_errors.append(dict(scope="source_interval", type=type(interval_error).__name__, message=str(interval_error)))
        result.update(status="REJECTED_AND_ROLLED_BACK" if attempted and not rollback_errors
                      else ("ROLLBACK_INCOMPLETE" if rollback_errors else "REJECTED_BEFORE_SOURCE_CHANGE"),
                      error=dict(type=type(error).__name__, message=str(error)),
                      changed_paths=[path for path, _ in attempted],
                      changed_count=len(attempted),
                      rollback_attempted=bool(attempted),
                      rollback_scope="fixed_historical_matching_source_targets",
                      rollback_complete=not rollback_errors,
                      rollback_states=rollback_states, rollback_errors=rollback_errors,
                      permissions_materialized=False, finished_ns=time.time_ns())
        pin = None
        if recorder is not None:
            try:
                recorder.event("rejected", error=result["error"], rollback_complete=result["rollback_complete"],
                               rollback_states=rollback_states, rollback_errors=rollback_errors)
                try:
                    os.stat("report.pending.json", dir_fd=recorder.fd, follow_symlinks=False)
                except FileNotFoundError:
                    pass
                else:
                    os.rename("report.pending.json", "report.incomplete.json", src_dir_fd=recorder.fd, dst_dir_fd=recorder.fd)
                pin = recorder.report(result)
            except BaseException as record_error:
                result["record_error"] = dict(type=type(record_error).__name__, message=str(record_error))
        return (4 if rollback_errors else 2), dict(status=result["status"], error=result["error"], report=pin,
                                                 rollback_complete=result["rollback_complete"],
                                                 record_error=result.get("record_error"))
    finally:
        if recorder is not None:
            recorder.close()
        anchors.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, help="Absolute repository root; genuine C1 bbd2f1e ancestor required")
    parser.add_argument("--manifest", help="Pinned v4 manifest; default is ROOT/config/hia/checkout-source-modes-v5.json")
    parser.add_argument("--output", required=True, help="New evidence directory outside the repository")
    parser.add_argument("--historical-role", choices=sorted(HISTORICAL_ROOTS), help="Explicit immutable historical source-mode policy")
    parser.add_argument("--historical-root", help="Independent genuine checkout for --historical-role")
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--check", action="store_true", help="Read only: exit 3 when exact valid 0644 sources need materialization")
    actions.add_argument("--apply", action="store_true", help="Validate all 18, then fchmod only required existing descriptors")
    args = parser.parse_args(argv)
    def interrupted(signum, frame):
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        raise InterruptedError("signal:" + str(signum))
    previous = {s: signal.signal(s, interrupted) for s in (signal.SIGINT, signal.SIGTERM)}
    try:
        require(bool(args.historical_role) == bool(args.historical_root), "historical_role_root_pair_required")
        manifest = args.manifest or args.root + "/config/hia/" + MANIFEST_NAME
        if args.historical_role:
            code, value = run_historical(args.root, args.historical_root, args.historical_role, manifest, args.output, args.apply)
        else:
            code, value = run(args.root, manifest, args.output, args.apply)
        print(json.dumps(value, sort_keys=True))
        return code
    finally:
        for s, handler in previous.items():
            signal.signal(s, handler)


if __name__ == "__main__":
    raise SystemExit(main())
