// Local development-only caller. All transport, nonce ownership, accounting,
// store handling and request verification are the original Node library.
use rusqlite::{Connection, OpenFlags};
use serde_json::json;
use std::{
    fs::{self, File},
    io::{Read, Write},
    net::TcpListener,
    sync::{atomic::{AtomicBool, Ordering}, Arc},
    thread,
    time::{Duration, Instant},
};
use trnm_pon_node::{
    ingress::{call_authenticated, now, serve_authenticated, AuthenticatedClient,
              AuthenticatedServer, DevelopmentIdentity, Metrics, Request},
    Node, Settings,
};
use zeroize::Zeroizing;

const GAP_MS: u64 = 160;
const CALLS: u64 = 256;

fn fresh_fixture() -> DevelopmentIdentity {
    let mut seed = Zeroizing::new([0_u8; 32]);
    File::open("/dev/urandom").unwrap().read_exact(&mut *seed).unwrap();
    let text = Zeroizing::new(hex::encode(&*seed));
    DevelopmentIdentity::from_secret_hex(&text).unwrap()
}

struct Server {
    stop: Arc<AtomicBool>,
    worker: Option<thread::JoinHandle<Metrics>>,
}
impl Server {
    fn finish(&mut self) -> Metrics {
        self.stop.store(true, Ordering::Release);
        self.worker.take().unwrap().join().unwrap()
    }
}
impl Drop for Server {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Release);
        if let Some(worker) = self.worker.take() {
            let _ = worker.join();
        }
    }
}

fn main() {
    assert!(cfg!(target_os = "linux"));
    assert_eq!(std::env::args_os().count(), 1);
    let directory = tempfile::tempdir().unwrap();
    let settings = Settings::development(Some(now().unwrap() - 100)).unwrap();
    let server_key = fresh_fixture();
    let client_key = fresh_fixture();
    let authentication = AuthenticatedServer::new(
        server_key.clone(), [client_key.public_key().to_owned()], 1
    ).unwrap();
    let client = AuthenticatedClient::new(client_key, server_key.public_key().to_owned(), 1).unwrap();
    let node = Node::open(directory.path(), settings.clone(), 1).unwrap();
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let address = listener.local_addr().unwrap();
    assert!(address.ip().is_loopback());
    let stop = Arc::new(AtomicBool::new(false));
    let server_stop = stop.clone();
    let mut server = Server {
        stop,
        worker: Some(thread::spawn(move || {
            serve_authenticated(listener, node, Duration::from_secs(60), server_stop, authentication)
                .unwrap()
        })),
    };
    let start = Instant::now();
    let mut nonce = 1;
    let mut samples = vec![];
    println!("seq,start_ns,duration_ns,before,after,height,audit_rows,status");
    for seq in 1..=CALLS {
        if seq > 1 {
            thread::sleep(Duration::from_millis(GAP_MS));
        }
        let before = nonce;
        let begin = Instant::now();
        let response = call_authenticated(address, &Request::Head, &settings, &client, &mut nonce);
        let ns = begin.elapsed().as_nanos();
        let offset = (begin - start).as_nanos();
        match response {
            Ok(reply) => {
                let height = &reply["height"];
                let rows = &reply["authenticated_audit_rows"];
                println!("{seq},{offset},{ns},{before},{nonce},{height},{rows},ok");
                assert_eq!(height, 0);
                assert_eq!(rows, seq);
                assert_eq!(nonce, seq + 1);
            }
            Err(error) => {
                let status = if error.to_string() == "REMOTE_RETRYABLE:BUSY:Duplicate" {
                    "busy_duplicate"
                } else {
                    "other_error"
                };
                println!("{seq},{offset},{ns},{before},{nonce},,,{status}");
                let metrics = server.finish();
                eprintln!("{}", json!({"event":"stopped", "metrics":metrics}));
                panic!("signed native Head failed at call {seq} ({status})");
            }
        }
        samples.push(ns);
        if [16, 64, 256].contains(&seq) {
            let mut ordered = samples.clone();
            ordered.sort_unstable();
            let bytes: u64 = fs::read_dir(directory.path()).unwrap()
                .map(|f| f.unwrap().metadata().unwrap().len()).sum();
            eprintln!("{}", json!({
                "event":"checkpoint", "completed":seq,
                "upper_median_ns":ordered[ordered.len()/2],
                "max_ns":ordered.last().unwrap(), "last_ns":ns, "directory_bytes":bytes
            }));
        }
        std::io::stdout().flush().unwrap();
    }
    let elapsed = start.elapsed().as_nanos();
    let metrics = server.finish();
    eprintln!("{}", json!({"event":"joined","elapsed_ns":elapsed,"metrics":metrics}));
    assert_eq!(metrics.socket_connections, CALLS);
    assert_eq!(metrics.authenticated_requests, CALLS);
    assert_eq!(metrics.completed_requests, CALLS);
    assert_eq!(metrics.busy_requests, 0);
    assert_eq!(metrics.replayed_responses, 0);
    assert_eq!(metrics.rejected_requests, 0);
    assert_eq!(metrics.pending_busy_requests, 0);
    assert_eq!(metrics.malformed_requests, 0);
    assert_eq!(metrics.work_verifications, 0);
    let reopened = Node::open(directory.path(), settings, 1).unwrap();
    let stats = reopened.stats().unwrap();
    assert_eq!(stats["authenticated_sessions"], 1);
    assert_eq!(stats["authenticated_pending"], 0);
    assert_eq!(stats["authenticated_audit_rows"], CALLS);
    assert_eq!(stats["height"], 0);
    assert_eq!(stats["production_activation"], false);
    drop(reopened);
    let db = Connection::open_with_flags(
        directory.path().join("native.sqlite"), OpenFlags::SQLITE_OPEN_READ_ONLY
    ).unwrap();
    let bodies: u64 = db.query_row(
        "SELECT COUNT(*) FROM peer_request_audit WHERE response IS NOT NULL", [], |r| r.get(0)
    ).unwrap();
    assert_eq!(bodies, 16);
    eprintln!("{}", json!({
        "event":"reopened", "height":stats["height"], "production_activation":false,
        "authenticated_sessions":stats["authenticated_sessions"],
        "authenticated_pending":stats["authenticated_pending"],
        "authenticated_audit_rows":stats["authenticated_audit_rows"],
        "retained_bodies":bodies, "sqlite_version":rusqlite::version()
    }));
}
