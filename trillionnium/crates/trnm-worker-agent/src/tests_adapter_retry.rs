//! Compare the actual selected callers with the retained original call graph.

use super::*;
use serde_json::{json, Value};
use std::cell::{Cell, RefCell};
use std::collections::BTreeSet;
use std::os::unix::process::ExitStatusExt;

type Observation = (Value, Vec<Value>);

fn observe_llm(original: bool, limit: u32, base: u64, events: &[i32]) -> Observation {
    let trace = RefCell::new(Vec::new());
    let calls = Cell::new(0usize);
    let operation = || {
        let index = calls.get();
        let event = *events.get(index).expect("unexpected extra LLM attempt");
        calls.set(index + 1);
        trace.borrow_mut().push(json!(["operation", index, event]));
        match event {
            0 | 1 => Err(AdapterError {
                kind: if event == 0 {
                    AdapterErrorKind::Retriable
                } else {
                    AdapterErrorKind::NonRetriable
                },
                context: format!("failure:{index}:链\0  "),
            }),
            2 => Ok(serde_json::from_value::<LlmAdapterResponse>(json!({
                "output_text": format!("response:{index}:é\0"),
                "provider_request_id": Some(""),
                "provider": Some(" provider "),
                "model": Some("模型"),
                "adapter": None::<String>,
                "agent_protocol": Some("agent-protocol"),
                "compliance_profile": Some("compliance-profile")
            }))
            .expect("actual Worker response type")),
            _ => panic!("LLM operation crossed its terminal boundary"),
        }
    };
    let sleep = |duration: Duration| {
        trace
            .borrow_mut()
            .push(json!(["sleep", duration.as_millis()]));
    };
    let result = if original {
        run_llm_adapter_with_retry_inner_original(limit, base, operation, sleep)
    } else {
        run_llm_adapter_with_retry_inner(limit, base, operation, sleep)
    };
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
            "retriable": error.kind == AdapterErrorKind::Retriable,
            "context": error.context
        }),
    };
    (result, trace.into_inner())
}

fn observe_transaction(original: bool, limit: u32, base: u64, events: &[i32]) -> Observation {
    observe_transaction_with_receipt_modes(original, limit, base, events, None)
}

fn observe_transaction_with_receipt_modes(
    original: bool,
    limit: u32,
    base: u64,
    events: &[i32],
    receipt_modes: Option<&[u8]>,
) -> Observation {
    let trace = RefCell::new(Vec::new());
    let calls = Cell::new(0usize);
    let operation = || {
        let index = calls.get();
        let event = *events
            .get(index)
            .expect("unexpected extra transaction attempt");
        calls.set(index + 1);
        trace.borrow_mut().push(json!(["operation", index, event]));
        if event == -1 {
            return Err(anyhow!("execution:{index}:链\0  "));
        }
        let status = match event {
            -15 => std::process::ExitStatus::from_raw(15),
            0 | 1 | 9 | 10 | 11 | 64 => std::process::ExitStatus::from_raw(event << 8),
            _ => panic!("transaction operation crossed its terminal boundary"),
        };
        let receipt = format!("{{\"tx_hash\":\"0x{:064x}\"}}", index + 1);
        let (stdout, stderr) = match receipt_modes {
            Some(modes) => {
                let secondary = format!("{{\"tx_hash\":\"0x{:064x}\"}}", index + 101);
                match modes[index] {
                    0 => (Vec::new(), Vec::new()),
                    1 => (receipt.into_bytes(), Vec::new()),
                    2 => (Vec::new(), secondary.into_bytes()),
                    3 => (receipt.into_bytes(), secondary.into_bytes()),
                    _ => panic!("unknown receipt fixture"),
                }
            }
            None => match index % 4 {
                0 => (receipt.into_bytes(), Vec::new()),
                1 => (vec![0xff, 0, b'x'], receipt.into_bytes()),
                2 => (Vec::new(), Vec::new()),
                _ => (receipt.into_bytes(), b"{\"tx_hash\":\"0xffff\"}".to_vec()),
            },
        };
        Ok(Output {
            status,
            stdout,
            stderr,
        })
    };
    let sleep = |duration: Duration| {
        trace
            .borrow_mut()
            .push(json!(["sleep", duration.as_millis()]));
    };
    let result = if original {
        run_adapter_with_retry_inner_original(limit, base, operation, sleep)
    } else {
        run_adapter_with_retry_inner(limit, base, operation, sleep)
    };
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
    (result, trace.into_inner())
}

fn assert_pair(
    observe: fn(bool, u32, u64, &[i32]) -> Observation,
    limit: u32,
    base: u64,
    events: &[i32],
) {
    let original = observe(true, limit, base, events);
    let selected = observe(false, limit, base, events);
    assert_eq!(
        selected, original,
        "limit={limit}, base={base}, events={events:?}"
    );
    let operations = selected
        .1
        .iter()
        .filter(|row| row[0] == "operation")
        .count();
    assert!((operations as u64) <= u64::from(limit) + 1);
    assert!(selected
        .1
        .iter()
        .all(|row| row[0] != "sleep" || row[1] != 0));
    if base == 0 {
        assert!(selected.1.iter().all(|row| row[0] != "sleep"));
    }
}

#[test]
fn selected_backoff_matches_original_full_width_policy() {
    let mut cases = BTreeSet::new();
    for base in [
        0,
        1,
        2,
        3,
        255,
        1 << 31,
        (1 << 63) - 1,
        1 << 63,
        u64::MAX - 1,
        u64::MAX,
    ] {
        for attempt in [0, 1, 2, 31, 32, 62, 63, 64, 65, 80, u32::MAX - 1, u32::MAX] {
            cases.insert((base, attempt));
        }
    }
    for attempt in 0..64 {
        let threshold = u64::MAX >> attempt;
        for base in [
            threshold.saturating_sub(1),
            threshold,
            threshold.saturating_add(1),
        ] {
            cases.insert((base, attempt));
        }
    }
    for (base, attempt) in cases {
        let expected = backoff_delay_ms_original(base, attempt);
        assert_eq!(exp_backoff_delay_ms_original(base, attempt), expected);
        assert_eq!(
            backoff_delay_ms(base, attempt),
            expected,
            "base={base}, attempt={attempt}"
        );
        assert_eq!(
            exp_backoff_delay_ms(base, attempt),
            expected,
            "base={base}, attempt={attempt}"
        );
        #[cfg(worker_decisions_hia)]
        for limit in [
            0,
            1,
            attempt.saturating_sub(1),
            attempt,
            attempt.saturating_add(1),
            u32::MAX,
        ] {
            use trnm_worker_task_state_boundary::adapter_retry::{
                llm_transition, transaction_transition, LlmAction, LlmAttemptOutcome,
                ReceiptSource, TransactionAction,
            };
            let transition = transaction_transition(false, true, true, 1, attempt, limit, base);
            if attempt > limit {
                assert!(
                    transition.is_err(),
                    "attempt outside the original loop domain"
                );
            } else {
                let transition = transition.expect("typed transaction request");
                assert_eq!(transition.receipt_source, ReceiptSource::Current);
                assert_eq!(
                    transition.action,
                    if attempt < limit {
                        TransactionAction::Continue
                    } else {
                        TransactionAction::Exhausted
                    }
                );
                assert_eq!(
                    transition.sleep_ms,
                    if attempt < limit { expected } else { 0 }
                );
                let succeeded = transaction_transition(true, false, true, 9, attempt, limit, base)
                    .expect("success precedes the supplied exit code");
                assert_eq!(succeeded.action, TransactionAction::Success);
                assert_eq!(succeeded.receipt_source, ReceiptSource::Prior);
                assert_eq!(succeeded.sleep_ms, 0);
            }
            for retriable in [false, true] {
                let decision = trnm_worker_task_state_boundary::adapter_retry::policy(
                    base, attempt, limit, retriable,
                )
                .expect("typed policy request");
                assert_eq!(decision.delay_ms, expected);
                assert_eq!(decision.should_retry, retriable && attempt < limit);
            }
            for outcome in [
                LlmAttemptOutcome::Success,
                LlmAttemptOutcome::RetriableError,
                LlmAttemptOutcome::NonRetriableError,
            ] {
                let transition = llm_transition(base, attempt, limit, outcome);
                if attempt > limit {
                    assert!(
                        transition.is_err(),
                        "attempt outside the original LLM loop domain"
                    );
                    continue;
                }
                let transition = transition.expect("typed LLM transition request");
                let action = match outcome {
                    LlmAttemptOutcome::Success => LlmAction::Success,
                    LlmAttemptOutcome::NonRetriableError => LlmAction::NonRetriable,
                    LlmAttemptOutcome::RetriableError if attempt == limit => LlmAction::Exhausted,
                    LlmAttemptOutcome::RetriableError => LlmAction::Continue,
                };
                assert_eq!(
                    transition.action, action,
                    "base={base}, attempt={attempt}, limit={limit}, outcome={outcome:?}"
                );
                assert_eq!(
                    transition.sleep_ms,
                    if action == LlmAction::Continue {
                        expected
                    } else {
                        0
                    }
                );
            }
        }
    }
}

#[test]
fn selected_llm_retry_matches_original_result_and_sleep_order() {
    let mut count = 0;
    for limit in 0..4 {
        for base in [0, 1, (1 << 63) + 1, u64::MAX] {
            for mut pattern in 0..81 {
                let mut events = Vec::new();
                for _ in 0..4 {
                    events.push(pattern % 3);
                    pattern /= 3;
                }
                events.push(999);
                assert_pair(observe_llm, limit, base, &events);
                count += 1;
            }
        }
    }
    for attempt in [31, 62, 63, 64, 65, 70] {
        for base in [0, 1, 3, u64::MAX] {
            for final_event in [0, 1, 2] {
                let mut events = vec![0; attempt as usize];
                events.extend([final_event, 999]);
                assert_pair(observe_llm, attempt, base, &events);
                count += 1;
            }
        }
    }
    for base in [0, 1, u64::MAX] {
        for events in [&[0, 2, 999][..], &[0, 1, 999], &[1, 999], &[2, 999]] {
            assert_pair(observe_llm, u32::MAX, base, events);
            count += 1;
        }
    }
    assert_eq!(count, 1380);
}

#[test]
fn selected_transaction_retry_matches_original_result_and_sleep_order() {
    let mut count = 0;
    let values = [0, 1, 9, 10, 11, -1];
    for limit in 0..3 {
        for base in [0, 1, u64::MAX] {
            for mut pattern in 0..216 {
                let mut events = Vec::new();
                for _ in 0..3 {
                    events.push(values[pattern % values.len()]);
                    pattern /= values.len();
                }
                events.push(999);
                assert_pair(observe_transaction, limit, base, &events);
                count += 1;
            }
        }
    }
    for attempt in [3, 31, 63, 64, 65] {
        for base in [0, 1, u64::MAX] {
            for final_event in values {
                let mut events = vec![1; attempt as usize];
                events.extend([final_event, 999]);
                assert_pair(observe_transaction, attempt, base, &events);
                count += 1;
            }
        }
    }
    for base in [0, 1, u64::MAX] {
        for events in [
            [1, 0, 999],
            [1, 9, 999],
            [1, -1, 999],
            [-15, 10, 999],
            [64, 11, 999],
        ] {
            assert_pair(observe_transaction, u32::MAX, base, &events);
            count += 1;
        }
    }
    assert_eq!(count, 2049);
}

#[test]
fn selected_transaction_transition_matches_original_receipt_priority() {
    let mut count = 0;
    for pattern in 0..64 {
        let modes = [pattern & 3, (pattern >> 2) & 3, (pattern >> 4) & 3];
        for base in [0, 1, u64::MAX] {
            for terminal in [0, 1, 9, 10, 11, 64, -15] {
                let events = [1, 1, terminal];
                let original =
                    observe_transaction_with_receipt_modes(true, 2, base, &events, Some(&modes));
                let selected =
                    observe_transaction_with_receipt_modes(false, 2, base, &events, Some(&modes));
                assert_eq!(
                    selected, original,
                    "modes={modes:?}, rc={terminal}, base={base}"
                );
                assert_eq!(
                    selected
                        .1
                        .iter()
                        .filter(|row| row[0] == "operation")
                        .count(),
                    3
                );
                assert!(selected
                    .1
                    .iter()
                    .all(|row| row[0] != "sleep" || row[1] != 0));
                count += 1;
            }
            for terminal in [0, 9, 10, 11] {
                let events = [1, 1, terminal];
                assert_eq!(
                    observe_transaction_with_receipt_modes(
                        false,
                        u32::MAX,
                        base,
                        &events,
                        Some(&modes),
                    ),
                    observe_transaction_with_receipt_modes(
                        true,
                        u32::MAX,
                        base,
                        &events,
                        Some(&modes),
                    ),
                    "full-width limit, modes={modes:?}, rc={terminal}, base={base}"
                );
                count += 1;
            }
        }
    }
    assert_eq!(count, 2112);
}
