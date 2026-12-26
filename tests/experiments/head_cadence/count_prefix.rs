// Offline SQL-only control. All rows are synthetic. No network or node store.
use rusqlite::{params, Connection, Statement, StatementStatus};

// Exact table declarations and one COUNT query from store.rs at the pinned source.
const DDL: &str = r#"
CREATE TABLE peer_replay(session_id BLOB PRIMARY KEY,chain_id BLOB NOT NULL,protocol_digest BLOB NOT NULL,peer_id BLOB NOT NULL,profile_digest BLOB NOT NULL,generation INTEGER NOT NULL CHECK(generation>0),highest_ack INTEGER NOT NULL CHECK(highest_ack>=0),pending_nonce INTEGER,pending_digest BLOB,pending_bytes INTEGER, CHECK((pending_nonce IS NULL AND pending_digest IS NULL AND pending_bytes IS NULL) OR (pending_nonce IS NOT NULL AND pending_nonce>0 AND pending_digest IS NOT NULL AND pending_bytes>0)));
CREATE TABLE peer_request_audit(session_id BLOB NOT NULL,nonce INTEGER NOT NULL CHECK(nonce>0),payload_digest BLOB NOT NULL,payload BLOB,response_digest BLOB,response BLOB,status INTEGER NOT NULL CHECK(status IN (0,1,2)),PRIMARY KEY(session_id,nonce),FOREIGN KEY(session_id) REFERENCES peer_replay(session_id));
"#;
const COUNT: &str = "SELECT COUNT(*) FROM peer_request_audit WHERE session_id=? AND nonce<=? AND status IN (1,2)";

fn count(statement: &mut Statement<'_>, rows: i64) -> i64 {
    let actual: i64 = statement.query_row(params![b"fixture".as_slice(), rows], |r| r.get(0)).unwrap();
    assert_eq!(actual, rows);
    let steps = statement.reset_status(StatementStatus::VmStep);
    assert!(steps > 0);
    i64::from(steps)
}

fn main() {
    let db = Connection::open_in_memory().unwrap();
    db.execute_batch("PRAGMA foreign_keys=ON").unwrap();
    db.execute_batch(DDL).unwrap();
    db.execute(
        "INSERT INTO peer_replay VALUES(?,X'01',X'02',X'03',X'04',1,0,NULL,NULL,NULL)",
        [b"fixture".as_slice()],
    ).unwrap();
    let mut query = db.prepare(COUNT).unwrap();
    let mut steps = 0_i64;
    let mut matches = 0_i64;
    println!("sqlite_version,requests,count_queries,matched_rows_total,last_pair_vm_steps,cumulative_vm_steps");
    for n in 1_i64..=1024 {
        let begin = count(&mut query, n-1);
        db.execute("INSERT INTO peer_request_audit VALUES(?,?,X'11',X'22',NULL,NULL,0)",
                   params![b"fixture".as_slice(),n]).unwrap();
        let finish = count(&mut query, n-1);
        steps += begin + finish;
        matches += 2*(n-1);
        db.execute("UPDATE peer_request_audit SET status=1,response=X'33' WHERE nonce=?", [n]).unwrap();
        db.execute("UPDATE peer_replay SET highest_ack=?", [n]).unwrap();
        if n > 16 {
            db.execute("UPDATE peer_request_audit SET response=NULL,status=2 WHERE nonce=?", [n-16]).unwrap();
        }
        if [1,2,4,8,16,32,64,128,256,512,1024].contains(&n) {
            assert_eq!(matches,n*(n-1));
            println!("{},{n},{},{matches},{},{steps}", rusqlite::version(), 2*n, begin+finish);
        }
    }
}
