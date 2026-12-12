"""Actual native/original Ack operations with complete owned filesystem records."""
from pathlib import Path
import fcntl
import hashlib
import json
import lzma
import os
import shutil
import subprocess
import threading
import time
from hia.platform.worker_journal_append import fixtures
from hia.platform.worker_journal_log_append.qualify import capture_files, verify_files, compare_files
from hia.platform.worker_clock import build as clock_build
from hia.platform.worker_journal_ack_encode.qualification.cases import packet, json_line, mutate, U64
from .build import HERE, ROOT, identity, require, save, sources
from . import contract


def compile_fixture(output):
    out = Path(output); out.mkdir(parents=True, exist_ok=False)
    target = out / "libtrnm_clock_fixture.so"
    source = clock_build.HERE / "qualification/clock_fixture.c"
    argv = ["/usr/bin/gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared",
            "-Wl,-z,noexecstack", str(source), "-o", str(target)]
    before = {str(p): identity(p) for p in (Path('/usr/bin/gcc').resolve(), source)}
    run = subprocess.run(argv, capture_output=True, timeout=60)
    (out / 'compile.stdout.raw').write_bytes(run.stdout); (out / 'compile.stderr.raw').write_bytes(run.stderr)
    save(out / 'compile.json', {'argv':argv,'exit_code':run.returncode,'inputs':before,'timeout_seconds':60})
    require(run.returncode == 0 and not run.stdout and not run.stderr, 'Clock observer build failed')
    require(before == {n:identity(n) for n in before}, 'Clock observer source/tool changed')
    return target


def compile_client(output, library, fixture, language='c', optimization='O2'):
    target = Path(output); compiler = Path('/usr/bin/gcc' if language == 'c' else '/usr/bin/g++').resolve()
    source = HERE / 'observe.c'; standard = 'c11' if language == 'c' else 'c++17'
    inputs = {str(p):identity(p) for p in (compiler, source, HERE / 'worker_journal_ack_append.h', library, fixture)}
    argv = [str(compiler), '-std='+standard, '-'+optimization, '-Wall', '-Wextra', '-Werror',
            '-x', language, '-I', str(HERE), str(source), '-x', 'none', str(library), str(fixture),
            '-Wl,-rpath,'+str(library.parent), '-Wl,-rpath,'+str(fixture.parent), '-o', str(target)]
    run = subprocess.run(argv, capture_output=True, timeout=60)
    target.with_suffix('.stdout.raw').write_bytes(run.stdout);target.with_suffix('.stderr.raw').write_bytes(run.stderr)
    save(target.with_suffix('.compile.json'), {'argv':argv,'exit_code':run.returncode,'inputs':inputs,'timeout_seconds':60})
    require(run.returncode == 0 and not run.stdout and not run.stderr, 'Actual Ack public client build failed')
    require(inputs == {n:identity(n) for n in inputs}, 'Ack public client source/tool changed')
    return target


def execute(binary, wire, directory, *, physical=None, hold_lock=False, release_after=None):
    artifact = identity(binary)
    before = capture_files(directory, "before")
    with lzma.open(directory / "stdin.raw.xz", "wb", preset=1) as stream:
        stream.write(wire)
    lock_fd, timer = None, None
    mutex = threading.Lock()

    def unlock():
        nonlocal lock_fd
        with mutex:
            if lock_fd is not None:
                fcntl.flock(lock_fd, fcntl.LOCK_UN); os.close(lock_fd); lock_fd = None

    if hold_lock or release_after is not None:
        require(physical is not None, "Missing owned advisory lock fixture")
        lock_fd = os.open(physical, os.O_RDWR | os.O_CLOEXEC)
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        if release_after is not None:
            timer = threading.Timer(release_after, unlock); timer.start()
    start = time.monotonic()
    try:
        observed = subprocess.run([str(binary)], cwd=directory / "fs", input=wire,
                                  capture_output=True, timeout=60)
        code, stdout, stderr, timed_out = observed.returncode, observed.stdout, observed.stderr, False
    except subprocess.TimeoutExpired as error:
        code, stdout, stderr, timed_out = None, error.stdout or b"", error.stderr or b"", True
    finally:
        if timer is not None:
            timer.cancel(); timer.join()
        unlock()
    seconds = time.monotonic() - start
    (directory / "stdout.raw").write_bytes(stdout)
    (directory / "stderr.raw").write_bytes(stderr)
    after = capture_files(directory, "after")
    row = {"argv": [str(binary)], "artifact": artifact, "artifact_after": identity(binary),
           "cwd": str(directory / "fs"), "exit_code": code, "timed_out": timed_out,
           "timeout_seconds": 60, "seconds": seconds,
           "stdin": {"bytes": len(wire), "sha256": hashlib.sha256(wire).hexdigest()},
           "stdout": identity(directory / "stdout.raw"), "stderr": identity(directory / "stderr.raw"),
           "before": identity(directory / "before.json"), "after": identity(directory / "after.json"),
           "hold_lock": hold_lock, "release_after": release_after}
    save(directory / "observation.json", row)
    require(row["artifact"] == row["artifact_after"], "Executed ordinary artifact changed")
    require(code == 0 and not timed_out and len(stdout) % contract.RESPONSE.size == 0,
            "Ordinary original/native Ack append process failed: " + str(directory))
    # Large successful fixture states remain completely recoverable from the
    # lossless captures. Remove only these owned live copies after capture;
    # source trees, raw streams and both complete file-state records remain.
    removed = []
    for name, metadata in after["entries"].items():
        if metadata["type"] == "file" and metadata["bytes"] > (1 << 20):
            (directory / "fs" / os.fsdecode(bytes.fromhex(name))).unlink()
            removed.append(name)
    if removed:
        save(directory / "post-capture-cleanup.json", {"removed_owned_large_files": removed,
             "complete_before_and_after_captures_retained": True})
    return row, stdout


def request(raw, seconds=1700000000, nanos=123456789, mode=1, error=0):
    return (mode, seconds & U64, nanos & U64, error, raw)


def observe(binary, specification, directory, rows):
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=False)
    requested, physical = fixtures.prepare(directory / 'fs', specification)
    wire = b''.join(contract.HEADER.pack(mode, seconds, nanos, error, len(requested), len(raw)) + requested + raw
                    for mode, seconds, nanos, error, raw in rows)
    process, stdout = execute(binary, wire, directory, physical=physical,
                              hold_lock=specification.get('hold_lock', False),
                              release_after=specification.get('release_after'))
    replies = [list(contract.RESPONSE.unpack_from(stdout, at)) for at in range(0, len(stdout), contract.RESPONSE.size)]
    require(len(replies) == len(rows) and all(r[0] == contract.NORMAL_MAGIC and r[2] == contract.MAGIC for r in replies),
            'Complete Ack response roster differs')
    return {'process':process, 'replies':replies}


def pair(original, native, specification, directory, rows):
    directory = Path(directory); directory.mkdir(parents=True, exist_ok=False)
    save(directory / 'case.json', specification)
    observed = {role: observe(binary, specification, directory / role, rows)
                for role, binary in (('original',original),('native',native))}
    require((directory/'original/stdout.raw').read_bytes() == (directory/'native/stdout.raw').read_bytes(),
            'Complete original/native Ack response differs: '+specification['name'])
    require(all(row[-1] == 1 for row in observed['native']['replies']), 'Valid Ack must acquire clock once')
    if 'expect_status' in specification:
        require(all(row[1] == specification['expect_status'] for row in observed['native']['replies']),
                'Expected Ack append status differs')
    for label in ('before','after'):compare_files(directory/'original',directory/'native',label)
    result = {'status':'PASS', 'name':specification['name'], 'requests':len(rows),
              'replies':observed['native']['replies'], 'complete_before_after_bytes_compared':True}
    save(directory/'comparison.json',result)
    return result


def ordinary():
    import itertools
    rows=[]
    for options in itertools.product((None,'','present'),repeat=4):
        rows.append(request(packet((1<<128)-1,U64,('accepted',*options))))
    for seconds,nanos in ((-(1<<63),0),(-1,999999999),(0,0),(0,999999),(0,1000000),
                          (1,999999999),((1<<64)//1000,999999999),((1<<63)-1,999999999)):
        for task in (0,U64):rows.append(request(packet((1<<128)-1,task),seconds,nanos))
    for text in ('','"\\/\b\t\n\f\r\x00','汉🙂\u2028',''.join(chr(i) for i in range(32))):
        for index in range(5):
            fields=['status','commit','reveal','reason','run'];fields[index]=text
            rows.append(request(packet((1<<128)-1,U64,fields,tuple(reversed(range(5))))))
    return rows


def full_record(target):
    seconds,nanos=1700000000,123456789
    value=seconds*1000+nanos//1000000
    fields=['accepted',None,None,None,'']
    extra=target-len(json_line(value,U64,fields));require(extra>=0,'Invalid complete JSON fixture size')
    fields[-1]='z'*extra
    return packet((1<<128)-1,U64,fields)
