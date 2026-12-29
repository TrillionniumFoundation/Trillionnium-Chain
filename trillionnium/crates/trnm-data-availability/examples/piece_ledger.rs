//! One pinned local file, shared receiver credits and a single committing thread.
//! Uses only fixed public bytes, with no peer discovery or external endpoints.
//! See piece_ledger.md for the accounting boundary and repeatable experiment.
#![forbid(unsafe_code)]
use serde_json::json;
use std::{
    fs,
    io::{ErrorKind, Read, Write},
    net::{Ipv4Addr, TcpListener, TcpStream},
    path::{Path, PathBuf},
    thread,
    time::{Duration, Instant},
};
use std::{
    net::Shutdown,
    sync::{
        mpsc::{sync_channel, SyncSender},
        Barrier, Condvar, Mutex,
    },
};
use trnm_data_availability::cell::*;

const PIECE: u32 = CELL_BEP52_PIECE_BYTES_V1;
const CONFIG: &[u8] = b"local test controls";
type R<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

fn store(path: impl AsRef<Path>) -> R<CellStoreV1> {
    Ok(CellStoreV1::open(
        path.as_ref(),
        CellCacheConfigV4 {
            max_database_bytes: 16 << 20,
            max_logical_bytes: 8 << 20,
            max_chunk_rows: 512,
            max_manifest_rows: 32,
        },
    )?)
}
fn read(path: impl AsRef<Path>) -> R<CellStoreV1> {
    Ok(CellStoreV1::open_read_only(path.as_ref())?)
}
fn until() -> Instant {
    Instant::now() + Duration::from_secs(30)
}
fn session(label: u64) -> R<CellBep52PeerSessionV1> {
    let mut ticket = [17; 32];
    ticket[..8].copy_from_slice(&label.to_le_bytes());
    Ok(CellBep52PeerSessionV1::new(
        ticket,
        CellBep52PeerLimitsV1 {
            deadline: until(),
            request_timeout: Duration::from_secs(5),
            max_connections: 3,
            max_received_bytes: 2 << 20,
            max_sent_bytes: 2 << 20,
            max_messages: 256,
        },
    )?)
}
fn scan() -> R<CellContentReadSessionV2> {
    Ok(CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            max_payload_bytes: 8 << 20,
            max_chunks: 512,
            deadline: until(),
        },
        1,
    )?)
}
fn words(size: usize) -> Vec<u8> {
    (0..size.div_ceil(4) as u32)
        .flat_map(|i| {
            let z = i.wrapping_mul(2654435761).wrapping_add(7919);
            (0x3f000000 | (z & 0x7fffff)).to_le_bytes()
        })
        .take(size)
        .collect()
}
fn context(runtime: CellDigestV1) -> CellContextV1 {
    CellContextV1 {
        family: "public-numeric".into(),
        base: [1; 32],
        parent: [4; 32],
        tokenizer: [2; 32],
        layout: [3; 32],
        runtime,
    }
}
fn named(
    manifest: &CellManifestV1,
    role: CellFileRoleV1,
) -> R<(CellReleaseClosureV1, CellLoaderContextV1)> {
    let row = CellClosureFileV1 {
        path: "item.bin".into(),
        role,
        manifest: manifest.id(),
        payload_sha256: manifest.payload_sha256(),
        payload_bytes: manifest.size(),
        dependencies: vec![],
    };
    let closure =
        CellReleaseClosureV1::new(manifest.context().clone(), 1, [7; 32], vec![0], vec![row])?;
    let loader = CellLoaderContextV1 {
        closure_id: closure.id(),
        context: manifest.context().clone(),
        selected_generation: closure.selected_generation(),
        loader_profile: closure.loader_profile(),
        required_roles: vec![role],
        max_payload_bytes: 8 << 20,
        max_chunks: 512,
    };
    Ok((closure, loader))
}
struct Fixture {
    content: CellVersionContentV2,
    pin: CellContentDigestV2,
    model: CellLoaderContextV1,
    env: CellLoaderContextV1,
    binding: CellBep52BindingV1,
    aux: CellManifestV1,
}
impl Fixture {
    fn start(root: &Path, db: &CellStoreV1, size: usize) -> R<Self> {
        let (asset, config) = (root.join("asset"), root.join("control"));
        fs::write(&asset, words(size))?;
        fs::write(&config, CONFIG)?;
        let aux = db.pack_file(&config, context([8; 32]), PIECE)?;
        let (environment, env) = named(&aux, CellFileRoleV1::Configuration)?;
        let manifest = db.pack_file(&asset, context(environment.id()), PIECE)?;
        let binding =
            CellBep52BindingV1::from_pinned_manifest(&manifest, manifest.id(), manifest.context())?;
        binding.verify_info_bytes(&binding.info_bytes())?;
        binding.verify_metainfo_bytes(&binding.metainfo_bytes())?;
        binding.verify_magnet(&binding.magnet().encode())?;
        let (closure, model) = named(&manifest, CellFileRoleV1::Base)?;
        let root_model = CellModelReleaseRootV1::new(closure, vec![])?;
        let mut files = vec![manifest.clone(), aux.clone()];
        files.sort_by_key(CellManifestV1::id);
        let version = CellVersionManifestV1::new(root_model, environment, files)?;
        let who = CellVersionLoaderContextV1 {
            model: &model,
            environment: &env,
            commitment: version.commitment(),
        };
        let declaration = CellVersionContentV2::capture_cached(&version, db, &who, &mut scan()?)?;
        let pin = declaration.commitment();
        let content = CellVersionContentV2::decode(&declaration.encode())?;
        content
            .pin_for_owner(&who, pin)?
            .verify_manifest(&manifest)?;
        println!(
            "{}",
            json!({"kind":"version","payload":digest_hex(manifest.payload_sha256()),
            "sizes":manifest.chunks().iter().map(|c|c.size).collect::<Vec<_>>(),
            "leaves":manifest.chunks().iter().map(|c|digest_hex(c.sha256)).collect::<Vec<_>>(),
            "manifest":digest_hex(manifest.id()),"magnet":binding.magnet().encode(),
            "info_bytes":binding.info_bytes().len(),"tcm_bytes":manifest.encode().len(),"tcv_bytes":content.encode().len(),
            "pin":pin.iter().map(|v|format!("{v:02x}")).collect::<String>()})
        );
        Ok(Self {
            content,
            pin,
            model,
            env,
            binding,
            aux,
        })
    }
    fn expected(&self) -> CellVersionLoaderContextV1<'_> {
        CellVersionLoaderContextV1 {
            model: &self.model,
            environment: &self.env,
            commitment: self.content.version().commitment(),
        }
    }
    fn pinned(&self) -> R<PinnedCellVersionContentV2<'_>> {
        Ok(self.content.pin_for_owner(&self.expected(), self.pin)?)
    }
    fn provision(
        &self,
        src: &CellStoreV1,
        dest: &CellStoreV1,
        manifest: &CellManifestV1,
        indices: &[usize],
    ) -> R<()> {
        let pin = self.pinned()?;
        pin.verify_manifest(manifest)?;
        dest.put_manifest(manifest.id(), &manifest.encode())?;
        for &i in indices {
            let c = &manifest.chunks()[i];
            let b = src.chunk(c.sha256)?.ok_or("fixture chunk")?;
            pin.verify_chunk(manifest.id(), i, &b)?;
            dest.put_chunk(c, &b)?;
        }
        Ok(())
    }
}

#[derive(Default)]
struct Log {
    sent: u64,
    received: u64,
    inbound: u64,
    outbound: u64,
    bytes: u64,
    sequence: Vec<usize>,
}
impl Log {
    fn write(&mut self, s: &mut TcpStream, b: &[u8]) -> R<()> {
        s.write_all(&(b.len() as u32).to_be_bytes())?;
        s.write_all(b)?;
        self.sent += 4 + b.len() as u64;
        self.outbound += 1;
        Ok(())
    }
    fn frame(&mut self, s: &mut TcpStream) -> R<Vec<u8>> {
        let mut prefix = [0; 4];
        s.read_exact(&mut prefix)?;
        let len = u32::from_be_bytes(prefix) as usize;
        if !(1..=256).contains(&len) {
            return Err("fixed caller message".into());
        }
        let mut b = vec![0; len];
        s.read_exact(&mut b)?;
        self.received += 4 + len as u64;
        self.inbound += 1;
        Ok(b)
    }
}

// Only the ordinary, fixed exchange used by this native downloader. The sender
// has no reference to the owner store or to another peer's chunk store.
fn partial(mut stream: TcpStream, id: usize, f: &Fixture, src: &CellStoreV1) -> R<Log> {
    let timeout = Some(Duration::from_secs(5));
    stream.set_read_timeout(timeout)?;
    stream.set_write_timeout(timeout)?;
    stream.set_nodelay(true)?;
    let pin = f.pinned()?;
    let m = f.binding.manifest();
    pin.verify_manifest(m)?;
    let mut advertised = vec![0; 1 + m.chunks().len().div_ceil(8)];
    advertised[0] = 5;
    for (i, c) in m.chunks().iter().enumerate() {
        if let Some(b) = src.chunk(c.sha256)? {
            pin.verify_chunk(m.id(), i, &b)?;
            advertised[1 + i / 8] |= 128 >> (i % 8);
        }
    }
    let mut hs = [0; 68];
    stream.read_exact(&mut hs)?;
    assert_eq!(&hs[..20], b"\x13BitTorrent protocol");
    assert_eq!(&hs[28..48], &f.binding.info_hash()[..20]);
    assert_eq!(hs[25], 16);
    hs[48..].fill(21 + id as u8);
    stream.write_all(&hs)?;
    let mut log = Log {
        sent: 68,
        received: 68,
        ..Log::default()
    };
    let info = f.binding.info_bytes();
    let n = info.len();
    let extension = format!("\x14\x00d1:md11:ut_metadatai1ee13:metadata_sizei{n}ee");
    log.write(&mut stream, extension.as_bytes())?;
    log.write(&mut stream, &advertised)?;
    assert_eq!(log.frame(&mut stream)?, b"\x14\x00d1:md11:ut_metadatai1eee");
    assert_eq!(
        log.frame(&mut stream)?,
        b"\x14\x01d8:msg_typei0e5:piecei0ee"
    );
    let mut answer = format!("\x14\x01d8:msg_typei1e5:piecei0e10:total_sizei{n}ee").into_bytes();
    answer.extend_from_slice(&info);
    log.write(&mut stream, &answer)?;
    assert_eq!(log.frame(&mut stream)?, [2]);
    log.write(&mut stream, &[1])?;
    for _ in 0..=m.chunks().len() {
        let b = log.frame(&mut stream)?;
        if b == [3] {
            return Ok(log);
        }
        assert_eq!(b.len(), 13);
        assert_eq!(b[0], 6);
        let ix = u32::from_be_bytes(b[1..5].try_into()?) as usize;
        let c = &m.chunks()[ix];
        assert_eq!(&b[5..9], &[0; 4]);
        assert_eq!(&b[9..13], &c.size.to_be_bytes());
        let data = src.chunk(c.sha256)?.ok_or("offered piece")?;
        pin.verify_chunk(m.id(), ix, &data)?;
        let mut response = vec![7];
        response.extend_from_slice(&b[1..9]);
        response.extend_from_slice(&data);
        log.write(&mut stream, &response)?;
        log.sequence.push(ix);
        log.bytes += data.len() as u64;
    }
    Err("fixed exchange".into())
}

// Directed loopback only. The caller owns the original reservation and lifetime.
struct Origin {
    path: PathBuf,
    listener: TcpListener,
    offered: Vec<usize>,
}
impl Origin {
    fn accept(&self) -> R<TcpStream> {
        let stop = Instant::now() + Duration::from_secs(7);
        loop {
            match self.listener.accept() {
                Ok((stream, addr)) => {
                    assert!(addr.ip().is_loopback());
                    stream.set_nonblocking(false)?;
                    return Ok(stream);
                }
                Err(e) if e.kind() == ErrorKind::WouldBlock && Instant::now() < stop => {
                    thread::sleep(Duration::from_micros(80))
                }
                Err(e) => return Err(e.into()),
            }
        }
    }
    fn serve(&self, f: &Fixture, id: usize, label: u64) -> R<Log> {
        let db = read(&self.path)?;
        if self.offered.len() == f.binding.manifest().chunks().len() {
            let seed = CellBep52SeedV1::prepare(&db, &f.binding, until())?;
            let mut s = session(label)?;
            seed.serve_connection(self.accept()?, [id as u8 + 21; 20], &mut s)?;
            let u = s.usage();
            assert_eq!(u.connection_attempts, 1);
            assert_eq!(u.refused_connections + u.dht_query_attempts, 0);
            return Ok(Log {
                sent: u.sent_bytes,
                received: u.received_bytes,
                inbound: u.received_messages - 1,
                outbound: u.sent_messages,
                ..Log::default()
            });
        }
        partial(self.accept()?, id, f, &db)
    }
}

// Every charge below is a client-side application-byte reservation. These
// fixed frames cover one short info document, one bitfield and no discovery.
// No part of the setup credit is returned when payload credit is recycled.
const MAX_WIRE: u64 = 2 * 1024 * 1024;
const MAX_FRAMES: u64 = 256;
const MAX_PEERS: usize = 3;
const MAX_REQUESTS: usize = 11;

#[derive(Clone, Copy, Default, Debug, PartialEq, Eq)]
struct Cost {
    tx: u64,
    rx: u64,
    messages: u64,
    asks: usize,
}
impl Cost {
    fn setup(peers: usize, n: usize, info_bytes: usize) -> Self {
        assert!((1..=MAX_PEERS).contains(&peers));
        assert!((1..=MAX_REQUESTS).contains(&n));
        assert!((100..1000).contains(&info_bytes));
        Self {
            tx: 139 * peers as u64,
            rx: (178 + info_bytes + n.div_ceil(8)) as u64 * peers as u64,
            // Four framed messages per direction and both handshakes.
            messages: 10 * peers as u64,
            asks: 0,
        }
    }
    fn add(self, length: u64) -> Self {
        Self {
            tx: self.tx + 17,
            rx: self.rx + 13 + length,
            messages: self.messages + 2,
            asks: self.asks + 1,
        }
    }
    fn within(self, cap: Self) -> bool {
        self.tx <= cap.tx
            && self.rx <= cap.rx
            && self.messages <= cap.messages
            && self.asks <= cap.asks
    }
    fn view(self) -> [u64; 4] {
        [self.tx, self.rx, self.messages, self.asks as u64]
    }
}

#[derive(Debug, PartialEq, Eq, Clone, Copy)]
enum Phase {
    Ready,
    InFlight,
    Pending,
    Committed,
}
struct Request {
    owner: usize,
    bytes: u64,
    phase: Phase,
}
struct State {
    pieces: Vec<Request>,
    cost: Cost,
    // in flight, verified but unwritten (including the writer), committed
    bytes: [u64; 3],
    peak: u64,
    waits: usize,
    changes: Vec<[u64; 9]>,
}
struct Credits {
    state: Mutex<State>,
    space: Condvar,
    quota: Cost,
    total: u64,
    live: u64,
    deadline: Instant,
}
impl Credits {
    fn new(owners: &[usize], sizes: &[u64], peers: usize, info_bytes: usize, live: u64) -> Self {
        assert_eq!(sizes.len(), owners.len());
        let setup = Cost::setup(peers, sizes.len(), info_bytes);
        let quota = sizes.iter().copied().fold(setup, Cost::add);
        assert!(quota.within(Cost {
            tx: MAX_WIRE,
            rx: MAX_WIRE,
            messages: MAX_FRAMES,
            asks: MAX_REQUESTS
        }));
        let pieces = sizes
            .iter()
            .zip(owners)
            .map(|(&bytes, &owner)| {
                assert!((1..=u64::from(PIECE)).contains(&bytes) && bytes <= live && owner < peers);
                Request {
                    owner,
                    bytes,
                    phase: Phase::Ready,
                }
            })
            .collect();
        Self {
            state: Mutex::new(State {
                pieces,
                cost: setup,
                bytes: [0; 3],
                peak: 0,
                waits: 0,
                changes: vec![],
            }),
            quota,
            total: sizes.iter().sum(),
            live,
            deadline: until(),
            space: Condvar::new(),
        }
    }

    // A single lock spans byte admission, piece ownership and the wire debit.
    fn advance(&self, index: usize, peer: usize, next: Phase, start: Instant) -> R<()> {
        let mut state = self.state.lock().expect("credit ledger");
        assert_eq!(state.pieces[index].owner, peer);
        let n = state.pieces[index].bytes;
        if next == Phase::InFlight {
            if state.bytes[0] + state.bytes[1] + n > self.live {
                state.waits += 1;
            }
            while state.bytes[0] + state.bytes[1] + n > self.live {
                let left = self
                    .deadline
                    .checked_duration_since(Instant::now())
                    .ok_or("credit deadline")?;
                let (guard, timeout) = self.space.wait_timeout(state, left).expect("credit wait");
                if timeout.timed_out() {
                    return Err("credit deadline".into());
                }
                state = guard;
            }
            if Instant::now() >= self.deadline {
                return Err("request deadline".into());
            }
        }
        match (state.pieces[index].phase, next) {
            (Phase::Ready, Phase::InFlight) => {
                let charged = state.cost.add(n);
                assert!(charged.within(self.quota));
                state.cost = charged;
                state.bytes[0] += n;
            }
            (Phase::InFlight, Phase::Pending) => {
                state.bytes[0] -= n;
                state.bytes[1] += n;
            }
            (Phase::Pending, Phase::Committed) => {
                state.bytes[1] -= n;
                state.bytes[2] += n;
            }
            _ => return Err("expected one complete visit per piece".into()),
        }
        state.pieces[index].phase = next;
        let [flight, pending, stored] = state.bytes;
        assert!(flight + pending <= self.live && flight + pending + stored <= self.total);
        state.peak = state.peak.max(flight + pending);
        let cost = state.cost;
        state.changes.push([
            tick(start),
            index as u64,
            peer as u64,
            next as u64,
            flight,
            pending,
            stored,
            cost.tx,
            cost.rx,
        ]);
        drop(state);
        if next == Phase::Committed {
            self.space.notify_all();
        }
        Ok(())
    }

    fn receipt(&self) -> serde_json::Value {
        let state = self.state.lock().expect("ledger");
        assert_eq!(state.bytes, [0, 0, self.total]);
        assert_eq!(state.cost, self.quota);
        assert!(state.pieces.iter().all(|p| p.phase == Phase::Committed));
        json!({"limit":self.live,"peak":state.peak,"waits":state.waits,
             "granted":state.cost.view(),"events":state.changes})
    }
}
struct Received {
    log: Log,
    intervals: Vec<[u64; 4]>,
    opened: u64,
    closed: u64,
}
fn tick(start: Instant) -> u64 {
    start.elapsed().as_nanos() as u64
}

fn receive(
    origin: &Origin,
    id: usize,
    f: &Fixture,
    plan: &[usize],
    start: Instant,
    handoff: &SyncSender<(usize, Vec<u8>)>,
    credits: &Credits,
) -> R<Received> {
    let pin = f.pinned()?;
    let manifest = f.binding.manifest();
    pin.verify_manifest(manifest)?;
    let endpoint = origin.listener.local_addr()?;
    assert!(endpoint.ip().is_loopback());
    let opened = tick(start);
    let timeout = Duration::from_secs(5);
    let mut stream = TcpStream::connect_timeout(&endpoint, timeout)?;
    stream.set_nodelay(true)?;
    stream.set_read_timeout(Some(timeout))?;
    stream.set_write_timeout(Some(timeout))?;
    let mut hello = [0u8; 68];
    hello[..20].copy_from_slice(b"\x13BitTorrent protocol");
    hello[25] = 16;
    hello[28..48].copy_from_slice(&f.binding.info_hash()[..20]);
    hello[48..].fill(99);
    stream.write_all(&hello)?;
    let mut other = [0; 68];
    stream.read_exact(&mut other)?;
    hello[48..].fill(21 + id as u8);
    assert_eq!(hello, other);
    let mut log = Log {
        sent: 68,
        received: 68,
        ..Log::default()
    };
    log.write(&mut stream, b"\x14\x00d1:md11:ut_metadatai1eee")?;
    let n = f.binding.info_bytes().len();
    let extension = format!("\x14\x00d1:md11:ut_metadatai1ee13:metadata_sizei{n}ee");
    assert_eq!(extension.as_bytes(), log.frame(&mut stream)?);
    let mut expected = vec![0; 1 + manifest.chunks().len().div_ceil(8)];
    expected[0] = 5;
    for i in &origin.offered {
        expected[1 + i / 8] |= 128 >> (i % 8);
    }
    assert_eq!(expected, log.frame(&mut stream)?);
    log.write(&mut stream, b"\x14\x01d8:msg_typei0e5:piecei0ee")?;
    let prefix = format!("\x14\x01d8:msg_typei1e5:piecei0e10:total_sizei{n}ee");
    let metadata = log.frame(&mut stream)?;
    f.binding
        .verify_info_bytes(metadata.strip_prefix(prefix.as_bytes()).ok_or("metadata")?)?;
    log.write(&mut stream, &[2])?;
    assert_eq!(log.frame(&mut stream)?, [1]);
    let mut intervals = vec![];
    for &index in plan {
        assert!(origin.offered.contains(&index));
        let piece = &manifest.chunks()[index];
        let mut request = [0; 13];
        request[0] = 6;
        request[1..5].copy_from_slice(&(index as u32).to_be_bytes());
        request[9..].copy_from_slice(&piece.size.to_be_bytes());
        credits.advance(index, id, Phase::InFlight, start)?;
        let before = tick(start);
        log.write(&mut stream, &request)?;
        let issued = tick(start);
        let mut header = [0; 13];
        stream.read_exact(&mut header)?;
        assert_eq!(&header[..4], &(piece.size + 9).to_be_bytes());
        assert_eq!(header[4], 7);
        assert_eq!(&header[5..], &request[1..9]);
        let mut bytes = vec![0u8; piece.size as usize];
        stream.read_exact(&mut bytes)?;
        let complete = tick(start);
        log.received += 13 + bytes.len() as u64;
        log.inbound += 1;
        pin.verify_chunk(manifest.id(), index, &bytes)?;
        intervals.push([index as u64, before, issued, complete]);
        log.bytes += bytes.len() as u64;
        credits.advance(index, id, Phase::Pending, start)?;
        handoff.send((index, bytes)).map_err(|_| "writer")?;
    }
    log.write(&mut stream, &[3])?;
    stream.shutdown(Shutdown::Write)?;
    Ok(Received {
        log,
        intervals,
        opened,
        closed: tick(start),
    })
}

struct Group {
    mirror: bool,
    peers: Vec<Origin>,
}

impl Group {
    fn new(root: &Path, f: &Fixture, owner: &CellStoreV1, mirror: bool) -> R<Self> {
        let mut peers = vec![];
        let manifest = f.binding.manifest();
        for i in 0..MAX_PEERS {
            let offered = (0..manifest.chunks().len())
                .filter(|k| mirror || k % MAX_PEERS == i)
                .collect::<Vec<_>>();
            let path = root.join(format!("{mirror}_{i}.db"));
            f.provision(owner, &store(&path)?, manifest, &offered)?;
            let disk = read(&path)?;
            for (ix, item) in manifest.chunks().iter().enumerate() {
                assert_eq!(disk.chunk(item.sha256)?.is_some(), offered.contains(&ix));
            }
            let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0))?;
            listener.set_nonblocking(true)?;
            peers.push(Origin {
                path,
                listener,
                offered,
            });
        }
        Ok(Self { mirror, peers })
    }

    fn visit(&self, run: usize, mode: char, f: &Fixture, path: &Path) -> R<()> {
        let prep = Instant::now();
        let file = f.binding.manifest();
        let pin = f.pinned()?;
        pin.verify_manifest(file)?;
        let sizes = file
            .chunks()
            .iter()
            .map(|c| u64::from(c.size))
            .collect::<Vec<_>>();
        let n = sizes.len();
        let size = sizes.iter().sum::<u64>();
        let native = mode == 'N';
        let active = if self.mirror && matches!(mode, 'N' | 'A') {
            1
        } else {
            MAX_PEERS
        };
        let owners = (0..n).map(|k| k % active).collect::<Vec<_>>();
        let mut plan = vec![vec![]; active];
        for (index, &peer) in owners.iter().enumerate() {
            assert!(self.peers[peer].offered.contains(&index));
            plan[peer].push(index);
        }
        let width = u64::from(PIECE);
        let capacity = match mode {
            'N' => 0,
            'L' => 5 * width,
            'P' => 2 * width,
            'Q' => width,
            'A' => width + sizes[n - 1],
            _ => return Err("fixed experiment".into()),
        };
        let info_bytes = f.binding.info_bytes().len();
        let budget = (!native).then(|| Credits::new(&owners, &sizes, active, info_bytes, capacity));
        let endpoints = self
            .peers
            .iter()
            .map(|p| p.listener.local_addr())
            .collect::<Result<Vec<_>, _>>()?;
        assert!(endpoints.iter().all(|p| p.ip().is_loopback()));
        let database = store(path)?;
        let label = 10 * run as u64 + 1;
        let mut operation = session(label)?;
        let launch = Barrier::new(1 + active + if native { 0 } else { active });
        let start = Instant::now();
        let (sources, packets, gate_ns, join_ns) = thread::scope(|scope| -> R<_> {
            let gate = &launch;
            let servers = (0..active)
                .map(|i| {
                    scope.spawn(move || {
                        gate.wait();
                        self.peers[i].serve(f, i, label + 1 + i as u64)
                    })
                })
                .collect::<Vec<_>>();
            let (sender, queue) = sync_channel(1);
            let mut workers = vec![];
            if let Some(book) = &budget {
                for (i, order) in plan.iter().enumerate() {
                    let handoff = sender.clone();
                    workers.push(scope.spawn(move || {
                        gate.wait();
                        receive(&self.peers[i], i, f, order, start, &handoff, book)
                    }));
                }
            }
            drop(sender);
            let ready = tick(start);
            gate.wait();
            if let Some(book) = &budget {
                database.put_manifest(file.id(), &file.encode())?;
                for (index, bytes) in queue {
                    pin.verify_chunk(file.id(), index, &bytes)?;
                    database.put_chunk(&file.chunks()[index], &bytes)?;
                    drop(bytes);
                    // Return only RAM credit. The wire debit is permanent.
                    book.advance(index, owners[index], Phase::Committed, start)?;
                }
            } else {
                let report = fetch_cell_bep52_with_content(
                    &database,
                    &f.binding,
                    &pin,
                    &endpoints,
                    [99; 20],
                    &mut operation,
                )?;
                assert_eq!(report.cached_chunks, 0);
                assert_eq!(report.downloaded_chunks as usize, n);
                assert_eq!(report.downloaded_bytes, size);
                assert_eq!(
                    report.supplying_peers,
                    endpoints[..active].iter().copied().collect()
                );
            }
            let mut results = vec![];
            for worker in workers {
                results.push(worker.join().expect("receiver")?);
            }
            let mut receipts = vec![];
            for server in servers {
                receipts.push(server.join().expect("supplier")?);
            }
            Ok((receipts, results, ready, tick(start)))
        })?;
        let mut counters = vec![];
        let mut windows = vec![];
        let mut actual = Cost::default();
        for (peer, source) in sources.iter().enumerate() {
            let wanted = &plan[peer];
            if !self.mirror {
                assert_eq!(source.sequence, *wanted);
            }
            let amount = wanted.iter().map(|&i| sizes[i]).sum::<u64>();
            assert_eq!(source.received, 139 + 17 * wanted.len() as u64);
            assert_eq!(
                source.sent,
                (178 + info_bytes + n.div_ceil(8)) as u64 + 13 * wanted.len() as u64 + amount
            );
            assert_eq!(source.inbound, 4 + wanted.len() as u64);
            assert_eq!(source.outbound, source.inbound);
            actual.tx += source.received;
            actual.rx += source.sent;
            actual.messages += source.inbound + source.outbound + 2;
            actual.asks += wanted.len();
            if !native {
                let incoming = &packets[peer];
                assert_eq!(source.received, incoming.log.sent);
                assert_eq!(source.sent, incoming.log.received);
                assert_eq!(source.inbound, incoming.log.outbound);
                assert_eq!(source.outbound, incoming.log.inbound);
                assert_eq!(incoming.log.bytes, amount);
                windows.push(json!([
                    peer,
                    incoming.opened,
                    incoming.closed,
                    incoming.intervals
                ]));
            }
            counters.push(json!([peer, wanted, source.received, source.sent, amount]));
        }
        if let Some(book) = &budget {
            assert_eq!(actual, book.quota);
            let check = fetch_cell_bep52_with_content(
                &database,
                &f.binding,
                &pin,
                &[],
                [99; 20],
                &mut operation,
            )?;
            assert_eq!(check.cached_chunks as usize, n);
            assert_eq!(check.downloaded_bytes, 0);
        }
        let u = operation.usage();
        assert_eq!(u.completed_fetches, 1);
        assert_eq!(u.dht_query_attempts + u.refused_connections, 0);
        if native {
            assert_eq!((u.sent_bytes, u.received_bytes), (actual.tx, actual.rx));
            assert_eq!(u.connection_attempts, active as u64);
        } else {
            assert_eq!(u.connection_attempts + u.sent_bytes + u.received_bytes, 0);
        }
        drop(database);
        let complete = tick(start);
        let reopened = read(path)?;
        let observation = f
            .content
            .verify_cached(&reopened, &f.expected(), f.pin, &mut scan()?)?;
        assert_eq!(observation.usage().attempted_scans, 1);
        assert_eq!(
            observation.usage().reserved_payload_bytes,
            size + CONFIG.len() as u64
        );
        let delivered = path.with_extension("delivered");
        reopened.materialize(file, &delivered)?;
        assert!(fs::read(&delivered)? == words(size as usize));
        let times = [gate_ns, join_ns, complete, tick(start), tick(prep)];
        println!(
            "{}",
            json!({"run":run,"mirror":self.mirror,"mode":mode,"wire":actual.view(),
          "sources":counters,"windows":windows,"time":times,"payload":size,"verified":true,
          "credit":budget.as_ref().map(Credits::receipt)})
        );
        Ok(())
    }
}

fn main() -> R<()> {
    let root = PathBuf::from(
        std::env::args_os()
            .nth(1)
            .ok_or("new trial directory required")?,
    );
    fs::create_dir(&root)?;
    let mut run = 0usize;
    for (full, tail) in [(2, 1), (7, 4096), (7, 16384), (10, 260)] {
        let size = full * PIECE as usize + tail;
        let case = root.join(format!("size{size}"));
        fs::create_dir(&case)?;
        let owner = store(case.join("owner.db"))?;
        let fixture = Fixture::start(&case, &owner, size)?;
        let groups = [
            Group::new(&case, &fixture, &owner, false)?,
            Group::new(&case, &fixture, &owner, true)?,
        ];
        let modes = ['N', 'L', 'P', 'Q', 'A'];
        for turn in 0..modes.len() {
            for offset in 0..groups.len() {
                let group = &groups[(turn + offset) % groups.len()];
                for j in 0..modes.len() {
                    let mode = modes[(j + turn) % modes.len()];
                    let trial = case.join(format!("trial{run}"));
                    fs::create_dir(&trial)?;
                    let path = trial.join("received.db");
                    fixture.provision(&owner, &store(&path)?, &fixture.aux, &[0])?;
                    group.visit(run, mode, &fixture, &path)?;
                    fs::remove_dir_all(trial)?;
                    run += 1;
                }
            }
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn pending_and_inflight_share_one_balance() -> R<()> {
        let sizes = [16384, 16384, 260];
        let book = Credits::new(&[0, 1, 2], &sizes, 3, 151, 16644);
        let start = Instant::now();
        book.advance(0, 0, Phase::InFlight, start)?;
        book.advance(0, 0, Phase::Pending, start)?;
        book.advance(2, 2, Phase::InFlight, start)?;
        assert_eq!(book.state.lock().expect("state").bytes, [260, 16384, 0]);
        book.advance(0, 0, Phase::Committed, start)?;
        book.advance(1, 1, Phase::InFlight, start)?;
        for i in [1, 2] {
            book.advance(i, i, Phase::Pending, start)?;
            book.advance(i, i, Phase::Committed, start)?;
        }
        assert_eq!(book.receipt()["peak"], 16644);
        Ok(())
    }

    #[test]
    fn a_single_mirror_pays_for_one_session() {
        let sizes = [16384, 16384, 260];
        let single = Credits::new(&[0, 0, 0], &sizes, 1, 151, 16384);
        let striped = Credits::new(&[0, 1, 2], &sizes, 3, 151, 16384);
        assert_eq!(single.quota.view(), [190, 33397, 16, 3]);
        assert_eq!(striped.quota.view(), [468, 34057, 36, 3]);
        assert_eq!(single.total, striped.total);
    }
}
