// Installed only into the separate #421 candidate tree by prepare_node.py.
#[cfg(all(feature = "auth-delta-candidate", target_os = "linux", target_arch = "x86_64"))]
mod auth_delta_candidate {
    use super::*;
    use trnm_sqlite_io_boundary::{PrivateAuthDeltaFrontierFixture, PrivateAuthDtr2Fixture};

    const FRAME: usize = 20 + 160 + 2 * 4096;
    type Field<'a> = Option<&'a [u8]>;

    fn typed_frame(fields: [Field<'_>; 3], raw: &mut [u8; FRAME]) -> usize {
        raw[..8].copy_from_slice(b"ABR1\x01\0\0\0");
        let mut to = 20;
        for (index, field) in fields.into_iter().enumerate() {
            let start = 8 + 4 * index;
            let len = field.map_or(u32::MAX, |v| v.len() as u32);
            raw[start..start + 4].copy_from_slice(&len.to_le_bytes());
            if let Some(value) = field {
                raw[to..to + value.len()].copy_from_slice(value);
                to += value.len();
            }
        }
        to
    }

    fn local_failure() -> Error {
        Error::from("NATIVE_AUTH_DELTA_CANDIDATE_INTEGRITY").local_integrity()
    }

    pub(super) fn root(rows: &[Delta], progress: &mut dyn FnMut() -> Result<()>) -> Result<Hash> {
        // Preserve first cancellation before reading any row or opening artifacts.
        progress()?;
        // Width/count selection is not a refusal. Only the old route applies
        // beyond this probe's bounds, with unchanged progress and errors.
        if rows.len() > 131072 || rows.iter().any(|(key, before, after)| {
            key.len() > 160 || before.as_ref().is_some_and(|v| v.len() > 4096)
                || after.as_ref().is_some_and(|v| v.len() > 4096)
        }) {
            // The original helper performs that same initial pulse internally.
            // We already performed it above, so forward only subsequent pulses.
            let mut first = true;
            return delta_root_with_progress(rows, &mut || {
                if std::mem::take(&mut first) {
                    Ok(())
                } else {
                    progress()
                }
            });
        }
        let adf = PrivateAuthDeltaFrontierFixture::from_verified_image(
            include_bytes!("candidate-adf.hepta"), include_bytes!("candidate-adf.so"),
        ).map_err(|_| local_failure())?;
        let dtr = PrivateAuthDtr2Fixture::from_verified_image(
            include_bytes!("candidate-dtr2.hepta"), include_bytes!("candidate-dtr2.so"),
        ).map_err(|_| local_failure())?;
        let mut output = adf.begin().map_err(|_| local_failure())?;
        let mut raw = [0; FRAME];
        for (index, (key, before, after)) in rows.iter().enumerate() {
            let end = typed_frame([Some(key.as_bytes()), before.as_deref(), after.as_deref()], &mut raw);
            let bytes = dtr.canonical_tuple(&raw[..end]).map_err(|_| local_failure())?;
            output.append_original_tuple(&bytes).map_err(|_| local_failure())?;
            if (index + 1).is_multiple_of(256) {
                progress()?;
            }
        }
        let root = output.finish().map_err(|_| local_failure())?;
        progress()?;
        Ok(root)
    }
}

#[cfg(all(feature = "auth-delta-candidate", not(all(target_os = "linux", target_arch = "x86_64"))))]
compile_error!("the isolated Auth candidate only supports the pinned Linux x86-64 ABI");
