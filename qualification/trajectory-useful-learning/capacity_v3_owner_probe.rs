//! Synthetic cold-start probe for the existing native checkpoint library.
//! Test transport only. No listeners, production custody or authority flags.
#![forbid(unsafe_code)]

use std::{
    env,
    error::Error,
    io::{self, Read, Write},
    process,
};
use trnm_checkpoint_store::{
    read_external_journal_checkpoint_v1, write_new_external_journal_checkpoint_v1,
    ExternalCheckpointAuthorityErrorV2, ExternalCheckpointAuthorityV2,
};
use trnm_checkpoint_types::{ExternalCheckpointV2, EXTERNAL_CHECKPOINT_RECORD_BYTES_V2 as SIZE};

fn parse(raw: &[u8]) -> Result<ExternalCheckpointV2, &'static str> {
    ExternalCheckpointV2::decode_canonical_exact(raw).map_err(|_| "invalid native checkpoint")
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = env::args().collect();
    if args.len() == 4 && args[1] == "register" {
        let authority = ExternalCheckpointAuthorityV2::register_new(&args[2])?;
        write_new_external_journal_checkpoint_v1(&args[3], authority.journal_checkpoint_v1()?)?;
        return Ok(());
    }
    if args.len() < 4 {
        return Err("missing authority or independent checkpoint".into());
    }
    let previous = read_external_journal_checkpoint_v1(&args[3])?;
    let mut authority =
        ExternalCheckpointAuthorityV2::reopen_with_external_checkpoint(&args[2], previous)?;
    let mut raw = Vec::new();
    io::stdin()
        .take((2 * SIZE + 1) as u64)
        .read_to_end(&mut raw)?;
    match args[1].as_str() {
        "load" if args.len() == 4 => {
            let scope = raw.try_into().map_err(|_| "scope length")?;
            if let Some(value) = authority.load_checked(scope)? {
                io::stdout().write_all(&value.encode_canonical())?;
            }
        }
        mode @ ("cas" | "exit-before-export" | "exit-after-export") if args.len() == 5 => {
            let (expected, target) = match raw.len() {
                SIZE => (None, parse(&raw)?),
                n if n == 2 * SIZE => (Some(parse(&raw[..SIZE])?), parse(&raw[SIZE..])?),
                _ => return Err("wrong compare length".into()),
            };
            match authority.compare_and_advance_checked(expected, target) {
                Err(ExternalCheckpointAuthorityErrorV2::CompareFailed) => process::exit(75),
                Err(error) => return Err(error.into()),
                Ok(()) => {}
            }
            if mode == "exit-before-export" {
                process::exit(81);
            }
            let next = authority.journal_checkpoint_v1()?;
            if previous.record_count().checked_add(1) != Some(next.record_count()) {
                return Err("unexpected journal advance".into());
            }
            write_new_external_journal_checkpoint_v1(&args[4], next)?;
            if mode == "exit-after-export" {
                process::exit(82);
            }
        }
        _ => return Err("unknown operation or wrong arguments".into()),
    }
    Ok(())
}
