//! Stack metadata for the selected ordinary Worker's borrowed UTF-8 config core.

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct InvalidNumericConfig;

unsafe extern "C" {
    fn trnm_worker_adapter_retry_config_hia_v2(
        input: *const u8,
        input_len: usize,
        output: *mut u8,
        output_len: usize,
        metadata: *mut u8,
        metadata_len: usize,
    ) -> u32;
}

fn resolve(
    width: u8,
    cli: Option<u64>,
    env_raw: Option<&str>,
    default: u64,
    minimum: u64,
) -> Result<u64, InvalidNumericConfig> {
    let input = env_raw.unwrap_or_default().as_bytes();
    let mut metadata = [0xc7u8; 52];
    metadata[..36].fill(0);
    metadata[..8].copy_from_slice(b"WNC00002");
    metadata[8] = width;
    metadata[9] = u8::from(cli.is_some());
    metadata[10] = u8::from(env_raw.is_some());
    metadata[12..20].copy_from_slice(&cli.unwrap_or(0).to_le_bytes());
    metadata[20..28].copy_from_slice(&default.to_le_bytes());
    metadata[28..36].copy_from_slice(&minimum.to_le_bytes());
    let expected_metadata = metadata;
    let mut output = [0xa5u8; 25];
    // SAFETY: the source-bound static entry has the standard six-argument
    // borrowed-buffer ABI. The borrowed UTF-8 remains live, the two stack
    // buffers are disjoint, and the synchronous native call retains no pointer.
    // Only the first 36 metadata bytes are admitted; its extra tail is a guard.
    let status = unsafe {
        trnm_worker_adapter_retry_config_hia_v2(
            input.as_ptr(),
            input.len(),
            output.as_mut_ptr(),
            output.len(),
            metadata.as_mut_ptr(),
            36,
        )
    };
    if status != 0 || metadata != expected_metadata || output[8..] != [0xa5; 17] {
        return Err(InvalidNumericConfig);
    }
    let mut bytes = [0u8; 8];
    bytes.copy_from_slice(&output[..8]);
    Ok(u64::from_le_bytes(bytes))
}

pub fn resolve_u32(
    cli: Option<u32>,
    env_raw: Option<&str>,
    default: u32,
    minimum: u32,
) -> Result<u32, InvalidNumericConfig> {
    let value = resolve(
        32,
        cli.map(u64::from),
        env_raw,
        u64::from(default),
        u64::from(minimum),
    )?;
    u32::try_from(value).map_err(|_| InvalidNumericConfig)
}

pub fn resolve_u64(
    cli: Option<u64>,
    env_raw: Option<&str>,
    default: u64,
    minimum: u64,
) -> Result<u64, InvalidNumericConfig> {
    resolve(64, cli, env_raw, default, minimum)
}
