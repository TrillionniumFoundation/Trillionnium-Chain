"""Bind both fixed normal Node source presets to the independent frozen oracle."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from .build import ROOT, STOCKS, binding, git, need, read
from .prepare_node import BASE, BOUNDARY, STORE

REVIEWED_TREES = {
    "direct": "0292428fc712acad5ff447ac6467fb3d97a4bb6c",
    "selfhost": "39e17684d67989e55d550c411850bba29a037c7e",
}

ROSTER = frozenset({
    STORE / "native_authenticated.rs",
    STORE.parents[1] / "Cargo.toml",
    BOUNDARY / "Cargo.toml",
    BOUNDARY / "src/lib.rs",
    BOUNDARY / "src/candidate_auth_delta.rs",
    *(STORE / f"candidate-{piece}.{kind}"
      for piece in ("adf", "dtr2") for kind in ("hepta", "so")),
})


def run(stock):
    # The only source/input producer is this checkout's fixed preparer. No
    # receipt paths, candidate trees, git refs, indices or images come from CLI.
    result = subprocess.check_output(
        [sys.executable, "-B", "-m", "hia.platform.auth_delta_candidate.prepare_node", stock],
        cwd=ROOT, timeout=180,
    )
    receipt = json.loads(result)
    return bind_receipt(stock, receipt)


def bind_receipt(stock, receipt):
    """Verify the actual unspliced preparation, without building another pair."""
    original, candidate = (Path(receipt[role]) for role in ("original", "candidate"))
    changes = receipt["candidate_inputs"]
    need(receipt["preset"] == stock and set(changes) == {str(x) for x in ROSTER}
         and receipt["package"]["original_qualification"] == BASE,
         "unexpected prepared Node recipe")
    need(original.parent == candidate.parent and
         original.parent.name.startswith("trnm-auth-node-candidate-") and
         original.parent.parent == Path("/tmp"), "unexpected preparer source roots")
    with tempfile.TemporaryDirectory(prefix="trnm-auth-node-git-", dir="/tmp") as work:
        work = Path(work)
        subprocess.check_output(["git", "init", "--bare", "-q", str(work)], timeout=20)
        source_objects = git("rev-parse", "--path-format=absolute", "--git-path", "objects").decode().strip()
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_DIR=str(work), GIT_OBJECT_DIRECTORY=str(work / "objects"),
                   GIT_ALTERNATE_OBJECT_DIRECTORIES=source_objects,
                   GIT_INDEX_FILE=str(work / "index"),
                   GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
                   GIT_AUTHOR_NAME="Frozen Auth Source Binding",
                   GIT_COMMITTER_NAME="Frozen Auth Source Binding",
                   GIT_AUTHOR_EMAIL="fixed-auth@example.invalid", GIT_COMMITTER_EMAIL="fixed-auth@example.invalid")
        # The isolated index has the release repo's objects, but not a shallow
        # clone's boundary file. A synthetic child must not predate its frozen
        # parent: Git's ancestry walk would otherwise visit missing predecessors
        # before considering this child. Derive both dates from the pinned commit.
        instant = str(int(git("show", "-s", "--format=%ct", BASE).strip()) + 1) + " +0000"
        env.update(GIT_AUTHOR_DATE=instant, GIT_COMMITTER_DATE=instant)

        def g(*args, data=None):
            return subprocess.check_output(["git", "--no-replace-objects", *args],
                                           cwd=ROOT, env=env, input=data, timeout=20).decode().strip()

        g("read-tree", BASE)
        raw_pieces = {}
        for rel, sha in sorted(changes.items()):
            path = Path(rel)
            raw = read(candidate / path, 262144)
            need(hashlib.sha256(raw).hexdigest() == sha, "prepared Node source content changed")
            raw_pieces[rel] = raw
        pin = binding()
        for piece in ("adf", "dtr2"):
            spec = pin["pieces"][piece]
            for kind, sha in (("hepta", spec["source_sha256"]), ("so", spec[stock]["sha256"])):
                need(hashlib.sha256(raw_pieces[str(STORE / f"candidate-{piece}.{kind}")]).hexdigest() == sha,
                     "wrong candidate stock image/source")
        for rel, raw in raw_pieces.items():
            oid = g("hash-object", "-w", "--stdin", data=raw)
            g("update-index", "--add", "--cacheinfo", f"100644,{oid},{rel}")
        tree = g("write-tree")
        need(tree == REVIEWED_TREES[stock], "generated source tree differs from the reviewed preset")
        commit = g("commit-tree", tree, "-p", BASE, "-m", f"Fixed Auth Node source preset: {stock}")
        need(g("diff-tree", "--no-commit-id", "--name-only", "-r", BASE, commit).splitlines() ==
             sorted(changes), "unexpected Git source delta")
        proof = subprocess.check_output([
            sys.executable, "-B", "-m", "hia.platform.auth_delta_candidate.verify_dual_source",
            "--oracle-root", str(original), "--candidate-root", str(candidate),
            "--candidate-commit", commit, "--candidate-tree", tree,
        ], cwd=ROOT, env=env, timeout=40)
        return {"preset": stock, "preparer": receipt["package"]["head"],
                "proof": json.loads(proof), "candidate_inputs": changes,
                "objects_retained": False, "node_executed": False}


def main():
    need(len(sys.argv) == 1, "no arguments: both fixed presets only")
    print(json.dumps({"schema": "trnm.prepared-auth-node-dual-source.v1",
                      "results": [run(stock) for stock in STOCKS]}, sort_keys=True))


if __name__ == "__main__":
    main()
