//! Explicit external pin import/export; never automatic local recovery.
use super::*;

pub fn read_cell_adoption_journal_checkpoint_v1(
    path: impl AsRef<Path>,
) -> Result<CellAdoptionJournalCheckpointV1, ExternalCheckpointAuthorityErrorV2> {
    let file = OpenOptions::new()
        .read(true)
        .custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW | libc::O_NONBLOCK)
        .open(path)
        .map_err(|source| ExternalCheckpointAuthorityErrorV2::Io {
            stage: "open adoption journal pin",
            source,
        })?;
    let metadata = file
        .metadata()
        .map_err(|source| ExternalCheckpointAuthorityErrorV2::Io {
            stage: "stat adoption journal pin",
            source,
        })?;
    if !metadata.is_file() || metadata.len() != CELL_ADOPTION_JOURNAL_CHECKPOINT_BYTES_V1 as u64 {
        return Err(ExternalCheckpointAuthorityErrorV2::InvalidConfig(
            "adoption journal pin file shape",
        ));
    }
    let mut bytes = Vec::with_capacity(CELL_ADOPTION_JOURNAL_CHECKPOINT_BYTES_V1 + 1);
    file.take((CELL_ADOPTION_JOURNAL_CHECKPOINT_BYTES_V1 + 1) as u64)
        .read_to_end(&mut bytes)
        .map_err(|source| ExternalCheckpointAuthorityErrorV2::Io {
            stage: "read adoption journal pin",
            source,
        })?;
    CellAdoptionJournalCheckpointV1::decode_canonical_exact(&bytes)
}

/// Create-only export. The successful write does not attest independent custody.
pub fn write_new_cell_adoption_journal_checkpoint_v1(
    path: impl AsRef<Path>,
    pin: CellAdoptionJournalCheckpointV1,
) -> Result<(), ExternalCheckpointAuthorityErrorV2> {
    let path = path.as_ref();
    if !path.is_absolute() || path.file_name().is_none() {
        return Err(ExternalCheckpointAuthorityErrorV2::InvalidConfig(
            "adoption journal pin export path",
        ));
    }
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .custom_flags(libc::O_CLOEXEC | libc::O_NOFOLLOW)
        .open(path)
        .map_err(|source| ExternalCheckpointAuthorityErrorV2::Io {
            stage: "create adoption journal pin export",
            source,
        })?;
    file.write_all(&pin.encode_canonical())
        .and_then(|()| file.sync_all())
        .map_err(|source| ExternalCheckpointAuthorityErrorV2::Io {
            stage: "persist adoption journal pin export",
            source,
        })?;
    File::open(path.parent().expect("absolute export has a parent"))
        .and_then(|p| p.sync_all())
        .map_err(|source| ExternalCheckpointAuthorityErrorV2::Io {
            stage: "sync adoption journal pin export directory",
            source,
        })
}
