"""Materialize a real two-file candidate commit without modifying its producer."""
from pathlib import Path
from . import contract as c


def clone(commands, source, destination, commit, branch=None):
    source, destination = Path(source).resolve(strict=True), Path(destination).resolve()
    c.require(not destination.exists() and not destination.is_relative_to(source), "Use a fresh separate checkout")
    commands.run(destination.name + "-clone", ["git", "clone", "--shared", "--no-hardlinks", "--no-checkout",
                 source, destination], cwd=source)
    origin = c.snapshot.git(source, "remote", "get-url", "origin").decode().strip()
    c.require(origin in c.snapshot.ORIGINS, "Clone source is not the canonical repository")
    commands.run(destination.name + "-origin", ["git", "remote", "set-url", "origin", origin], cwd=destination)
    # A shared local clone uses its source's genuine object store but Git does
    # not copy the source's promisor metadata. Preserve an actual blob:none
    # promise before writing a child tree with intentionally absent archives.
    # Do not mark an ordinary incomplete repository as a partial clone.
    promise = commands.run(destination.name + "-source-promisor", ["git", "config", "--local",
        "--get-regexp", r"^remote\.origin\.(promisor|partialclonefilter)$"], cwd=source, succeeds=False)
    c.require(promise.returncode in (0, 1) and not promise.stderr,
              "Cannot inspect the actual source's partial-clone metadata")
    if promise.returncode == 0:
        c.require(sorted(promise.stdout.splitlines()) ==
                  [b"remote.origin.partialclonefilter blob:none", b"remote.origin.promisor true"],
                  "Unsupported or incomplete source partial-clone metadata")
        for key, value in (("remote.origin.promisor", "true"),
                           ("remote.origin.partialclonefilter", "blob:none")):
            commands.run(destination.name + "-" + key.rsplit(".", 1)[1],
                         ["git", "config", "--local", key, value], cwd=destination)
    else:
        c.require(not promise.stdout, "Absent partial-clone metadata returned unexpected content")
    sparse = Path(c.snapshot.git(destination, "rev-parse", "--git-path", "info/sparse-checkout").decode().strip())
    if not sparse.is_absolute():
        sparse = destination / sparse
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
              "Actual new-checkout preflight differs")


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
