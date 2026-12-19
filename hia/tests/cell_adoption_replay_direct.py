"""Private Direct stock replay in the unchanged selected-task fixture."""
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import selectors
import struct
import subprocess
import tempfile
import time
from types import SimpleNamespace

from hia.tests import cell_adoption_replay_held_consume as linked
from hia.tests import cell_adoption_replay_selected_task as selected
from hia.tests import test_da_cell_adoption_transition as old
from hia.tests.native_support import NativeModule

PROBE = Path(__file__).with_name("rust_da_cell_adoption_replay_direct.rs")
DIRECT_SHA = "48cf4ee73a4f5d72918a2d0f1d1d786e82ebc38650e46fbf9d4ae889d7e9a2c1"
SOURCE_SHA = "d8d7192e6cf627ef41025ecfda14372da6b0210266ca8db3982c197eb672a620"
REQUEST = b"HIA_RAE_DIRECT_REQUEST "
OUT, SCRATCH = bytes([0xA5])*17, bytes([0xC3])*23
MAX_RECORD, MAX_STDOUT, MAX_REQUESTS = 4400, 256*1024, 64
BUDGET = 25


def original_overlay(root):
    overlay, leaf = old.prepare(root)
    altered = selected.exact_replacements(overlay, ((linked.OLD_CALL,linked.NEW_CALL),))
    (root/old.OWNER).write_bytes(altered)
    overlay_files = selected.overlay_task(root,altered)
    original_probe = PROBE.read_bytes()
    leaf_data=old.PROBE.read_bytes()+b"\n"+original_probe
    leaf.write_bytes(leaf_data)
    return {**overlay_files,leaf:leaf_data}, original_probe


def respond(native, line, ordinal, remaining):
    seq, body = line.split()
    frame = bytes.fromhex(body.decode("ascii"))
    if (seq != str(ordinal).encode() or body != frame.hex().encode()
            or not 8<=len(frame)<=2120 or frame[:4]!=b"RAE1"):
        raise ValueError("Invalid bounded original Direct replay request")
    result=native.call("f0",(frame,OUT,SCRATCH),timeout=min(2,remaining)).require_returned()
    if (result.abi_status!=0 or tuple(result.arguments)!=(frame,OUT,SCRATCH)
            or result.value not in (0,10,11)):
        raise ValueError("Direct RAE1 result did not preserve the three borrowed buffers")
    return frame,result.value


def exchange(binary,root,native):
    until=time.monotonic()+BUDGET
    def remaining():
        seconds=until-time.monotonic()
        if seconds<=0:
            raise TimeoutError("Private direct replay exceeded supervisor bound")
        return seconds
    stdout,buf = bytearray(),bytearray()
    requests=[]
    pending=b""
    with selectors.DefaultSelector() as poll, subprocess.Popen(
        [binary,"--exact",selected.CASE,"--nocapture","--test-threads=1"],
        cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
    ) as child:
        try:
            for name in ("stdout","stderr"):
                fd=getattr(child,name)
                os.set_blocking(fd.fileno(),False)
                poll.register(fd,selectors.EVENT_READ,name)
            os.set_blocking(child.stdin.fileno(),False)
            while poll.get_map():
                events=poll.select(remaining())
                if not events:
                    raise TimeoutError("Private Direct replay pipe expired")
                for key,_ in events:
                    if key.data=="stdin":
                        try:
                            pending=pending[os.write(key.fd,pending):]
                        except BlockingIOError:
                            continue
                        if not pending:
                            poll.unregister(child.stdin)
                        continue
                    try:
                        data=os.read(key.fd,4096)
                    except BlockingIOError:
                        continue
                    if not data:
                        poll.unregister(key.fileobj)
                        continue
                    if key.data=="stderr":
                        raise ValueError(f"Unexpected private original stderr: {data[:256]!r}")
                    if len(stdout)+len(data)>MAX_STDOUT:
                        raise ValueError("Private original transcript extent exceeded")
                    stdout.extend(data)
                    buf.extend(data)
                    while b"\n" in buf:
                        line,_,tail=buf.partition(b"\n")
                        buf[:]=tail
                        if len(line)>MAX_RECORD:
                            raise ValueError("Private original record extent exceeded")
                        before, marker, record = line.partition(REQUEST)
                        if marker:
                            if (before or pending or len(requests)>=MAX_REQUESTS):
                                raise ValueError("Overlapping or unexpected private Direct request")
                            n=len(requests)
                            frame,status=respond(native,record,n,remaining())
                            requests.append((frame,status))
                            pending=struct.pack("<II",n,status)
                            poll.register(child.stdin,selectors.EVENT_WRITE,"stdin")
                    if len(buf)>MAX_RECORD:
                        raise ValueError("Private record incomplete beyond extent")
            if child.wait(timeout=remaining()) or pending or buf:
                raise ValueError("Private original replay pipe did not finish cleanly")
        finally:
            child.stdin.close()
            if child.poll() is None:
                # Only own fixture, no independently owned process group.
                child.kill()
                child.wait(timeout=3)
    if b"running 1 test\n" not in stdout or b"1 passed; 0 failed" not in stdout:
        raise ValueError("Original exact selected task not successfully executed")
    lines=stdout.splitlines()
    original=linked.lines_for(lines,b"HIA_ADOPTION_REPLAY_EVIDENCE ")
    consumed=linked.lines_for(lines,b"HIA_ADOPTION_REPLAY_CONSUMED ")
    if (len(requests)!=28 or original!=consumed or len(consumed)!=len(requests)
            or any(phase!=b"1" or int(status)!=want or bytes.fromhex(raw.decode("ascii"))!=wire
                   for (phase,status,raw),(wire,want) in zip(consumed,requests,strict=True))):
        raise ValueError("No exact original/native consumed replay transcript match")
    return {"stock":"direct","original_child_reaped":True,"direct_requests":len(requests),
            **selected.observation(SimpleNamespace(stdout=bytes(stdout)))}


def main():
    if (platform.system(),platform.machine())!=("Linux","x86_64"):
        raise ValueError("Only exact private Linux x86-64 fixture")
    if any(os.environ.get(k) for k in ("RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS","RUSTC_WRAPPER","RUSTC_WORKSPACE_WRAPPER")):
        raise ValueError("Expected unchanged locked original target flags")
    with tempfile.TemporaryDirectory(prefix="trnm-rae1-selected-direct-") as tmp, NativeModule(
        old.REPLAY,byte_exports=("f0",),backend="direct"
    ) as native:
        root=Path(tmp)
        if (native.artifact_sha256!=DIRECT_SHA or native.exports!=frozenset({"f0"})
                or native.receipt["claims"]["fallback_used"]
                or native.receipt["chain_migration"]["composed_source_sha256"]!=SOURCE_SHA):
            raise ValueError("Wrong admitted stock Direct load image")
        overlay, original_probe=original_overlay(root)
        binary=old.compile_original(root)
        binary_sha=sha256(binary.read_bytes()).hexdigest()
        verdict=exchange(binary,root,native)
        if (any(path.read_bytes()!=raw for path,raw in overlay.items())
                or original_probe!=PROBE.read_bytes() or binary_sha!=sha256(binary.read_bytes()).hexdigest()
                or DIRECT_SHA!=sha256(native.library.read_bytes()).hexdigest()):
            raise ValueError("Private source or admitted image changed")
        print(json.dumps({**verdict,"original_binary_sha256":binary_sha,"native_library_sha256":DIRECT_SHA,
                          "production_modified":False},sort_keys=True))


if __name__=="__main__":
    main()
