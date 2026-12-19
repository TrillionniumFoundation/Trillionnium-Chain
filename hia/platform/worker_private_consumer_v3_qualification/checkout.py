"""Real shared-object Git checkouts with an explicit qualification source scope."""
from pathlib import Path

from hia.platform.worker_private_main_split_v2.candidate import alternate_bytes, object_stores
from . import contract as c


def clone(commands, source, destination, commit, *, branch=None):
    source, destination = Path(source).resolve(strict=True), Path(destination).resolve()
    c.require(not destination.exists() and not destination.is_relative_to(source),
              "Use a fresh separate actual Git checkout")
    stores, before = object_stores(source)
    commands.run(destination.name + "-init", ["git", "init", destination], cwd=source)
    origin = c.snapshot.git(source, "remote", "get-url", "origin").decode().strip()
    c.require(origin in c.snapshot.ORIGINS, "Source is not the canonical repository")
    commands.run(destination.name + "-origin", ["git", "remote", "add", "origin", origin], cwd=destination)
    promise = commands.run(destination.name + "-source-promisor", ["git", "config", "--local",
        "--get-regexp", r"^remote\.origin\.(promisor|partialclonefilter)$"], cwd=source, succeeds=False)
    c.require(promise.returncode in (0, 1) and not promise.stderr,
              "Cannot inspect the source's actual partial-clone metadata")
    if promise.returncode == 0:
        c.require(sorted(promise.stdout.splitlines()) ==
                  [b"remote.origin.partialclonefilter blob:none", b"remote.origin.promisor true"],
                  "Unsupported source partial-clone metadata")
        for key, value in (("remote.origin.promisor", "true"), ("remote.origin.partialclonefilter", "blob:none")):
            commands.run(destination.name + "-" + key.rsplit(".", 1)[1],
                         ["git", "config", "--local", key, value], cwd=destination)
    else:
        c.require(not promise.stdout, "Absent partial-clone metadata returned content")
    alternate = destination / ".git/objects/info/alternates"
    c.require(not alternate.exists() and not alternate.is_symlink(), "Unexpected new Git alternates")
    flattened = ("\n".join(stores) + "\n").encode()
    alternate.write_bytes(flattened)
    c.require(object_stores(source) == (stores, before),
              "Actual object-store closure changed during checkout setup")
    c.save(commands.output / (destination.name + "-object-stores.json"), {
        "actual_source": str(source), "actual_checkout": str(destination), "stores": before,
        "direct_order": stores, "flattened_alternates": c.identity(flattened),
        "source_metadata_mutated": False, "object_bytes_fabricated": False,
    })
    sparse = destination / ".git/info/sparse-checkout"
    sparse.parent.mkdir(parents=True, exist_ok=True)
    sparse.write_text(c.SPARSE)
    argv = ["git", "-c", "core.sparseCheckout=true", "-c", "core.sparseCheckoutCone=false", "checkout"]
    argv += ["-b", branch, commit] if branch else ["--detach", commit]
    commands.run(destination.name + "-checkout", argv, cwd=destination)
    mode = "--dev" if branch else "--audit"
    proof = commands.run(destination.name + "-preflight", ["bash", "scripts/project-preflight.sh", mode],
                         cwd=destination, timeout=30)
    parsed = c.original.unique_json(proof.stdout)
    c.require(parsed["result"] == "PASS" and parsed["mode"] == mode and parsed["packages"] == 28
              and parsed["remote_policy_mutated"] is False and not proof.stderr,
              "Actual new checkout preflight differs")
    c.require(object_stores(source) == (stores, before)
              and alternate_bytes(alternate)[0] == flattened,
              "Actual Git object-store metadata changed during checkout")


def materialize(commands, reference, output):
    reference_root = Path(reference["context"]["root"])
    root = Path(output) / "candidate-checkout"
    clone(commands, reference_root, root, reference["context"]["head"],
          branch="feature/chain-private-consumer-v3-qualified")
    transformed = c.transform.materialize(reference_root, root)
    effective = sorted(transformed["candidate_sources"])
    c.require(len(effective) == 9, "Actual materialization changed its nine-file roster")
    c.save(Path(output) / "materialization.json", transformed)
    commands.run("candidate-stage-exact-nine-files", ["git", "add", "--", *effective], cwd=root)
    staged = commands.run("candidate-staged-preflight", ["bash", "scripts/project-preflight.sh", "--staged"],
                          cwd=root, timeout=30)
    c.require(c.original.unique_json(staged.stdout)["result"] == "PASS" and not staged.stderr,
              "Candidate staged preflight failed")
    commands.run("candidate-staged-byte-check", ["git", "diff", "--cached", "--check"], cwd=root)
    commands.run("candidate-real-commit", ["git", "-c", "user.name=Codex",
        "-c", "user.email=codex@openai.com", "commit", "-m",
        "test(worker): materialize exact complete private consumer v3 qualification"], cwd=root)
    captured = c.capture(root, "candidate")
    proof = c.bind_domains(reference, captured, reference_root, root)
    c.save(Path(output) / "candidate-before.json", captured)
    c.save(Path(output) / "candidate-source-contract.json", proof)
    bundle = Path(output) / "actual-candidate.bundle"
    commands.run("candidate-genuine-bundle", ["git", "bundle", "create", bundle,
                 reference["context"]["head"] + "..HEAD"], cwd=root)
    commands.run("candidate-bundle-verify", ["git", "bundle", "verify", bundle], cwd=root)
    return root, captured, proof
