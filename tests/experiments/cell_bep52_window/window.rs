// Included only by the isolated BEP52 normal-delivery experiment.
use std::collections::VecDeque;

struct Metrics {
    width: usize,
    floor: Duration,
    started: Instant,
    outstanding: [usize; 4],
    completed: Vec<u64>,
    parked: u64,
}

impl Metrics {
    fn new() -> Self {
        let width = std::env::var("WINDOW_TEST_WIDTH").unwrap().parse().unwrap();
        let micros = std::env::var("WINDOW_TEST_US").unwrap().parse().unwrap();
        assert!(matches!(width, 1 | 2 | 4));
        assert!(matches!(micros, 0 | 1000));
        Self {
            width,
            floor: Duration::from_micros(micros),
            started: Instant::now(),
            outstanding: [0; 4],
            completed: Vec::new(),
            parked: 0,
        }
    }
    fn finish(&mut self) {
        let elapsed = self.started.elapsed().as_nanos() as u64;
        self.completed.sort_unstable();
        let n = self.completed.len();
        assert!(n > 0 && n <= 1100);
        eprintln!(
            "{}",
            serde_json::json!([
                self.width,
                self.floor.as_micros() as u64,
                self.outstanding,
                n,
                self.completed.iter().sum::<u64>(),
                self.completed[0],
                self.completed[n.div_ceil(2) - 1],
                self.completed[(95 * n).div_ceil(100) - 1],
                self.completed[n - 1],
                self.parked,
                elapsed
            ])
        );
    }
}

struct Pending {
    begin: u32,
    length: u32,
    request: Vec<u8>,
    deadline: Instant,
    sent: Instant,
}

// One queue lives only inside one original storage chunk. The peer in these
// experiments responds in request order. Nothing here publishes a partial chunk.
fn receive_piece(
    stream: &mut TcpStream,
    state: &mut PeerState,
    session: &mut CellBep52PeerSessionV1,
    index: u32,
    size: u32,
    bytes: &mut Vec<u8>,
    metrics: &mut Metrics,
) -> CellResultV1<bool> {
    let mut queue: VecDeque<Pending> = VecDeque::with_capacity(metrics.width);
    let mut offset = 0u32;
    let mut rejected = false;
    while (!rejected && offset < size) || !queue.is_empty() {
        while !rejected && offset < size && queue.len() < metrics.width {
            if state.choked && !queue.is_empty() {
                break;
            }
            let deadline = session.request_deadline()?;
            while state.choked {
                state.control(&session.read_frame(stream, deadline, false)?.unwrap())?;
            }
            let length = (size - offset).min(CELL_BEP52_LEAF_BYTES_V2);
            let request = block_request(6, index, offset, length);
            session.send_frame(stream, &request, deadline)?;
            queue.push_back(Pending {
                begin: offset,
                length,
                request,
                deadline,
                sent: Instant::now(),
            });
            offset += length;
        }
        metrics.outstanding[queue.len() - 1] += 1;
        let p = queue.pop_front().unwrap();
        loop {
            let body = session.read_frame(stream, p.deadline, false)?.unwrap();
            if body.first() == Some(&7) {
                require(
                    body.len() == 9 + p.length as usize
                        && read_u32(&body[1..5]) == index
                        && read_u32(&body[5..9]) == p.begin,
                    "BEP52 storage piece correlation/length",
                )?;
                // Delay only local acceptance on this client's monotonic clock.
                // Every request keeps the deadline established before its send.
                let gate = p.sent + metrics.floor;
                let entered = Instant::now();
                while Instant::now() < gate {
                    session.check(p.deadline)?;
                    std::thread::sleep(
                        gate.min(p.deadline)
                            .saturating_duration_since(Instant::now()),
                    );
                }
                let ready = Instant::now();
                if entered < gate {
                    metrics.parked += ready.duration_since(entered).as_nanos() as u64;
                }
                session.check(p.deadline)?;
                metrics
                    .completed
                    .push(ready.duration_since(p.sent).as_nanos() as u64);
                if !rejected {
                    require(bytes.len() == p.begin as usize, "ordered test block offset")?;
                    bytes.extend_from_slice(&body[9..]);
                }
                break;
            }
            if body.first() == Some(&16) {
                require(
                    body.len() == p.request.len() && body[1..] == p.request[1..],
                    "BEP52 storage reject correlation",
                )?;
                // Stop issuing and account for the remaining already sent requests.
                rejected = true;
                break;
            }
            state.control(&body)?;
        }
    }
    Ok(rejected)
}
