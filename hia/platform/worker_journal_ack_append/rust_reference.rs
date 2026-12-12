#![allow(dead_code, unexpected_cfgs, unused_imports)]
use anyhow::{Error, Result};
use serde::{Deserialize, Serialize};
use std::ffi::OsString;
use std::io::{self, Read, Write};
use std::os::unix::ffi::OsStringExt;
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};
include_original_ack_type!();
include_original_ack_calls!();
include_observer_decode!();
mod worker_journal;
include_original_error_classifier!();
unsafe extern "C" {
    fn trnm_clock_fixture_set(mode:u64,seconds:i64,nanos:i64,error:i32);
    fn trnm_clock_fixture_calls()->u64;
}
fn bad_protocol()->! {std::process::exit(64)}
fn resource_failure()->! {std::process::exit(71)}
fn main()->Result<(),Box<dyn std::error::Error>> {
    if std::env::args_os().count()!=1 {bad_protocol()}
    let mut input=io::BufReader::new(io::stdin().lock());
    let mut output=io::BufWriter::new(io::stdout().lock());
    loop {
        let mut header=[0u8;48];
        loop {match input.read(&mut header[..1]) {
            Ok(0)=>return Ok(()),Ok(1)=>break,
            Err(e) if e.kind()==io::ErrorKind::Interrupted=>continue,_=>bad_protocol(),
        }}
        if input.read_exact(&mut header[1..]).is_err(){bad_protocol()}
        let w:Vec<u64>=header.chunks_exact(8).map(|x|u64::from_le_bytes(x.try_into().unwrap())).collect();
        if w[0]>2 {bad_protocol()}
        let length=w[4].checked_add(w[5]).filter(|n|*n<i64::MAX as u64).unwrap_or_else(||resource_failure()) as usize;
        let mut bytes=Vec::new();if bytes.try_reserve_exact(length).is_err(){resource_failure()}
        bytes.resize(length,0);if input.read_exact(&mut bytes).is_err(){bad_protocol()}
        let path_length=w[4] as usize;
        let path=PathBuf::from(OsString::from_vec(bytes[..path_length].to_vec()));
        let rec=decode(&bytes[path_length..]).unwrap_or_else(||bad_protocol());
        unsafe {trnm_clock_fixture_set(w[0],w[1] as i64,w[2] as i64,w[3] as i32)};
        // Only the unchanged complete original append_ack performs this operation.
        let observed=std::panic::catch_unwind(std::panic::AssertUnwindSafe(||
            append_ack(&path,rec.task_id,&rec.status,rec.commit_tx_hash.clone(),
                       rec.reveal_tx_hash.clone(),rec.reason_code.clone(),rec.run_id.clone())));
        let clock_calls=unsafe{trnm_clock_fixture_calls()};
        let mut result=[0u64;20];result[0]=u64::from_le_bytes(*b"WJAAO01\0");
        let status=match observed {
            Err(_)=>{result[1]=1;(11u64<<32)|1},
            Ok(outcome)=>{
                // A second unchanged now_ms call observes the fixed supplied timespec.
                // Its call is excluded from the already captured operation call count.
                // This observer performs no second append and cannot supply its result.
                let observed_ms=now_ms();
                let observed_rec=AckRecord{ts_unix_ms:observed_ms,..rec};
                result[1]=3;result[2]=serde_json::to_string(&observed_rec)?.len() as u64;
                result[4]=u64::from_le_bytes(*b"WWCLKR01");result[5]=3;
                result[7]=w[1];result[8]=w[2];result[9]=observed_ms as u64;result[10]=(observed_ms>>64) as u64;
                let mut detail=[0u64;8];detail[0]=u64::from_le_bytes(*b"WJAPP01\0");
                let code=match outcome{Ok(())=>0,Err(error)=>classify(error,&mut detail)};
                result[12..].copy_from_slice(&detail);code
            },
        };
        for word in [u64::from_le_bytes(*b"WJAAN01\0"),status].iter().chain(result.iter()).chain(std::iter::once(&clock_calls)) {
            output.write_all(&word.to_le_bytes())?;
        }
        output.flush()?;
    }
}
