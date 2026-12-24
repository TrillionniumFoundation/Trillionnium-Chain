"""Compose typed transport for the complete original public accept_bundle API."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

RUSTFMT_SHA256 = "56b31ad3ec8fe0277a2884a189e243b8f04e9b48e5fd22e547c1516c5f8fd34c"
RUSTFMT_VERSION = "rustfmt 1.9.0-stable (59807616e1 2026-04-14)"

INPUTS = {
    "hia/platform/pq_release_rotation/rust_reference.rs":
        "a3d1fadb3a9a98dc7bd61dbfa88f57c0898a96a1bbb2f9ceb373f30340090aef",
    "hia/platform/release_unsigned_full_v1/reference.rs":
        "fb559a59371126fe286542bc8b006659978910e63fbbf27a31fc8e46056e49b1",
}

PROJECTIONS = r'''
fn release_projection(value: &trnm_release_bundle::pq_release::VerifiedPqReleaseV1) -> [u8; 80] {
    let mut raw = [0_u8; 80];
    raw[0] = value.role() as u8;
    raw[8..16].copy_from_slice(&value.version().to_le_bytes());
    raw[16..48].copy_from_slice(&value.content());
    raw[48..80].copy_from_slice(&value.checkpoint());
    raw
}

fn pair_projection(
    bundle: &trnm_release_bundle::VerifiedReleaseBundleV0,
    release: &trnm_release_bundle::pq_release::VerifiedPqReleaseV1,
) -> [u8; 248] {
    let mut raw = [0_u8; 248];
    raw[0..32].copy_from_slice(&bundle.bundle_digest.0);
    raw[32..64].copy_from_slice(&bundle.exact_source_digest.0);
    raw[64..96].copy_from_slice(&bundle.artifact_set_digest.0);
    raw[96..128].copy_from_slice(&bundle.sbom_digest.0);
    raw[128..160].copy_from_slice(&bundle.provenance_digest.0);
    raw[160..164].copy_from_slice(&bundle.artifact_count.to_le_bytes());
    raw[164..168].copy_from_slice(&bundle.package_count.to_le_bytes());
    raw[168..248].copy_from_slice(&release_projection(release));
    raw
}
'''

BUNDLE_BRANCH = r'''    } else if row["kind"] == "bundle_accept" {
        let candidate = metadata(&row["metadata"])?;
        let message = hex::encode(candidate.signing_message());
        let (bundle, required) = bundle_transport::decode(&bytes(row, "bundle_wire")?)
            .map_err(|value| value.to_string())?;
        let observed = match owner.accept_bundle(
            &bundle,
            &required,
            &candidate,
            &signatures(&row["signatures"])?,
            unsigned(row, "at")?,
        ) {
            Err(value) => error(value),
            Ok((verified_bundle, release)) => json!({
                "role": release.role() as u8,
                "version": release.version(),
                "content": hex::encode(release.content()),
                "checkpoint": hex::encode(release.checkpoint()),
                "projection": hex::encode(pair_projection(&verified_bundle, &release))
            }),
        };
        Ok(json!({"id":row["id"], "message":message, "result":observed, "state":snapshot(owner)}))
'''


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Retained typed-transport boundary differs: " + old[:80])
    return text.replace(old, new)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def format_source(source, rustfmt):
    rustfmt = Path(rustfmt)
    if (not rustfmt.is_absolute() or not rustfmt.is_file() or rustfmt.is_symlink()
            or rustfmt.resolve(strict=True) != rustfmt):
        raise ValueError("Use the real pinned rustfmt executable")
    before = identity(rustfmt.read_bytes())
    if before["sha256"] != RUSTFMT_SHA256:
        raise ValueError("The exact rustfmt binary differs")
    version = subprocess.run([str(rustfmt), "--version"], capture_output=True,
                             check=True, timeout=15)
    if version.stderr or version.stdout.decode().strip() != RUSTFMT_VERSION:
        raise ValueError("The exact rustfmt version differs")
    config = 'edition = "2021"\n'
    with tempfile.TemporaryDirectory(prefix="pq-bundle-reference-format-") as temporary:
        config_path = Path(temporary) / "rustfmt.toml"
        config_path.write_text(config)
        argv = [str(rustfmt), "--edition", "2021", "--emit", "stdout",
                "--config-path", str(config_path)]
        first = subprocess.run(argv, input=source.encode(), capture_output=True,
                               cwd=temporary, check=True, timeout=30)
        second = subprocess.run(argv, input=first.stdout, capture_output=True,
                                cwd=temporary, check=True, timeout=30)
    if first.stderr or second.stderr or first.stdout != second.stdout:
        raise ValueError("Exact Rust formatting is not repeatable")
    if identity(rustfmt.read_bytes()) != before:
        raise ValueError("The exact rustfmt binary changed")
    return first.stdout.decode(), {"tool": before, "version": RUSTFMT_VERSION,
        "edition": "2021", "config": config, "stdin_transport": True,
        "second_format_identical": True}


def compose(source_root, rustfmt):
    sources, texts = {}, []
    for name, expected in INPUTS.items():
        raw = (source_root / name).read_bytes()
        record = identity(raw)
        if record["sha256"] != expected:
            raise ValueError("Retained observer transport differs: " + name)
        sources[name] = record
        texts.append(raw.decode())
    original, unsigned = texts
    helpers = unsigned[unsigned.index("fn invalid("):unsigned.index("fn main()")]
    helpers = replace_once(helpers, "fn decode(raw: &[u8])", "pub(super) fn decode(raw: &[u8])")
    codec = ("\nmod bundle_transport {\n    use std::io;\n"
             "    use trnm_release_bundle::{ArtifactEntryV0, BuildInputV0, BuilderProvenanceV0, "
             "Digest32V0, ExactSourceV0, ReleaseBundleV0, SbomPackageV0};\n\n"
             + "\n".join("    " + line if line else "" for line in helpers.rstrip().splitlines())
             + "\n}\n")
    result = replace_once(original, "use serde_json::{json, Value};",
                          "#![forbid(unsafe_code)]\n\nuse serde_json::{json, Value};")
    result = replace_once(result, '} else if row["kind"] == "accept" {\n        Ok(PqReleaseEventV1::Release {',
                          '} else if row["kind"] == "accept" || row["kind"] == "bundle_accept" {\n'
                          '        Ok(PqReleaseEventV1::Release {')
    result = replace_once(result, '    if row["kind"] == "accept" || row["kind"] == "rotate" {',
                          '    if row["kind"] == "accept" || row["kind"] == "rotate"\n'
                          '        || row["kind"] == "bundle_accept" {')
    branch = '    } else if row["kind"] == "accept" {\n        let candidate = metadata(&row["metadata"])?;'
    result = replace_once(result, branch, BUNDLE_BRANCH + branch)
    result = replace_once(result,
        '"content":hex::encode(value.content()), "checkpoint":hex::encode(value.checkpoint())}),',
        '"content":hex::encode(value.content()), "checkpoint":hex::encode(value.checkpoint()),\n'
        '                "projection":hex::encode(release_projection(&value))}),')
    result = replace_once(result, "fn observe(\n", codec + PROJECTIONS + "\nfn observe(\n")
    unformatted = identity(result.encode())
    result, formatter = format_source(result, rustfmt)
    if "StopAtSignature" in result or "impl ReleaseSignatureVerifier" in result:
        raise ValueError("The complete public API transport gained a signature stub")
    binding = {
        "schema": "trnm.pq-release-bundle-original-observer-composition.v1",
        "transport_inputs": sources, "source": identity(result.encode()),
        "unformatted_source": unformatted, "formatter": formatter,
        "original_crate_function_extraction_used": False,
        "actual_original_method": "PqReleaseAuthorityV1::accept_bundle",
        "original_crate_feature": "pq-root-v3",
        "signature_acceptance_stub_used": False, "public_verified_flag_accepted": False,
        "fresh_original_compilation_observed": False, "full_original_differential_passed": False,
        "old_observers_modified": False,
    }
    return result, binding


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--rustfmt", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    source, binding = compose(args.source_root, args.rustfmt)
    base = args.output_root / "hia/platform/pq_release_bundle_v1"
    encoded = json.dumps(binding, indent=2, sort_keys=True) + "\n"
    if args.check:
        if ((base / "reference.rs").read_text() != source
                or (base / "reference-source-binding.json").read_text() != encoded):
            raise ValueError("Original typed reference composition differs")
    else:
        base.mkdir(parents=True, exist_ok=True)
        (base / "reference.rs").write_text(source)
        (base / "reference-source-binding.json").write_text(encoded)
    print(json.dumps(binding))


if __name__ == "__main__":
    main()
