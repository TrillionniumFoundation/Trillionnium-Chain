// The frozen module contains the entire original SQL/read/canonical validation,
// plus a candidate built from it with only the relational gate substituted.
#![allow(dead_code)]

use rusqlite::{Connection, OpenFlags};
use serde::Serialize;
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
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
static NATIVE_GATE: OnceLock<Gate> = OnceLock::new();
static NATIVE_CALLS: AtomicUsize = AtomicUsize::new(0);

// Keep the independently qualified shared object resident for the lifetime of
// this isolated fixture process. It receives read-only row bytes, never a DB
// connection, file path, callback or capability to modify persistent data.
unsafe extern "C" {
    fn dlopen(path: *const c_char, flags: c_int) -> *mut c_void;
    fn dlsym(handle: *mut c_void, name: *const c_char) -> *mut c_void;
}

fn native_row_gate(previous: Option<&str>, row: &Delta, count: usize) -> bool {
    fn len(value: Option<&[u8]>) -> [u8; 2] {
        value.map_or(u16::MAX, |x| u16::try_from(x.len()).unwrap()).to_le_bytes()
    }
    let carried = previous.map(str::as_bytes);
    let key = row.0.as_bytes();
    let before = row.1.as_deref();
    let after = row.2.as_deref();
    let mut packet = Vec::from(*b"TDY1");
    packet.extend(u32::try_from(count).unwrap().to_le_bytes());
    packet.extend(len(carried));
    packet.extend(len(Some(key)));
    packet.extend(len(before));
    packet.extend(len(after));
    for value in [carried, Some(key), before, after].into_iter().flatten() {
        packet.extend_from_slice(value);
    }
    let saved = packet.clone();
    let mut output = [0xa5; 7];
    let mut scratch = [0x8f; 11];
    let gate = NATIVE_GATE.get().unwrap();
    // The exact verified byte ABI accepts three independently allocated,
    // non-overlapping spans. The original SQL owner still owns database access.
    let returned = unsafe {
        gate(packet.as_ptr(), packet.len() as u64, output.as_mut_ptr(),
             output.len() as u64, scratch.as_mut_ptr(), scratch.len() as u64)
    };
    assert_eq!(packet, saved);
    assert_eq!(output, [0xa5; 7]);
    assert_eq!(scratch, [0x8f; 11]);
    NATIVE_CALLS.fetch_add(1, Ordering::Relaxed);
    match returned {
        0 => true,
        2 => false,
        _ => panic!("Unexpected native ABI or row gate status {returned}"),
    }
}

fn main() -> std::result::Result<(), Box<dyn std::error::Error>> {
    let mut args = std::env::args_os().skip(1);
    let path = args.next().expect("fixture database");
    if let Some(library) = args.next() {
        let library = CString::new(library.as_os_str().as_bytes())?;
        let gate = unsafe {
            let handle = dlopen(library.as_ptr(), 2); // RTLD_NOW, local symbols.
            assert!(!handle.is_null());
            let entry = dlsym(handle, c"f0".as_ptr());
            assert!(!entry.is_null());
            std::mem::transmute::<*mut c_void, Gate>(entry)
        };
        NATIVE_GATE.set(gate).unwrap();
    }
    assert!(args.next().is_none());
    let mut request = String::new();
    io::stdin().read_to_string(&mut request)?;
    let cases: Vec<(u8, Option<usize>)> = serde_json::from_str(&request)?;
    let db = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_ONLY)?;
    db.execute_batch("PRAGMA query_only=ON;")?;
    let tx = db.unchecked_transaction()?;
    let mode: String = tx.query_row("PRAGMA journal_mode", [], |row| row.get(0))?;
    assert_eq!(mode, "wal");
    let mut observations = Vec::new();
    for (id, stop) in cases {
        let mut progress_calls = 0;
        let mut progress = || {
            progress_calls += 1;
            if Some(progress_calls) == stop {
                return Err(Error::from("NATIVE_DELTA_FIXTURE_CANCELLED"));
            }
            Ok(())
        };
        let mut visited = 0;
        let mut ordered = Sha256::new();
        let mut visit = |row: Delta| {
            let canonical = canonical(&row)?;
            ordered.update((canonical.len() as u64).to_le_bytes());
            ordered.update(canonical);
            visited += 1;
            Ok(())
        };
        let before_calls = NATIVE_CALLS.load(Ordering::Relaxed);
        let result = if NATIVE_GATE.get().is_some() {
            visit_deltas_with_native_gate(&tx, [id; 32], &mut progress, &mut visit)
        } else {
            visit_deltas(&tx, [id; 32], &mut progress, &mut visit)
        };
        let status = match result {
            Ok(count) => json!({"count": count}),
            Err(error) => json!({
                "message":error.to_string(),
                "kind":format!("{:?}",error.kind()),
                "code":error.code().map(|code|code.as_str()),
                "source":error.source().map(|source|source.to_string()),
            }),
        };
        observations.push(json!({
            "id":id, "progress":progress_calls, "visited":visited, "status":status,
            "ordered_sha256":format!("{:x}", ordered.finalize()),
            "native_calls":NATIVE_CALLS.load(Ordering::Relaxed)-before_calls,
        }));
    }
    tx.rollback()?;
    assert_eq!(db.total_changes(), 0);
    println!("{}", json!(observations));
    Ok(())
}
