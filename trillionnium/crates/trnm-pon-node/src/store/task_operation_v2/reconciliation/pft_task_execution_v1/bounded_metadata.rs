//! Checked namespace reads on the original metadata owner.
//!
//! UTF-8 uses two primary-key ranges in one read snapshot. A matching BLOB key
//! is invalid, so it is rejected rather than merged with valid TEXT history.
//! Projection guards run in SQL before values reach Rust. This bounds returned
//! and retained fields; it does not bound SQLite's index-page/overflow reads or
//! make a global engine-memory, I/O or latency claim.
use crate::{ensure, Result};
use rusqlite::{params, Connection, Transaction, TransactionBehavior};

#[derive(Clone, Copy)]
pub(super) struct ReadSpec {
    pub namespace: &'static str,
    pub max_key_bytes: usize,
    pub max_value_bytes: usize,
    pub max_rows: usize,
    pub key_error: &'static str,
    pub value_error: &'static str,
    pub capacity_error: &'static str,
}

pub(super) type CheckedRow = (String, usize, Vec<u8>, String, usize, Vec<u8>);

// CASE is deliberately nested: wrong value types never reach length(value),
// whose TEXT semantics could read/return bytes unrelated to the BLOB limit.
const PROJECTION: &str = "typeof(key),octet_length(key),\
CASE WHEN typeof(key)='text' THEN CASE WHEN octet_length(key)<=?1 \
THEN CAST(key AS BLOB) ELSE X'' END ELSE X'' END,\
typeof(value),CASE WHEN typeof(value)='blob' THEN length(value) ELSE 0 END,\
CASE WHEN typeof(value)='blob' THEN CASE WHEN length(value)<=?2 \
THEN value ELSE X'' END ELSE X'' END";

// Node validates the original schema, which owns this BINARY primary-key index.
// Requiring it prevents a missing/unusable index from silently becoming a scan.
const BLOB_PROBE: &str = "SELECT EXISTS(SELECT 1 FROM metadata \
INDEXED BY sqlite_autoindex_metadata_1 \
WHERE key>=CAST(?1 AS BLOB) AND key<CAST(?2 AS BLOB) \
AND typeof(key)='blob' LIMIT 1)";

fn text_sql() -> String {
    format!(
        "SELECT {PROJECTION} FROM metadata INDEXED BY sqlite_autoindex_metadata_1 \
         WHERE key COLLATE BINARY>=?3 AND key COLLATE BINARY<?4 \
         AND typeof(key)='text' \
         AND CASE WHEN octet_length(key)>?1 THEN 1 \
         ELSE CAST(key AS TEXT) GLOB ?5 END \
         ORDER BY key LIMIT ?6"
    )
}

// In UTF-16 a matching TEXT key necessarily contains zero bytes in its ASCII
// namespace when cast to BLOB. It cannot equal an original canonical key. A
// matching BLOB key is already an invalid type. Therefore only an empty match
// set can pass the original domain readers. Preserve that case with the exact
// original predicate, without projecting values or ordering raw keys. This
// conservative path still scans global keys and may read/convert whole keys.
const FOREIGN_ENCODING_PROBE: &str = "SELECT EXISTS(SELECT 1 FROM metadata \
WHERE CAST(key AS TEXT) GLOB ?1 LIMIT 1)";

pub(super) fn read(db: &Connection, spec: ReadSpec) -> Result<Vec<CheckedRow>> {
    read_with_boundary(db, spec, || Ok(()))
}

fn read_with_boundary(
    db: &Connection,
    spec: ReadSpec,
    after_probe: impl FnOnce() -> Result<()>,
) -> Result<Vec<CheckedRow>> {
    ensure(
        spec.namespace.is_ascii()
            && spec.namespace.ends_with(':')
            && !spec
                .namespace
                .bytes()
                .any(|b| matches!(b, 0 | b'*' | b'?' | b'[' | b']')),
        "PFT_METADATA_NAMESPACE_CONFIG",
    )?;
    let limit = spec
        .max_rows
        .checked_add(1)
        .ok_or("PFT_METADATA_NAMESPACE_CONFIG")?;
    let mut upper = spec.namespace[..spec.namespace.len() - 1].to_owned();
    upper.push(';');
    let pattern = format!("{}*", spec.namespace);

    // Public history reads and atomic writers already own a transaction.
    // Cold-open/pre-write callers also use this reader in autocommit mode; only
    // those calls acquire a local Deferred snapshot. Never commit the caller's
    // transaction, and let an owned transaction roll back on every early error.
    let owned = if db.is_autocommit() {
        Some(Transaction::new_unchecked(
            db,
            TransactionBehavior::Deferred,
        )?)
    } else {
        None
    };
    let encoding: String = db.query_row("PRAGMA encoding", [], |row| row.get(0))?;
    let utf8 = encoding.eq_ignore_ascii_case("UTF-8");
    if !utf8 {
        let found: bool = db.query_row(FOREIGN_ENCODING_PROBE, [&pattern], |row| row.get(0))?;
        ensure(!found, spec.key_error)?;
        after_probe()?;
        if let Some(tx) = owned {
            tx.commit()?;
        }
        return Ok(Vec::new());
    }
    {
        // With a fixed ASCII literal prefix and the original BINARY order,
        // [prefix, successor(prefix)) contains exactly its UTF-8 byte prefix.
        // Every matching BLOB key is invalid under the existing reader contract.
        // This probe returns a scalar and never projects any key or value.
        let blob_key: bool =
            db.query_row(BLOB_PROBE, params![spec.namespace, upper], |row| row.get(0))?;
        ensure(!blob_key, spec.key_error)?;
    }
    after_probe()?;
    let sql = text_sql();
    let mut query = db.prepare(&sql)?;
    let mut rows = query.query(params![
        spec.max_key_bytes,
        spec.max_value_bytes,
        spec.namespace,
        upper,
        pattern,
        limit,
    ])?;
    let mut checked = Vec::new();
    while let Some(row) = rows.next()? {
        ensure(checked.len() < spec.max_rows, spec.capacity_error)?;
        let key_kind: String = row.get(0)?;
        ensure(key_kind == "text", spec.key_error)?;
        let key_length: usize = row.get(1)?;
        ensure(key_length <= spec.max_key_bytes, spec.key_error)?;
        let key_raw: Vec<u8> = row.get(2)?;
        ensure(
            key_raw.len() == key_length && key_raw.is_ascii() && !key_raw.contains(&0),
            spec.key_error,
        )?;
        let value_kind: String = row.get(3)?;
        ensure(value_kind == "blob", spec.value_error)?;
        let value_length: usize = row.get(4)?;
        ensure(value_length <= spec.max_value_bytes, spec.value_error)?;
        let raw: Vec<u8> = row.get(5)?;
        ensure(raw.len() == value_length, spec.value_error)?;
        checked.push((key_kind, key_length, key_raw, value_kind, value_length, raw));
    }
    drop(rows);
    drop(query);
    if let Some(tx) = owned {
        tx.commit()?;
    }
    Ok(checked)
}

#[cfg(test)]
mod tests;
