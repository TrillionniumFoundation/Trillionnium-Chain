"""Retain ordinary commands and their actual domain's source intervals."""
from pathlib import Path
import shutil
import subprocess
import time
from . import contract as c


class Commands:
    def __init__(self, output, root, sources=None):
        self.output, self.root = Path(output), Path(root)
        self.output.mkdir(parents=True, exist_ok=True)
        self.expected, self.records = sources, []
        if sources is not None:
            c.save(self.output / "source-before.json", sources)

    def fence(self):
        if self.expected is None:
            return None
        return c.original.require_map(self.root, self.expected, "Actual " + str(self.root))

    def run(self, name, argv, *, env=None, cwd=None, timeout=240, succeeds=True, keep_timeout=False):
        c.original.canonical(name)
        folder = self.output / (f"{len(self.records):03}-" + name)
        folder.mkdir(exist_ok=False)
        before = self.fence()
        if before is not None:
            c.save(folder / "source-before.json", before)
        environment = dict(env if env is not None else c.snapshot.environment())
        environment.update(PYTHONDONTWRITEBYTECODE="1", GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1")
        args = list(map(str, argv))
        tool = Path(shutil.which(args[0], path=environment.get("PATH")) or args[0]).resolve(strict=True)
        args[0] = str(tool)
        tool_before = c.identity(tool.read_bytes())
        working = Path(cwd or self.root)
        started = time.monotonic()
        code, expired, stdout, stderr = None, False, b"", b""
        try:
            process = subprocess.run(args, cwd=working, env=environment, capture_output=True, timeout=timeout)
            code, stdout, stderr = process.returncode, process.stdout, process.stderr
        except subprocess.TimeoutExpired as error:
            expired, stdout, stderr = True, error.stdout or b"", error.stderr or b""
        finally:
            (folder / "stdout.raw").write_bytes(stdout)
            (folder / "stderr.raw").write_bytes(stderr)
            row = {"name": name, "directory": folder.name, "argv": args, "cwd": str(working),
                   "exit_code": code, "timed_out": expired, "timeout_seconds": timeout,
                   "seconds": time.monotonic() - started, "stdout": c.identity(stdout),
                   "stderr": c.identity(stderr), "tool_before": tool_before,
                   "tool_after": c.identity(tool.read_bytes())}
            c.save(folder / "command.json", row)
            self.records.append(row)
        c.require(row["tool_before"] == row["tool_after"], "Actual command executable changed")
        after = self.fence()
        if after is not None:
            c.save(folder / "source-after.json", after)
            c.require(before == after == self.expected, "Actual command source interval differs")
        if succeeds:
            c.require(code == 0 and not expired, "Actual retained command failed: " + str(folder))
        else:
            c.require(keep_timeout or not expired, "Refusal control timed out: " + str(folder))
        return subprocess.CompletedProcess(args, code, stdout, stderr)
