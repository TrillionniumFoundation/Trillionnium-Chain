"""Run the current subreaper consumer with its exact libc, in a mount namespace.

The ordinary Worker suites retain their host runtime. This adapter applies only
to the named current consumer and only when an exact package is supplied. It
does not replace host libraries, change test IDs, or translate receipt PIDs.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import platform
import select
import shutil
import signal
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
    host_libraries = provenance.capture(target for _, target in mounts)
    by_name = {source.name: mount_sources[str(source)] for source, _ in mounts}
    need({key: by_name["libc.so.6"][key] for key in ("bytes", "sha256")} == {
        "bytes": libc_profile.EXPECTED["libc_bytes"], "sha256": libc_profile.EXPECTED["libc_sha256"]},
         "Extracted libc differs from the original consumer profile")
    need({key: by_name["ld-linux-x86-64.so.2"][key] for key in ("bytes", "sha256")} == libc_profile.LOADER,
         "Extracted loader differs from the original consumer profile")
    inputs.update(mount_sources)
    inputs.update(host_libraries)
    return {"profile": PROFILE, "package": str(package), "inputs": inputs,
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
        provenance.verify(self.runtime["inputs"])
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
    provenance.verify(runtime["inputs"])
    info_read, info_write = os.pipe()
    gate_read, gate_write = os.pipe()
    process, descriptor = None, None
    try:
        arguments = [runtime["bwrap"], "--bind", "/", "/", "--unshare-user",
                     "--die-with-parent", "--info-fd", str(info_write),
                     "--block-fd", str(gate_read), "--proc", "/proc", "--dev-bind", "/dev", "/dev"]
        for source, target in runtime["mounts"]:
            arguments.extend(("--ro-bind", source, target))
        arguments.extend(("--", *command))
        process = subprocess.Popen(arguments, cwd=cwd, env=environment, stdout=stdout, stderr=stderr,
                                   start_new_session=True, pass_fds=(info_write, gate_read))
        os.close(info_write)
        info_write = None
        os.close(gate_read)
        gate_read = None
        info = read_launch_info(info_read)
        descriptor, identity = bind_child(process, info)
        provenance.verify(runtime["inputs"])
        os.write(gate_write, b"1")
        return Binding(process, identity["pid"], runtime, descriptor, identity)
    except BaseException:
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
        if descriptor is not None:
            os.close(descriptor)
        raise
    finally:
        for descriptor in (info_read, info_write, gate_read, gate_write):
            if descriptor is not None:
                os.close(descriptor)
