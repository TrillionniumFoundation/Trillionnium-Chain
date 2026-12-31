"""Run the current subreaper consumer with its exact libc, in a mount namespace.

The ordinary Worker suites retain their host runtime. This adapter applies only
to the named current consumer and only when an exact package is supplied. It
does not replace host libraries, change test IDs, or translate receipt PIDs.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import platform
import select
import shutil
import signal
import stat
import subprocess
import time

from hia.platform.worker_subreaper_consumer_v1 import libc_profile, provenance

MODULE = "hia.tests.test_worker_subreaper_consumer_current_v2"
PROFILE = "trnm.hia.worker-subreaper-libc-2.43.mount.v1"
PACKAGE_ENV = "HIA_WORKER_SUBREAPER_LIBC_DEB"
PACKAGE_URL = ("https://archive.ubuntu.com/ubuntu/pool/main/g/glibc/"
               "libc6_2.43-2ubuntu2.9_amd64.deb")
PACKAGE_BYTES = 2105392
PACKAGE_SHA256 = "7da449937f888e93ff88cdd94a0025b6093a635fe0ff3627a16cf76c1e907754"
LIBDIR = Path("/usr/lib/x86_64-linux-gnu")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def checked_package(path):
    observed = provenance.pin(path)
    need((observed["bytes"], observed["sha256"]) == (PACKAGE_BYTES, PACKAGE_SHA256),
         "Worker runtime package bytes differ from the fixed official package")
    return observed


def executable(name):
    found = shutil.which(name)
    need(found is not None, "Worker runtime requires executable: " + name)
    path = Path(found).resolve(strict=True)
    need(os.access(path, os.X_OK), "Worker runtime executable is not executable")
    return path


def observe_host_libraries(paths):
    """Record existing system files, including their actual hard-link counts.

    These files are retained host state, not admitted candidate inputs. Extracted
    candidate libraries still use the original single-link provenance guard.
    """
    observations = {}
    for path in sorted(set(map(Path, paths))):
        need(path.parent == LIBDIR and path.resolve(strict=True) == path,
             "Unexpected host library observation path")
        descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
        try:
            before = os.fstat(descriptor)
            need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= 16 << 20,
                 "Bounded regular host library required")
            attrs = {name: os.getxattr(descriptor, name).hex()
                     for name in sorted(os.listxattr(descriptor))}
            digest, count = hashlib.sha256(), 0
            while True:
                raw = os.read(descriptor, 1 << 20)
                if not raw:
                    break
                count += len(raw)
                need(count <= before.st_size, "Host library grew during observation")
                digest.update(raw)
            need(count == before.st_size and provenance.physical(before) ==
                 provenance.physical(os.fstat(descriptor)) ==
                 provenance.physical(os.stat(path, follow_symlinks=False)) and
                 attrs == {name: os.getxattr(descriptor, name).hex()
                           for name in sorted(os.listxattr(descriptor))},
                 "Host library changed during observation")
            observations[str(path)] = {"bytes": count, "sha256": digest.hexdigest(),
                                       "state": provenance.physical(before), "xattrs": attrs}
        finally:
            os.close(descriptor)
    return observations


def verify_inputs(runtime):
    provenance.verify(runtime["inputs"])
    need(observe_host_libraries(runtime["host_libraries"]) == runtime["host_libraries"],
         "Original host library interval changed")


def prepare(module, environment, directory):
    if module != MODULE or PACKAGE_ENV not in environment:
        return None
    need(environment[PACKAGE_ENV], "Empty Worker runtime package selection")
    need((platform.system(), platform.machine()) == ("Linux", "x86_64"),
         "Isolated Worker runtime requires Linux x86-64")
    need(not any(environment.get(key) for key in ("LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT")),
         "Isolated Worker runtime refuses ambient loader overrides")
    package = Path(environment[PACKAGE_ENV]).absolute()
    package_identity = checked_package(package)
    bwrap, extractor = executable("bwrap"), executable("dpkg-deb")
    runtime = Path(directory) / "runtime-profile"
    runtime.mkdir(exist_ok=False)
    inputs = provenance.capture((package, bwrap, extractor))
    with (runtime / "extract.stdout").open("xb") as out, (runtime / "extract.stderr").open("xb") as err:
        subprocess.run([str(extractor), "--extract", str(package), str(runtime / "package")],
                       env=environment, stdout=out, stderr=err, check=True, timeout=30)
    provenance.verify(inputs)
    need(inputs[str(package)] == package_identity, "Worker package changed before extraction")
    source_directory = runtime / "package" / LIBDIR.relative_to("/")
    mounts = []
    for source in sorted(source_directory.iterdir()):
        if source.is_file() and not source.is_symlink() and ".so" in source.name:
            target = LIBDIR / source.name
            need(target.is_file() and not target.is_symlink(),
                 "Runtime library target is not an existing regular file: " + str(target))
            mounts.append((source, target))
    need(mounts and len({target for _, target in mounts}) == len(mounts),
         "Empty or duplicate runtime library mounts")
    mount_sources = provenance.capture(source for source, _ in mounts)
    host_libraries = observe_host_libraries(target for _, target in mounts)
    by_name = {source.name: mount_sources[str(source)] for source, _ in mounts}
    need({key: by_name["libc.so.6"][key] for key in ("bytes", "sha256")} == {
        "bytes": libc_profile.EXPECTED["libc_bytes"], "sha256": libc_profile.EXPECTED["libc_sha256"]},
         "Extracted libc differs from the original consumer profile")
    need({key: by_name["ld-linux-x86-64.so.2"][key] for key in ("bytes", "sha256")} == libc_profile.LOADER,
         "Extracted loader differs from the original consumer profile")
    inputs.update(mount_sources)
    return {"profile": PROFILE, "package": str(package), "inputs": inputs,
            "host_libraries": host_libraries,
            "bwrap": str(bwrap), "mounts": [(str(a), str(b)) for a, b in mounts],
            "child_request": {"profile": PROFILE, "module": MODULE,
                              "libraries": {str(target): mount_sources[str(source)]
                                            for source, target in mounts}}}


def observe_child(request):
    need(type(request) is dict and set(request) == {"profile", "module", "libraries"}
         and request["profile"] == PROFILE and request["module"] == MODULE,
         "Unknown isolated Worker runtime request")
    need(type(request["libraries"]) is dict and request["libraries"],
         "Missing isolated Worker library observations")
    provenance.verify(request["libraries"])
    libc = libc_profile.current()
    need(libc["libc_identity"] == request["libraries"].get(libc["libc_path"])
         and libc["loader_identity"] == request["libraries"].get(libc["loader_path"]),
         "Actual loaded Worker libc or loader differs from the mounted input")
    return {"profile": PROFILE, "pid": os.getpid(), "ppid": os.getppid(),
            "pgrp": os.getpgrp(), "mount_namespace": os.stat("/proc/self/ns/mnt").st_ino,
            "pid_namespace": os.stat("/proc/self/ns/pid").st_ino, "libc": libc}


def read_launch_info(descriptor, timeout=10):
    deadline, raw = time.monotonic() + timeout, b""
    while True:
        need(len(raw) < 8192, "Oversized Worker runtime launch information")
        remaining = deadline - time.monotonic()
        need(remaining > 0 and select.select([descriptor], [], [], remaining)[0],
             "Worker runtime did not reach its execution barrier")
        part = os.read(descriptor, 8192 - len(raw))
        if not part:
            break
        raw += part
    info = json.loads(raw)
    need(type(info) is dict and type(info.get("child-pid")) is int
         and type(info.get("mnt-namespace")) is int and info["child-pid"] > 0,
         "Malformed Worker runtime process information")
    return info


def bind_child(process, info):
    child = info["child-pid"]
    descriptor = os.pidfd_open(child)
    try:
        raw = Path(f"/proc/{child}/stat").read_text()
        fields = raw[raw.rindex(")") + 2:].split()
        identity = {"pid": child, "launcher_pid": process.pid, "ppid": int(fields[1]),
                    "pgrp": int(fields[2]), "start_time_ticks": int(fields[19]),
                    "mount_namespace": os.stat(f"/proc/{child}/ns/mnt").st_ino,
                    "pid_namespace": os.stat(f"/proc/{child}/ns/pid").st_ino}
        fdinfo = dict(line.split(":", 1) for line in
                      Path(f"/proc/self/fdinfo/{descriptor}").read_text().splitlines())
        need(identity["ppid"] == identity["pgrp"] == process.pid
             and identity["mount_namespace"] == info["mnt-namespace"]
             and identity["mount_namespace"] != os.stat("/proc/self/ns/mnt").st_ino
             and identity["pid_namespace"] == os.stat("/proc/self/ns/pid").st_ino
             and int(fdinfo["Pid"]) == child,
             "Worker runtime child is not bound to its actual launcher and namespaces")
        need(not select.select([descriptor], [], [], 0)[0],
             "Worker runtime child exited before execution")
        return descriptor, identity
    except BaseException:
        os.close(descriptor)
        raise


@dataclass
class Binding:
    process: subprocess.Popen
    pid: int
    runtime: dict | None = None
    pidfd: int | None = None
    identity: dict | None = None

    def validate(self, receipt):
        if self.runtime is None:
            need("runtime_profile" not in receipt, "Unexpected Worker runtime receipt")
            return None
        need(self.pidfd is not None and select.select([self.pidfd], [], [], 0)[0],
             "Isolated Worker process has not exited")
        verify_inputs(self.runtime)
        observed = receipt.get("runtime_profile")
        need(type(observed) is dict and set(observed) == {"before", "after"}
             and observed["before"] == observed["after"],
             "Worker runtime physical interval changed or did not complete")
        current = observed["before"]
        need(type(current) is dict and set(current) == {
            "profile", "pid", "ppid", "pgrp", "mount_namespace", "pid_namespace", "libc"},
             "Malformed Worker runtime receipt")
        need(current["profile"] == PROFILE and all(current[key] == self.identity[key]
             for key in ("pid", "ppid", "pgrp", "mount_namespace", "pid_namespace")),
             "Worker runtime receipt differs from the held process identity")
        libraries = self.runtime["child_request"]["libraries"]
        libc = current["libc"]
        need({key: libc.get(key) for key in libc_profile.EXPECTED} == libc_profile.EXPECTED
             and libc["libc_identity"] == libraries.get(libc["libc_path"])
             and libc["loader_identity"] == libraries.get(libc["loader_path"]),
             "Worker runtime receipt differs from the fixed loaded library inputs")
        return {"profile": PROFILE, "identity": self.identity,
                "inputs": self.runtime["inputs"], "mounts": self.runtime["mounts"],
                "host_libraries": self.runtime["host_libraries"],
                "actual_runtime": observed, "physical_interval_unchanged": True}

    def close(self):
        if self.pidfd is not None:
            os.close(self.pidfd)
            self.pidfd = None


def launch(command, *, cwd, environment, stdout, stderr, runtime=None):
    if runtime is None:
        process = subprocess.Popen(command, cwd=cwd, env=environment,
                                   stdout=stdout, stderr=stderr, start_new_session=True)
        return Binding(process, process.pid)
    need(runtime["profile"] == PROFILE, "Unknown isolated Worker runtime")
    verify_inputs(runtime)
    descriptors = {}
    process = None

    def close_owned(name):
        descriptor = descriptors.pop(name, None)
        if descriptor is not None:
            os.close(descriptor)

    try:
        descriptors["info_read"], descriptors["info_write"] = os.pipe()
        descriptors["gate_read"], descriptors["gate_write"] = os.pipe()
        arguments = [runtime["bwrap"], "--bind", "/", "/", "--unshare-user",
                     "--die-with-parent", "--info-fd", str(descriptors["info_write"]),
                     "--block-fd", str(descriptors["gate_read"]),
                     "--proc", "/proc", "--dev-bind", "/dev", "/dev"]
        for source, target in runtime["mounts"]:
            arguments.extend(("--ro-bind", source, target))
        arguments.extend(("--", *command))
        process = subprocess.Popen(
            arguments, cwd=cwd, env=environment, stdout=stdout, stderr=stderr,
            start_new_session=True,
            pass_fds=(descriptors["info_write"], descriptors["gate_read"]))
        close_owned("info_write")
        close_owned("gate_read")
        info = read_launch_info(descriptors["info_read"])
        descriptors["pidfd"], identity = bind_child(process, info)
        verify_inputs(runtime)
        close_owned("info_read")
        os.write(descriptors["gate_write"], b"1")
        close_owned("gate_write")
        binding = Binding(process, identity["pid"], runtime, descriptors["pidfd"], identity)
        descriptors.pop("pidfd")
        return binding
    except BaseException as original:
        def note(action, failure):
            original.add_note("Worker runtime cleanup " + action + " failed: "
                              + type(failure).__name__ + ": " + str(failure))

        if process is not None:
            running = True
            try:
                running = process.poll() is None
            except BaseException as failure:
                note("poll", failure)
            if running:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                except BaseException as failure:
                    note("kill process group", failure)
            try:
                process.wait(timeout=5)
            except BaseException as failure:
                note("bounded wait", failure)
        for name in tuple(descriptors):
            try:
                close_owned(name)
            except BaseException as failure:
                note("close " + name, failure)
        raise
