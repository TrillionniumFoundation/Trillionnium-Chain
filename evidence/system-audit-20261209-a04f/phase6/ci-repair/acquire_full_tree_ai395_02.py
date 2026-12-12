#!/usr/bin/env python3
"""One bounded public source acquisition, complete blob check and old-gate replay."""
import datetime
import gzip
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile
import time
import traceback
import urllib.parse
import urllib.request

HEAD = "73c7e2b51aecc8358dff733e2a75826e61c5da8b"
ROOT = pathlib.Path("/home/qq/chain-ci-complete-tree-73c7-a04f-02")
EXPECTED = pathlib.Path("/home/qq/chain-ci-tree-a04f-73c7.expected.json.gz")
EXPECTED_SHA = "30a0225b38784cdc47489a5c7a05c94f47c1dfc9bb7abbb3502a057ff69cf03c"
START = time.monotonic()
DEADLINE = START + 1100

def save(name, data):
    (ROOT / name).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")

def remaining(cap):
    left = DEADLINE - time.monotonic()
    if left < 5:
        raise TimeoutError("original source-audit deadline exhausted")
    return min(left - 4, cap)

def command(label, args, cwd, cap=30):
    t = time.monotonic()
    with (ROOT / (label + ".stdout")).open("xb") as out, (ROOT / (label + ".stderr")).open("xb") as err:
        p = subprocess.run(args, cwd=cwd, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1",
                           GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0"),
                           stdout=out, stderr=err, timeout=remaining(cap))
    receipt = dict(argv=args, exit_code=p.returncode, seconds=time.monotonic()-t)
    save(label + ".receipt.json", receipt)
    return p.returncode

assert not EXPECTED.is_symlink() and EXPECTED.is_file()
expected_raw = EXPECTED.read_bytes()
assert len(expected_raw) == 1330615 and hashlib.sha256(expected_raw).hexdigest() == EXPECTED_SHA
expected = json.loads(gzip.decompress(expected_raw))
assert expected["head"] == HEAD and len(expected["entries"]) == 45568
ROOT.mkdir(mode=0o700, exist_ok=False)
state = dict(schema="trnm-complete-tree-source-audit-v1", status="STARTED",
             source_head=HEAD, source_tree=expected["tree"],
             expected_tree_sha256=EXPECTED_SHA, started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
             runtime=sys.version, acquisition_retries=0, rust_tests_executed=0,
             git_metadata_is_fresh_projection=True, git_head_reproduction_claimed=False)
try:
    assert shutil.disk_usage(ROOT).free > 20 << 30, "less than 20 GiB free"
    url = "https://codeload.github.com/TrillionniumFoundation/Trillionnium-Chain/tar.gz/" + HEAD
    old_prefix = pathlib.Path("/home/qq/chain-ci-complete-tree-73c7-a04f/source.tar.gz.partial")
    prefix_size = 1073741824
    prefix_sha = "21fd1625cdac542594e2a0590f683cc4139b2adb92bd041a9f905b9b565fa4b8"
    expected_etag = '"0aeecf16ef039bc43824be14464845320215404acc8bbd1e53f0cf433343a429"'
    assert old_prefix.is_file() and not old_prefix.is_symlink()
    def prefix_identity():
        h = hashlib.sha256()
        with old_prefix.open("rb") as src:
            before = os.fstat(src.fileno())
            assert before.st_size == prefix_size and before.st_nlink == 1
            for block in iter(lambda: src.read(1 << 20), b""):
                h.update(block)
            after = os.fstat(src.fileno())
        assert (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns) == (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
        assert h.hexdigest() == prefix_sha
        return dict(bytes=prefix_size, sha256=h.hexdigest(), device=after.st_dev,
                    inode=after.st_ino, mtime_ns=after.st_mtime_ns, ctime_ns=after.st_ctime_ns)
    original_prefix_identity = prefix_identity()
    state["original_prefix_before"] = original_prefix_identity
    request = urllib.request.Request(url, headers={"User-Agent": "Trillionnium-source-audit/2",
        "Accept-Encoding": "identity", "Range": f"bytes={prefix_size}-", "If-Range": expected_etag})
    count = 0
    network_bytes = 0
    digest = hashlib.sha256()
    download_start = time.monotonic()
    download_deadline = min(DEADLINE - 100, download_start + 750)
    partial = ROOT / "source.tar.gz.partial"
    limit = 5 << 30
    next_progress = 64 << 20
    with urllib.request.urlopen(request, timeout=30) as response, partial.open("xb") as out:
        assert response.status in (200,206), response.status
        assert urllib.parse.urlsplit(response.url).hostname == "codeload.github.com", response.url
        assert response.headers.get("ETag") == expected_etag, "archive representation changed"
        content_length = response.headers.get("Content-Length")
        response_range = response.headers.get("Content-Range")
        if content_length is not None:
            assert int(content_length) <= limit, "response exceeds the finite byte allowance"
        state["response"] = dict(url=response.url, status=response.status,
            content_length=content_length, content_range=response_range, etag=response.headers.get("ETag"),
            requested_prefix_bytes=prefix_size, full_response_if_range_not_supported=response.status==200)
        save("acquisition-started.json", state["response"])
        total_expected = None
        if response.status == 206:
            import re
            match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response_range or "")
            assert match, "missing complete Content-Range"
            begin,finish,total_expected=map(int,match.groups())
            assert begin == prefix_size and finish+1 == total_expected and prefix_size < total_expected <= limit
            if content_length is not None:
                assert int(content_length) == total_expected-prefix_size
            copied = hashlib.sha256()
            with old_prefix.open("rb") as original:
                for block in iter(lambda: original.read(1 << 20), b""):
                    out.write(block); digest.update(block); copied.update(block); count += len(block)
            assert count == prefix_size and copied.hexdigest() == prefix_sha
        repeated_prefix = hashlib.sha256()
        repeated_prefix_bytes = 0
        while True:
            if time.monotonic() >= download_deadline:
                raise TimeoutError("original 750-second download deadline exhausted")
            block = response.read(min(1 << 20, limit-count+1))
            if not block:
                break
            network_bytes += len(block)
            if count+len(block) > limit:
                raise ValueError("archive exceeded the finite 5 GiB allowance")
            if response.status == 200 and repeated_prefix_bytes < prefix_size:
                take = min(len(block),prefix_size-repeated_prefix_bytes)
                repeated_prefix.update(block[:take]); repeated_prefix_bytes += take
                if repeated_prefix_bytes == prefix_size:
                    assert repeated_prefix.hexdigest() == prefix_sha, "200 response differs from retained prefix"
            out.write(block); digest.update(block); count += len(block)
            if network_bytes >= next_progress:
                print(json.dumps({"stage":"download","network_bytes":network_bytes,
                    "archive_bytes":count,"seconds":time.monotonic()-download_start}),flush=True)
                next_progress += 64 << 20
    if content_length is not None:
        assert network_bytes == int(content_length), "truncated archive response"
    if total_expected is not None:
        assert count == total_expected
    if state["response"]["status"] == 200:
        assert repeated_prefix_bytes == prefix_size and repeated_prefix.hexdigest() == prefix_sha
    assert prefix_identity() == original_prefix_identity, "original failure prefix changed"
    state["original_prefix_unchanged"] = True
    state["network_bytes"] = network_bytes
    state["reused_prefix_bytes"] = prefix_size if state["response"]["status"] == 206 else 0
    archive_path = ROOT / "source.tar.gz"
    partial.rename(archive_path)
    state["archive"] = dict(bytes=count, sha256=digest.hexdigest(),
                            seconds=time.monotonic()-download_start)
    save("acquisition-completed.json", state["archive"])
    checkout = ROOT / "checkout"
    checkout.mkdir()
    inventory = {}
    total = 0
    prefix = "Trillionnium-Chain-" + HEAD
    with tarfile.open(archive_path, "r:gz") as archive:
        for item in archive:
            remaining(1)
            parts = pathlib.PurePosixPath(item.name).parts
            if not parts or parts[0] != prefix or ".." in parts or item.name.startswith("/"):
                raise ValueError("unexpected archive path: " + item.name)
            if item.isdir():
                continue
            if not item.isfile() or len(parts) < 2:
                raise ValueError("nonregular archive member: " + item.name)
            name = "/".join(parts[1:])
            if name not in expected["entries"] or name in inventory:
                raise ValueError("unregistered or duplicate archive member: " + name)
            identity = expected["entries"][name]
            total += item.size
            if total > 5 << 30 or item.size > 256 << 20:
                raise ValueError("expanded source byte limit exceeded")
            actual_mode = "100755" if item.mode & 0o111 else "100644"
            if actual_mode != identity["mode"]:
                raise ValueError("source executable mode mismatch: " + name)
            git_hash = hashlib.sha1(b"blob " + str(item.size).encode() + b"\0")
            strong_hash = hashlib.sha256()
            target = checkout / name
            target.parent.mkdir(parents=True, exist_ok=True)
            got = 0
            with archive.extractfile(item) as src, target.open("xb") as out:
                while chunk := src.read(1 << 20):
                    out.write(chunk)
                    got += len(chunk)
                    git_hash.update(chunk)
                    strong_hash.update(chunk)
            if got != item.size or git_hash.hexdigest() != identity["git_blob"]:
                raise ValueError("original Git blob mismatch: " + name)
            target.chmod(0o755 if actual_mode == "100755" else 0o644)
            inventory[name] = dict(bytes=got, sha256=strong_hash.hexdigest(), **identity)
    if set(inventory) != set(expected["entries"]):
        raise ValueError("incomplete archive: " + repr(sorted(set(expected["entries"])-set(inventory))[:10]))
    assert total == 4057621540, ("source byte denominator differs from exact hosted CI", total)
    save("complete-source-inventory.json", inventory)
    state["source"] = dict(files=len(inventory), bytes=total, all_git_blobs_match=True,
                          inventory_sha256=hashlib.sha256((ROOT/"complete-source-inventory.json").read_bytes()).hexdigest())
    # Only local metadata is created. No fake commit or revision is installed.
    assert command("git-init", ["git", "init", "--quiet",
                   "--initial-branch=fix/chain-ci-complete-tree-20261210-a04f"], checkout) == 0
    assert command("git-origin", ["git", "remote", "add", "origin",
                   "https://github.com/TrillionniumFoundation/Trillionnium-Chain.git"], checkout) == 0
    assert command("preflight", ["bash", "scripts/project-preflight.sh"], checkout) == 0
    sys.path.insert(0, str(checkout / "scripts/ci"))
    import check_repository
    invalid = []
    json_count = 0
    json_bytes = 0
    for name, identity in sorted(inventory.items()):
        remaining(1)
        if not name.endswith(".json"):
            continue
        json_count += 1
        json_bytes += identity["bytes"]
        try:
            check_repository.load(checkout / name)
        except (ValueError, UnicodeError) as error:
            invalid.append(dict(path=name, error=str(error), type=type(error).__name__, **identity))
    scan = dict(json_files=json_count, json_bytes=json_bytes,
                invalid_json_count=len(invalid), invalid=invalid,
                checker_sha256=inventory["scripts/ci/check_repository.py"]["sha256"])
    save("complete-json-diagnostic.json", scan)
    state["strict_json_scan"] = scan
    state["original_gate_exit"] = command("original-repository-gate",
        [sys.executable, "-B", "scripts/ci/check_repository.py"], checkout, 120)
    state["status"] = "COMPLETE_SOURCE_SCAN_AND_ORIGINAL_GATE_OBSERVATION"
except Exception as error:
    state["status"] = "FAILED_PRESERVED"
    state["error"] = repr(error)
    (ROOT / "exception.txt").write_text(traceback.format_exc())
finally:
    state["elapsed_seconds"] = time.monotonic()-START
    state["ended_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    save("RESULT.json", state)
    print(json.dumps(state, sort_keys=True))
sys.exit(0 if state["status"] == "COMPLETE_SOURCE_SCAN_AND_ORIGINAL_GATE_OBSERVATION" else 1)
