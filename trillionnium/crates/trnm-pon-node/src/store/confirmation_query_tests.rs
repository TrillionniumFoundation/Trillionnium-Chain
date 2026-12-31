use super::*;
use std::sync::{
    atomic::{AtomicUsize, Ordering},
    Arc, Mutex,
};

fn exercise(mut node: Node, growth: bool) {
    let pair = ([1; 32], [2; 32]);
    let mut distinct: Vec<_> = (0..256)
        .map(|index: u16| {
            let mut transaction = [0; 32];
            transaction[30..].copy_from_slice(&index.to_le_bytes());
            (transaction, [2; 32])
        })
        .collect();
    let cases = [
        (vec![], "CONFIRMATION_LIMIT", 0),
        (vec![pair; 257], "CONFIRMATION_LIMIT", 0),
        (vec![pair, pair], "DUPLICATE_QUERY", 0),
        (vec![pair], "M14_QUERY_CANCELLED", 1),
        (vec![pair, (pair.0, [3; 32])], "M14_QUERY_CANCELLED", 1),
        (vec![pair, ([3; 32], pair.1)], "M14_QUERY_CANCELLED", 1),
        (distinct.clone(), "M14_QUERY_CANCELLED", 1),
        {
            distinct[255] = distinct[0];
            (distinct, "DUPLICATE_QUERY", 0)
        },
    ];
    for (queries, expected, callback_count) in cases {
        let changes = node.db.total_changes();
        let autocommit = node.db.is_autocommit();
        let sql = Arc::new(Mutex::new(Vec::new()));
        let observed_sql = sql.clone();
        node.db
            .trace_v2(
                rusqlite::trace::TraceEventCodes::SQLITE_TRACE_STMT,
                Some(move |event: rusqlite::trace::TraceEvent<'_>| {
                    if let rusqlite::trace::TraceEvent::Stmt(_, text) = event {
                        observed_sql.lock().unwrap().push(text.to_owned());
                    }
                }),
            )
            .unwrap();
        let callbacks = AtomicUsize::new(0);
        let error = if growth {
            node.growth_confirmations_with_progress(&queries, 1_800_010_000, &|_| {
                callbacks.fetch_add(1, Ordering::SeqCst);
                Err("M14_QUERY_CANCELLED".into())
            })
            .unwrap_err()
        } else {
            node.confirmations_with_progress(&queries, 1_800_010_000, &mut |_| {
                callbacks.fetch_add(1, Ordering::SeqCst);
                Err("M14_QUERY_CANCELLED".into())
            })
            .unwrap_err()
        };
        node.db
            .trace_v2(
                rusqlite::trace::TraceEventCodes::empty(),
                None::<fn(rusqlite::trace::TraceEvent<'_>)>,
            )
            .unwrap();
        assert_eq!(error.to_string(), expected);
        assert_eq!(callbacks.load(Ordering::SeqCst), callback_count);
        assert!(
            sql.lock().unwrap().is_empty(),
            "query admission executed SQL"
        );
        assert_eq!(node.db.total_changes(), changes);
        assert_eq!(node.db.is_autocommit(), autocommit);
    }
}

#[test]
fn legacy_query_gate_preserves_error_precedence_progress_and_zero_sql() {
    let directory = tempfile::tempdir().unwrap();
    let node = Node::open(directory.path(), Settings::development(None).unwrap(), 2).unwrap();
    exercise(node, false);
}

#[test]
fn growth_query_gate_preserves_error_precedence_progress_and_zero_sql() {
    let directory = tempfile::tempdir().unwrap();
    let settings = Settings::development_with_profiles(
        Some(1),
        "native-public-evaluation-dev-v1",
        trnm_mvcc_fee::continuity_v1::PROFILE,
    )
    .unwrap()
    .with_permanent_account_growth_v2("native-growth-v2-test")
    .unwrap();
    let node = Node::open_with_permanent_account_growth_v2(directory.path(), settings).unwrap();
    exercise(node, true);
}
