//! Ordinary full-count fixtures linked to the complete unchanged Rust crate.
//! The signature callback always refuses; the output is an unsigned observation.
#![forbid(unsafe_code)]

use std::cell::Cell;
use std::io::{self, Read, Write};
use trnm_release_bundle::{
    verify_release_bundle_v0, ArtifactEntryV0, BuildInputV0, BuilderProvenanceV0, Digest32V0,
    ExactSourceV0, ReleaseBundleHostErrorV0, ReleaseBundleV0, ReleaseSignatureVerifierV0,
    SbomPackageV0,
};

const SIGNATURE_STOP: &str = "full-count reference reached original signature boundary";

#[derive(Default)]
struct StopAtSignature(Cell<u64>);

impl ReleaseSignatureVerifierV0 for StopAtSignature {
    type Error = io::Error;

    fn verify_release_signature(&self, _: &ReleaseBundleV0) -> Result<(), Self::Error> {
        self.0.set(self.0.get() + 1);
        Err(io::Error::other(SIGNATURE_STOP))
    }
}

fn invalid(message: &str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn span(raw: &[u8], start: usize, length: usize) -> io::Result<&[u8]> {
    let end = start
        .checked_add(length)
        .ok_or_else(|| invalid("fixture span overflows"))?;
    raw.get(start..end)
        .ok_or_else(|| invalid("fixture span exceeds its owner"))
}

fn u16_at(raw: &[u8], at: usize) -> io::Result<usize> {
    let bytes = span(raw, at, 2)?
        .try_into()
        .map_err(|_| invalid("fixture u16 width differs"))?;
    Ok(usize::from(u16::from_le_bytes(bytes)))
}

fn u64_at(raw: &[u8], at: usize) -> io::Result<u64> {
    let bytes = span(raw, at, 8)?
        .try_into()
        .map_err(|_| invalid("fixture u64 width differs"))?;
    Ok(u64::from_le_bytes(bytes))
}

fn count(raw: &[u8], at: usize) -> io::Result<usize> {
    usize::try_from(u64_at(raw, at)?).map_err(|_| invalid("fixture count exceeds address width"))
}

fn end(start: usize, width: usize, rows: usize) -> io::Result<usize> {
    rows.checked_mul(width)
        .and_then(|bytes| start.checked_add(bytes))
        .ok_or_else(|| invalid("fixture roster extent overflows"))
}

fn field(raw: &[u8], length_at: usize, data_at: usize, capacity: usize) -> io::Result<Vec<u8>> {
    let length = u16_at(raw, length_at)?;
    if length > capacity {
        return Err(invalid("fixture text exceeds its physical slot"));
    }
    Ok(span(raw, data_at, length)?.to_vec())
}

fn digest(raw: &[u8], at: usize) -> io::Result<Digest32V0> {
    Ok(Digest32V0(span(raw, at, 32)?.try_into().map_err(
        |_| invalid("fixture digest width differs"),
    )?))
}

fn boolean(raw: &[u8], at: usize) -> io::Result<bool> {
    match span(raw, at, 1)?[0] {
        0 => Ok(false),
        1 => Ok(true),
        _ => Err(invalid("fixture Boolean is not typed")),
    }
}

type Required = Vec<(Vec<u8>, Vec<u8>)>;

fn decode(raw: &[u8]) -> io::Result<(ReleaseBundleV0, Required)> {
    if span(raw, 1067, 8)? != b"RBFULL01" {
        return Err(invalid("full-count fixture namespace differs"));
    }
    let art_count = count(raw, 1075)?;
    let pkg_count = count(raw, 1083)?;
    let key_count = count(raw, 1091)?;
    let input_count = count(raw, 1099)?;
    let art_begin = 1107;
    let pkg_begin = end(art_begin, 877, art_count)?;
    let key_begin = end(pkg_begin, 1351, pkg_count)?;
    let fixed = end(key_begin, 772, key_count)?;
    let input_begin = end(fixed, 320, 1)?;
    let full_end = end(input_begin, 578, input_count)?;
    if full_end != raw.len() {
        return Err(invalid("full-count fixture extent differs"));
    }
    let exact_source = ExactSourceV0 {
        repository_digest: digest(raw, 106)?,
        commit_digest: digest(raw, 138)?,
        tree_digest: digest(raw, 170)?,
        cargo_lock_digest: digest(raw, 202)?,
        toolchain_digest: digest(raw, 234)?,
        production_closure_digest: digest(raw, 266)?,
        dirty: boolean(raw, 298)?,
    };
    let artifacts = raw[art_begin..pkg_begin]
        .chunks_exact(877)
        .map(|row| {
            Ok(ArtifactEntryV0 {
                logical_name: field(row, 0, 109, 512)?,
                media_type: field(row, 2, 621, 256)?,
                size_bytes: u64_at(row, 4)?,
                content_digest: digest(row, 13)?,
                executable: boolean(row, 12)?,
                platform_digest: digest(row, 45)?,
                source_path_digest: digest(row, 77)?,
            })
        })
        .collect::<io::Result<Vec<_>>>()?;
    let sbom_packages = raw[pkg_begin..key_begin]
        .chunks_exact(1351)
        .map(|row| {
            Ok(SbomPackageV0 {
                package_name: field(row, 0, 71, 512)?,
                package_version: field(row, 2, 583, 256)?,
                source_digest: digest(row, 7)?,
                package_checksum: digest(row, 39)?,
                license_expression: field(row, 4, 839, 512)?,
                direct_production_dependency: boolean(row, 6)?,
            })
        })
        .collect::<io::Result<Vec<_>>>()?;
    let required = raw[key_begin..fixed]
        .chunks_exact(772)
        .map(|row| Ok((field(row, 0, 4, 512)?, field(row, 2, 516, 256)?)))
        .collect::<io::Result<Vec<_>>>()?;
    let build_inputs = raw[input_begin..full_end]
        .chunks_exact(578)
        .map(|row| {
            Ok(BuildInputV0 {
                logical_name: field(row, 0, 66, 512)?,
                source_digest: digest(row, 2)?,
                content_digest: digest(row, 34)?,
            })
        })
        .collect::<io::Result<Vec<_>>>()?;
    let provenance = BuilderProvenanceV0 {
        builder_identity_digest: digest(raw, fixed)?,
        workflow_digest: digest(raw, fixed + 32)?,
        run_identity_digest: digest(raw, fixed + 64)?,
        isolated_environment_digest: digest(raw, fixed + 96)?,
        exact_source_digest: digest(raw, fixed + 128)?,
        artifact_set_digest: digest(raw, fixed + 160)?,
        sbom_digest: digest(raw, fixed + 192)?,
        provenance_digest: digest(raw, fixed + 224)?,
        build_inputs,
    };
    let previous = digest(raw, fixed + 256)?;
    Ok((
        ReleaseBundleV0 {
            bundle_name: field(raw, 0, 299, 512)?,
            release_version: field(raw, 2, 811, 256)?,
            protocol_digest: digest(raw, 10)?,
            exact_source,
            artifacts,
            sbom_packages,
            provenance,
            previous_bundle_digest: (previous != Digest32V0([0; 32])).then_some(previous),
            signer_identity_digest: digest(raw, 42)?,
            signature_digest: digest(raw, 74)?,
            bundle_digest: digest(raw, fixed + 288)?,
        },
        required,
    ))
}

fn main() -> io::Result<()> {
    let mut raw = Vec::new();
    io::stdin().read_to_end(&mut raw)?;
    let (release, required) = decode(&raw)?;
    let boundary = StopAtSignature::default();
    match verify_release_bundle_v0(&boundary, &release, &required) {
        Err(ReleaseBundleHostErrorV0::Signature(error))
            if error.to_string() == SIGNATURE_STOP && boundary.0.get() == 1 => {}
        other => {
            return Err(io::Error::other(format!(
                "normal fixture did not reach the original signature boundary once: {other:?}"
            )));
        }
    }
    let mut out = io::stdout().lock();
    out.write_all(&release.canonical_digest().0)?;
    out.write_all(&release.exact_source.canonical_digest().0)?;
    out.write_all(&release.artifact_set_digest().0)?;
    out.write_all(&release.sbom_digest().0)?;
    out.write_all(&release.provenance.canonical_digest().0)?;
    let artifacts = u32::try_from(release.artifacts.len()).map_err(|_| invalid("artifact count"))?;
    let packages = u32::try_from(release.sbom_packages.len()).map_err(|_| invalid("package count"))?;
    out.write_all(&artifacts.to_le_bytes())?;
    out.write_all(&packages.to_le_bytes())
}
