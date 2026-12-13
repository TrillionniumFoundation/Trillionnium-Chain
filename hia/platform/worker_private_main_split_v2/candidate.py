"""Materialize a real two-file candidate commit without modifying its producer."""
from pathlib import Path
import os
import stat
from . import contract as c


def alternate_bytes(path):
    """Record exact held regular metadata bytes, or explicit actual absence."""
    if not path.exists():
        c.require(not path.is_symlink(), "Dangling Git alternate metadata")
        return b"", None
    named = path.lstat()
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as stream:
        held = os.fstat(stream.fileno())
        c.require(stat.S_ISREG(named.st_mode) and stat.S_ISREG(held.st_mode)
                  and held.st_nlink == 1 and (named.st_dev, named.st_ino) == (held.st_dev, held.st_ino)
                  and named.st_size == held.st_size <= (1 << 20), "Invalid actual Git alternate metadata")
        data = stream.read((1 << 20) + 1)
        after = os.fstat(stream.fileno())
    keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode", "st_nlink")
    version = {key: getattr(held, key) for key in keys}
    c.require(len(data) == held.st_size and version == {key: getattr(after, key) for key in keys}
              == {key: getattr(path.lstat(), key) for key in keys}, "Git alternate metadata changed during read")
    return data, version


def object_stores(root):
    raw = c.snapshot.git(root, "rev-parse", "--git-path", "objects").decode().strip()
    first = Path(raw)
    if not first.is_absolute():
        first = Path(root) / first
    order, receipts, visiting = [], {}, set()

    def visit(path):
        path = path.resolve(strict=True)
        c.require(path.is_dir() and "\n" not in str(path) and "\r" not in str(path),
                  "Invalid actual Git object-store directory")
        c.require(path not in visiting, "Cyclic actual Git alternates")
        if str(path) in receipts:
            return
        visiting.add(path)
        alternate = path / "info/alternates"
        data, version = alternate_bytes(alternate)
        c.require((not data or data.endswith(b"\n")) and b"\r" not in data,
                  "Unterminated or unsupported actual Git alternates")
        for line in data.decode().splitlines():
            c.require(line and not line.startswith('"') and "\0" not in line,
                      "Unsupported actual Git alternate path")
            linked = Path(line)
            visit(linked if linked.is_absolute() else path / linked)
        # Register deepest stores first: Git sees them before traversing a
        # parent's own alternates and avoids exhausting its nesting bound.
        c.require(alternate_bytes(alternate) == (data, version),
                  "Actual Git alternates changed during discovery")
        receipts[str(path)] = {"alternates": c.identity(data), "raw_hex": data.hex(),
                               "version": version, "lines": data.decode().splitlines()}
        order.append(str(path))
        visiting.remove(path)

    visit(first)
    return order, receipts


def clone(commands, source, destination, commit, branch=None):
    source, destination = Path(source).resolve(strict=True), Path(destination).resolve()
    c.require(not destination.exists() and not destination.is_relative_to(source), "Use a fresh separate Git checkout")
    stores, before = object_stores(source)
    # Git clone may invoke upload-pack even for a local promisor source. That
    # eagerly requests intentionally unmaterialized archive blobs. Initialize
    # an honest shared-object checkout without fetching or manufacturing them.
    commands.run(destination.name + "-init", ["git", "init", destination], cwd=source)
    origin = c.snapshot.git(source, "remote", "get-url", "origin").decode().strip()
    c.require(origin in c.snapshot.ORIGINS, "Clone source is not the canonical repository")
    commands.run(destination.name + "-origin", ["git", "remote", "add", "origin", origin], cwd=destination)
    promise = commands.run(destination.name + "-source-promisor", ["git", "config", "--local",
        "--get-regexp", r"^remote\.origin\.(promisor|partialclonefilter)$"], cwd=source, succeeds=False)
    c.require(promise.returncode in (0, 1) and not promise.stderr,
              "Cannot inspect the actual source's partial-clone metadata")
    if promise.returncode == 0:
        c.require(sorted(promise.stdout.splitlines()) ==
                  [b"remote.origin.partialclonefilter blob:none", b"remote.origin.promisor true"],
                  "Unsupported or incomplete source partial-clone metadata")
        for key, value in (("remote.origin.promisor", "true"), ("remote.origin.partialclonefilter", "blob:none")):
            commands.run(destination.name + "-" + key.rsplit(".", 1)[1],
                         ["git", "config", "--local", key, value], cwd=destination)
    else:
        c.require(not promise.stdout, "Absent partial-clone metadata returned unexpected content")
    alternate = destination / ".git/objects/info/alternates"
    c.require(not alternate.exists() and not alternate.is_symlink(),
              "Fresh Git domain unexpectedly supplied alternate stores")
    flattened = ("\n".join(stores) + "\n").encode()
    with alternate.open("xb") as stream:
        stream.write(flattened)
    c.require(alternate_bytes(alternate)[0] == flattened and object_stores(source) == (stores, before),
              "Actual object-store closure changed during new-checkout setup")
    c.save(commands.output / (destination.name + "-object-stores.json"),
           {"actual_source": str(source), "actual_new_checkout": str(destination), "stores": before,
            "direct_order": stores, "original_alternates_absent": True,
            "flattened_alternates": c.identity(flattened), "source_metadata_mutated": False,
            "object_bytes_fabricated": False})
    sparse = destination / ".git/info/sparse-checkout"
    sparse.parent.mkdir(parents=True, exist_ok=True)
    sparse.write_text(c.snapshot.SPARSE)
    argv = ["git", "-c", "core.sparseCheckout=true", "-c", "core.sparseCheckoutCone=false", "checkout"]
    argv += ["-b", branch, commit] if branch else ["--detach", commit]
    commands.run(destination.name + "-checkout", argv, cwd=destination)
    mode = "--dev" if branch else "--audit"
    proof = commands.run(destination.name + "-preflight", ["bash", "scripts/project-preflight.sh", mode],
                         cwd=destination, timeout=30)
    parsed = c.original.unique_json(proof.stdout)
    c.require(parsed["result"] == "PASS" and parsed["mode"] == mode and parsed["packages"] == 28
              and parsed["remote_policy_mutated"] is False and not proof.stderr,
              "Actual new Git checkout preflight differs")
    c.require(object_stores(source) == (stores, before)
              and alternate_bytes(alternate)[0] == flattened,
              "Actual object-store metadata changed during checkout or preflight")


def materialize(output, commands, reference):
    output = Path(output)
    reference_root = Path(reference["context"]["root"])
    root = output / "candidate-checkout"
    clone(commands, reference_root, root, reference["context"]["head"],
          branch="feature/chain-private-main-split-v2-qualified")
    raw, entry = c.read_source(root, c.MAIN), c.read_source(root, c.TEMPLATE)
    candidate = c.forward(raw, entry)
    target = root / c.ENTRY
    c.require(not target.exists(), "Candidate extraction destination already exists")
    target.write_bytes(entry)
    (root / c.MAIN).write_bytes(candidate)
    commands.run("candidate-stage-exact-two-files", ["git", "add", "--", c.MAIN, c.ENTRY], cwd=root)
    staged = commands.run("candidate-staged-preflight", ["bash", "scripts/project-preflight.sh", "--staged"],
                          cwd=root, timeout=30)
    c.require(c.original.unique_json(staged.stdout)["result"] == "PASS" and not staged.stderr,
              "Actual candidate staged preflight failed")
    commands.run("candidate-staged-byte-check", ["git", "diff", "--cached", "--check"], cwd=root)
    commands.run("candidate-real-commit", ["git", "-c", "user.name=Codex", "-c", "user.email=codex@openai.com",
                 "commit", "-m", "refactor(worker): extract exact private submission entry candidate"], cwd=root)
    captured = c.capture(root, "candidate")
    proof = c.bind_domains(reference, captured, reference_root, root)
    bundle = output / "actual-candidate.bundle"
    commands.run("candidate-genuine-bundle", ["git", "bundle", "create", bundle,
                 reference["context"]["head"] + "..HEAD"], cwd=root)
    commands.run("candidate-bundle-verify", ["git", "bundle", "verify", bundle], cwd=root)
    c.save(output / "candidate-before.json", captured)
    c.save(output / "candidate-source-contract.json", proof)
    return root, captured, proof
