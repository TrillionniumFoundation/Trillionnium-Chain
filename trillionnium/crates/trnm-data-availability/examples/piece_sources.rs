//! Fixed public interoperability example. Native receive for one TCV2 manifest.
//! A tiny loopback fixture supplies real partial stores and accurate bitfields.
//! No peer discovery, default service, untrusted inputs, or publication.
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
use trnm_data_availability::cell::*;

const PIECE: u32 = 16384;
const SIZE: u32 = 10 * PIECE + 260;
const PREFILL: [usize; 4] = [0, 3, 5, 10];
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
fn words() -> Vec<u8> {
    (0..SIZE / 4)
        .flat_map(|i| {
            let z = i.wrapping_mul(2654435761).wrapping_add(7919);
            (0x3f000000 | (z & 0x7fffff)).to_le_bytes()
        })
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
    fn start(root: &Path, db: &CellStoreV1) -> R<Self> {
        let (asset, config) = (root.join("asset"), root.join("control"));
        fs::write(&asset, words())?;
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

struct Trial<'a> {
    f: &'a Fixture,
    layout: &'a str,
    origins: Vec<Origin>,
    id: u64,
}
impl Trial<'_> {
    fn fetch(&self, dbpath: &Path, stage: usize) -> R<()> {
        let start = Instant::now();
        let f = self.f;
        let m = f.binding.manifest();
        let cached = match stage {
            0 => vec![],
            2 => PREFILL.to_vec(),
            _ => (0..11).collect(),
        };
        let target = store(dbpath)?;
        let mut need = vec![true; m.chunks().len()];
        for &i in &cached {
            need[i] = false;
        }
        let mut expected = Vec::new();
        let mut addresses = Vec::new();
        for peer in &self.origins {
            let addr = peer.listener.local_addr()?;
            assert!(addr.ip().is_loopback());
            addresses.push(addr);
            if need.iter().any(|v| *v) {
                let take = peer
                    .offered
                    .iter()
                    .copied()
                    .filter(|i| need[*i])
                    .collect::<Vec<_>>();
                assert!(!take.is_empty());
                for &ix in &take {
                    need[ix] = false;
                }
                expected.push(take);
            }
        }
        assert!(need.iter().all(|x| !*x));
        let pin = f.pinned()?;
        let ticket = (4 * self.id + stage as u64 + 1) * 10;
        let mut reservation = session(ticket)?;
        let n = expected.len();
        let (r, logs) = thread::scope(|s| -> R<_> {
            let handles = self
                .origins
                .iter()
                .take(n)
                .enumerate()
                .map(|(i, peer)| s.spawn(move || peer.serve(f, i, ticket + 1 + i as u64)))
                .collect::<Vec<_>>();
            let result = fetch_cell_bep52_with_content(
                &target,
                &f.binding,
                &pin,
                &addresses,
                [99; 20],
                &mut reservation,
            );
            let logs = handles
                .into_iter()
                .map(|h| h.join().expect("fixture sender"))
                .collect::<R<Vec<_>>>()?;
            Ok((result?, logs))
        })?;
        let transfer = start.elapsed().as_nanos() as u64;
        drop(target);
        assert_eq!(r.manifest_id, m.id());
        assert_eq!(r.info_hash, f.binding.info_hash());
        assert_eq!(r.payload_sha256, m.payload_sha256());
        assert_eq!(r.payload_bytes, m.size());
        assert_eq!(r.cached_chunks, cached.len());
        assert_eq!(r.downloaded_chunks, 11 - cached.len());
        assert_eq!(
            r.supplying_peers,
            addresses.iter().take(n).copied().collect()
        );
        let u = reservation.usage();
        assert_eq!(u.connection_attempts, n as u64);
        assert_eq!(u.completed_fetches, 1);
        assert_eq!(u.refused_connections + u.dht_query_attempts, 0);
        assert_eq!(u.sent_bytes, logs.iter().map(|l| l.received).sum::<u64>());
        assert_eq!(u.received_bytes, logs.iter().map(|l| l.sent).sum::<u64>());
        assert_eq!(u.sent_messages, logs.iter().map(|l| l.inbound).sum::<u64>());
        assert_eq!(
            u.received_messages,
            logs.iter().map(|l| l.outbound).sum::<u64>()
        );
        let mut events = vec![];
        for (i, peer) in self.origins.iter().enumerate() {
            let native = peer.offered.len() == 11;
            let idle = Log::default();
            let log = logs.get(i).unwrap_or(&idle);
            let want = expected.get(i).cloned().unwrap_or_default();
            let amount = want
                .iter()
                .map(|&ix| m.chunks()[ix].size as u64)
                .sum::<u64>();
            if !native {
                assert_eq!(log.sequence, want);
                assert_eq!(log.bytes, amount);
            }
            events.push(json!({"peer":i,"native_seed":native,"offers":peer.offered,"expected":want,
                "observed":if native{None}else{Some(&log.sequence)},"payload":amount,
                "received":log.received,"sent":log.sent,"request_frames":log.inbound,"response_frames":log.outbound}));
        }
        let closed = read(dbpath)?;
        let observed = f
            .content
            .verify_cached(&closed, &f.expected(), f.pin, &mut scan()?)?;
        assert_eq!(observed.usage().attempted_scans, 1);
        assert_eq!(
            observed.usage().reserved_payload_bytes,
            SIZE as u64 + CONFIG.len() as u64
        );
        let dest = dbpath.with_extension(format!("done{stage}"));
        closed.materialize(m, &dest)?;
        assert!(fs::read(&dest)? == words());
        println!(
            "{}",
            json!({"kind":"stage","layout":self.layout,"stage":stage,
            "cached":cached,"connections":u.connection_attempts,"pieces":r.downloaded_chunks,
            "data":r.downloaded_bytes,"tx":u.sent_bytes,"rx":u.received_bytes,
            "dht":u.dht_query_attempts,"transfer_ns":transfer,"elapsed_ns":start.elapsed().as_nanos() as u64,
            "completed":u.completed_fetches,"events":events,"strong_reopen":true})
        );
        Ok(())
    }
}

fn exercise(
    root: &Path,
    owner: &CellStoreV1,
    f: &Fixture,
    id: u64,
    name: &str,
    sets: Vec<Vec<usize>>,
) -> R<()> {
    let folder = root.join(name);
    fs::create_dir(&folder)?;
    let m = f.binding.manifest();
    let mut origins = vec![];
    for (i, offered) in sets.into_iter().enumerate() {
        let path = folder.join(format!("peer{i}.db"));
        f.provision(owner, &store(&path)?, m, &offered)?;
        let disk = read(&path)?;
        let mut got = vec![];
        for (ix, c) in m.chunks().iter().enumerate() {
            if disk.chunk(c.sha256)?.is_some() {
                got.push(ix);
            }
        }
        assert_eq!(got, offered);
        let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0))?;
        listener.set_nonblocking(true)?;
        origins.push(Origin {
            path,
            listener,
            offered,
        });
    }
    let t = Trial {
        f,
        layout: name,
        origins,
        id,
    };
    let cold = folder.join("cold.db");
    f.provision(owner, &store(&cold)?, &f.aux, &[0])?;
    t.fetch(&cold, 0)?;
    t.fetch(&cold, 1)?;
    let subset = folder.join("subset.db");
    {
        let another = store(&subset)?;
        f.provision(owner, &another, &f.aux, &[0])?;
        f.provision(&read(&cold)?, &another, m, &PREFILL)?;
    }
    t.fetch(&subset, 2)?;
    t.fetch(&subset, 3)?;
    Ok(())
}

fn main() -> R<()> {
    let root = PathBuf::from(
        std::env::args_os()
            .nth(1)
            .ok_or("new trial directory required")?,
    );
    fs::create_dir(&root)?;
    let db = store(root.join("owner.db"))?;
    let f = Fixture::start(&root, &db)?;
    let all: Vec<usize> = (0..11).collect();
    let layout = |k: usize, p: fn(usize, usize) -> bool| {
        (0..k)
            .map(|j| (0..11).filter(|i| p(*i, j)).collect::<Vec<_>>())
            .collect::<Vec<_>>()
    };
    let paired = layout(3, |i, j| i % 3 != j);
    let plans = [
        ("one", vec![all.clone()]),
        ("mirrors", vec![all; 3]),
        ("even_odd", layout(2, |i, j| i % 2 == j)),
        ("striped", layout(3, |i, j| i % 3 == j)),
        ("ranged", layout(3, |i, j| i / 4 == j)),
        ("paired", paired.clone()),
        ("paired_reverse", paired.into_iter().rev().collect()),
    ];
    for (id, (name, sets)) in plans.into_iter().enumerate() {
        exercise(&root, &db, &f, id as u64, name, sets)?;
    }
    Ok(())
}
