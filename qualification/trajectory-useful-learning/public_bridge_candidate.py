"""Materialize an isolated, source-pinned Hepta owner candidate for the Chain bridge.

Requires authorized access to both Hepta revisions. Only reads Git objects and
writes to a new sibling directory. Never checks out or edits a branch.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
CHAIN = "24311c47479f21488713796477732089500c0db7"
MAIN = "5bb826a44b29a15edfb3edafcae25be5f0c24461"
REVOKE = "1bce98a6658fda4be816f29649c84c1b386a988e"
ART = "codex-rs/hepta-learning-artifacts"
SRC = ART + "/src/"
PROFILE = "integrations/hepta-selected-cell-current-source-v1"
INPUTS = ("codex-rs/Cargo.toml", ART, "codex-rs/hepta-types",
          "codex-rs/third_party/getrandom-0.2.17")
NEW = ("manifest_provenance", "owner_manifest_provenance", "owner_manifest_provenance_tests",
       "owner_revocation", "owner_revocation_records", "owner_revocation_tests",
       "owner_service_revocation")
FACTORED = ("closure_v2", "dataset_revocation", "owner_current_reader_tests")
MERGED = ("owner_host", "owner_service", "owner_current_reader", "lib")


def git(repo, *args, data=None):
    return subprocess.run(["git", "--no-lazy-fetch", "-C", repo, *args],
                          input=data, stdout=subprocess.PIPE, check=True).stdout


def pinned_files(repo, revision, inputs):
    """Read only regular blobs from the commit, without trusting the worktree."""
    rows = git(repo, "ls-tree", "-rz", revision, "--", *inputs).split(b"\0")[:-1]
    paths = {}
    for row in rows:
        fields, name = row.split(b"\t", 1)
        mode, kind, oid = fields.split()
        name = name.decode()
        if (mode != b"100644" or kind != b"blob" or name.startswith("/")
                or ".." in Path(name).parts or name in paths):
            raise ValueError("expected unique regular source paths")
        paths[name] = oid
    if not paths:
        raise ValueError("empty source selection")
    buf = git(repo, "cat-file", "--batch", data=b"".join(v + b"\n" for v in paths.values()))
    out = {}
    for name, oid in paths.items():
        header, sep, buf = buf.partition(b"\n")
        actual, kind, size = header.split()
        length = int(size)
        if (not sep or actual != oid or kind != b"blob" or buf[length:length + 1] != b"\n"):
            raise ValueError("unexpected git response")
        out[name], buf = buf[:length], buf[length + 1:]
    if buf:
        raise ValueError("trailing git response")
    return out


def once(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError(f"ambiguous merge anchor {anchor!r}")
    return text.replace(anchor, replacement)


def span(text, left, right):
    start = text.index(left)
    return text[start:text.index(right, start)]


def host(text, donor):
    text = once(text, 'use crate::ArtifactManifest;\n', '')
    end = 'pub use revocation_records::DatasetRevocationPublicationReceiptV1;'
    text = once(text, 'mod pft_sidecars;\npub(crate) use pft_sidecars::PublicationPayloadV1;',
                span(donor, 'mod pft_sidecars;', end) + end)
    # Import only the modified transaction steps. Keep the current file opener,
    # writer logic, drain control and unrelated entry points.
    for name in ("pub fn begin_publication", "pub fn stage_compatibility_registration",
                 "fn ensure_payload_durable_inner", "fn ensure_registry_durable_inner",
                 "fn ensure_witness_durable_inner", "fn acknowledge_inner"):
        anchor = f"    {name}("
        text = once(text, span(text, anchor, "\n    }\n"), span(donor, anchor, "\n    }\n"))
    end = '        let receipt = matched.ok_or(ArtifactOwnerHostError::CheckpointMissing)?;'
    start = '        if let Some(receipt) =\n            revocation_records::registry_receipt'
    text = once(text, end, span(donor, start, end) + end)
    end = '    ParameterShards(crate::PftParameterShardErrorV1),'
    text = once(text, end, span(donor, '    DatasetRevocationRecoveryRequired(', end) + end)
    text = once(text, "read_registry_snapshot(File::open(path)?, receipt)?",
                "read_registry_snapshot(open_owner_file(&path)?, receipt)?")
    anchor = "fn open_small_record(path:"
    text = once(text, anchor, """fn open_revocation_record(
    path: &Path,
    limit: usize,
) -> Result<(File, Vec<u8>), ArtifactOwnerHostError> {
    let (file, bytes) = open_small_record(path, limit)?;
    verify_owner_file(&file, path)?;
    Ok((file, bytes))
}

fn read_revocation_record(path: &Path, limit: usize) -> Result<Vec<u8>, ArtifactOwnerHostError> {
    open_revocation_record(path, limit).map(|(_, bytes)| bytes)
}

""" + anchor)
    return text + donor.split("mod current_reader_tests;\n", 1)[1]


def service(text, donor):
    anchor = '#[path = "owner_service_revocation.rs"]'
    first = '#[derive(Clone, Debug)]'
    text = text.replace(first, span(donor, anchor, first) + first, 1)
    end = '        Ok(Self {'
    text = once(text, span(text, '        let recovery = host.recovery_required_operations()?', end),
                span(donor, '        let mut recovery: Vec<_> = host', end))
    validate = '        self.validate_request(request)?;'
    return text.replace(validate, '        self.host.require_no_pending_dataset_revocation()?;\n'
                        + validate, 1)


def reader(text, donor):
    end = "        matched.ok_or(ArtifactOwnerHostError::CheckpointMissing)"
    start = "        if let Some(receipt) = super::revocation_records::registry_receipt("
    return once(text, end, span(donor, start, end) + end)


def exports(text, donor):
    for marker, end in (("mod manifest_provenance;", "mod model;"),
                        ("pub use owner_host::DatasetRevocationPublicationReceiptV1;",
                         "pub use owner_host::LearningArtifactOwnerHost;")):
        text = once(text, end, span(donor, marker, end) + end)
    return text


def candidate(base, donor):
    merged = dict(base)
    for name in NEW + FACTORED:
        path = f"{SRC}{name}.rs"
        if (path in base) != (name in FACTORED):
            raise ValueError("unexpected file overlap")
        merged[path] = donor[path]
    for module in ("owner_manifest_provenance", "owner_revocation_records"):
        path = f"{SRC}{module}.rs"
        text = once(merged[path].decode(), "read_small_record(", "read_revocation_record(")
        if module == "owner_manifest_provenance":
            text = once(text, "open_small_record(", "open_revocation_record(")
        merged[path] = text.encode()
    path = SRC + "owner_revocation.rs"
    rev = merged[path].decode()
    if rev.count("File::open(self.root.join(relative))?") != 2:
        raise ValueError("unexpected owner read sites")
    rev = rev.replace("File::open(self.root.join(relative))?", "open_owner_file(&self.root.join(relative))?")
    merged[path] = once(rev, "File::open(path)?", "open_owner_file(&path)?").encode()
    for name, merge in zip(MERGED, (host, service, reader, exports), strict=True):
        path = f"{SRC}{name}.rs"
        merged[path] = merge(base[path].decode(), donor[path].decode()).encode()
    merged[SRC + "owner_revocation_tests.rs"] += (HERE / "public_bridge_cross.rs").read_bytes()
    return merged


def manifest(files):
    return {p: hashlib.sha256(v).hexdigest() for p, v in sorted(files.items())}


def stamp(files):
    return hashlib.sha256(json.dumps(manifest(files), sort_keys=True,
                                     separators=(',', ':')).encode()).hexdigest()


def materialize(chain, main, upstream):
    if git(chain, "rev-parse", "HEAD").decode().strip() != CHAIN:
        raise ValueError("wrong Chain profile source")
    if git(chain, "status", "--porcelain", "--untracked-files=all"):
        raise ValueError("dirty Chain profile source")
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=chain, check=True,
                   stdout=subprocess.PIPE)
    base = pinned_files(main, MAIN, INPUTS)
    donor = pinned_files(upstream, REVOKE, (ART,))
    merged = candidate(base, donor)
    report = {"chain": CHAIN, "hepta_main": MAIN, "revocation_source": REVOKE,
              "profile_lock_sha256": hashlib.sha256((chain / PROFILE / "Cargo.lock").read_bytes()).hexdigest(),
              "base_sha256": stamp(base), "upstream_artifacts_sha256": stamp(donor),
              "candidate_sha256": stamp(merged),
              "changed": manifest({p: v for p, v in merged.items() if base.get(p) != v})}
    harness = chain.parent / "owner-tests"
    if harness.exists():
        raise FileExistsError(harness)
    out = chain.parent / "hepta-private-ci"
    out.mkdir(mode=0o700, exist_ok=False)
    for name, data in merged.items():
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as handle:
            handle.write(data)
    harness.mkdir(mode=0o700)
    for suffix in ("toml", "lock"):
        data = (HERE / ("public_bridge_owner." + suffix)).read_bytes()
        with (harness / ("Cargo." + suffix)).open("xb") as handle:
            handle.write(data)
        report["owner_" + suffix + "_sha256"] = hashlib.sha256(data).hexdigest()
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("chain", "main", "upstream"):
        parser.add_argument(arg, type=lambda path: Path(path).resolve(strict=True))
    args = parser.parse_args()
    print(json.dumps(materialize(args.chain, args.main, args.upstream), indent=2, sort_keys=True))
