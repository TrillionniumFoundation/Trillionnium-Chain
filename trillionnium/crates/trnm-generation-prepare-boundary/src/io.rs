//! Mechanical, synchronous SQLite operations on the caller's existing connection.
//!
//! HIA selects SQL, binding values, column types, iteration and transaction order.
//! This provider never replays a generation decision or infers an error from text.
//! Each physical error is the actual owned rusqlite error from the requested call.
//! Four private statement slots borrow the same SQLite instance as the caller.
//!
//! Every integer below is a little-endian u64. A successful response starts with
//! zero. A failed I/O response is exactly `[token, kind]`, where kind is GE32's
//! Callback=2, Store=3 or Io=4. Malformed private requests return ErrorAbiFault.
//!
//! | Op | Request | Successful response |
//! | -- | ------- | ------------------- |
//! | 1 Prepare | slot, SQL UTF-8 bytes | 0 |
//! | 2 Bind | slot, index, type, value bytes | 0 |
//! | 3 QueryStart | slot | 0 |
//! | 4 Step | slot | 0, row-present |
//! | 5 Column | slot, index, type | 0, value-present, total bytes |
//! | 6 Execute | slot | 0, changed rows |
//! | 7 ExecuteBatch | SQL UTF-8 bytes | 0 |
//! | 8 DropStatement | slot | 0 |
//! | 9 Autocommit | empty | 0, autocommit |
//! | 10 ReadColumn | offset, requested bytes | 0, actual bytes, total bytes, data |
//! | 11 StepRequired | slot | 0, 1 |
//! | 12 CodecError | selector, argument 0, argument 1 | retained error token, kind |
//! | 13 BeginCleanup | empty | 0 |
//!
//! Bind types are 0=NULL, 1=i64, 2=u64, 3=blob, 4=text. Column types are
//! 1=i64, 2=u64, 3=Vec<u8>, 4=String, 5=Option<Vec<u8>>, 6=Option<String>.
//! Column performs the real typed `Row::get` once. ReadColumn only copies cached
//! bytes and imposes a transfer bound, never a total SQLite value-size bound.
//! Any other operation affecting a statement invalidates that column cache.
//! CodecError constructs one native codec failure selected by HIA; it receives
//! no original bytes and performs no Rust Borsh/UTF-8 revalidation. Selectors are
//! 1=short input, 2=trailing input, 3=enum tag, 4=Option tag,
//! 5=invalid UTF-8(index, length), 6=incomplete UTF-8(index, 0).
//! BeginCleanup freezes the already selected primary cause. Subsequent physical
//! errors have a separate retained object/token and cannot replace an original
//! native Invalid or the original callback/Store/Io error.
//!
//! The caller must consume `finish` and reject an unclean lifecycle. HIA must
//! issue normal COMMIT/ROLLBACK itself. Emergency rollback is only cleanup of an
//! abandoned call-created transaction, and is explicitly observable as failure.

use crate::errors::{ErrorAbiFault, RetainedCause, RetainedError};
use fallible_streaming_iterator::FallibleStreamingIterator;
use rusqlite::{types::Null, Connection, Rows, Statement};
use std::{
    io,
    ptr::NonNull,
    sync::atomic::{AtomicU64, Ordering},
};

pub const STATEMENT_SLOTS: usize = 4;
pub const MAX_COLUMN_CHUNK: usize = (1 << 20) - 24;

// Tokens are process-local and never reused, including across Provider objects.
// Exhaustion is a private ABI fault rather than wrapping into a stale authority.
static NEXT_ERROR_TOKEN: AtomicU64 = AtomicU64::new(1);

// Own an allocation without keeping a live Box's unique aliasing promise while
// Rows holds a shared reference into it. Moving Provider/Slot only moves this raw
// handle. The only reconstruction of Box happens after its Rows has been dropped.
// No Clone, Send or Sync implementation is permitted for this private owner.
struct OwnedStatement<'conn> {
    pointer: NonNull<Statement<'conn>>,
}

impl<'conn> OwnedStatement<'conn> {
    fn new(statement: Statement<'conn>) -> Self {
        let pointer = NonNull::new(Box::into_raw(Box::new(statement)))
            .expect("Box::into_raw always returns a non-null allocation");
        Self { pointer }
    }
}

impl Drop for OwnedStatement<'_> {
    fn drop(&mut self) {
        // SAFETY: this private owner receives exactly one Box allocation and is
        // never cloned. Slot drops Rows before dropping this owner, so no cursor
        // borrows the Statement when Box's unique ownership is reconstructed.
        unsafe {
            drop(Box::from_raw(self.pointer.as_ptr()));
        }
    }
}

struct Slot<'conn> {
    // This order also protects an automatically dropped Slot. clear() below is
    // used explicitly before releasing its allocation or observing transaction state.
    rows: Option<Rows<'conn>>,
    statement: Option<OwnedStatement<'conn>>,
}

impl<'conn> Slot<'conn> {
    fn empty() -> Self {
        Self {
            rows: None,
            statement: None,
        }
    }

    fn clear(&mut self) {
        // A Rows destructor resets the statement. Its allocation must still exist.
        drop(self.rows.take());
        drop(self.statement.take());
    }

    fn idle_statement(&mut self) -> Result<&mut Statement<'conn>, ErrorAbiFault> {
        need(
            self.rows.is_none(),
            "V32 statement is borrowed by a live cursor",
        )?;
        let statement = self
            .statement
            .as_mut()
            .ok_or(ErrorAbiFault("V32 statement slot is empty"))?;
        // SAFETY: the allocation is live and uniquely owned by this private
        // slot. The checked absence of Rows means no Statement/Row reference is
        // retained elsewhere. No method returns that reference outside Provider.
        Ok(unsafe { statement.pointer.as_mut() })
    }
}

impl Drop for Slot<'_> {
    fn drop(&mut self) {
        self.clear();
    }
}

struct ColumnValue {
    present: bool,
    bytes: Vec<u8>,
}

/// Observation taken after cursors/statements are dropped and before any
/// emergency rollback. `retained` is the first actual failure, moved once.
#[derive(Debug)]
pub struct Finished<E> {
    pub retained: Option<RetainedError<E>>,
    pub secondary: Option<RetainedError<E>>,
    pub cleanup_started: bool,
    pub normal_rollback_attempted: bool,
    pub emergency_rollback_attempted: bool,
    pub entry_autocommit: bool,
    pub exit_autocommit: bool,
    pub abandoned_transaction: bool,
    pub cleanup_error: Option<rusqlite::Error>,
}

impl<E> Finished<E> {
    pub fn lifecycle_clean(&self) -> bool {
        !self.abandoned_transaction
            && self.cleanup_error.is_none()
            && self.secondary.is_none()
            && self.entry_autocommit == self.exit_autocommit
    }
}

struct Lifecycle {
    exit_autocommit: bool,
    abandoned_transaction: bool,
    emergency_rollback_attempted: bool,
    cleanup_error: Option<rusqlite::Error>,
}

/// Owns all cursor borrows and error objects for one synchronous native call.
/// The ordinary constructor borrows Connection exclusively until finish. The
/// private read-only constructor admits the original shared snapshot interface.
#[must_use = "finish the provider and inspect its lifecycle before reporting a result"]
pub struct Provider<'conn, E> {
    connection: &'conn Connection,
    slots: [Slot<'conn>; STATEMENT_SLOTS],
    column: Option<ColumnValue>,
    retained: Option<RetainedError<E>>,
    secondary: Option<RetainedError<E>>,
    cleanup_started: bool,
    normal_rollback_attempted: bool,
    entry_autocommit: bool,
    // None retains the original exclusive-provider cleanup rule. A shared
    // reader owns only transactions started by its actual successful BEGIN.
    read_transaction_owned: Option<bool>,
    cleaned: bool,
}

fn need(condition: bool, message: &'static str) -> Result<(), ErrorAbiFault> {
    if condition {
        Ok(())
    } else {
        Err(ErrorAbiFault(message))
    }
}

fn exact(raw: &[u8], count: usize) -> Result<(), ErrorAbiFault> {
    need(
        raw.len() == count,
        "V32 I/O request has the wrong exact length",
    )
}

fn word(raw: &[u8], offset: usize) -> Result<u64, ErrorAbiFault> {
    let bytes = raw
        .get(offset..offset + 8)
        .ok_or(ErrorAbiFault("V32 I/O request is truncated"))?;
    let mut value = [0; 8];
    value.copy_from_slice(bytes);
    Ok(u64::from_le_bytes(value))
}

fn index(value: u64) -> Result<usize, ErrorAbiFault> {
    usize::try_from(value).map_err(|_| ErrorAbiFault("V32 I/O index does not fit this host"))
}

fn slot(raw: &[u8]) -> Result<usize, ErrorAbiFault> {
    let value = index(word(raw, 0)?)?;
    need(
        value < STATEMENT_SLOTS,
        "V32 I/O statement slot is out of range",
    )?;
    Ok(value)
}

fn utf8(raw: &[u8]) -> Result<&str, ErrorAbiFault> {
    std::str::from_utf8(raw).map_err(|_| ErrorAbiFault("V32 private SQL/text request is not UTF-8"))
}

fn response(values: &[u64]) -> Vec<u8> {
    values
        .iter()
        .flat_map(|value| value.to_le_bytes())
        .collect()
}

impl<'conn, E> Provider<'conn, E> {
    pub fn new(connection: &'conn mut Connection) -> Self {
        let entry_autocommit = connection.is_autocommit();
        Self {
            connection,
            slots: std::array::from_fn(|_| Slot::empty()),
            column: None,
            retained: None,
            secondary: None,
            cleanup_started: false,
            normal_rollback_attempted: false,
            entry_autocommit,
            read_transaction_owned: None,
            cleaned: false,
        }
    }

    /// GR43 and V44 preserve the original shared Connection borrow. Only their narrow
    /// read-only dispatcher is used with this constructor.
    #[cfg(feature = "checked-bulk-fold")]
    pub(crate) fn new_readonly(connection: &'conn Connection) -> Self {
        let entry_autocommit = connection.is_autocommit();
        Self {
            connection,
            slots: std::array::from_fn(|_| Slot::empty()),
            column: None,
            retained: None,
            secondary: None,
            cleanup_started: false,
            normal_rollback_attempted: false,
            entry_autocommit,
            read_transaction_owned: Some(false),
            cleaned: false,
        }
    }

    #[cfg(feature = "payment")]
    pub(crate) fn read_snapshot_complete(&self) -> bool {
        self.read_transaction_owned == Some(false)
            && self.connection.is_autocommit()
            && self
                .slots
                .iter()
                .all(|slot| slot.statement.is_none() && slot.rows.is_none())
    }

    /// A mechanical read capability: HIA still selects the SQL, bindings,
    /// snapshots and failure cleanup. No write statement or durable append
    /// operation is available through this entry.
    #[cfg(feature = "checked-bulk-fold")]
    pub(crate) fn invoke_readonly(
        &mut self,
        opcode: u64,
        raw: &[u8],
    ) -> Result<Vec<u8>, ErrorAbiFault> {
        need(
            self.read_transaction_owned.is_some(),
            "V43 read dispatcher requires a shared read provider",
        )?;
        let result = match opcode {
            1 => {
                let result = self.prepare(raw)?;
                if word(&result, 0)? == 0 {
                    let at = slot(raw)?;
                    need(
                        self.slots[at].idle_statement()?.readonly(),
                        "V43 requested a statement that is not SQLite read-only",
                    )?;
                }
                Ok(result)
            }
            7 => {
                need(
                    matches!(raw, b"BEGIN DEFERRED" | b"COMMIT" | b"ROLLBACK"),
                    "V43 requested a batch outside its read transaction capability",
                )?;
                self.invoke(opcode, raw)
            }
            2..=5 | 8..=13 => self.invoke(opcode, raw),
            _ => Err(ErrorAbiFault(
                "V43 requested an operation outside its read capability",
            )),
        }?;
        if opcode == 7 {
            if raw == b"BEGIN DEFERRED" && word(&result, 0)? == 0 {
                self.read_transaction_owned = Some(true);
            }
            if self.connection.is_autocommit() {
                self.read_transaction_owned = Some(false);
            }
        }
        Ok(result)
    }

    fn retain(&mut self, cause: RetainedCause<E>) -> Result<u64, ErrorAbiFault> {
        let slot = if self.cleanup_started {
            &mut self.secondary
        } else {
            &mut self.retained
        };
        if let Some(original) = slot.as_ref() {
            return Ok(original.token);
        }
        let token = NEXT_ERROR_TOKEN
            .fetch_update(Ordering::Relaxed, Ordering::Relaxed, |next| {
                next.checked_add(1)
            })
            .map_err(|_| ErrorAbiFault("V32 original-error token namespace is exhausted"))?;
        *slot = Some(RetainedError { token, cause });
        Ok(token)
    }

    /// Retain the actual callback result, without changing its original class.
    pub fn retain_callback(&mut self, cause: E) -> Result<u64, ErrorAbiFault> {
        self.retain(RetainedCause::Callback(cause))
    }

    /// Retain an actual I/O error produced within this native invocation.
    pub fn retain_io(&mut self, cause: io::Error) -> Result<u64, ErrorAbiFault> {
        self.retain(RetainedCause::Io(cause))
    }

    pub fn retained_status(&self) -> Option<(u64, u32)> {
        self.retained
            .as_ref()
            .map(|saved| (saved.token, saved.cause.kind()))
    }

    pub fn cleanup_started(&self) -> bool {
        self.cleanup_started
    }

    fn active_error_status(&self) -> Option<(u64, u32)> {
        let slot = if self.cleanup_started {
            &self.secondary
        } else {
            &self.retained
        };
        slot.as_ref().map(|saved| (saved.token, saved.cause.kind()))
    }

    fn failed(&mut self, cause: rusqlite::Error) -> Result<Vec<u8>, ErrorAbiFault> {
        self.retain(RetainedCause::Store(cause))?;
        let (token, kind) = self
            .active_error_status()
            .ok_or(ErrorAbiFault("V32 original I/O error was not retained"))?;
        Ok(response(&[token, u64::from(kind)]))
    }

    /// Execute exactly one requested mechanical operation. A prior error does
    /// not block cleanup. BeginCleanup separates the original primary from the
    /// first later physical cleanup error without discarding either object.
    pub fn invoke(&mut self, opcode: u64, raw: &[u8]) -> Result<Vec<u8>, ErrorAbiFault> {
        match opcode {
            1 => self.prepare(raw),
            2 => self.bind(raw),
            3 => self.query_start(raw),
            4 => self.step(raw, false),
            5 => self.column(raw),
            6 => self.execute(raw),
            7 => self.execute_batch(raw),
            8 => self.drop_statement(raw),
            9 => {
                exact(raw, 0)?;
                Ok(response(&[0, u64::from(self.connection.is_autocommit())]))
            }
            10 => self.read_column(raw),
            11 => self.step(raw, true),
            12 => self.codec_error(raw),
            13 => {
                exact(raw, 0)?;
                self.cleanup_started = true;
                Ok(response(&[0]))
            }
            _ => Err(ErrorAbiFault("V32 I/O opcode is unknown")),
        }
    }

    fn prepare(&mut self, raw: &[u8]) -> Result<Vec<u8>, ErrorAbiFault> {
        let at = slot(raw)?;
        let sql = utf8(&raw[8..])?;
        need(
            self.slots[at].statement.is_none(),
            "V32 Prepare requires an empty statement slot",
        )?;
        self.column = None;
        let connection: &'conn Connection = self.connection;
        match connection.prepare(sql) {
            Ok(statement) => {
                self.slots[at].statement = Some(OwnedStatement::new(statement));
                Ok(response(&[0]))
            }
            Err(error) => self.failed(error),
        }
    }

    fn bind(&mut self, raw: &[u8]) -> Result<Vec<u8>, ErrorAbiFault> {
        let at = slot(raw)?;
        let parameter = index(word(raw, 8)?)?;
        let kind = word(raw, 16)?;
        let payload = raw
            .get(24..)
            .ok_or(ErrorAbiFault("V32 Bind request is truncated"))?;
        match kind {
            0 => exact(payload, 0)?,
            1 | 2 => exact(payload, 8)?,
            3 => {}
            4 => {
                utf8(payload)?;
            }
            _ => return Err(ErrorAbiFault("V32 Bind type is unknown")),
        }
        need(
            self.slots[at].rows.is_none(),
            "V32 Bind cannot mutate a borrowed statement",
        )?;
        self.column = None;
        let statement = self.slots[at].idle_statement()?;
        let result = match kind {
            0 => statement.raw_bind_parameter(parameter, Null),
            1 => statement.raw_bind_parameter(parameter, word(payload, 0)? as i64),
            2 => statement.raw_bind_parameter(parameter, word(payload, 0)?),
            3 => statement.raw_bind_parameter(parameter, payload),
            4 => statement.raw_bind_parameter(parameter, utf8(payload)?),
            _ => unreachable!("Bind type was checked above"),
        };
        match result {
            Ok(()) => Ok(response(&[0])),
            Err(error) => self.failed(error),
        }
    }

    fn query_start(&mut self, raw: &[u8]) -> Result<Vec<u8>, ErrorAbiFault> {
        exact(raw, 8)?;
        let at = slot(raw)?;
        self.column = None;
        let statement = self.slots[at].idle_statement()?;
        let rows = statement.raw_query();
        // SAFETY: Statement lives in a stable, privately owned raw allocation.
        // No live Box can reassert unique aliasing when Provider moves, and no
        // method exposes its handle or a Row/Rows reference. While rows is Some,
        // every operation
        // that could mutably access Statement is refused. clear(), Slot::drop,
        // Provider::finish and Provider::drop all drop Rows before reconstructing
        // and dropping the unique Box owner.
        // The shared Connection reference outlives both, and the caller's
        // original Connection borrow lasts until this synchronous Provider ends.
        // Moving Provider/Slot moves only NonNull handles, never the Statement.
        let rows: Rows<'conn> = unsafe { std::mem::transmute::<Rows<'_>, Rows<'conn>>(rows) };
        self.slots[at].rows = Some(rows);
        Ok(response(&[0]))
    }

    fn step(&mut self, raw: &[u8], required: bool) -> Result<Vec<u8>, ErrorAbiFault> {
        exact(raw, 8)?;
        let at = slot(raw)?;
        self.column = None;
        let rows = self.slots[at]
            .rows
            .as_mut()
            .ok_or(ErrorAbiFault("V32 Step requires an active cursor"))?;
        let result = rows.advance().map(|()| rows.get().is_some());
        match result {
            Ok(true) => Ok(response(&[0, 1])),
            Ok(false) => {
                drop(self.slots[at].rows.take());
                if required {
                    self.failed(rusqlite::Error::QueryReturnedNoRows)
                } else {
                    Ok(response(&[0, 0]))
                }
            }
            Err(error) => {
                drop(self.slots[at].rows.take());
                self.failed(error)
            }
        }
    }

    fn column(&mut self, raw: &[u8]) -> Result<Vec<u8>, ErrorAbiFault> {
        exact(raw, 24)?;
        let at = slot(raw)?;
        let column = index(word(raw, 8)?)?;
        let kind = word(raw, 16)?;
        need(matches!(kind, 1..=6), "V32 Column type is unknown")?;
        self.column = None;
        let rows = self.slots[at]
            .rows
            .as_ref()
            .ok_or(ErrorAbiFault("V32 Column requires an active cursor"))?;
        let row = rows
            .get()
            .ok_or(ErrorAbiFault("V32 Column requires a current row"))?;
        let result = match kind {
            1 => row.get::<_, i64>(column).map(|value| ColumnValue {
                present: true,
                bytes: value.to_le_bytes().to_vec(),
            }),
            2 => row.get::<_, u64>(column).map(|value| ColumnValue {
                present: true,
                bytes: value.to_le_bytes().to_vec(),
            }),
            3 => row.get::<_, Vec<u8>>(column).map(|bytes| ColumnValue {
                present: true,
                bytes,
            }),
            4 => row.get::<_, String>(column).map(|value| ColumnValue {
                present: true,
                bytes: value.into_bytes(),
            }),
            5 => row
                .get::<_, Option<Vec<u8>>>(column)
                .map(|value| ColumnValue {
                    present: value.is_some(),
                    bytes: value.unwrap_or_default(),
                }),
            6 => row
                .get::<_, Option<String>>(column)
                .map(|value| ColumnValue {
                    present: value.is_some(),
                    bytes: value.unwrap_or_default().into_bytes(),
                }),
            _ => unreachable!("Column type was checked above"),
        };
        match result {
            Ok(value) => {
                let answer = response(&[0, u64::from(value.present), value.bytes.len() as u64]);
                self.column = Some(value);
                Ok(answer)
            }
            Err(error) => self.failed(error),
        }
    }

    fn execute(&mut self, raw: &[u8]) -> Result<Vec<u8>, ErrorAbiFault> {
        exact(raw, 8)?;
        let at = slot(raw)?;
        self.column = None;
        let result = self.slots[at].idle_statement()?.raw_execute();
        match result {
            Ok(changed) => Ok(response(&[0, changed as u64])),
            Err(error) => self.failed(error),
        }
    }

    fn execute_batch(&mut self, raw: &[u8]) -> Result<Vec<u8>, ErrorAbiFault> {
        let sql = utf8(raw)?;
        self.column = None;
        // This is an observation of HIA's actual canonical cleanup request,
        // not a Rust decision to issue SQL. A failed normal rollback must not
        // be retried by finish: original Transaction::Drop tries it once.
        if self.cleanup_started && raw == b"ROLLBACK" {
            self.normal_rollback_attempted = true;
        }
        match self.connection.execute_batch(sql) {
            Ok(()) => Ok(response(&[0])),
            Err(error) => self.failed(error),
        }
    }

    fn drop_statement(&mut self, raw: &[u8]) -> Result<Vec<u8>, ErrorAbiFault> {
        exact(raw, 8)?;
        let at = slot(raw)?;
        self.column = None;
        // Empty slots are allowed so cleanup can be unconditional. Destructors
        // deliberately retain rusqlite's ordinary secondary-error semantics.
        self.slots[at].clear();
        Ok(response(&[0]))
    }

    fn read_column(&self, raw: &[u8]) -> Result<Vec<u8>, ErrorAbiFault> {
        exact(raw, 16)?;
        let offset = index(word(raw, 0)?)?;
        let requested = index(word(raw, 8)?)?;
        need(
            requested <= MAX_COLUMN_CHUNK,
            "V32 ReadColumn transfer exceeds its foreign span",
        )?;
        let value = self
            .column
            .as_ref()
            .ok_or(ErrorAbiFault("V32 ReadColumn has no cached typed value"))?;
        need(
            offset <= value.bytes.len(),
            "V32 ReadColumn offset exceeds the typed value",
        )?;
        let actual = requested.min(value.bytes.len() - offset);
        let mut answer = response(&[0, actual as u64, value.bytes.len() as u64]);
        answer.extend_from_slice(&value.bytes[offset..offset + actual]);
        Ok(answer)
    }

    fn codec_error(&mut self, raw: &[u8]) -> Result<Vec<u8>, ErrorAbiFault> {
        exact(raw, 24)?;
        let selector = word(raw, 0)?;
        let argument0 = word(raw, 8)?;
        let argument1 = word(raw, 16)?;
        // Borsh 1.8.1's actual errors for this event domain all use InvalidData.
        // Its String decoder passes FromUtf8Error::to_string(), not the boxed
        // FromUtf8Error. These messages therefore create the same owned string
        // error payload. HIA alone decides which condition occurred and where.
        let message = match selector {
            1 | 2 => {
                need(
                    argument0 == 0 && argument1 == 0,
                    "V32 short/trailing codec arguments must be zero",
                )?;
                if selector == 1 {
                    "Unexpected length of input"
                } else {
                    "Not all bytes read"
                }
                .to_owned()
            }
            3 => {
                need(
                    argument0 <= 255 && argument1 == 0,
                    "V32 enum codec tag must be one byte",
                )?;
                format!("Unexpected variant tag: {argument0}")
            }
            4 => {
                need(
                    (2..=255).contains(&argument0) && argument1 == 0,
                    "V32 Option codec tag must be an invalid one-byte representation",
                )?;
                format!("Invalid Option representation: {argument0}. The first byte must be 0 or 1")
            }
            5 => {
                index(argument0)?;
                need(
                    (1..=3).contains(&argument1),
                    "V32 invalid UTF-8 sequence length must be 1, 2 or 3",
                )?;
                format!("invalid utf-8 sequence of {argument1} bytes from index {argument0}")
            }
            6 => {
                index(argument0)?;
                need(argument1 == 0, "V32 incomplete UTF-8 has no error length")?;
                format!("incomplete utf-8 byte sequence from index {argument0}")
            }
            _ => return Err(ErrorAbiFault("V32 native codec error selector is unknown")),
        };
        self.retain_io(io::Error::new(io::ErrorKind::InvalidData, message))?;
        let (token, kind) = self
            .active_error_status()
            .ok_or(ErrorAbiFault("V32 native codec error was not retained"))?;
        Ok(response(&[token, u64::from(kind)]))
    }

    fn cleanup(&mut self) -> Lifecycle {
        // Drop must not retry an emergency rollback after finish, even if it
        // failed. Its original error is returned in the explicit observation.
        self.cleaned = true;
        self.column = None;
        for slot in &mut self.slots {
            slot.clear();
        }
        let exit_autocommit = self.connection.is_autocommit();
        let abandoned_transaction =
            self.read_transaction_owned.unwrap_or(self.entry_autocommit) && !exit_autocommit;
        let emergency_rollback_attempted = abandoned_transaction && !self.normal_rollback_attempted;
        // Preserve both the original first cause and its post-error connection
        // state. Retrying a normally attempted rollback can change an error's
        // externally observable effects when only its first attempt was denied.
        let cleanup_error = if emergency_rollback_attempted {
            self.connection.execute_batch("ROLLBACK").err()
        } else {
            None
        };
        Lifecycle {
            exit_autocommit,
            abandoned_transaction,
            emergency_rollback_attempted,
            cleanup_error,
        }
    }

    /// End every cursor borrow before releasing Connection. Emergency cleanup
    /// never replaces a previously retained cause and never certifies success.
    pub fn finish(mut self) -> Finished<E> {
        let lifecycle = self.cleanup();
        Finished {
            retained: self.retained.take(),
            secondary: self.secondary.take(),
            cleanup_started: self.cleanup_started,
            normal_rollback_attempted: self.normal_rollback_attempted,
            emergency_rollback_attempted: lifecycle.emergency_rollback_attempted,
            entry_autocommit: self.entry_autocommit,
            exit_autocommit: lifecycle.exit_autocommit,
            abandoned_transaction: lifecycle.abandoned_transaction,
            cleanup_error: lifecycle.cleanup_error,
        }
    }
}

impl<E> Drop for Provider<'_, E> {
    fn drop(&mut self) {
        if !self.cleaned {
            // Unwinding/abandonment has no normal native result. Normal callers
            // must use finish so this rollback cannot become invisible success.
            drop(self.cleanup());
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use rusqlite::{types::Type, Error as StoreError};
    use std::sync::Arc;

    fn request(values: &[u64], tail: &[u8]) -> Vec<u8> {
        let mut raw = response(values);
        raw.extend_from_slice(tail);
        raw
    }

    fn ok(provider: &mut Provider<'_, String>, op: u64, values: &[u64], tail: &[u8]) -> Vec<u8> {
        let result = provider.invoke(op, &request(values, tail)).unwrap();
        assert_eq!(
            word(&result, 0).unwrap(),
            0,
            "unexpected retained failure: {result:?}"
        );
        result
    }

    fn select(provider: &mut Provider<'_, String>, sql: &str) {
        ok(provider, 1, &[0], sql.as_bytes());
        ok(provider, 3, &[0], &[]);
        assert_eq!(ok(provider, 11, &[0], &[]), response(&[0, 1]));
    }

    fn get(provider: &mut Provider<'_, String>, column: u64, kind: u64) -> (bool, Vec<u8>) {
        let metadata = ok(provider, 5, &[0, column, kind], &[]);
        let size = word(&metadata, 16).unwrap();
        assert!(size <= MAX_COLUMN_CHUNK as u64);
        let raw = ok(provider, 10, &[0, size], &[]);
        assert_eq!(word(&raw, 8).unwrap(), size);
        assert_eq!(word(&raw, 16).unwrap(), size);
        (word(&metadata, 8).unwrap() == 1, raw[24..].to_vec())
    }

    #[test]
    fn v32_io_roundtrips_real_typed_bindings_columns_and_same_connection() {
        let mut connection = Connection::open_in_memory().unwrap();
        let mut provider = Provider::<String>::new(&mut connection);
        ok(&mut provider, 7, &[], b"CREATE TABLE items (n, i, u, b, t)");
        ok(
            &mut provider,
            1,
            &[0],
            b"INSERT INTO items VALUES (?1,?2,?3,?4,?5)",
        );
        for (parameter, kind, value) in [
            (1, 0, vec![]),
            (2, 1, (-17i64).to_le_bytes().to_vec()),
            (3, 2, 97u64.to_le_bytes().to_vec()),
            (4, 3, vec![0, 255, 42]),
            (5, 4, "plain UTF-8: 链".as_bytes().to_vec()),
        ] {
            ok(&mut provider, 2, &[0, parameter, kind], &value);
        }
        assert_eq!(ok(&mut provider, 6, &[0], &[]), response(&[0, 1]));
        ok(&mut provider, 8, &[0], &[]);
        select(&mut provider, "SELECT n,i,u,b,t FROM items");
        assert_eq!(get(&mut provider, 0, 5), (false, vec![]));
        assert_eq!(get(&mut provider, 0, 6), (false, vec![]));
        assert_eq!(
            get(&mut provider, 1, 1),
            (true, (-17i64).to_le_bytes().to_vec())
        );
        assert_eq!(
            get(&mut provider, 2, 2),
            (true, 97u64.to_le_bytes().to_vec())
        );
        assert_eq!(get(&mut provider, 3, 3), (true, vec![0, 255, 42]));
        assert_eq!(
            get(&mut provider, 4, 4),
            (true, "plain UTF-8: 链".as_bytes().to_vec())
        );
        assert_eq!(ok(&mut provider, 4, &[0], &[]), response(&[0, 0]));
        let finished = provider.finish();
        assert!(finished.lifecycle_clean());
        assert!(finished.retained.is_none());
        assert_eq!(
            connection
                .query_row("SELECT COUNT(*) FROM items", [], |r| r.get::<_, u64>(0))
                .unwrap(),
            1
        );
    }

    #[test]
    fn v32_io_optional_null_and_empty_values_remain_distinct() {
        let mut connection = Connection::open_in_memory().unwrap();
        let mut provider = Provider::<String>::new(&mut connection);
        select(&mut provider, "SELECT NULL, x'', ''");
        assert_eq!(get(&mut provider, 0, 5), (false, vec![]));
        assert_eq!(get(&mut provider, 0, 6), (false, vec![]));
        assert_eq!(get(&mut provider, 1, 5), (true, vec![]));
        assert_eq!(get(&mut provider, 2, 6), (true, vec![]));
        assert!(provider.finish().lifecycle_clean());
    }

    #[test]
    fn v32_io_large_typed_column_is_copied_without_a_total_size_limit() {
        let original: Vec<u8> = (0..MAX_COLUMN_CHUNK * 2 + 37)
            .map(|at| (at % 251) as u8)
            .collect();
        let mut connection = Connection::open_in_memory().unwrap();
        connection
            .execute_batch("CREATE TABLE data(value BLOB)")
            .unwrap();
        connection
            .execute("INSERT INTO data VALUES (?1)", [&original])
            .unwrap();
        let mut provider = Provider::<String>::new(&mut connection);
        select(&mut provider, "SELECT value FROM data");
        assert_eq!(
            ok(&mut provider, 5, &[0, 0, 3], &[]),
            response(&[0, 1, original.len() as u64])
        );
        let mut actual = Vec::new();
        while actual.len() < original.len() {
            let part = ok(
                &mut provider,
                10,
                &[actual.len() as u64, MAX_COLUMN_CHUNK as u64],
                &[],
            );
            assert_eq!(word(&part, 16).unwrap(), original.len() as u64);
            assert_eq!(word(&part, 8).unwrap() as usize, part.len() - 24);
            actual.extend_from_slice(&part[24..]);
        }
        assert_eq!(actual, original);
        assert!(provider
            .invoke(10, &request(&[0, MAX_COLUMN_CHUNK as u64 + 1], &[]))
            .is_err());
        assert!(provider
            .invoke(10, &request(&[original.len() as u64 + 1, 0], &[]))
            .is_err());
        assert!(provider.finish().lifecycle_clean());
    }

    #[test]
    fn v32_io_typed_failures_keep_the_actual_sqlite_error() {
        for (sql, kind) in [
            ("SELECT 'text' AS sequence", 2),
            ("SELECT -1 AS sequence", 2),
            ("SELECT CAST(x'ff' AS TEXT) AS schema_sql", 4),
            ("SELECT 1 AS scalar", 3),
        ] {
            let mut connection = Connection::open_in_memory().unwrap();
            let expected = match kind {
                2 => connection
                    .query_row(sql, [], |row| row.get::<_, u64>(0))
                    .unwrap_err(),
                3 => connection
                    .query_row(sql, [], |row| row.get::<_, Vec<u8>>(0))
                    .unwrap_err(),
                _ => connection
                    .query_row(sql, [], |row| row.get::<_, String>(0))
                    .unwrap_err(),
            };
            let mut provider = Provider::<String>::new(&mut connection);
            select(&mut provider, sql);
            let failed = provider.invoke(5, &request(&[0, 0, kind], &[])).unwrap();
            assert_eq!(failed.len(), 16);
            assert_ne!(word(&failed, 0).unwrap(), 0);
            assert_eq!(word(&failed, 8).unwrap(), 3);
            let finished = provider.finish();
            assert!(finished.lifecycle_clean());
            let saved = finished.retained.unwrap();
            assert_eq!(saved.token, word(&failed, 0).unwrap());
            let RetainedCause::Store(actual) = saved.cause else {
                panic!("Store changed class")
            };
            assert_eq!(format!("{actual:?}"), format!("{expected:?}"));
            assert_eq!(actual.to_string(), expected.to_string());
        }
    }

    #[test]
    fn v32_io_unsigned_bind_conversion_keeps_original_boxed_error() {
        let mut connection = Connection::open_in_memory().unwrap();
        let expected = connection
            .prepare("SELECT ?1")
            .unwrap()
            .raw_bind_parameter(1, u64::MAX)
            .unwrap_err();
        assert!(matches!(expected, StoreError::ToSqlConversionFailure(_)));
        let mut provider = Provider::<String>::new(&mut connection);
        ok(&mut provider, 1, &[0], b"SELECT ?1");
        let failed = provider
            .invoke(2, &request(&[0, 1, 2], &u64::MAX.to_le_bytes()))
            .unwrap();
        assert_eq!(word(&failed, 8).unwrap(), 3);
        let RetainedCause::Store(actual) = provider.finish().retained.unwrap().cause else {
            panic!("Store changed class");
        };
        assert!(matches!(actual, StoreError::ToSqlConversionFailure(_)));
        assert_eq!(format!("{actual:?}"), format!("{expected:?}"));
    }

    #[test]
    fn v32_io_required_and_optional_rows_preserve_the_original_distinction() {
        let mut connection = Connection::open_in_memory().unwrap();
        let mut provider = Provider::<String>::new(&mut connection);
        ok(&mut provider, 1, &[0], b"SELECT 1 WHERE 0");
        ok(&mut provider, 3, &[0], &[]);
        assert_eq!(ok(&mut provider, 4, &[0], &[]), response(&[0, 0]));
        assert!(provider.retained_status().is_none());
        ok(&mut provider, 3, &[0], &[]);
        let failed = provider.invoke(11, &request(&[0], &[])).unwrap();
        assert_eq!(word(&failed, 8).unwrap(), 3);
        let finished = provider.finish();
        assert!(finished.lifecycle_clean());
        assert!(matches!(
            finished.retained.unwrap().cause,
            RetainedCause::Store(StoreError::QueryReturnedNoRows)
        ));
    }

    #[test]
    fn v32_io_statement_mutation_is_refused_until_its_cursor_is_dropped() {
        let mut connection = Connection::open_in_memory().unwrap();
        let mut provider = Provider::<String>::new(&mut connection);
        select(&mut provider, "SELECT 1 UNION ALL SELECT 2");
        assert!(provider.invoke(1, &request(&[0], b"SELECT 3")).is_err());
        assert!(provider.invoke(2, &request(&[0, 1, 0], &[])).is_err());
        assert!(provider.invoke(3, &request(&[0], &[])).is_err());
        assert!(provider.invoke(6, &request(&[0], &[])).is_err());
        assert_eq!(
            get(&mut provider, 0, 1),
            (true, 1i64.to_le_bytes().to_vec())
        );
        assert_eq!(ok(&mut provider, 4, &[0], &[]), response(&[0, 1]));
        assert!(provider.invoke(10, &request(&[0, 8], &[])).is_err());
        assert_eq!(
            get(&mut provider, 0, 1),
            (true, 2i64.to_le_bytes().to_vec())
        );
        ok(&mut provider, 8, &[0], &[]);
        select(&mut provider, "SELECT 3");
        assert_eq!(
            get(&mut provider, 0, 1),
            (true, 3i64.to_le_bytes().to_vec())
        );
        let finished = provider.finish();
        assert!(finished.lifecycle_clean());
        assert!(finished.retained.is_none());
    }

    #[test]
    fn v32_io_can_move_its_carrier_without_moving_live_statement_allocations() {
        let mut connection = Connection::open_in_memory().unwrap();
        let mut provider = Provider::<String>::new(&mut connection);
        select(&mut provider, "SELECT 1 UNION ALL SELECT 2");
        let mut moved = Box::new(provider);
        assert_eq!(get(&mut moved, 0, 1), (true, 1i64.to_le_bytes().to_vec()));
        assert_eq!(ok(&mut moved, 4, &[0], &[]), response(&[0, 1]));
        assert_eq!(get(&mut moved, 0, 1), (true, 2i64.to_le_bytes().to_vec()));
        assert!((*moved).finish().lifecycle_clean());
    }

    #[test]
    fn v32_io_first_error_survives_real_cleanup_failures() {
        let mut connection = Connection::open_in_memory().unwrap();
        let mut provider = Provider::<String>::new(&mut connection);
        select(&mut provider, "SELECT 'text' AS sequence");
        let first = provider.invoke(5, &request(&[0, 0, 2], &[])).unwrap();
        let cleanup = provider.invoke(7, b"ROLLBACK").unwrap();
        assert_eq!(cleanup, first);
        ok(&mut provider, 8, &[0], &[]);
        let finished = provider.finish();
        assert!(finished.lifecycle_clean());
        assert!(matches!(finished.retained.unwrap().cause,
            RetainedCause::Store(StoreError::InvalidColumnType(0, name, Type::Text))
                if name == "sequence"));
    }

    #[test]
    fn v32_io_callback_and_io_errors_keep_their_original_owned_objects() {
        let mut connection = Connection::open_in_memory().unwrap();
        let original = "owner preserves its allocation and original class".repeat(4096);
        let pointer = original.as_ptr();
        let mut provider = Provider::<String>::new(&mut connection);
        let token = provider.retain_callback(original).unwrap();
        assert_eq!(
            provider.invoke(7, b"ROLLBACK").unwrap(),
            response(&[token, 2])
        );
        let RetainedCause::Callback(actual) = provider.finish().retained.unwrap().cause else {
            panic!("callback changed class");
        };
        assert_eq!(actual.as_ptr(), pointer);

        #[derive(Debug)]
        struct Cause(Arc<String>);
        impl std::fmt::Display for Cause {
            fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
                f.write_str(&self.0)
            }
        }
        impl std::error::Error for Cause {}
        let identity = Arc::new(String::from("native codec owned cause"));
        let mut provider = Provider::<String>::new(&mut connection);
        let token = provider
            .retain_io(io::Error::new(
                io::ErrorKind::InvalidData,
                Cause(Arc::clone(&identity)),
            ))
            .unwrap();
        assert_eq!(
            provider.invoke(7, b"ROLLBACK").unwrap(),
            response(&[token, 4])
        );
        let RetainedCause::Io(actual) = provider.finish().retained.unwrap().cause else {
            panic!("Io changed class");
        };
        assert!(Arc::ptr_eq(
            &actual.get_ref().unwrap().downcast_ref::<Cause>().unwrap().0,
            &identity
        ));
    }

    #[test]
    fn v32_io_stale_tokens_are_not_reissued_to_later_invocations() {
        let mut connection = Connection::open_in_memory().unwrap();
        let mut first = Provider::<String>::new(&mut connection);
        let first_token = first.retain_callback("first".into()).unwrap();
        let first = first.finish();
        let mut second = Provider::<String>::new(&mut connection);
        let second_token = second.retain_callback("second".into()).unwrap();
        assert_ne!(first_token, second_token);
        assert_eq!(first.retained.unwrap().token, first_token);
        assert_eq!(second.finish().retained.unwrap().token, second_token);
    }

    #[test]
    fn v32_io_normal_transactions_finish_cleanly_and_publish_no_fabricated_head() {
        let mut connection = Connection::open_in_memory().unwrap();
        connection
            .execute_batch("CREATE TABLE data(value)")
            .unwrap();
        let mut provider = Provider::<String>::new(&mut connection);
        ok(&mut provider, 7, &[], b"BEGIN IMMEDIATE");
        assert_eq!(ok(&mut provider, 9, &[], &[]), response(&[0, 0]));
        ok(&mut provider, 7, &[], b"INSERT INTO data VALUES (1)");
        ok(&mut provider, 7, &[], b"COMMIT");
        let finished = provider.finish();
        assert!(finished.lifecycle_clean());
        assert!(finished.retained.is_none());
        assert_eq!(
            connection
                .query_row("SELECT COUNT(*) FROM data", [], |r| r.get::<_, u64>(0))
                .unwrap(),
            1
        );
        let mut provider = Provider::<String>::new(&mut connection);
        ok(
            &mut provider,
            7,
            &[],
            b"BEGIN IMMEDIATE; INSERT INTO data VALUES (2)",
        );
        ok(&mut provider, 7, &[], b"ROLLBACK");
        assert!(provider.finish().lifecycle_clean());
        assert_eq!(
            connection
                .query_row("SELECT COUNT(*) FROM data", [], |r| r.get::<_, u64>(0))
                .unwrap(),
            1
        );
    }

    #[test]
    fn v32_io_abandoned_transaction_is_rolled_back_and_explicitly_rejected() {
        let mut connection = Connection::open_in_memory().unwrap();
        connection
            .execute_batch("CREATE TABLE data(value)")
            .unwrap();
        let mut provider = Provider::<String>::new(&mut connection);
        ok(
            &mut provider,
            7,
            &[],
            b"BEGIN IMMEDIATE; INSERT INTO data VALUES (1)",
        );
        select(&mut provider, "SELECT value FROM data");
        let finished = provider.finish();
        assert!(finished.abandoned_transaction);
        assert!(finished.entry_autocommit);
        assert!(!finished.exit_autocommit);
        assert!(!finished.lifecycle_clean());
        assert!(finished.cleanup_error.is_none());
        assert!(connection.is_autocommit());
        assert_eq!(
            connection
                .query_row("SELECT COUNT(*) FROM data", [], |r| r.get::<_, u64>(0))
                .unwrap(),
            0
        );
    }

    #[test]
    fn v32_io_existing_outer_transaction_is_never_rolled_back_by_cleanup() {
        let mut connection = Connection::open_in_memory().unwrap();
        connection
            .execute_batch("CREATE TABLE data(value); BEGIN IMMEDIATE; INSERT INTO data VALUES (1)")
            .unwrap();
        let expected = connection.execute_batch("BEGIN IMMEDIATE").unwrap_err();
        let mut provider = Provider::<String>::new(&mut connection);
        let failed = provider.invoke(7, b"BEGIN IMMEDIATE").unwrap();
        assert_eq!(word(&failed, 8).unwrap(), 3);
        let finished = provider.finish();
        assert!(finished.lifecycle_clean());
        assert!(!finished.entry_autocommit);
        assert!(!finished.exit_autocommit);
        assert!(!finished.abandoned_transaction);
        let RetainedCause::Store(actual) = finished.retained.unwrap().cause else {
            panic!("nested BEGIN changed its original error");
        };
        assert_eq!(format!("{actual:?}"), format!("{expected:?}"));
        assert!(!connection.is_autocommit());
        assert_eq!(
            connection
                .query_row("SELECT COUNT(*) FROM data", [], |r| r.get::<_, u64>(0))
                .unwrap(),
            1
        );
        connection.execute_batch("ROLLBACK").unwrap();
    }

    #[test]
    fn v32_io_drop_cleans_an_unfinished_transaction_after_dropping_live_rows() {
        let mut connection = Connection::open_in_memory().unwrap();
        connection
            .execute_batch("CREATE TABLE data(value)")
            .unwrap();
        {
            let mut provider = Provider::<String>::new(&mut connection);
            ok(
                &mut provider,
                7,
                &[],
                b"BEGIN IMMEDIATE; INSERT INTO data VALUES (1)",
            );
            select(&mut provider, "SELECT value FROM data");
        }
        assert!(connection.is_autocommit());
        assert_eq!(
            connection
                .query_row("SELECT COUNT(*) FROM data", [], |r| r.get::<_, u64>(0))
                .unwrap(),
            0
        );
    }

    #[test]
    fn v32_io_borrows_an_already_open_database_with_normalized_input_longer_than_512_bytes() {
        struct TempRoot(std::path::PathBuf);
        impl Drop for TempRoot {
            fn drop(&mut self) {
                let _ = std::fs::remove_dir_all(&self.0);
            }
        }
        let unique = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos();
        let root = TempRoot(
            std::env::temp_dir().join(format!("trnm-v32-provider-{}-{unique}", std::process::id())),
        );
        std::fs::create_dir_all(&root.0).unwrap();
        // The ordinary Unix VFS bounds its resolved pathname. Its input may be
        // longer: redundant '.' components disappear during normalization.
        // This exercises a genuinely openable >512-byte input, not a pathname
        // rejected by SQLite itself before Provider can borrow the connection.
        let path = std::path::PathBuf::from(format!(
            "{}/{}generation.sqlite",
            root.0.display(),
            "./".repeat(300)
        ));
        assert!(path.to_string_lossy().len() > 512);
        let mut connection = Connection::open(&path).unwrap();
        let mut provider = Provider::<String>::new(&mut connection);
        ok(
            &mut provider,
            7,
            &[],
            b"CREATE TABLE data(value); BEGIN IMMEDIATE; INSERT INTO data VALUES (1); COMMIT",
        );
        assert!(provider.finish().lifecycle_clean());
        assert_eq!(
            connection
                .query_row("SELECT COUNT(*) FROM data", [], |r| r.get::<_, u64>(0))
                .unwrap(),
            1
        );
        drop(connection);
        assert!(root.0.join("generation.sqlite").is_file());
    }

    #[test]
    fn v32_io_private_frame_faults_do_not_invent_a_public_error() {
        let mut connection = Connection::open_in_memory().unwrap();
        let mut provider = Provider::<String>::new(&mut connection);
        for (op, raw) in [
            (0, vec![]),
            (14, vec![]),
            (13, vec![0]),
            (1, vec![0; 7]),
            (1, request(&[STATEMENT_SLOTS as u64], b"SELECT 1")),
            (1, request(&[0], &[255])),
            (2, request(&[0, 1, 4], &[255])),
            (2, request(&[0, 1, 0], &[1])),
            (3, request(&[0, 0], &[])),
            (4, request(&[0], &[])),
            (5, request(&[0, 0, 1], &[])),
            (9, request(&[0], &[])),
            (10, request(&[0, 1], &[])),
        ] {
            assert!(provider.invoke(op, &raw).is_err());
        }
        assert!(provider.retained_status().is_none());
        let finished = provider.finish();
        assert!(finished.lifecycle_clean());
        assert!(finished.retained.is_none());
    }

    #[test]
    fn v32_io_codec_factory_rejects_private_faults_and_preserves_first_cause() {
        let mut connection = Connection::open_in_memory().unwrap();
        let mut provider = Provider::<String>::new(&mut connection);
        for fields in [
            [0, 0, 0],
            [7, 0, 0],
            [1, 1, 0],
            [2, 0, 1],
            [3, 256, 0],
            [3, 1, 1],
            [4, 0, 0],
            [4, 1, 0],
            [5, 0, 0],
            [5, 0, 4],
            [6, 0, 1],
        ] {
            assert!(provider.invoke(12, &request(&fields, &[])).is_err());
        }
        assert!(provider.retained_status().is_none());
        let token = provider
            .retain_callback("original callback error".into())
            .unwrap();
        assert_eq!(
            provider.invoke(12, &request(&[1, 0, 0], &[])).unwrap(),
            response(&[token, 2])
        );
        let finished = provider.finish();
        assert!(finished.lifecycle_clean());
        assert!(matches!(finished.retained.unwrap().cause,
            RetainedCause::Callback(value) if value == "original callback error"));
    }

    fn primary_packet(kind: u32, detail: u32, token: u64) -> Vec<u8> {
        let mut packet = vec![0; crate::errors::PACKET_BYTES];
        packet[..4].copy_from_slice(crate::errors::MAGIC);
        packet[4..8].copy_from_slice(&crate::errors::ABI_VERSION.to_le_bytes());
        packet[8..12].copy_from_slice(&kind.to_le_bytes());
        packet[12..16].copy_from_slice(&detail.to_le_bytes());
        packet[16..24].copy_from_slice(&token.to_le_bytes());
        packet
    }

    #[test]
    fn v32_io_native_invalid_remains_primary_when_real_rollback_cleanup_fails() {
        let mut connection = Connection::open_in_memory().unwrap();
        let mut provider = Provider::<String>::new(&mut connection);
        // HIA has selected GENERATION_STATEMENT before announcing cleanup. A
        // real failing cleanup operation must not occupy its primary slot.
        ok(&mut provider, 13, &[], &[]);
        let secondary = provider.invoke(7, b"ROLLBACK").unwrap();
        assert_eq!(secondary.len(), 16);
        assert_ne!(word(&secondary, 0).unwrap(), 0);
        assert_eq!(word(&secondary, 8).unwrap(), 3);
        assert!(provider.retained_status().is_none());
        let mut finished = provider.finish();
        assert!(finished.cleanup_started);
        assert!(!finished.lifecycle_clean());
        assert!(finished.entry_autocommit && finished.exit_autocommit);
        assert!(!finished.abandoned_transaction);
        assert!(matches!(
            &finished.secondary.as_ref().unwrap().cause,
            RetainedCause::Store(StoreError::SqliteFailure(..))
        ));
        let original = crate::errors::decode_error::<String>(
            &primary_packet(1, 44, 0),
            &mut finished.retained,
        )
        .unwrap();
        assert!(matches!(
            original.error,
            crate::errors::DecodedError::Invalid("GENERATION_STATEMENT")
        ));
        assert_eq!(
            finished.secondary.as_ref().unwrap().token,
            word(&secondary, 0).unwrap()
        );
    }

    #[test]
    fn v32_io_original_store_remains_primary_when_real_rollback_cleanup_fails() {
        let mut connection = Connection::open_in_memory().unwrap();
        let mut provider = Provider::<String>::new(&mut connection);
        select(&mut provider, "SELECT 'text' AS sequence");
        let primary = provider.invoke(5, &request(&[0, 0, 2], &[])).unwrap();
        let primary_token = word(&primary, 0).unwrap();
        ok(&mut provider, 13, &[], &[]);
        let secondary = provider.invoke(7, b"ROLLBACK").unwrap();
        let secondary_token = word(&secondary, 0).unwrap();
        assert_ne!(primary_token, secondary_token);
        assert_eq!(word(&secondary, 8).unwrap(), 3);
        assert_eq!(provider.retained_status(), Some((primary_token, 3)));
        ok(&mut provider, 8, &[0], &[]);
        let mut finished = provider.finish();
        assert!(!finished.lifecycle_clean());
        let original = crate::errors::decode_error::<String>(
            &primary_packet(3, 0, primary_token),
            &mut finished.retained,
        )
        .unwrap();
        assert!(matches!(original.error,
            crate::errors::DecodedError::Store(StoreError::InvalidColumnType(0, name, Type::Text))
                if name == "sequence"));
        let secondary = finished.secondary.unwrap();
        assert_eq!(secondary.token, secondary_token);
        assert!(matches!(
            secondary.cause,
            RetainedCause::Store(StoreError::SqliteFailure(..))
        ));
    }

    #[test]
    fn v32_io_active_transaction_observation_does_not_consume_or_replace_its_original_primary() {
        for kind in [1u32, 3] {
            let mut connection = Connection::open_in_memory().unwrap();
            connection
                .execute_batch("CREATE TABLE data(value)")
                .unwrap();
            let mut provider = Provider::<String>::new(&mut connection);
            ok(
                &mut provider,
                7,
                &[],
                b"BEGIN IMMEDIATE; INSERT INTO data VALUES (1)",
            );
            let token = if kind == 3 {
                select(&mut provider, "SELECT 'text' AS sequence");
                let failed = provider.invoke(5, &request(&[0, 0, 2], &[])).unwrap();
                word(&failed, 0).unwrap()
            } else {
                0
            };
            ok(&mut provider, 13, &[], &[]);
            // Deliberately abandon a still-active call-created transaction to
            // verify the independent failure observation and emergency cleanup.
            let mut finished = provider.finish();
            assert!(finished.abandoned_transaction);
            assert!(finished.entry_autocommit);
            assert!(!finished.exit_autocommit);
            assert!(!finished.lifecycle_clean());
            assert!(finished.cleanup_error.is_none());
            let detail = if kind == 1 { 44 } else { 0 };
            let original = crate::errors::decode_error::<String>(
                &primary_packet(kind, detail, token),
                &mut finished.retained,
            )
            .unwrap();
            match original.error {
                crate::errors::DecodedError::Invalid(reason) => {
                    assert_eq!(kind, 1);
                    assert_eq!(reason, "GENERATION_STATEMENT");
                }
                crate::errors::DecodedError::Store(StoreError::InvalidColumnType(
                    0,
                    name,
                    Type::Text,
                )) => {
                    assert_eq!(kind, 3);
                    assert_eq!(name, "sequence");
                }
                other => panic!("cleanup changed the original primary: {other:?}"),
            }
            assert!(connection.is_autocommit());
            assert_eq!(
                connection
                    .query_row("SELECT COUNT(*) FROM data", [], |r| r.get::<_, u64>(0))
                    .unwrap(),
                0
            );
        }
    }
}
