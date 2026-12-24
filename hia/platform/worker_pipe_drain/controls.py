"""Ordinary real native callable/protocol observations; no policy emulation."""
from pathlib import Path
import ctypes as C
import fcntl
import json
import mmap
import os
import struct
import subprocess
from hia.platform.worker_pipe_drain import contract

P = C.c_void_p
U = C.c_uint64
S = C.c_int64


class View(C.Structure):
    _fields_ = [("data", P), ("size", U)]


class Native:
    def __init__(self, image):
        raw = Path(image).read_bytes()
        contract.validate_image(raw)
        self.mapping = mmap.mmap(-1, len(raw), flags=mmap.MAP_PRIVATE|mmap.MAP_ANONYMOUS,
                                 prot=mmap.PROT_READ|mmap.PROT_WRITE)
        self.mapping.write(raw)
        self.address = C.addressof(C.c_char.from_buffer(self.mapping))
        self.libc = C.CDLL(None, use_errno=True)
        self.libc.mprotect.argtypes = [P, C.c_size_t, C.c_int]
        self.libc.mprotect.restype = C.c_int
        self.libc.mincore.argtypes = [P, C.c_size_t, P]
        self.libc.mincore.restype = C.c_int
        assert self.libc.mprotect(self.address, len(raw), 5) == 0
        specs = {"adopt": (P, S, S), "nonblocking": (U, S), "prepare": (U, P),
                 "step": (U, P, U), "both": (U, P), "view": (View, P, U),
                 "snapshot": (U, P, P), "release": (U, P)}
        self.calls = {name: C.CFUNCTYPE(*signature)(self.address+contract.ENTRIES[name])
                      for name, signature in specs.items()}

    def state(self, owner):
        raw = (U * 10)()
        assert self.calls["snapshot"](owner, raw) == 0
        assert raw[0].to_bytes(8, "little") == b"PIPEOWN1"
        return list(raw)

    def data(self, owner, index):
        view = self.calls["view"](owner, index)
        assert view.data and view.size <= contract.OUTPUT_LIMIT
        return C.string_at(view.data, view.size)

    def release(self, owner):
        assert self.calls["release"](owner) == 0
        resident = C.c_ubyte()
        for at in (0, contract.MEMORY_BYTES-4096):
            C.set_errno(0)
            assert self.libc.mincore(owner+at, 4096, C.byref(resident)) == -1 and C.get_errno() == 12

    def close(self):
        self.mapping.close()


def run_callable(image, directory):
    directory = Path(directory)
    directory.mkdir()
    api = Native(image)
    rows = []
    def record(name, **fields):
        rows.append({"name": name, "status": "PASS", **fields})
    read_fd, write_fd = os.pipe()
    before = fcntl.fcntl(read_fd, fcntl.F_GETFL)
    for pair in ((read_fd, read_fd), (-2, -1), (-1, -2), (2**31, -1), (-1, 2**31)):
        assert not api.calls["adopt"](*pair)
        assert fcntl.fcntl(read_fd, fcntl.F_GETFL) == before
    for invalid_fd in (-1, 2**31, 2**32+read_fd, 2**63-1):
        assert api.calls["nonblocking"](invalid_fd) == 4 << 32
        assert fcntl.fcntl(read_fd, fcntl.F_GETFL) == before
    record("refused-adoption-does-not-transfer-descriptors", cases=5,
           unrepresentable_borrowed_fd_refusals=4, live_alias_flags_unchanged=True)
    fcntl.fcntl(read_fd, fcntl.F_SETFL, before | os.O_APPEND)
    owner = api.calls["adopt"](read_fd, -1)
    assert owner
    os.write(write_fd, b"before-prepare\x00")
    first = api.state(owner)
    assert api.calls["step"](owner, 0) == 4 << 32
    assert api.state(owner) == first
    assert api.calls["prepare"](owner) == 0
    assert fcntl.fcntl(read_fd, fcntl.F_GETFL) == before | os.O_APPEND | os.O_NONBLOCK
    assert api.calls["step"](owner, 0) == 1
    expected = b"before-prepare\x00"
    assert api.data(owner, 0) == expected
    stable = api.state(owner)
    assert api.calls["step"](owner, 2) == 4 << 32
    assert api.state(owner) == stable
    record("prepare-order-preserves-flags-and-read-prefix", bytes=len(expected), state=stable)
    os.close(write_fd)
    assert api.calls["step"](owner, 0) == 1
    try:
        fcntl.fcntl(read_fd, fcntl.F_GETFD)
    except OSError as error:
        assert error.errno == 9
    else:
        raise AssertionError("EOF did not close owned actual descriptor")
    assert api.calls["both"](owner) == 0 and api.data(owner, 0) == expected
    eof = api.state(owner)
    api.release(owner)
    record("eof-closes-descriptor-and-release-unmaps-output", state=eof)
    empty = api.calls["adopt"](-1, -1)
    assert empty and api.calls["both"](empty) == 0
    assert api.calls["prepare"](empty) == 0
    assert api.calls["both"](empty) == 0
    api.release(empty)
    record("absent-stream-does-not-read-or-progress")
    invalid = C.create_string_buffer(80)
    for handle in (None, C.cast(invalid, P)):
        assert api.calls["prepare"](handle) == 4 << 32
        assert api.calls["step"](handle, 0) == 4 << 32
        assert api.calls["both"](handle) == 4 << 32
        assert api.calls["release"](handle) == 4 << 32
    assert api.calls["nonblocking"](2**31-1) == (2 << 32) | 9
    record("invalid-accessible-handles-and-borrowed-fcntl-error")
    api.close()
    result = {"status": "PASS", "controls": len(rows), "rows": rows,
              "runtime_host_business_proxy": False, "owned_handles_remaining": 0}
    (directory / "report.json").write_text(json.dumps(result, sort_keys=True, indent=2)+"\n")
    return result


def response_rows(raw):
    rows = []
    while raw:
        assert len(raw) >= 96 and raw[:8] == b"WPIP0001"
        status, *state = struct.unpack_from("<11Q", raw, 8)
        out_size, err_size = state[4:6]
        size = 96 + out_size + err_size
        assert size <= len(raw)
        rows.append({"status": status, "state": state,
                     "stdout": raw[96:96+out_size], "stderr": raw[96+out_size:size]})
        raw = raw[size:]
    return rows


def run_protocol(image, directory):
    directory = Path(directory)
    directory.mkdir()
    adopt = struct.pack("<Qii", 1, -1, -1)
    rows = []
    cases = (("eof", b"", [], 0, 0), ("arguments", b"", ["extra"], 64, 0),
             ("partial", b"\1", [], 64, 0), ("unknown", bytes(16), [], 64, 0),
             ("invalid-fd", struct.pack("<Qii", 1, -2, -1), [], 64, 0),
             ("duplicate-fd", struct.pack("<Qii", 1, 3, 3), [], 64, 0),
             ("absent", adopt+struct.pack("<6Q", 2, 0, 5, 0, 7, 0), [], 0, 4),
             ("prefix-preserved", adopt+b"\1", [], 64, 1),
             ("repeated", (adopt+struct.pack("<2Q", 7, 0))*16, [], 0, 32))
    for name, content, extra, code, count in cases:
        result = subprocess.run([str(image), *extra], input=content, capture_output=True, timeout=3)
        (directory / (name+".stdin.raw")).write_bytes(content)
        (directory / (name+".stdout.raw")).write_bytes(result.stdout)
        (directory / (name+".stderr.raw")).write_bytes(result.stderr)
        assert result.returncode == code and not result.stderr
        assert len(response_rows(result.stdout)) == count
        rows.append({"name": name, "exit_code": code, "responses": count,
                     "argv":[str(image),*extra],"pass_fds":[],"timeout_seconds":3,"timed_out":False})
    fds = [os.pipe(), os.pipe()]
    try:
        out, err = b"ordinary\x00out", b"ordinary\xfferr"
        os.write(fds[0][1], out); os.write(fds[1][1], err)
        os.close(fds[0][1]); os.close(fds[1][1])
        content = struct.pack("<Qii", 1, fds[0][0], fds[1][0])+struct.pack("<8Q", 2, 0, 5, 0, 6, 0, 7, 0)
        result = subprocess.run([str(image)], input=content, pass_fds=(fds[0][0], fds[1][0]),
                                capture_output=True, timeout=3)
        (directory / "actual-pipes.stdin.raw").write_bytes(content)
        (directory / "actual-pipes.stdout.raw").write_bytes(result.stdout)
        (directory / "actual-pipes.stderr.raw").write_bytes(result.stderr)
        assert result.returncode == 0 and not result.stderr
        observed = response_rows(result.stdout)
        assert len(observed) == 5 and observed[2]["status"] == 3
        assert observed[2]["stdout"] == out and observed[2]["stderr"] == err
        assert observed[3]["stdout"] == out and observed[3]["stderr"] == err
        assert observed[2]["state"][2:4] == [2**64-1]*2
        assert observed[4]["state"] == [0]*10
        rows.append({"name": "actual-inherited-pipes", "exit_code": 0, "responses": 5,
                     "argv":[str(image)],"pass_fds":[fds[0][0],fds[1][0]],"timeout_seconds":3,"timed_out":False})
    finally:
        os.close(fds[0][0]); os.close(fds[1][0])
    result = {"status": "PASS", "controls": len(rows), "rows": rows}
    (directory / "report.json").write_text(json.dumps(result, sort_keys=True, indent=2)+"\n")
    return result


def caller_source():
    header = Path(__file__).resolve().parent / "worker_pipe_drain.h"
    source = r'''
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include "HEADER"
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
int main(int argc, char **argv) {
 assert(argc==2 && sizeof(trnm_worker_pipe_view)==16 && sizeof(trnm_worker_pipe_snapshot)==80);
 FILE *f=fopen(argv[1],"rb");assert(f);unsigned char raw[8192];assert(fread(raw,1,sizeof raw,f)==sizeof raw);assert(fclose(f)==0);
 unsigned char *image=(unsigned char *)mmap(NULL,sizeof raw,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);assert(image!=MAP_FAILED);
 memcpy(image,raw,sizeof raw);assert(mprotect(image,sizeof raw,PROT_READ|PROT_EXEC)==0);
 trnm_worker_pipe_adopt_fn adopt=(trnm_worker_pipe_adopt_fn)(image+ADOPT);
 trnm_worker_pipe_prepare_fn prepare=(trnm_worker_pipe_prepare_fn)(image+PREPARE);
 trnm_worker_pipe_both_fn both=(trnm_worker_pipe_both_fn)(image+BOTH);
 trnm_worker_pipe_view_fn view=(trnm_worker_pipe_view_fn)(image+VIEW);
 trnm_worker_pipe_snapshot_fn snapshot=(trnm_worker_pipe_snapshot_fn)(image+SNAPSHOT);
 trnm_worker_pipe_release_fn release=(trnm_worker_pipe_release_fn)(image+RELEASE);
 int out[2],err[2];assert(pipe(out)==0&&pipe(err)==0);
 unsigned char a[]={0,1,2,255,4,0},b[]={9,8,0,7};assert(write(out[1],a,sizeof a)==(ssize_t)sizeof a);assert(write(err[1],b,sizeof b)==(ssize_t)sizeof b);
 assert(close(out[1])==0&&close(err[1])==0);
 trnm_worker_pipe_owner *owner=adopt(out[0],err[0]);assert(owner&&prepare(owner)==0&&both(owner)==3);
 trnm_worker_pipe_view x=view(owner,0),y=view(owner,1);assert(x.size==sizeof a&&y.size==sizeof b);assert(!memcmp(x.data,a,sizeof a)&&!memcmp(y.data,b,sizeof b));
 trnm_worker_pipe_snapshot s;assert(snapshot(owner,&s)==0);assert(s.stdout_fd==-1&&s.stderr_fd==-1&&s.remaining==8388608-sizeof a-sizeof b);
 assert(fcntl(out[0],F_GETFD)==-1&&errno==EBADF);assert(fcntl(err[0],F_GETFD)==-1&&errno==EBADF);
 assert(release(owner)==0);unsigned char resident=0;assert(mincore(owner,4096,&resident)==-1&&errno==ENOMEM);
 assert(munmap(image,sizeof raw)==0);puts("PASS");return 0;
}
'''.replace("HEADER", str(header))
    for name, offset in contract.ENTRIES.items():
        source = source.replace(name.upper(), str(offset))
    return source


def run_c_callers(image, directory):
    directory = Path(directory)
    directory.mkdir()
    source = caller_source()
    source_path = directory / "caller.c"
    source_path.write_text(source)
    rows = []
    for name, compiler, standard in (("c11", "cc", "c11"), ("cpp17", "c++", "c++17")):
        binary = directory / name
        command = [compiler, "-x", "c" if name == "c11" else "c++", "-std="+standard,
                   "-O2", "-Wall", "-Wextra", "-Werror", str(source_path), "-o", str(binary)]
        build = subprocess.run(command, capture_output=True, timeout=30)
        (directory / (name+".build.stdout.raw")).write_bytes(build.stdout)
        (directory / (name+".build.stderr.raw")).write_bytes(build.stderr)
        assert build.returncode == 0, "ordinary native caller compilation failed"
        result = subprocess.run([str(binary), str(image)], capture_output=True, timeout=3)
        (directory / (name+".stdout.raw")).write_bytes(result.stdout)
        (directory / (name+".stderr.raw")).write_bytes(result.stderr)
        assert result.returncode == 0 and result.stdout == b"PASS\n" and not result.stderr
        rows.append({"name": name, "argv": command, "run_argv":[str(binary),str(image)],
                     "build_exit_code":build.returncode,"exit_code":result.returncode,
                     "build_timeout_seconds":30,"timeout_seconds":3,
                     "status": "PASS", "binary_sha256": contract.digest(binary.read_bytes())})
    result = {"status": "PASS", "controls": len(rows), "rows": rows}
    (directory / "report.json").write_text(json.dumps(result, sort_keys=True, indent=2)+"\n")
    return result
