"""Armed read-only Auth replay: materialize once in original visit_deltas."""
AUTH = "trillionnium/crates/trnm-pon-node/src/store/native_authenticated.rs"

AUTH_START = b"""fn visit_deltas(
    db: &Connection,
    id: Hash,
    progress: &mut dyn FnMut() -> Result<()>,
    mut visit: impl FnMut(Delta) -> Result<()>,
) -> Result<usize> {
    progress()?;
"""
AUTH_OVERLAY = b"""fn visit_deltas(
    db: &Connection,
    id: Hash,
    progress: &mut dyn FnMut() -> Result<()>,
    visit: impl FnMut(Delta) -> Result<()>,
) -> Result<usize> {
    visit_deltas_with_after(db, id, progress, visit, |_, _| Ok(false))
}

fn visit_deltas_with_after(
    db: &Connection,
    id: Hash,
    progress: &mut dyn FnMut() -> Result<()>,
    mut visit: impl FnMut(Delta) -> Result<()>,
    mut typed_after: impl FnMut(usize, &[u8]) -> Result<bool>,
) -> Result<usize> {
    progress()?;
"""
AUTH_INNER = b"""            for bytes in [&row.1, &row.2].into_iter().flatten() {
                let value: Value = serde_json::from_slice(bytes)?;
                ensure(canonical(&value)? == *bytes, "NATIVE_STATE_DELTA_BYTES")?;
            }
"""
AUTH_SUBSTITUTED = b"""            for (column, bytes) in [&row.1, &row.2].into_iter().enumerate() {
                let Some(bytes) = bytes else { continue; };
                if column == 1 && typed_after(count, bytes)? {
                    continue;
                }
                let value: Value = serde_json::from_slice(bytes)?;
                ensure(canonical(&value)? == *bytes, "NATIVE_STATE_DELTA_BYTES")?;
            }
"""
AUTH_COLLECTOR = b"""
#[cfg(test)]
pub(super) type ReplayAfter = Vec<(usize, Value)>;

#[cfg(test)]
pub(super) fn deltas_with_replay_after(
    db: &Connection,
    id: Hash,
    progress: &mut dyn FnMut() -> Result<()>,
) -> Result<(Vec<Delta>, ReplayAfter)> {
    const MAX_VALUES: usize = 32;
    const MAX_VALUE_BYTES: usize = 16_384;
    let mut rows = Vec::new();
    let mut captured = Vec::new();
    let mut size = 0;
    visit_deltas_with_after(
        db, id, progress,
        |row| { rows.push(row); Ok(()) },
        |index, bytes| {
            if captured.len() == MAX_VALUES || bytes.len() > MAX_VALUE_BYTES - size {
                return Ok(false);
            }
            if let Some(value) = super::native_ancestry_tests::native_typed_early_after(index, bytes)? {
                size += bytes.len();
                captured.push((index, value));
                return Ok(true);
            }
            Ok(false)
        },
    )?;
    Ok((rows, captured))
}

"""
AUTH_MARKER = b"// Verification needs the commitment and count, not a second complete payload"

STORE_ROWS = b"""            for (index, (key, before, after)) in self
                .delta_rows_with_progress(id, progress)?
                .into_iter()
                .enumerate()
            {
"""
STORE_ROWS_OVERLAY = b"""            #[cfg(test)]
            let (rows, mut held_after) =
                if self.state_backend == StateBackend::AuthenticatedV1
                    && native_ancestry_tests::auth_replay_carry_is_armed()
                {
                    let (rows, typed) = native_authenticated::deltas_with_replay_after(
                        &self.db, id, progress,
                    )?;
                    (rows, typed.into_iter().peekable())
                } else {
                    (self.delta_rows_with_progress(id, progress)?, Vec::new().into_iter().peekable())
                };
            #[cfg(not(test))]
            let rows = self.delta_rows_with_progress(id, progress)?;
            for (index, (key, before, after)) in rows.into_iter().enumerate() {
"""
STORE_VALUE = b"""                    let value = native_ancestry_tests::replay_held_after(&bytes)?;
"""
STORE_VALUE_OVERLAY = b"""                    let value = if held_after.peek().is_some_and(|item| item.0 == index) {
                        let (ordinal, value) = held_after.next().expect("held after ordinal");
                        native_ancestry_tests::trace_auth_replay_consumed(ordinal, &bytes);
                        value
                    } else {
                        native_ancestry_tests::replay_held_after(&bytes)?
                    };
"""
STORE_FINISH = b"""            commitment = self
                .checked_historical_commitment(
                    id,
"""
STORE_FINISH_OVERLAY = b"""            #[cfg(test)]
            assert!(held_after.next().is_none(), "unconsumed original replay sidecar");
""" + STORE_FINISH


def _instrument(raw, edits):
    changed = raw
    for old, new in edits:
        if changed.count(old) != 1:
            raise ValueError("Expected one exact Auth replay sidecar anchor")
        changed = changed.replace(old, new)
    inverse = changed
    for old, new in reversed(edits):
        if inverse.count(new) != 1:
            raise ValueError("Expected one exact Auth replay sidecar inverse")
        inverse = inverse.replace(new, old)
    if inverse != raw:
        raise ValueError("Original Auth replay source did not restore exactly")
    return changed


def instrument_store(raw):
    return _instrument(raw, [
        (STORE_ROWS, STORE_ROWS_OVERLAY), (STORE_VALUE, STORE_VALUE_OVERLAY),
        (STORE_FINISH, STORE_FINISH_OVERLAY),
    ])


def instrument_auth(raw):
    return _instrument(raw, [
        (AUTH_START, AUTH_OVERLAY), (AUTH_INNER, AUTH_SUBSTITUTED),
        (AUTH_MARKER, AUTH_COLLECTOR + AUTH_MARKER),
    ])
