// Private locked-SQLite fixture, not linked into the Node crate.
#![allow(dead_code)]
use rusqlite::{params, Connection, OpenFlags, OptionalExtension, TransactionBehavior};
use rusqlite::types::ValueRef;
use serde::Serialize;
use serde_json::{json, Value};
use std::error::Error as _;
use std::ffi::{c_char,c_int,c_void,CString};
use std::io::{self,Read};
use std::os::unix::ffi::OsStrExt as _;
use std::sync::OnceLock;
use std::sync::atomic::{AtomicUsize,Ordering};

#[path = "frozen_error.rs"]
mod error;
use error::Error;
type Result<T>=std::result::Result<T,Error>;
type Hash=[u8;32];
struct Node<'a> { db:&'a Connection }
include!("frozen_native_delta.rs");

type Gate=unsafe extern "C" fn(*const u8,u64,*mut u8,u64,*mut u8,u64)->u64;
static GATE:OnceLock<Gate>=OnceLock::new();
static CALLS:AtomicUsize=AtomicUsize::new(0);
unsafe extern "C" {
    fn dlopen(path:*const c_char,mode:c_int)->*mut c_void;
    fn dlsym(handle:*mut c_void,name:*const c_char)->*mut c_void;
}

fn native_kv_projection(detach:bool,actual:Option<Vec<u8>>,before:Option<Vec<u8>>,
                        after:Option<Vec<u8>>)->Result<Option<Vec<u8>>> {
    let mut input=Vec::from(*b"KDA1");
    input.push(u8::from(detach));
    let parts=[actual.as_deref(),before.as_deref(),after.as_deref()];
    for part in &parts {
        input.extend(part.map_or(u16::MAX,|x|u16::try_from(x.len()).unwrap()).to_le_bytes());
    }
    for part in parts.into_iter().flatten() { input.extend_from_slice(part); }
    let saved=input.clone();
    let mut out=[0xac;4096];
    let mut scratch=[0x3f;9];
    // The isolated test runner uses the exact verified ELF ABI. It supplies
    // only preloaded bounded values, never the Connection or write authority.
    let result=unsafe {
        GATE.get().unwrap()(input.as_ptr(),input.len() as u64,out.as_mut_ptr(),out.len() as u64,
                            scratch.as_mut_ptr(),scratch.len() as u64)
    };
    assert_eq!(input,saved);
    assert_eq!(scratch,[0x3f;9]);
    CALLS.fetch_add(1,Ordering::Relaxed);
    match result {
        0 => { assert_eq!(out,[0xac;4096]); Ok(None) }
        1..=4097 => {
            let n=usize::try_from(result-1).unwrap();
            assert!(out[n..].iter().all(|b|*b==0xac));
            Ok(Some(out[..n].to_vec()))
        }
        65536 => {
            assert_eq!(out,[0xac;4096]);
            Err(Error::from("UNDO_ROOT").local_integrity())
        }
        _ => panic!("unexpected HIA projection result: {result}"),
    }
}

fn view(db:&Connection,slot:u64)->Result<Vec<(String,Value)>> {
    let mut stmt=db.prepare("SELECT key,value FROM kv WHERE slot=? ORDER BY key")?;
    let typed=stmt.query_map([slot],|row| {
        let v=match row.get_ref(1)? {
            ValueRef::Null=>json!(["null"]),
            ValueRef::Integer(n)=>json!(["integer",n]),
            ValueRef::Real(f)=>json!(["real-bits",f.to_bits()]),
            ValueRef::Text(t)=>json!(["text",t]),
            ValueRef::Blob(b)=>json!(["blob",b]),
        };
        Ok((row.get(0)?,v))
    })?.collect::<rusqlite::Result<Vec<_>>>()?;
    Ok(typed)
}

fn main()->std::result::Result<(),Box<dyn std::error::Error>> {
    let mut args=std::env::args_os().skip(1);
    let path=args.next().unwrap();
    if let Some(lib)=args.next() {
        let name=CString::new(lib.as_os_str().as_bytes())?;
        let gate=unsafe {
            let handle=dlopen(name.as_ptr(),2);
            assert!(!handle.is_null());
            let f=dlsym(handle,c"f0".as_ptr());
            assert!(!f.is_null());
            std::mem::transmute::<*mut c_void,Gate>(f)
        };
        GATE.set(gate).unwrap();
    }
    assert!(args.next().is_none());
    let mut request=String::new();
    io::stdin().read_to_string(&mut request)?;
    let cases:Vec<(u8,u64,bool,Option<usize>)>=serde_json::from_str(&request)?;
    let mut outcomes=Vec::new();
    for (marker,slot,detach,stop) in cases {
        let mut writer=Connection::open(&path)?;
        writer.execute_batch("PRAGMA wal_autocheckpoint=0;")?;
        assert_eq!(writer.query_row("PRAGMA journal_mode",[],|r|r.get::<_,String>(0))?,"wal");
        let reader=Connection::open_with_flags(&path,OpenFlags::SQLITE_OPEN_READ_ONLY)?;
        let before=view(&reader,slot)?;
        let tx=writer.transaction_with_behavior(TransactionBehavior::Immediate)?;
        let owner=Node {db:&tx};
        let mut progress_count=0;
        let mut progress=|| {
            progress_count+=1;
            if Some(progress_count)==stop {
                return Err(Error::from("PRIVATE_DELTA_FIXTURE_CANCELLED"));
            } Ok(())
        };
        let old=CALLS.load(Ordering::Relaxed);
        let result=if GATE.get().is_some() {
            owner.apply_candidate([marker;32],slot,detach,&mut progress)
        } else {
            owner.apply_delta_with_progress([marker;32],slot,detach,&mut progress)
        };
        let staged=view(&tx,slot)?;
        assert_eq!(view(&reader,slot)?,before);
        let status=match result {
            Ok(())=>{ tx.commit()?; assert_eq!(view(&reader,slot)?,staged);json!({"commit":true}) }
            Err(e)=>{ tx.rollback()?;assert_eq!(view(&reader,slot)?,before);
                      json!({"message":e.to_string(),"kind":format!("{:?}",e.kind()),
                              "code":e.code().map(|c|c.as_str()),"source":e.source().map(ToString::to_string)}) }
        };
        drop(reader);
        drop(writer);
        let cold=Connection::open_with_flags(&path,OpenFlags::SQLITE_OPEN_READ_ONLY)?;
        let reopened=view(&cold,slot)?;
        assert_eq!(reopened,if status.get("commit").is_some(){staged.clone()}else{before.clone()});
        assert_eq!(cold.total_changes(),0);
        outcomes.push(json!({
            "block":marker,"slot":slot,"detach":detach,"before":before,"staged":staged,"reopened":reopened,
            "status":status,"progress":progress_count,"native_calls":CALLS.load(Ordering::Relaxed)-old
        }));
    }
    println!("{}",json!(outcomes));
    Ok(())
}
