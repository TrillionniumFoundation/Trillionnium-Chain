"""Normal fast-forward publication through the already selected local gh channel."""
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

bundle, bundle_sha, new_head, expected_tree = sys.argv[1:]
base = "bf8121942397043195a1f82e295786f668668b0b"
branch = "fix/chain-usefulness-mixture-current-20261209-0910"
checkout = Path("/Users/qianqi/chain-audit-publication-20261209-a04f")
receipt_path = Path("/Users/qianqi/chain-audit-phase5-publication-receipt-20261209-a04f.json")
git = "/usr/bin/git"
gh = "/opt/homebrew/bin/gh"
repository = "TrillionniumFoundation/Trillionnium-Chain"
remote_url = "https://github.com/TrillionniumFoundation/Trillionnium-Chain.git"


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


record = {
    "schema": "chain-audit-phase5-publication-v1",
    "channel": "HeptaRuntime/mac/local-gh",
    "expected_actor": "ProfHepta",
    "base": base,
    "head": new_head,
    "tree": expected_tree,
    "branch": branch,
    "bundle": bundle,
    "bundle_sha256": bundle_sha,
    "started_at_utc": now(),
    "published": False,
    "commands": [],
}


def save():
    receipt_path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")


def run(argv, *, stdin=None, timeout=90):
    started = time.monotonic()
    result = subprocess.run(
        argv, cwd=checkout, text=True, input=stdin,
        capture_output=True, timeout=timeout, check=False,
    )
    item = {
        "argv": argv, "rc": result.returncode,
        "seconds": time.monotonic() - started,
        "stdout": result.stdout, "stderr": result.stderr,
    }
    if stdin is not None:
        item["stdin"] = stdin
    record["commands"].append(item)
    save()
    if result.returncode:
        raise RuntimeError("command failed: " + repr(argv))
    return result.stdout.strip()


if receipt_path.exists():
    raise RuntimeError("receipt already exists; reconcile the original operation")


try:
    save()
    raw = Path(bundle).read_bytes()
    if hashlib.sha256(raw).hexdigest() != bundle_sha:
        raise RuntimeError("bundle SHA256 mismatch")
    record["bundle_bytes"] = len(raw)
    if run([git, "rev-parse", "HEAD"]) != base:
        raise RuntimeError("publication checkout moved")
    if run([git, "status", "--porcelain"]):
        raise RuntimeError("publication checkout is dirty")
    run(["/bin/bash", "scripts/project-preflight.sh", "--audit"])
    run([git, "bundle", "verify", bundle])
    run([git, "bundle", "unbundle", bundle])
    if run([git, "rev-parse", new_head + "^{commit}"]) != new_head:
        raise RuntimeError("bundle head mismatch")
    if run([git, "rev-parse", new_head + "^{tree}"]) != expected_tree:
        raise RuntimeError("bundle tree mismatch")
    run([git, "merge-base", "--is-ancestor", base, new_head])
    run([git, "merge", "--ff-only", new_head])
    if run([git, "status", "--porcelain"]):
        raise RuntimeError("publication checkout dirty after fast-forward")
    run(["/bin/bash", "scripts/project-preflight.sh", "--audit"])
    actor = run([gh, "api", "user", "--jq", ".login"])
    record["actor"] = actor
    if actor != "ProfHepta":
        raise RuntimeError("unexpected local GitHub actor")
    remote = run([
        gh, "api", f"repos/{repository}/git/ref/heads/{branch}",
        "--jq", ".object.sha",
    ])
    record["observed_remote_before"] = remote
    if remote != base:
        raise RuntimeError("remote advanced; preserve and re-integrate before publication")
    pr = json.loads(run([
        gh, "api", f"repos/{repository}/pulls/1089", "--jq",
        "{number,state,draft,merged,head:{ref:.head.ref,sha:.head.sha},base:{ref:.base.ref,sha:.base.sha}}",
    ]))
    record["pr_before"] = pr
    if pr["state"] != "open" or pr["merged"] or pr["head"] != {"ref": branch, "sha": base}:
        raise RuntimeError("PR identity/state differs from the selected candidate")
    tuple_input = f"HEAD {new_head} refs/heads/{branch} {base}\n"
    run([
        "/bin/bash", "scripts/project-preflight.sh", "--push", "origin", remote_url,
    ], stdin=tuple_input)
    record["push_attempt_started_at_utc"] = now()
    save()
    run([
        git, "-c", "credential.helper=", "-c",
        "credential.helper=!/opt/homebrew/bin/gh auth git-credential",
        "-c", "pack.window=0", "-c", "pack.depth=0",
        "push", "--no-thin", "origin", f"{new_head}:refs/heads/{branch}",
    ], timeout=180)
    after = run([
        gh, "api", f"repos/{repository}/git/ref/heads/{branch}",
        "--jq", ".object.sha",
    ])
    record["observed_remote_after"] = after
    if after != new_head:
        raise RuntimeError("remote publication could not be confirmed")
    record["published"] = True
    record["finished_at_utc"] = now()
    save()
    print(json.dumps(record, ensure_ascii=False))
except Exception as error:
    record["error"] = type(error).__name__ + ": " + str(error)
    record["finished_at_utc"] = now()
    save()
    print(json.dumps(record, ensure_ascii=False))
    raise
