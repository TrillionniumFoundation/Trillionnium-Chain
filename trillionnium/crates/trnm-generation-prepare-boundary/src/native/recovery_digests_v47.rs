//! Fixed-buffer transport for the two pure V47 recovery digest entries.
//! HIA owns the hash domains, SHA-512 calculation and sequence overflow decision.
use super::checkpoint_v45::CheckpointValue;
use super::{compiler_fence, need, ErrorAbiFault, Ordering, Step};

const WORK_BYTES: usize = 133_120;

extern "C" {
    fn trnm_g47_recovery_context(
        input: *const u8,
        input_bytes: u64,
        output: *mut u8,
        output_bytes: u64,
        work: *mut u8,
        work_bytes: u64,
    ) -> u64;
    fn trnm_g47_recovery_checkpoint(
        input: *const u8,
        input_bytes: u64,
        output: *mut u8,
        output_bytes: u64,
        work: *mut u8,
        work_bytes: u64,
    ) -> u64;
}

#[derive(Debug)]
pub enum RecoveryDigestFailure {
    SequenceOverflow,
    Abi(ErrorAbiFault),
}

impl From<ErrorAbiFault> for RecoveryDigestFailure {
    fn from(value: ErrorAbiFault) -> Self {
        Self::Abi(value)
    }
}

/// Owned work storage prepared before an operation can commit durable state.
/// Reusing it for context and checkpoint hashing performs no new allocation.
pub struct RecoveryDigestScratch(Vec<u8>);

impl RecoveryDigestScratch {
    pub fn try_new() -> Result<Self, ErrorAbiFault> {
        #[cfg(test)]
        if tests::REFUSE_NEW_SCRATCH.with(std::cell::Cell::get) {
            return Err(ErrorAbiFault("V47 private digest work allocation failed"));
        }
        let mut bytes = Vec::new();
        bytes
            .try_reserve_exact(WORK_BYTES)
            .map_err(|_| ErrorAbiFault("V47 private digest work allocation failed"))?;
        bytes.resize(WORK_BYTES, 0);
        Ok(Self(bytes))
    }
}

impl Drop for RecoveryDigestScratch {
    fn drop(&mut self) {
        for byte in &mut self.0 {
            // SAFETY: each byte belongs to this exclusively owned live work
            // allocation. Volatile writes retain the final clearing operation.
            unsafe { std::ptr::write_volatile(byte, 0) };
        }
        compiler_fence(Ordering::SeqCst);
    }
}

fn invoke_digest<const OUTPUT: usize>(
    step: Step,
    input: &[u8],
    work: &mut RecoveryDigestScratch,
) -> Result<(u32, [u8; OUTPUT]), ErrorAbiFault> {
    let mut output = [0u8; OUTPUT];
    // SAFETY: the three disjoint initialized spans remain live for the entire
    // synchronous invocation. The fixed statically linked entry was emitted by
    // the pinned Core verifier for this exact three-span Linux x86_64 ABI.
    let code = unsafe {
        step(
            input.as_ptr(),
            input.len() as u64,
            output.as_mut_ptr(),
            output.len() as u64,
            work.0.as_mut_ptr(),
            work.0.len() as u64,
        )
    };
    need(
        code >> 32 == 0,
        "V47 foreign-buffer wrapper rejected its borrowed spans",
    )?;
    Ok((code as u32, output))
}

/// Hash the complete canonical configuration and durable journal identity.
pub fn execute_recovery_context(
    configuration: &[u8; 100],
    journal: &[u8; 32],
) -> Result<[u8; 64], ErrorAbiFault> {
    let mut work = RecoveryDigestScratch::try_new()?;
    execute_recovery_context_with_scratch(configuration, journal, &mut work)
}

/// Hash a context using storage already held by the caller.
pub fn execute_recovery_context_with_scratch(
    configuration: &[u8; 100],
    journal: &[u8; 32],
    work: &mut RecoveryDigestScratch,
) -> Result<[u8; 64], ErrorAbiFault> {
    let mut input = [0u8; 132];
    input[..100].copy_from_slice(configuration);
    input[100..].copy_from_slice(journal);
    let (code, output) = invoke_digest(trnm_g47_recovery_context, &input, work)?;
    need(
        code == 0,
        "V47 context entry refused its fixed typed buffers",
    )?;
    Ok(output)
}

/// Hash one typed recovery head. Sequence addition and overflow are HIA-owned.
pub fn execute_recovery_checkpoint_parts(
    context: &[u8; 64],
    events: u64,
    event_root: &[u8; 32],
) -> Result<CheckpointValue, RecoveryDigestFailure> {
    let mut work = RecoveryDigestScratch::try_new()?;
    execute_recovery_checkpoint_parts_with_scratch(context, events, event_root, &mut work)
}

/// Complete a recovery head without allocating work after the real COMMIT.
pub fn execute_recovery_checkpoint_parts_with_scratch(
    context: &[u8; 64],
    events: u64,
    event_root: &[u8; 32],
    work: &mut RecoveryDigestScratch,
) -> Result<CheckpointValue, RecoveryDigestFailure> {
    let mut input = [0u8; 104];
    input[..64].copy_from_slice(context);
    input[64..72].copy_from_slice(&events.to_be_bytes());
    input[72..].copy_from_slice(event_root);
    let (code, output) = invoke_digest::<72>(trnm_g47_recovery_checkpoint, &input, work)?;
    if code == 1 {
        return Err(RecoveryDigestFailure::SequenceOverflow);
    }
    need(
        code == 0,
        "V47 checkpoint entry refused its fixed typed buffers",
    )?;
    let mut sequence = [0u8; 8];
    sequence.copy_from_slice(&output[..8]);
    let mut root = [0u8; 64];
    root.copy_from_slice(&output[8..]);
    Ok(CheckpointValue {
        sequence: u64::from_be_bytes(sequence),
        root,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::cell::Cell;

    thread_local! {
        pub(super) static REFUSE_NEW_SCRATCH: Cell<bool> = const { Cell::new(false) };
    }

    struct RefuseNewScratch;

    impl Drop for RefuseNewScratch {
        fn drop(&mut self) {
            REFUSE_NEW_SCRATCH.with(|value| value.set(false));
        }
    }

    #[test]
    fn v47_prepared_scratch_survives_later_constructor_refusal() {
        let configuration = [59; 100];
        let journal = [92; 32];
        let context = execute_recovery_context(&configuration, &journal).unwrap();
        let expected = execute_recovery_checkpoint_parts(&context, 255, &[17; 32]).unwrap();
        let mut work = RecoveryDigestScratch::try_new().unwrap();
        let address = work.0.as_ptr();
        REFUSE_NEW_SCRATCH.with(|value| value.set(true));
        let _refusal = RefuseNewScratch;

        assert!(RecoveryDigestScratch::try_new().is_err());
        assert!(execute_recovery_context(&configuration, &journal).is_err());
        assert!(execute_recovery_checkpoint_parts(&context, 255, &[17; 32]).is_err());
        assert_eq!(
            execute_recovery_context_with_scratch(&configuration, &journal, &mut work).unwrap(),
            context
        );
        assert!(matches!(
            execute_recovery_checkpoint_parts_with_scratch(
                &context,
                u64::MAX,
                &[255; 32],
                &mut work
            ),
            Err(RecoveryDigestFailure::SequenceOverflow)
        ));
        let actual =
            execute_recovery_checkpoint_parts_with_scratch(&context, 255, &[17; 32], &mut work)
                .unwrap();
        assert_eq!(actual.sequence, expected.sequence);
        assert_eq!(actual.root, expected.root);
        assert_eq!(work.0.as_ptr(), address);
        assert_eq!(work.0.len(), WORK_BYTES);
    }
}
