// Public Rust readback reference for the private GRB8 wire.
// This adapter contains no replay, resource-priority, or optional-value rules.
// GenerationReadbackV2 does not itself derive Borsh: serialize its nine public
// fields individually with their original Borsh implementations.
use borsh::{BorshDeserialize, BorshSerialize};
use std::{
    env, fs,
    io::{self, Write},
    path::Path,
};
use trnm_service_settlement::native_generation_budget_v2::{
    ConfigurationV2, GenerationReadbackV2, NativeGenerationStoreV2,
};
use trnm_service_settlement::native_budget::{
    NativeBudgetErrorV1, NativeFundingObservationV1, NativeFundingOwnerV1,
    NativeFundingSourceV1, NativePaymentObservationV1, NativePaymentQueryV1,
};

fn invalid(message: &str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidInput, message)
}

fn append<T: BorshSerialize>(bytes: &mut Vec<u8>, value: &T) -> io::Result<()> {
    value.serialize(bytes)
}

fn record_id(text: &str) -> io::Result<[u8; 32]> {
    if text.len() != 64 || !text.bytes().all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c)) {
        return Err(invalid("record id must be 64 lowercase hexadecimal bytes"));
    }
    let mut id = [0u8; 32];
    for (index, value) in id.iter_mut().enumerate() {
        *value = u8::from_str_radix(&text[index * 2..index * 2 + 2], 16)
            .map_err(|_| invalid("invalid record id"))?;
    }
    Ok(id)
}

// This fixture callback is only used by the original public replay/readback
// checks. It performs no proof verification or funding authorization.
struct Reobservation {
    value: NativePaymentObservationV1,
    calls: usize,
}

impl NativeFundingOwnerV1 for Reobservation {
    fn observe_funding(
        &mut self,
        _: NativeFundingSourceV1,
    ) -> Result<NativeFundingObservationV1, NativeBudgetErrorV1> {
        Err(NativeBudgetErrorV1::Invalid("READBACK_V8_FIXTURE_NO_FUNDING"))
    }

    fn observe_payment(
        &mut self,
        query: &NativePaymentQueryV1,
    ) -> Result<NativePaymentObservationV1, NativeBudgetErrorV1> {
        assert_eq!(query.source, self.value.source);
        assert_eq!(query.subject, self.value.subject);
        assert_eq!(query.beneficiary, self.value.beneficiary);
        assert_eq!(query.operation, self.value.operation);
        assert_eq!(query.maximum_gross_units, self.value.gross_escrow_debit);
        self.calls += 1;
        Ok(self.value.clone())
    }
}

fn repeat_public(
    store: &mut NativeGenerationStoreV2,
    id: [u8; 32],
    before: &GenerationReadbackV2,
    reobserve: bool,
) -> io::Result<()> {
    let point = store.recovery_checkpoint_v3()
        .map_err(|error| io::Error::other(format!("checkpoint: {error:?}")))?;
    if let Some(job) = &before.job {
        store.bind_job(id, job.clone())
            .map_err(|error| io::Error::other(format!("bind replay: {error:?}")))?;
    }
    if let Some(failure) = &before.failure {
        store.fail(id, failure.clone())
            .map_err(|error| io::Error::other(format!("failure replay: {error:?}")))?;
    }
    if let Some(reason) = before.cancellation {
        let mut other_reason = reason;
        other_reason[0] ^= 0x01;
        store.cancel(id, other_reason)
            .map_err(|error| io::Error::other(format!("cancel replay: {error:?}")))?;
    }
    if let Some(payment) = &before.historical_payment {
        let mut owner = Reobservation { value: payment.clone(), calls: 0 };
        store.record_payment(&mut owner, id)
            .map_err(|error| io::Error::other(format!("payment replay: {error:?}")))?;
        assert_eq!(owner.calls, 0);
        if reobserve {
            owner.value.anchor.generation = owner.value.anchor.generation.checked_add(1)
                .ok_or_else(|| invalid("normal fixture generation overflow"))?;
            owner.value.anchor.block[0] ^= 0x01;
            let current = store.reobserve_payment(&mut owner, id)
                .map_err(|error| io::Error::other(format!("public reobservation: {error:?}")))?;
            assert_eq!(owner.calls, 1);
            assert_eq!(current, owner.value);
            assert_ne!(current.anchor, payment.anchor);
        }
    } else if reobserve {
        return Err(invalid("public reobservation requires a paid normal fixture"));
    }
    assert_eq!(store.readback(id).map_err(|error| io::Error::other(
        format!("readback after replay: {error:?}")))?, *before);
    assert_eq!(store.recovery_checkpoint_v3().map_err(|error| io::Error::other(
        format!("checkpoint after replay: {error:?}")))?, point);
    Ok(())
}

fn main() -> io::Result<()> {
    let mut args = env::args_os().skip(1);
    let database = args.next().ok_or_else(|| invalid("database path required"))?;
    let configuration = args.next().ok_or_else(|| invalid("configuration file required"))?;
    let raw_id = args.next().ok_or_else(|| invalid("record id required"))?;
    let mode = args.next();
    let mode = mode.as_ref().map(|value| value.to_str().unwrap_or(""));
    if args.next().is_some() || !matches!(mode, None | Some("--repeat-public") | Some("--reobserve-public")) {
        return Err(invalid("expected database, configuration, id, and optional public replay mode"));
    }
    let id = record_id(raw_id.to_str().ok_or_else(|| invalid("record id is not UTF-8"))?)?;
    if !fs::metadata(Path::new(&database))?.is_file() {
        return Err(invalid("reference requires an existing disposable journal fixture"));
    }
    let config_bytes = fs::read(configuration)?;
    let cfg = ConfigurationV2::try_from_slice(&config_bytes)?;
    let mut store = NativeGenerationStoreV2::open(Path::new(&database), cfg)
        .map_err(|error| io::Error::other(format!("public open: {error:?}")))?;
    let value = store
        .readback(id)
        .map_err(|error| io::Error::other(format!("public readback: {error:?}")))?;
    if let Some(mode) = mode {
        repeat_public(&mut store, id, &value, mode == "--reobserve-public")?;
    }
    let mut bytes = Vec::new();
    append(&mut bytes, &value.statement)?;
    append(&mut bytes, &value.dispatch_intent)?;
    append(&mut bytes, &value.job)?;
    append(&mut bytes, &value.verified)?;
    append(&mut bytes, &value.failure)?;
    append(&mut bytes, &value.cancellation)?;
    append(&mut bytes, &value.settlement)?;
    append(&mut bytes, &value.historical_payment)?;
    append(&mut bytes, &value.resource_charge)?;
    let mut output = io::stdout().lock();
    output.write_all(&bytes)?;
    output.flush()
}
