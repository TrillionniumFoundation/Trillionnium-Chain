//! Fresh normal proof and independent verification of the original W1 v2 relation.
//! This isolated research tool never authorizes chain admission or production use.
#[path = "../../w1_v2_verifier/src/image.rs"]
mod image;
mod profile;
#[path = "../../w1_hardened_verifier/src/wire.rs"]
mod wire;

use anyhow::{ensure, Context, Result};
use risc0_zkvm::{ApiClient, Asset, ExecutorEnv, ProverOpts, Receipt};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    fs::{self, File, OpenOptions},
    io::{Read, Write},
    path::Path,
    process::Command,
    time::Instant,
};
use trnm_w1_zk_relation::v2::{self, ArtifactCommitments};

const INPUT_SHA256: &str = "67b74fa2f417c0240d974e5ecea410d2b68d97d6dde667603aeb4d7ce59036cb";
const GUEST_SHA256: &str = "25718312ec3c6f5219d832e3516adfb5f82983156f669c5e7daa15bd22d1798f";
const HEADER_SHA256: &str = "7b96038f228a1eedccf7b29ffc54802aba691be7259e33937846c6bf6126d78f";
const ARTIFACTS_SHA256: &str = "802adcdd951cfb4cd7271df22c3bca6af66fee9f40454c74f8b5ff2c98a1b683";
const JOURNAL_SHA256: &str = "56a5fcd0a18fc4db36aa37583dc8f7f75fe8f811482eec36d9b7121bae6f07ee";
const MAX_BINARY: u64 = 1024 * 1024 * 1024;

fn sha(bytes: &[u8]) -> String {
    hex::encode(Sha256::digest(bytes))
}

fn bounded(path: &Path, limit: u64) -> Result<Vec<u8>> {
    let metadata = fs::symlink_metadata(path)?;
    ensure!(
        metadata.file_type().is_file() && metadata.len() <= limit,
        "regular bounded input required"
    );
    let mut bytes = Vec::new();
    File::open(path)?.take(limit + 1).read_to_end(&mut bytes)?;
    ensure!(bytes.len() as u64 <= limit, "input exceeded byte bound");
    Ok(bytes)
}

fn pinned(path: &Path, size: usize, digest: &str) -> Result<Vec<u8>> {
    let bytes = bounded(path, size as u64)?;
    ensure!(
        bytes.len() == size && sha(&bytes) == digest,
        "original migration input identity differs"
    );
    Ok(bytes)
}

fn write_new(path: &Path, bytes: &[u8]) -> Result<()> {
    let mut file = OpenOptions::new().write(true).create_new(true).open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    File::open(path.parent().context("artifact parent")?)?.sync_all()?;
    Ok(())
}

fn emit(mut value: Value) {
    value["profile_id"] = json!(profile::PROFILE_ID);
    value["migration_approved"] = json!(false);
    value["current_proof_use_eligible"] = json!(false);
    value["consensus_admission"] = json!(false);
    value["post_quantum_soundness_qualified"] = json!(false);
    value["production_qualified"] = json!(false);
    println!("{value}");
}

fn expected(header: &Path, artifact_path: &Path) -> Result<(Vec<u8>, ArtifactCommitments)> {
    let header = pinned(header, v2::HEADER_BYTES, HEADER_SHA256)?;
    let bytes = pinned(artifact_path, 64, ARTIFACTS_SHA256)?;
    Ok((
        header,
        ArtifactCommitments {
            model: bytes[..32].try_into()?,
            input: bytes[32..].try_into()?,
        },
    ))
}

fn public(header: &[u8], expected: &ArtifactCommitments, journal: &[u8]) -> Result<[u8; 32]> {
    ensure!(
        sha(journal) == JOURNAL_SHA256,
        "original complete journal differs"
    );
    v2::check_public_journal(header, expected, journal)
        .map_err(|error| anyhow::anyhow!("{error:?}"))
}

fn native(input_path: &Path, header_path: &Path, artifact_path: &Path) -> Result<Vec<u8>> {
    let input = pinned(input_path, v2::INPUT_BYTES, INPUT_SHA256)?;
    let (header, expected) = expected(header_path, artifact_path)?;
    ensure!(
        input[..v2::HEADER_BYTES] == header,
        "independent header differs from complete input"
    );
    let journal =
        v2::check_complete_relation(&input).map_err(|error| anyhow::anyhow!("{error:?}"))?;
    public(&header, &expected, &journal)?;
    Ok(journal)
}

fn verify_file(receipt_path: &Path, header_path: &Path, artifact_path: &Path) -> Result<Value> {
    let bytes = bounded(receipt_path, wire::MAX_RECEIPT)?;
    let (header, expected) = expected(header_path, artifact_path)?;
    let started = Instant::now();
    let receipt: Receipt = wire::decode(&bytes)?;
    let work_id = public(&header, &expected, &receipt.journal.bytes)?;
    profile::verify(&receipt)?;
    Ok(
        json!({"schema":"TRNM-W1-CURRENT-V3-FULL-VERIFY1", "sdk":profile::SDK_VERSION,
        "decode_public_and_crypto_verify_ns":started.elapsed().as_nanos(),
        "work_id":hex::encode(work_id), "receipt_bytes":bytes.len(), "receipt_sha256":sha(&bytes),
        "journal_sha256":sha(&receipt.journal.bytes), "image_id":image::IMAGE_ID,
        "control_root":profile::CONTROL_ROOT, "control_id":profile::CONTROL_ID,
        "verifier_parameters":profile::PARAMETERS, "normal_complete_proof_verified":true}),
    )
}

fn prove(args: &[String]) -> Result<()> {
    ensure!(
        args.len() == 7,
        "--prove R0VM R0VM_SHA256 INPUT GUEST HEADER EXPECTED_ARTIFACTS NEW_OUTPUT_DIRECTORY"
    );
    let backend = Path::new(&args[0]);
    ensure!(
        args[1].len() == 64 && args[1].bytes().all(|b| b.is_ascii_hexdigit()),
        "explicit backend SHA-256 required"
    );
    let backend_digest = sha(&bounded(backend, MAX_BINARY)?);
    ensure!(
        backend_digest == args[1],
        "backend bytes differ from supplied observation pin"
    );
    let version = Command::new(backend).arg("--version").output()?;
    ensure!(version.status.success(), "backend version query failed");
    let version_text = String::from_utf8(version.stdout)?;
    ensure!(
        version_text.split_whitespace().last() == Some(profile::SDK_VERSION),
        "backend is not the selected release"
    );
    profile::context()?;
    let input_path = Path::new(&args[2]);
    let guest_path = Path::new(&args[3]);
    let header_path = Path::new(&args[4]);
    let artifact_path = Path::new(&args[5]);
    let journal = native(input_path, header_path, artifact_path)?;
    let input = pinned(input_path, v2::INPUT_BYTES, INPUT_SHA256)?;
    let guest = pinned(guest_path, 375_928, GUEST_SHA256)?;
    ensure!(
        risc0_binfmt::compute_image_id(&guest)? == risc0_zkvm::Digest::from(image::IMAGE_ID),
        "SDK image ID differs from original retained guest"
    );
    let out = Path::new(&args[6]);
    fs::create_dir(out).context("output must be new; preserve previous observations")?;
    let invocation = json!({"schema":"TRNM-W1-CURRENT-V3-PROVE-INVOCATION1", "profile_id":profile::PROFILE_ID,
        "sdk":profile::SDK_VERSION, "backend_version":version_text.trim(), "backend_sha256":backend_digest,
        "guest_sha256":GUEST_SHA256, "guest_build_mode":"retained-original-v2-binary", "guest_compilation_performed":false,
        "image_id":image::IMAGE_ID, "input_sha256":INPUT_SHA256, "header_sha256":HEADER_SHA256,
        "expected_artifacts_sha256":ARTIFACTS_SHA256, "journal_sha256":JOURNAL_SHA256,
        "segment_limit_po2":18, "session_limit_cycles":1u64<<30,
        "control_root":profile::CONTROL_ROOT, "verifier_parameters":profile::PARAMETERS,
        "complete_proof_verified":false, "migration_approved":false, "consensus_admission":false});
    write_new(
        &out.join("invocation.json"),
        &serde_json::to_vec_pretty(&invocation)?,
    )?;
    write_new(&out.join("expected-journal.bin"), &journal)?;
    emit(json!({"schema":"TRNM-W1-CURRENT-V3-STAGE1", "stage":"NORMAL_COMPLETE_PROVE_STARTED"}));
    let started = Instant::now();
    let env = ExecutorEnv::builder()
        .segment_limit_po2(18)
        .session_limit(Some(1 << 30))
        .write_slice(&input)
        .build()?;
    let client = ApiClient::new_sub_process(backend)?;
    let proof = client.prove(&env, &ProverOpts::succinct(), Asset::Inline(guest.into()))?;
    let prove_ns = started.elapsed().as_nanos();
    ensure!(
        proof.receipt.journal.bytes == journal,
        "proven journal differs from original complete native relation"
    );
    profile::verify(&proof.receipt)?;
    let receipt_bytes = bincode::serialize(&proof.receipt)?;
    ensure!(
        receipt_bytes.len() as u64 <= wire::MAX_RECEIPT,
        "new receipt exceeds original bound"
    );
    write_new(&out.join("succinct.bin"), &receipt_bytes)?;
    let independent_readback = verify_file(&out.join("succinct.bin"), header_path, artifact_path)?;
    let result = json!({"schema":"TRNM-W1-CURRENT-V3-PROVE-RESULT1", "profile_id":profile::PROFILE_ID,
        "prove_ns":prove_ns, "receipt_sha256":sha(&receipt_bytes), "receipt_bytes":receipt_bytes.len(),
        "normal_complete_proof_verified":true, "independent_process_verification_performed":false,
        "same_process_durable_readback":independent_readback, "migration_approved":false,
        "current_proof_use_eligible":false, "post_quantum_soundness_qualified":false,
        "consensus_admission":false, "production_qualified":false});
    write_new(
        &out.join("result.json"),
        &serde_json::to_vec_pretty(&result)?,
    )?;
    emit(result);
    Ok(())
}

fn run() -> Result<()> {
    for name in [
        "RISC0_DEV_MODE",
        "RISC0_PROVER",
        "RISC0_EXECUTOR",
        "RISC0_SERVER_PATH",
        "BONSAI_API_URL",
        "BONSAI_API_KEY",
    ] {
        ensure!(
            std::env::var_os(name).is_none(),
            "unexpected proof environment: {name}"
        );
    }
    let args: Vec<String> = std::env::args().skip(1).collect();
    match args.first().map(String::as_str) {
        Some("--profile") if args.len() == 1 => {
            profile::context()?;
            emit(json!({"schema":"TRNM-W1-CURRENT-V3-COMPILED-PROFILE1", "sdk":profile::SDK_VERSION,
                "control_root":profile::CONTROL_ROOT, "control_id":profile::CONTROL_ID,
                "verifier_parameters":profile::PARAMETERS, "image_id":image::IMAGE_ID,
                "hash_suite":profile::HASH_SUITE, "proof_backend_executed":false}));
        }
        Some("--native-once") if args.len() == 4 => {
            let started = Instant::now();
            let journal = native(Path::new(&args[1]), Path::new(&args[2]), Path::new(&args[3]))?;
            emit(json!({"schema":"TRNM-W1-CURRENT-V3-NATIVE1", "complete_native_relation_ns":started.elapsed().as_nanos(),
                "journal_sha256":sha(&journal), "proof_backend_executed":false}));
        }
        Some("--verify") if args.len() == 4 => emit(verify_file(Path::new(&args[1]), Path::new(&args[2]), Path::new(&args[3]))?),
        Some("--prove") => prove(&args[1..])?,
        _ => anyhow::bail!("expected --profile, --native-once INPUT HEADER EXPECTED_ARTIFACTS, --verify RECEIPT HEADER EXPECTED_ARTIFACTS, or --prove R0VM R0VM_SHA256 INPUT GUEST HEADER EXPECTED_ARTIFACTS NEW_OUTPUT_DIRECTORY"),
    }
    Ok(())
}

fn main() -> Result<()> {
    run()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn originals() -> std::path::PathBuf {
        Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../evidence/pon-w1-full-v2-20261105")
    }

    #[test]
    fn original_complete_relation_keeps_its_independent_artifacts() {
        let root = originals();
        let journal = native(
            &root.join("input.bin"),
            &root.join("header.bin"),
            &root.join("expected-artifacts.bin"),
        )
        .unwrap();
        assert_eq!(sha(&journal), JOURNAL_SHA256);
    }

    #[test]
    fn retained_guest_keeps_the_original_sdk_image() {
        let guest = pinned(&originals().join("guest.bin"), 375_928, GUEST_SHA256).unwrap();
        assert_eq!(
            risc0_binfmt::compute_image_id(&guest).unwrap(),
            risc0_zkvm::Digest::from(image::IMAGE_ID)
        );
    }

    #[test]
    fn historical_profile_does_not_become_current_by_replay() {
        let bytes = pinned(
            &originals().join("succinct.bin"),
            257_014,
            "6c72828c9d05a62175e08fa3e7e1d0d5e85e785ad96b5beb5ec7a2e2490c26ee",
        )
        .unwrap();
        let receipt = wire::decode(&bytes).unwrap();
        assert!(profile::verify(&receipt).is_err());
    }
}
