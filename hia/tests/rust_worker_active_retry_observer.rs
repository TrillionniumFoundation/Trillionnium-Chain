//! Test-only observer compiled in two complete copies of the active Worker.

#![allow(unexpected_cfgs)]

#[cfg(any(worker_retry_hia, worker_decisions_hia))]
compile_error!("The independent active retry oracle must use the original profile");

use serde::Deserialize;
use serde_json::{json, Value};
use std::cell::{Cell, RefCell};
use std::io::Write;
use std::os::unix::process::ExitStatusExt;
use std::sync::atomic::{AtomicU64, Ordering};

static NATIVE_CALLS: AtomicU64 = AtomicU64::new(0);

#[cfg(trnm_hia_active_retry_candidate)]
unsafe extern "C" {
    #[link_name = "f0"]
    fn retry_native_entry(
        input: *const u8,
        input_len: u64,
        output: *mut u8,
        output_len: u64,
        scratch: *mut u8,
        scratch_len: u64,
    ) -> u64;
}

#[cfg(trnm_hia_active_retry_candidate)]
pub(crate) struct NativePolicy {
    pub(crate) delay_ms: u64,
    pub(crate) should_retry: bool,
}

#[cfg(trnm_hia_active_retry_candidate)]
pub(crate) fn native_policy(
    base_ms: u64,
    attempt: u32,
    limit: u32,
    retriable: bool,
) -> NativePolicy {
    let mut input = [0_u8; 17];
    input[..8].copy_from_slice(&base_ms.to_le_bytes());
    input[8..12].copy_from_slice(&attempt.to_le_bytes());
    input[12..16].copy_from_slice(&limit.to_le_bytes());
    input[16] = u8::from(retriable);
    let retained_input = input;
    let mut output = [0xa5_u8; 13];
    let mut scratch = [0x7d_u8; 17];
    // SAFETY: all three live arrays are disjoint and have the exact advertised
    // extents. The source-bound borrowed entry retains no pointer after return.
    let word = unsafe {
        retry_native_entry(
            input.as_ptr(),
            input.len() as u64,
            output.as_mut_ptr(),
            output.len() as u64,
            scratch.as_mut_ptr(),
            scratch.len() as u64,
        )
    };
    assert_eq!(word, 0, "native ABI or policy refusal");
    assert_eq!(input, retained_input, "native changed the borrowed request");
    assert_eq!(&output[9..], &[0xa5; 4], "native changed the output suffix");
    assert_eq!(scratch, [0x7d; 17], "native changed unused scratch");
    assert!(output[8] <= 1, "non-Boolean native retry result");
    NATIVE_CALLS.fetch_add(1, Ordering::SeqCst);
    NativePolicy {
        delay_ms: u64::from_le_bytes(output[..8].try_into().expect("eight delay bytes")),
        should_retry: output[8] == 1,
    }
}

#[derive(Deserialize)]
struct Case {
    label: String,
    limit: u32,
    base: u64,
    events: Vec<i32>,
}

#[derive(Deserialize)]
struct Corpus {
    backoff: Vec<(u64, u32)>,
    llm: Vec<Case>,
    transaction: Vec<Case>,
}

fn observe_llm(case: &Case) -> Value {
    let trace = RefCell::new(Vec::<Value>::new());
    let calls = Cell::new(0_usize);
    let before = NATIVE_CALLS.load(Ordering::SeqCst);
    let result = crate::run_llm_adapter_with_retry_inner(
        case.limit,
        case.base,
        || {
            let index = calls.get();
            let event = *case
                .events
                .get(index)
                .expect("unexpected extra LLM operation");
            calls.set(index + 1);
            trace.borrow_mut().push(json!(["operation", index, event]));
            match event {
                0 | 1 => Err(crate::AdapterError {
                    kind: if event == 0 {
                        crate::AdapterErrorKind::Retriable
                    } else {
                        crate::AdapterErrorKind::NonRetriable
                    },
                    context: format!("{}:failure:{index}:链\0  ", case.label),
                }),
                2 => Ok(serde_json::from_value::<crate::LlmAdapterResponse>(json!({
                    "output_text": format!("{}:response:{index}:é\0", case.label),
                    "provider_request_id": Some(""),
                    "provider": Some(" provider "),
                    "model": Some("模型"),
                    "adapter": None::<String>,
                    "agent_protocol": Some("agent-protocol"),
                    "compliance_profile": Some("compliance-profile")
                }))
                .expect("actual active Worker response type")),
                _ => panic!("forbidden LLM operation after its terminal boundary"),
            }
        },
        |duration| {
            trace
                .borrow_mut()
                .push(json!(["sleep", duration.as_millis()]));
        },
    );
    let result = match result {
        Ok(response) => json!({
            "ok": true,
            "output_text": response.output_text,
            "provider_request_id": response.provider_request_id,
            "provider": response.provider,
            "model": response.model,
            "adapter": response.adapter,
            "agent_protocol": response.agent_protocol,
            "compliance_profile": response.compliance_profile
        }),
        Err(error) => json!({
            "ok": false,
            "retriable": error.kind == crate::AdapterErrorKind::Retriable,
            "context": error.context
        }),
    };
    json!({
        "label": case.label,
        "result": result,
        "trace": trace.into_inner(),
        "native_calls": NATIVE_CALLS.load(Ordering::SeqCst) - before
    })
}

fn observe_transaction(case: &Case) -> Value {
    let trace = RefCell::new(Vec::<Value>::new());
    let calls = Cell::new(0_usize);
    let before = NATIVE_CALLS.load(Ordering::SeqCst);
    let result = crate::run_adapter_with_retry_inner(
        case.limit,
        case.base,
        || {
            let index = calls.get();
            let event = *case
                .events
                .get(index)
                .expect("unexpected extra transaction operation");
            calls.set(index + 1);
            trace.borrow_mut().push(json!(["operation", index, event]));
            if event == -1 {
                return Err(anyhow::anyhow!("{}:execution:{index}:链", case.label));
            }
            let status = match event {
                -15 => std::process::ExitStatus::from_raw(15),
                0 | 1 | 9 | 10 | 11 | 64 => std::process::ExitStatus::from_raw(event << 8),
                _ => panic!("forbidden transaction operation after its terminal boundary"),
            };
            let receipt = format!("{{\"tx_hash\":\"0x{:064x}\"}}", index + 1);
            let (stdout, stderr) = match index % 4 {
                0 => (receipt.into_bytes(), Vec::new()),
                1 => (vec![0xff, 0, b'x'], receipt.into_bytes()),
                2 => (Vec::new(), Vec::new()),
                _ => (receipt.into_bytes(), b"{\"tx_hash\":\"0xffff\"}".to_vec()),
            };
            Ok(std::process::Output {
                status,
                stdout,
                stderr,
            })
        },
        |duration| {
            trace
                .borrow_mut()
                .push(json!(["sleep", duration.as_millis()]));
        },
    );
    let result = match result {
        Ok(value) => json!({
            "returned": true,
            "ok": value.ok,
            "rc": value.rc,
            "tx_hash": value.tx_hash,
            "terminal": value.terminal
        }),
        Err(error) => json!({"returned": false, "error": format!("{error:#}")}),
    };
    json!({
        "label": case.label,
        "result": result,
        "trace": trace.into_inner(),
        "native_calls": NATIVE_CALLS.load(Ordering::SeqCst) - before
    })
}

#[test]
#[ignore = "requires explicit private corpus and output paths"]
fn observe_active_retry() {
    let input = std::env::var_os("TRNM_HIA_ACTIVE_RETRY_INPUT").expect("input path");
    let output = std::env::var_os("TRNM_HIA_ACTIVE_RETRY_OUTPUT").expect("output path");
    let corpus: Corpus =
        serde_json::from_slice(&std::fs::read(input).expect("read corpus")).expect("typed corpus");
    NATIVE_CALLS.store(0, Ordering::SeqCst);
    let backoff: Vec<Value> = corpus
        .backoff
        .iter()
        .map(|&(base, attempt)| {
            let before = NATIVE_CALLS.load(Ordering::SeqCst);
            let transaction = crate::backoff_delay_ms(base, attempt);
            let llm = crate::exp_backoff_delay_ms(base, attempt);
            json!({
                "transaction": transaction,
                "llm": llm,
                "native_calls": NATIVE_CALLS.load(Ordering::SeqCst) - before
            })
        })
        .collect();
    let llm: Vec<Value> = corpus.llm.iter().map(observe_llm).collect();
    let transaction: Vec<Value> = corpus.transaction.iter().map(observe_transaction).collect();
    let result = json!({
        "candidate": cfg!(trnm_hia_active_retry_candidate),
        "backoff": backoff,
        "llm": llm,
        "transaction": transaction,
        "total_native_calls": NATIVE_CALLS.load(Ordering::SeqCst)
    });
    let mut file = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(output)
        .expect("fresh output path");
    file.write_all(&serde_json::to_vec(&result).expect("serialize observations"))
        .expect("write observations");
    file.sync_all().expect("flush observations");
}
