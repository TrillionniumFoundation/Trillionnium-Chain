// Compiled only into a disposable test build, never a bridge dependency.
use std::net::SocketAddr;
use std::sync::Mutex;
use std::time::{Duration, Instant};

struct Observation {
    time: Instant,
    role: usize,
    name: &'static str,
    received: u64,
    sent: u64,
}

static EVENTS: Mutex<Vec<Observation>> = Mutex::new(Vec::new());
static ROLES: Mutex<Vec<SocketAddr>> = Mutex::new(Vec::new());

pub struct Recorder;

pub fn register(address: SocketAddr) -> usize {
    let mut roles = ROLES.lock().unwrap();
    roles.push(address);
    roles.len() - 1
}

pub fn note(address: SocketAddr, name: &'static str, received: u64, sent: u64) {
    let time = Instant::now();
    let role = ROLES
        .lock()
        .unwrap()
        .iter()
        .position(|a| *a == address)
        .unwrap_or(2);
    let mut events = EVENTS.lock().unwrap();
    if events.len() < 2048 {
        events.push(Observation {
            time,
            role,
            name,
            received,
            sent,
        });
    }
}

pub fn perturb(role: usize) {
    if let Ok(value) = std::env::var("TRNM_TEST_ORDER") {
        if (role == 0 && value == "first_late") || (role == 1 && value == "second_late") {
            std::thread::sleep(Duration::from_millis(30));
        }
    }
}

impl Drop for Recorder {
    fn drop(&mut self) {
        let mut events = EVENTS.lock().unwrap();
        events.sort_by_key(|e| e.time);
        if let Some(initial) = events.first().map(|e| e.time) {
            for event in events.iter() {
                eprintln!(
                    "CELL_OBS {} {} {} {} {}",
                    event.time.duration_since(initial).as_nanos(),
                    event.role,
                    event.name,
                    event.received,
                    event.sent
                );
            }
        }
        events.clear();
        ROLES.lock().unwrap().clear();
    }
}
