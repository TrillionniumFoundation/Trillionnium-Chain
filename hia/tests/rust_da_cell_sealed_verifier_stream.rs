// Test-only native post-seal verifier; no payload is handed to this carrier.
#[cfg(test)]
struct HiaPhysicalSealedVerify {
    child: std::process::Child,
    send: Option<std::io::PipeWriter>,
    recv: std::process::ChildStdout,
    blocks: u64,
    done: bool,
}

#[cfg(test)]
impl HiaPhysicalSealedVerify {
    fn start(file: &File, extent: u64, image: std::ffi::OsString) -> CellResultV1<Self> {
        use std::os::unix::fs::MetadataExt;
        use std::process::{Command, Stdio};
        let m = file.metadata()?;
        let cursor = rustix::fs::seek(file, rustix::fs::SeekFrom::Current(0)).map_err(io::Error::from)?;
        let mut frame = Vec::with_capacity(40);
        frame.extend_from_slice(b"CSF1\0\0\0\0");
        for v in [m.dev(), m.ino(), extent, cursor] {
            frame.extend_from_slice(&v.to_le_bytes());
        }
        let (read, send) = std::io::pipe()?;
        let mut cmd = Command::new(image);
        cmd.env_clear().stdin(Stdio::from(file.try_clone()?))
            .stdout(Stdio::piped()).stderr(Stdio::from(read));
        let mut child = cmd.spawn()?;
        drop(cmd);
        let recv = child.stdout.take().unwrap();
        let mut live = Self { child, send: Some(send), recv, blocks: 0, done: false };
        live.send.as_mut().unwrap().write_all(&frame)?;
        live.ack()?;
        Ok(live)
    }

    fn finish_child(&mut self, prefix: &[u8]) -> CellResultV1<Vec<u8>> {
        drop(self.send.take());
        let mut raw = prefix.to_vec();
        (&mut self.recv).take(97).read_to_end(&mut raw)?;
        let rc = self.child.wait()?;
        self.done = true;
        match rc.code() {
            Some(0) if raw.len() == 96 => Ok(raw),
            Some(70) if raw.is_empty() => Err(CellErrorV1::Invalid("sealed loader kernel seals/length")),
            Some(71) if raw.is_empty() => Err(io::Error::from(io::ErrorKind::UnexpectedEof).into()),
            Some(74) if raw.len() == 4 => Err(io::Error::from_raw_os_error(
                i32::from_le_bytes(raw.as_slice().try_into().unwrap())).into()),
            _ => Err(CellErrorV1::Invalid("test native physical sealed stream result")),
        }
    }

    fn ack(&mut self) -> CellResultV1<()> {
        let mut marker = [0];
        match self.recv.read(&mut marker)? {
            1 if marker[0] == 0 => Ok(()),
            1 => { self.finish_child(&marker)?; Err(CellErrorV1::Invalid("test native physical sealed stream unexpected finish")) },
            _ => { self.finish_child(&[])?; Err(CellErrorV1::Invalid("test native physical sealed stream missing acknowledgement")) },
        }
    }

    fn next(&mut self, at: u64, n: u64) -> CellResultV1<()> {
        self.send.as_mut().unwrap().write_all(&[1])?;
        self.ack()?;
        self.blocks += 1;
        println!("HIA_PHYSICAL_HELD_BLOCK {at} {n}");
        Ok(())
    }

    fn cancel(mut self) {
        // At either original checkpoint, EOF on the control pipe discards
        // unfinalized native state, closes its duplicate, and reaps it.
        drop(self.send.take());
        let mut residue = [0u8; 1];
        assert_eq!(self.recv.read(&mut residue).unwrap(), 0);
        assert_eq!(self.child.wait().unwrap().code(), Some(72));
        self.done = true;
        println!("HIA_PHYSICAL_HELD_REAP {}", self.blocks);
    }

    fn finish(mut self) -> CellResultV1<([u8;32],[u8;64])> {
        self.send.as_mut().unwrap().write_all(&[2])?;
        let raw = self.finish_child(&[])?;
        println!("HIA_PHYSICAL_HELD_FINAL {}", self.blocks);
        Ok((raw[..32].try_into().unwrap(), raw[32..].try_into().unwrap()))
    }
}

#[cfg(test)]
impl Drop for HiaPhysicalSealedVerify {
    fn drop(&mut self) {
        if !self.done {
            drop(self.send.take());
            let _ = self.child.kill();
            let _ = self.child.wait();
        }
    }
}

#[cfg(test)]
fn hia_physical_verify_sealed(
    file: &File, declared: &CellClosureFileV1, deadline: Instant,
    cancelled: &AtomicBool, image: std::ffi::OsString, cancel_after_first: bool,
) -> CellResultV1<[u8;64]> {
    let metadata = file.metadata()?;
    require(
        metadata.is_file()
            && metadata.len() == declared.payload_bytes
            && metadata.permissions().mode() & 0o7777 == 0o400
            && fcntl_get_seals(file)
                .map_err(io::Error::from)?
                .contains(required_seals()),
        "sealed loader kernel seals/length",
    )?;
    require((1..=196608).contains(&declared.payload_bytes), "test native physical sealed stream extent")?;
    let mut live = HiaPhysicalSealedVerify::start(file, declared.payload_bytes, image)?;
    let mut offset = 0u64;
    while offset < declared.payload_bytes {
        if let Err(error) = checkpoint(deadline, cancelled) {
            live.cancel();
            return Err(error);
        }
        let length = (declared.payload_bytes - offset).min(COPY_BYTES as u64);
        live.next(offset, length)?;
        offset += length;
        if cancel_after_first && offset == length {
            cancelled.store(true, std::sync::atomic::Ordering::Relaxed);
        }
        if let Err(error) = checkpoint(deadline, cancelled) {
            live.cancel();
            return Err(error);
        }
    }
    let (digest, observed) = live.finish()?;
    require(digest == declared.payload_sha256, "sealed loader complete payload digest")?;
    checkpoint(deadline, cancelled)?;
    Ok(observed)
}

#[test]
fn hia_original_physical_verification_keeps_held_member() {
    use std::os::unix::fs::MetadataExt;
    let image = std::env::var_os("TRNM_TEST_PHYSICAL_VERIFIER_IMAGE").unwrap();
    let (file, mut declared) = hia_sealed_stream_fixture();
    let witness = || {
        let m = file.metadata().unwrap();
        (m.dev(), m.ino(), m.mode(), m.len(), m.nlink(), fcntl_get_seals(&file).unwrap().bits(),
         rustix::fs::seek(&file, rustix::fs::SeekFrom::Current(0)).unwrap())
    };
    let before = witness();
    let deadline = || Instant::now() + std::time::Duration::from_secs(10);
    let cancel = AtomicBool::new(false);
    let original = verify_sealed_member(&file, &declared, deadline(), &cancel).unwrap();
    assert_eq!(hia_physical_verify_sealed(&file, &declared, deadline(), &cancel, image.clone(), false).unwrap(), original);
    assert_eq!(witness(), before);
    assert_eq!(file.read_at(&mut [0], declared.payload_bytes).unwrap(), 0);
    declared.payload_bytes += 1;
    for value in [
        verify_sealed_member(&file, &declared, deadline(), &cancel),
        hia_physical_verify_sealed(&file, &declared, deadline(), &cancel, image.clone(), false),
    ] {
        assert!(matches!(value, Err(CellErrorV1::Invalid("sealed loader kernel seals/length"))));
    }
    declared.payload_bytes -= 1;
    declared.payload_sha256[0] ^= 1;
    for value in [
        verify_sealed_member(&file, &declared, deadline(), &cancel),
        hia_physical_verify_sealed(&file, &declared, deadline(), &cancel, image.clone(), false),
    ] {
        assert!(matches!(value, Err(CellErrorV1::Invalid("sealed loader complete payload digest"))));
    }
    declared.payload_sha256[0] ^= 1;
    let cancelled = hia_physical_verify_sealed(&file, &declared, deadline(), &cancel, image, true);
    assert!(matches!(cancelled, Err(CellErrorV1::Invalid("resident operation cancelled"))));
    assert_eq!(witness(), before);
    println!("HIA_PHYSICAL_HELD_DESCRIPTOR {} {} {}", before.3, before.6, hex::encode(original));
}
