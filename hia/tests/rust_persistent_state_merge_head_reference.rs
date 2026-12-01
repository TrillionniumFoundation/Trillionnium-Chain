//! Fixture-only bridge for the original retained State write/read loops.
#![allow(dead_code)]
use rusqlite::{params, Connection, OpenFlags, TransactionBehavior};
use serde::Serialize;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::error::Error as _;
use std::ffi::{c_char, c_int, c_void, CString};
use std::io::{self, Read};
use std::os::unix::ffi::OsStrExt;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::OnceLock;

#[path = "frozen_error.rs"]
mod error;
use error::Error;
type Hash = [u8; 32];
type Result<T> = std::result::Result<T, Error>;
include!("frozen_native_delta.rs");

type Gate = unsafe extern "C" fn(*const u8, u64, *mut u8, u64, *mut u8, u64) -> u64;
static GATE: OnceLock<Gate> = OnceLock::new();
static CALLS: AtomicUsize = AtomicUsize::new(0);
static NATIVE_GATE: OnceLock<Gate> = OnceLock::new();
static NATIVE_CALLS: AtomicUsize = AtomicUsize::new(0);
unsafe extern "C" {
    fn dlopen(path: *const c_char, flags: c_int) -> *mut c_void;
    fn dlsym(handle: *mut c_void, name: *const c_char) -> *mut c_void;
}

fn persistent_head(left: Option<&str>, right: Option<&str>) -> u64 {
    let mut input = Vec::from(*b"SMH1");
    for part in [left, right] {
        let length = part.map_or(u16::MAX, |p| u16::try_from(p.len()).unwrap());
        input.extend(length.to_le_bytes());
    }
    for part in [left, right].into_iter().flatten() {
        input.extend(part.as_bytes());
    }
    let saved = input.clone();
    let mut output = [0x9a; 7];
    let mut scratch = [0xce; 11];
    // The held stock ELF only borrows the typed keys: no database handle,
    // values, writer or commit token crosses the byte ABI.
    let code = unsafe {
        GATE.get().unwrap()(input.as_ptr(), input.len() as u64,
            output.as_mut_ptr(), output.len() as u64,
            scratch.as_mut_ptr(), scratch.len() as u64)
    };
    assert_eq!(input,saved);
    assert_eq!(output,[0x9a; 7]);
    assert_eq!(scratch,[0xce; 11]);
    CALLS.fetch_add(1, Ordering::Relaxed);
    code
}

fn rows(conn: &Connection, id: Hash) -> Result<Vec<Delta>> {
    let mut stmt = conn.prepare("SELECT key,before,after FROM deltas WHERE block=? ORDER BY key")?;
    let collected = stmt.query_map([id.as_slice()], |row| {
        Ok((row.get(0)?, row.get(1)?, row.get(2)?))
    })?.collect::<rusqlite::Result<Vec<_>>>()?;
    Ok(collected)
}

fn load_gate(path: &std::ffi::OsStr) -> Gate {
    let file = CString::new(path.as_bytes()).expect("fixture library path");
    // This isolated process keeps exact selected stock ELFs resident.
    unsafe {
        let handle = dlopen(file.as_ptr(), 2); // RTLD_NOW, local symbols.
        assert!(!handle.is_null());
        let entry = dlsym(handle, c"f0".as_ptr());
        assert!(!entry.is_null());
        std::mem::transmute::<*mut c_void, Gate>(entry)
    }
}

fn read_receipt(conn: &Connection, id: Hash) -> Result<Value> {
    let mut progress_calls = 0;
    let mut read = Vec::new();
    let mut progress = || { progress_calls += 1; Ok(()) };
    let mut visit = |row: Delta| { read.push(row); Ok(()) };
    let count = if NATIVE_GATE.get().is_some() {
        visit_deltas_with_native_gate(conn, id, &mut progress, &mut visit)?
    } else {
        visit_deltas(conn, id, &mut progress, &mut visit)?
    };
    assert_eq!(count, read.len());
    let digest = format!("{:x}", Sha256::digest(canonical(&(id, &read))?));
    Ok(json!({"rows":read,"count":count,"progress":progress_calls,"ordered_sha256":digest}))
}

fn cold_receipt(path: &std::path::Path, id: Hash) -> Result<Value> {
    let db = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_ONLY)?;
    db.execute_batch("PRAGMA query_only=ON")?;
    let tx = db.unchecked_transaction()?;
    let receipt = read_receipt(&tx, id)?;
    tx.rollback()?;
    assert_eq!(db.total_changes(), 0);
    Ok(receipt)
}

fn main() -> std::result::Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    let path = std::path::Path::new(args.first().expect("fixture database"));
    let mut request = String::new();
    io::stdin().read_to_string(&mut request)?;

    let cold = args.get(1).is_some_and(|mode| mode == "--cold-read");
    if cold {
        assert!(args.len() == 2 || args.len() == 3);
        if args.len() == 3 {
            NATIVE_GATE.set(load_gate(&args[2])).unwrap();
        }
        let markers: Vec<u8> = serde_json::from_str(&request)?;
        let mut observed = Vec::new();
        for marker in markers {
            observed.push(json!({"block":marker,"receipt":cold_receipt(path,[marker;32])?}));
        }
        println!("{}",json!({"observed":observed,"native_reads":NATIVE_CALLS.load(Ordering::Relaxed)}));
        return Ok(());
    }
    assert!(args.len() == 1 || args.len() == 3);
    if args.len() == 3 {
        GATE.set(load_gate(&args[1])).unwrap();
        NATIVE_GATE.set(load_gate(&args[2])).unwrap();
    }

    let cases: Vec<(u8, State, State, Option<usize>)> = serde_json::from_str(&request)?;
    let mut observations = Vec::new();
    for (marker, prior, after, stop) in cases {
        let id = [marker; 32];
        let mut writer = Connection::open(path)?;
        writer.execute_batch("PRAGMA wal_autocheckpoint=0;")?;
        let mode: String = writer.query_row("PRAGMA journal_mode", [], |row| row.get(0))?;
        assert_eq!(mode, "wal");
        let reader = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_ONLY)?;
        let visible_before = rows(&reader, id)?;
        let tx = writer.transaction_with_behavior(TransactionBehavior::Immediate)?;
        let mut progress_values = Vec::new();
        let mut progress = |point| {
            let ExecutionProgress::PersistenceDelta { index } = point else { panic!("fixture scope") };
            progress_values.push(index);
            if stop == Some(index) {
                return Err(Error::from("PERSISTENT_DELTA_FIXTURE_CANCELLED"));
            }
            Ok(())
        };
        let old_writes = CALLS.load(Ordering::Relaxed);
        let old_reads = NATIVE_CALLS.load(Ordering::Relaxed);
        let result = if GATE.get().is_some() {
            write_candidate(&tx, id, &prior, &after, &mut progress)
        } else {
            write_original(&tx, id, &prior, &after, &mut progress)
        };
        let staged = rows(&tx, id)?;
        // The exact stored-delta decoder sees bytes after the original insert,
        // within this same open writer transaction. An outside read sees only
        // the prior commit. Neither receipt can decide whether to commit.
        let staged_readback = read_receipt(&tx, id)?;
        let outside_before_commit = read_receipt(&reader, id)?;
        assert_eq!(staged_readback["rows"],json!(staged));
        assert_eq!(outside_before_commit["rows"],json!(visible_before));
        let (status, final_rows) = match result {
            Ok(inserted) => {
                tx.commit()?;
                assert_eq!(rows(&reader, id)?, staged);
                (json!({"inserted":inserted}), &staged)
            }
            Err(error) => {
                tx.rollback()?;
                assert_eq!(rows(&reader, id)?, visible_before);
                (json!({"message":error.to_string(), "kind":format!("{:?}",error.kind()),
                        "code":error.code().map(|code|code.as_str()),
                        "source":error.source().map(ToString::to_string)}), &visible_before)
            }
        };
        drop(reader);
        drop(writer);
        let cold_after_close = cold_receipt(path,id)?;
        assert_eq!(cold_after_close["rows"],json!(final_rows));
        let correlation = format!("{:x}",Sha256::digest(canonical(&(
            id, &status, &progress_values, &staged_readback, &outside_before_commit, &cold_after_close
        ))?));
        observations.push(json!({
            "block":marker,"before":visible_before,"staged":staged,"fresh":final_rows,
            "status":status,"progress":progress_values,
            "native_calls":CALLS.load(Ordering::Relaxed)-old_writes,
            "native_reads":NATIVE_CALLS.load(Ordering::Relaxed)-old_reads,
            "staged_readback":staged_readback,"outside_readback":outside_before_commit,
            "reopened_readback":cold_after_close,"correlation_sha256":correlation,
        }));
    }
    let reader = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_ONLY)?;
    let integrity: String = reader.query_row("PRAGMA integrity_check", [], |row| row.get(0))?;
    assert_eq!(integrity, "ok");
    assert_eq!(reader.total_changes(),0);
    println!("{}",json!(observations));
    Ok(())
}
