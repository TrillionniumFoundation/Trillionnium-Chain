// Test-only filesystem adapter appended to the unchanged retained bytes reader.
// There is no retained release-finality file CLI. This adapter declares the new
// local read/close contract independently, then calls the real public verifier.
use std::ffi::OsStr;
use std::io::{Read as _, Write as _};
use std::os::fd::IntoRawFd as _;
use std::os::unix::ffi::OsStrExt as _;
use std::os::unix::fs::{MetadataExt as _, OpenOptionsExt as _};

unsafe extern "C" {
    fn close(fd: i32) -> i32;
}

fn file_identity(m: &std::fs::Metadata) -> [u64; 14] {
    [
        m.dev(),
        m.ino(),
        m.nlink(),
        u64::from(m.mode()),
        u64::from(m.uid()),
        u64::from(m.gid()),
        m.rdev(),
        m.size(),
        m.blksize(),
        m.blocks(),
        m.mtime() as u64,
        m.mtime_nsec() as u64,
        m.ctime() as u64,
        m.ctime_nsec() as u64,
    ]
}

fn actual_file(path: &OsStr) -> std::result::Result<Vec<u8>, u64> {
    if path.as_bytes().is_empty() || path.as_bytes().len() > 4095 || path.as_bytes().contains(&0) {
        return Err(32);
    }
    let mut file = std::fs::OpenOptions::new()
        .read(true)
        .custom_flags(657408) // O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK, Linux x86-64.
        .open(path)
        .map_err(|_| 33_u64)?;
    let result = (|| {
        let initial = file.metadata().map_err(|_| 34_u64)?;
        if !initial.is_file() {
            return Err(35);
        }
        let size = usize::try_from(initial.len()).map_err(|_| 36_u64)?;
        if size == 0 || size > INPUT_LIMIT {
            return Err(36);
        }
        let mut raw = Vec::with_capacity(size);
        let mut buffer = [0; 65536];
        let mut interrupts = 0;
        while raw.len() < size {
            let count = (size - raw.len()).min(buffer.len());
            match file.read(&mut buffer[..count]) {
                Ok(0) => return Err(37),
                Ok(n) => {
                    raw.extend_from_slice(&buffer[..n]);
                    interrupts = 0;
                }
                Err(error) if error.kind() == std::io::ErrorKind::Interrupted && interrupts < 8 => {
                    interrupts += 1;
                }
                Err(_) => return Err(37),
            }
        }
        interrupts = 0;
        loop {
            match file.read(&mut buffer[..1]) {
                Ok(0) => break,
                Ok(_) => return Err(40),
                Err(error) if error.kind() == std::io::ErrorKind::Interrupted && interrupts < 8 => {
                    interrupts += 1;
                }
                Err(_) => return Err(37),
            }
        }
        let after = file.metadata().map_err(|_| 34_u64)?;
        if file_identity(&initial) != file_identity(&after) {
            return Err(40);
        }
        Ok(raw)
    })();
    // Explicit close is part of this new adapter's contract. The retained
    // bytes-only API has no close operation and grants no such I/O guarantee.
    let closed = unsafe { close(file.into_raw_fd()) };
    if result.is_ok() && closed != 0 {
        Err(38)
    } else {
        result
    }
}

fn actual_files(paths: &[std::ffi::OsString]) -> std::result::Result<Vec<u8>, u64> {
    if paths.len() != 3
        || paths.iter().any(|path| {
            path.as_bytes().is_empty()
                || path.as_bytes().len() > 4095
                || path.as_bytes().contains(&0)
        })
    {
        return Err(32);
    }
    let committee = actual_file(&paths[0])?;
    let context = actual_file(&paths[1])?;
    let bundle = actual_file(&paths[2])?;
    let value = verify_certificate(&bundle, &committee, &context).map_err(|error| match error {
        VerificationError::Integer => 16_u64,
        VerificationError::Committee => 17,
        VerificationError::Context => 18,
        VerificationError::Statement => 19,
        VerificationError::Certificate => 20,
        VerificationError::Vote => 21,
        VerificationError::Signature => 22,
        VerificationError::Size => 23,
        VerificationError::Canonical => 24,
        VerificationError::Shape => 25,
        VerificationError::Digest => 26,
    })?;
    assert!(value.finality_certificate_valid());
    assert!(!value.model_quality_accepted() && !value.long_term_availability_accepted());
    assert!(!value.hepta_final_use() && !value.production_activation());
    let mut result = value.context().committee.to_vec();
    result.extend(value.statement().context);
    result.extend(value.value());
    result.extend(value.commit_view().to_le_bytes());
    let (a, c) = value.signer_counts();
    result.extend((a as u64).to_le_bytes());
    result.extend((c as u64).to_le_bytes());
    Ok(result)
}

fn main() -> std::io::Result<()> {
    let arguments: Vec<_> = std::env::args_os().skip(1).collect();
    let result = actual_files(&arguments);
    let status = result.as_ref().map_or_else(|code| *code, |_| 0_u64);
    let mut record = status.to_le_bytes().to_vec();
    if let Ok(value) = result {
        record.extend(value);
    }
    std::io::stdout().write_all(&record)?;
    std::process::exit(i32::from(status != 0));
}
