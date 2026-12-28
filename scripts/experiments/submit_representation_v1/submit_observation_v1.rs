//! Isolated loopback. Four signed commands plus the 12 original maintenance blocks.
//! Last step is one evaluator commit, never a full evaluation or a gain decision.
#![cfg(all(target_os = "linux", feature = "pq-native-openssl"))]
// Isolated lossless representation for the existing, signed Submit request.
// Only unchanged revalidated frames enter the original node. Separate socketpairs measure both encodings.
// This research codec has no network endpoint, verification API or grant.
use trnm_protocol::{pq_frame::TPQ1_SIGNED_BYTES, pq_legacy_profile::MAX_WIRE};
const WRAP: &[u8; 4] = b"TCB1";
const BEFORE: &[u8] = br#"{"op":"submit","packet":""#;
const AFTER: &[u8] = br#""}"#;
const HEAD: usize = 8 + TPQ1_SIGNED_BYTES;
fn compact_submit(w: &[u8]) -> Option<Vec<u8>> {
    if w.len() > MAX_WIRE || w.len() < HEAD + BEFORE.len() + AFTER.len() + 2 {
        return None;
    }
    let l = u32::from_be_bytes(w[4..8].try_into().ok()?) as usize;
    if l != w.len() - HEAD {
        return None;
    }
    let hexpart = w.get(HEAD..)?.strip_prefix(BEFORE)?.strip_suffix(AFTER)?;
    if hexpart.len() % 2 != 0 || !hexpart.iter().all(|b| matches!(*b,b'0'..=b'9'|b'a'..=b'f')) {
        return None;
    }
    let mut out = Vec::with_capacity(4 + HEAD + hexpart.len() / 2);
    out.extend_from_slice(WRAP);
    out.extend_from_slice(&w[..HEAD]);
    let offset = out.len();
    out.resize(offset + hexpart.len() / 2, 0);
    hex::decode_to_slice(hexpart, &mut out[offset..]).ok()?;
    Some(out)
}
fn expand_submit(c: &[u8]) -> Option<Vec<u8>> {
    if c.len() > MAX_WIRE || c.len() <= 4 + HEAD {
        return None;
    }
    let v = c.strip_prefix(WRAP)?;
    let l = u32::from_be_bytes(v[4..8].try_into().ok()?) as usize;
    let part = v.get(HEAD..)?;
    let size = BEFORE.len() + 2 * part.len() + AFTER.len();
    if size != l || HEAD + size > MAX_WIRE {
        return None;
    }
    let mut out = Vec::with_capacity(HEAD + size);
    out.extend_from_slice(&v[..HEAD]);
    out.extend_from_slice(BEFORE);
    let offset = out.len();
    out.resize(offset + 2 * part.len(), 0);
    hex::encode_to_slice(part, &mut out[offset..]).ok()?;
    out.extend_from_slice(AFTER);
    Some(out)
}
// Sender-side optimization when the original packet is still available.
// Check exact lower-case representation before reusing the supplied packet.
fn pack_known(w: &[u8], raw: &[u8]) -> Option<Vec<u8>> {
    if raw.is_empty() || raw.len() > MAX_WIRE / 2 || w.len() > MAX_WIRE {
        return None;
    }
    let l = BEFORE.len() + raw.len() * 2 + AFTER.len();
    if w.len() != HEAD + l || u32::from_be_bytes(w[4..8].try_into().ok()?) as usize != l {
        return None;
    }
    let hexpart = w.get(HEAD..)?.strip_prefix(BEFORE)?.strip_suffix(AFTER)?;
    let mut check = vec![0; raw.len() * 2];
    hex::encode_to_slice(raw, &mut check).ok()?;
    if check != hexpart {
        return None;
    }
    let mut out = Vec::with_capacity(4 + HEAD + raw.len());
    out.extend_from_slice(WRAP);
    out.extend_from_slice(&w[..HEAD]);
    out.extend_from_slice(raw);
    Some(out)
}
// Independent, non-dispatching laboratory with a private socketpair.
// TLS streams use public development fixtures and a separate ALPN. Nothing persists.
mod record_lab {
    use super::{expand_submit, Fixture, MAX_WIRE};
    use openssl::ssl::{
        select_next_proto, AlpnError, Ssl, SslContext, SslMethod, SslOptions, SslSessionCacheMode,
        SslStream, SslVerifyMode, SslVersion,
    };
    use openssl::x509::X509VerifyResult;
    use std::{
        io::{Read, Result, Write},
        os::unix::net::UnixStream,
        thread::{self, JoinHandle},
        time::Duration,
    };
    use trnm_pon_node::ingress::pq_network::tls::PqTlsClient;
    const PROTO: &[u8] = b"\x11trnm-audit-size/1";
    #[derive(Debug)]
    struct Counter {
        inner: UnixStream,
        n: usize,
    }
    impl Read for Counter {
        fn read(&mut self, b: &mut [u8]) -> Result<usize> {
            self.inner.read(b)
        }
    }
    impl Write for Counter {
        fn write(&mut self, b: &[u8]) -> Result<usize> {
            let n = self.inner.write(b)?;
            self.n += n;
            Ok(n)
        }
        fn flush(&mut self) -> Result<()> {
            self.inner.flush()
        }
    }
    fn session(f: &Fixture, server: bool) -> (Ssl, Vec<u8>) {
        let (local, other) = if server {
            (&f.server, &f.peer)
        } else {
            (&f.peer, &f.server)
        };
        let mut ctx = SslContext::builder(SslMethod::tls()).unwrap();
        ctx.set_min_proto_version(Some(SslVersion::TLS1_3)).unwrap();
        ctx.set_max_proto_version(Some(SslVersion::TLS1_3)).unwrap();
        ctx.set_groups_list("X25519MLKEM768").unwrap();
        ctx.set_sigalgs_list("mldsa65").unwrap();
        ctx.set_ciphersuites("TLS_AES_256_GCM_SHA384").unwrap();
        ctx.set_session_cache_mode(SslSessionCacheMode::OFF);
        ctx.set_options(SslOptions::NO_RENEGOTIATION | SslOptions::NO_TICKET);
        ctx.set_num_tickets(0).unwrap();
        ctx.set_max_early_data(0).unwrap();
        ctx.set_verify(if server {
            SslVerifyMode::PEER | SslVerifyMode::FAIL_IF_NO_PEER_CERT
        } else {
            SslVerifyMode::PEER
        });
        ctx.set_verify_depth(0);
        ctx.cert_store_mut().add_cert(f.ca.clone()).unwrap();
        ctx.set_certificate(&local.certificate).unwrap();
        ctx.set_private_key(&local.key).unwrap();
        ctx.check_private_key().unwrap();
        if server {
            ctx.set_alpn_select_callback(|_, v| {
                select_next_proto(PROTO, v).ok_or(AlpnError::ALERT_FATAL)
            })
        } else {
            ctx.set_alpn_protos(PROTO).unwrap()
        }
        let mut ssl = Ssl::new(&ctx.build()).unwrap();
        if !server {
            ssl.set_hostname("localhost").unwrap();
            ssl.param_mut().set_host("localhost").unwrap()
        }
        (ssl, other.certificate.to_der().unwrap())
    }
    fn channel(
        (ssl, peer): (Ssl, Vec<u8>),
        socket: UnixStream,
        server: bool,
    ) -> SslStream<Counter> {
        let timeout = Some(Duration::from_secs(10));
        socket.set_read_timeout(timeout).unwrap();
        socket.set_write_timeout(timeout).unwrap();
        let mut s = SslStream::new(
            ssl,
            Counter {
                inner: socket,
                n: 0,
            },
        )
        .unwrap();
        if server {
            s.accept().unwrap()
        } else {
            s.connect().unwrap()
        }
        assert_eq!(s.ssl().verify_result(), X509VerifyResult::OK);
        assert_eq!(s.ssl().peer_certificate().unwrap().to_der().unwrap(), peer);
        assert_eq!(s.ssl().selected_alpn_protocol(), Some(&PROTO[1..]));
        assert_eq!(s.ssl().version_str(), "TLSv1.3");
        assert_eq!(
            s.ssl().current_cipher().unwrap().name(),
            "TLS_AES_256_GCM_SHA384"
        );
        s
    }
    pub struct Arm {
        io: SslStream<Counter>,
        handle: JoinHandle<(usize, usize, Vec<Vec<u8>>)>,
        plain: Vec<Vec<u8>>,
        hs: usize,
    }
    impl Arm {
        pub fn start(f: &Fixture, compressed: bool, n: usize) -> Self {
            let (s, c) = UnixStream::pair().unwrap();
            let server = session(f, true);
            let checker: PqTlsClient = f.client();
            let handle = thread::spawn(move || {
                let mut io = channel(server, s, true);
                let hs = io.get_ref().n;
                let mut history = Vec::new();
                for _ in 0..n {
                    let mut hdr = [0u8; 4];
                    io.read_exact(&mut hdr).unwrap();
                    let l = u32::from_be_bytes(hdr) as usize;
                    assert!(l > 0 && l <= MAX_WIRE);
                    let mut b = vec![0; l];
                    io.read_exact(&mut b).unwrap();
                    let w = if compressed {
                        expand_submit(&b).unwrap()
                    } else {
                        b
                    };
                    let v = checker.restore_prepared(&w).unwrap();
                    assert_eq!(v.wire(), w.as_slice());
                    history.push(w);
                    io.write_all(b"OK").unwrap();
                    io.flush().unwrap();
                }
                (hs, io.get_ref().n - hs, history)
            });
            let io = channel(session(f, false), c, false);
            let hs = io.get_ref().n;
            Self {
                io,
                handle,
                plain: Vec::new(),
                hs,
            }
        }
        pub fn feed(&mut self, b: &[u8], wire: &[u8]) -> usize {
            let mut raw = (b.len() as u32).to_be_bytes().to_vec();
            raw.extend_from_slice(b);
            let n = self.io.get_ref().n;
            self.io.write_all(&raw).unwrap();
            self.io.flush().unwrap();
            let mut ack = [0; 2];
            self.io.read_exact(&mut ack).unwrap();
            assert_eq!(&ack, b"OK");
            self.plain.push(wire.to_vec());
            self.io.get_ref().n - n
        }
        pub fn finish(self) -> [usize; 4] {
            let (hs, acks, bytes) = self.handle.join().unwrap();
            assert_eq!(self.plain, bytes);
            [self.hs, hs, self.io.get_ref().n - self.hs, acks]
        }
    }
}

// A data-independent alphabet table compares the original lowercase hex to
// an already available packet without allocating an additional hex buffer.
const fn make_pairs() -> [[u8; 2]; 256] {
    let hex = b"0123456789abcdef";
    let mut table = [[0u8; 2]; 256];
    let mut i = 0;
    while i < 256 {
        table[i] = [hex[i >> 4], hex[i & 15]];
        i += 1;
    }
    table
}
static PAIRS: [[u8; 2]; 256] = make_pairs();
fn pack_reusing_packet(w: &[u8], raw: &[u8]) -> Option<Vec<u8>> {
    if raw.is_empty() || raw.len() > MAX_WIRE / 2 || w.len() > MAX_WIRE {
        return None;
    }
    let l = BEFORE.len() + raw.len() * 2 + AFTER.len();
    if w.len() != HEAD + l || u32::from_be_bytes(w[4..8].try_into().ok()?) as usize != l {
        return None;
    }
    let body = w.get(HEAD..)?.strip_prefix(BEFORE)?.strip_suffix(AFTER)?;
    if !body
        .chunks_exact(2)
        .zip(raw)
        .all(|(got, byte)| got == PAIRS[*byte as usize])
    {
        return None;
    }
    let mut out = Vec::with_capacity(WRAP.len() + HEAD + raw.len());
    out.extend_from_slice(WRAP);
    out.extend_from_slice(&w[..HEAD]);
    out.extend_from_slice(raw);
    Some(out)
}

fn session_grid(f: &Fixture, wires: &[(Vec<u8>, Vec<u8>)], rep: usize) -> Vec<serde_json::Value> {
    let mut rows = Vec::new();
    for capacity in [1, 4, 16] {
        let mut bytes = [[0usize; 4]; 2];
        let mut elapsed = [0u128; 2];
        let chunks = wires.chunks_exact(capacity);
        assert!(chunks.remainder().is_empty());
        for (i, chunk) in chunks.enumerate() {
            for step in 0..2 {
                let mode = (i + rep + step) % 2;
                let start = Instant::now();
                let mut channel = record_lab::Arm::start(f, mode == 1, capacity);
                for (prepared, packed) in chunk {
                    channel.feed(if mode == 0 { prepared } else { packed }, prepared);
                }
                let record = channel.finish();
                elapsed[mode] += start.elapsed().as_nanos();
                for (total, value) in bytes[mode].iter_mut().zip(record) {
                    *total += value;
                }
            }
        }
        assert_eq!(bytes[0][3], bytes[1][3]);
        assert!(bytes[0][2] > bytes[1][2]);
        rows.push(
            serde_json::json!({"per_session":capacity,"sessions":wires.len()/capacity,
               "bytes":bytes,"elapsed_ns":elapsed}),
        );
    }
    rows
}
use serde_json::{json, Value};
use std::{
    fs,
    net::TcpListener,
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc,
    },
    thread,
    time::{Duration, Instant},
};
use trnm_pon_node::{
    ingress::{
        now,
        pq_network::{
            tls::{serve_pq_tls13, PqTlsClient, PqTlsIdentity, PqTlsServer},
            PqNetworkPolicy, PqTlsPins, TLS_HANDSHAKE_LIMIT,
        },
        Request,
    },
    Node, Settings,
};
use trnm_protocol::pq_native_accounts_v2::{AccountProfile, UnverifiedEnvelope};
#[allow(dead_code)]
#[path = "../src/ingress/pq_network/tls/fixtures.rs"]
mod fixtures;
use fixtures::Fixture;
#[allow(dead_code)]
#[path = "pq_application_local_cli/fixture.rs"]
mod fixture;
use fixture::Application;
#[test]
fn lossless_presend_fixture_with_original_tls() {
    for rep in 0..6 {
        let app = Application::new();
        let root = tempfile::tempdir().unwrap();
        let mut a = app.open(&root.path().join("producer"));
        let dir = root.path().join("receiver");
        let b = app.open(&dir);
        let p0 = Instant::now();
        let samples = app.samples(&mut a);
        let fixture_ns = p0.elapsed().as_nanos();
        app.assert_task_and_evaluator_state(&a, &samples);
        assert_eq!(samples.packets.len() as u64, TLS_HANDSHAKE_LIMIT);
        let l = TcpListener::bind("127.0.0.1:0").unwrap();
        let address = l.local_addr().unwrap();
        let stop = Arc::new(AtomicBool::new(false));
        let cancel = stop.clone();
        let server = app.tls.server();
        let client = app.tls.client();
        let h = thread::spawn(move || {
            serve_pq_tls13(l, b, Duration::from_secs(45), cancel, server).unwrap()
        });
        let mut obs = Vec::new();
        let mut wires = Vec::new();
        let start = Instant::now();
        for (i, p) in samples.packets.iter().enumerate() {
            let raw = p.encode_for_settings(&app.tls.settings).unwrap();
            let mut roles = Vec::new();
            for t in &p.transactions {
                let w = UnverifiedEnvelope::decode_for_profile(t, AccountProfile::ApplicationV6)
                    .unwrap();
                roles.push(json!({"kind":w.kind,"checks":w.verification_count(),"bytes":t.len()}));
            }
            let t0 = Instant::now();
            let prepared = client
                .prepare(
                    1 + i as u64,
                    now().unwrap() + 50,
                    Request::Submit {
                        packet: hex::encode(&raw),
                    },
                )
                .unwrap();
            let tpack = Instant::now();
            let mut timings = [0u128; 3];
            let mut packed: Option<Vec<u8>> = None;
            let start_mode = (i + rep) % 3;
            for offset in 0..3 {
                let mode = (offset + start_mode) % 3;
                let t = Instant::now();
                let result = match mode {
                    0 => compact_submit(prepared.wire()),
                    1 => pack_known(prepared.wire(), &raw),
                    _ => pack_reusing_packet(prepared.wire(), &raw),
                }
                .unwrap();
                timings[mode] = t.elapsed().as_nanos();
                if let Some(previous) = &packed {
                    assert_eq!(&result, previous);
                }
                packed = Some(result);
            }
            let packed = packed.unwrap();
            let texpand = Instant::now();
            let exact = expand_submit(&packed).unwrap();
            let trestore = Instant::now();
            assert_eq!(exact, prepared.wire());
            let checked = client.restore_prepared(&exact).unwrap();
            let tr = Instant::now();
            assert_eq!(checked.wire(), prepared.wire());
            assert_eq!(&packed[4 + HEAD..], raw.as_slice());
            assert!(pack_known(prepared.wire(), &raw[1..]).is_none());
            let mut different = raw.clone();
            *different.last_mut().unwrap() ^= 1;
            assert!(pack_reusing_packet(prepared.wire(), &different).is_none());
            assert!(pack_reusing_packet(prepared.wire(), &raw[1..]).is_none());
            wires.push((prepared.wire().to_vec(), packed.clone()));
            assert!(expand_submit(&packed[..packed.len() - 1]).is_none());
            assert!(expand_submit(&packed[4..]).is_none());
            let ready = Instant::now();
            let reply = client
                .send_with_evidence(address, &checked, Duration::from_secs(5))
                .unwrap();
            let t1 = Instant::now();
            assert!(
                reply.response().ok,
                "response {} {:?}",
                i,
                reply.response().value
            );
            obs.push(json!({"height":i+1,"packet_B":raw.len(),"request_B":prepared.wire().len(),"reply_B":reply.wire().len(),
                "commands":roles,"packed_B":packed.len(),"pack_ns":timings,"start":start_mode,
                "expand_ns":trestore.duration_since(texpand).as_nanos(),"check_ns":tr.duration_since(trestore).as_nanos(),
                "identity":true,"sent_original":true,"prepare_ns":tpack.duration_since(t0).as_nanos(),"exchange_ns":t1.duration_since(ready).as_nanos()}));
        }
        let total = start.elapsed().as_nanos();
        stop.store(true, Ordering::Release);
        h.join().unwrap();
        let cold_start = Instant::now();
        let b = app.open(&dir);
        let reopened = cold_start.elapsed().as_nanos();
        app.assert_task_and_evaluator_state(&b, &samples);
        let tip = a.active().unwrap().0;
        assert_eq!(b.active().unwrap().0, tip);
        assert_eq!(a.state_at(tip).unwrap(), b.state_at(tip).unwrap());
        let s = b.pq_network_status(&app.tls.policy).unwrap();
        assert_eq!(s["tls_handshake_attempts"], 16);
        assert_eq!(s["records"], 16);
        let grid = session_grid(&app.tls, &wires, rep);
        println!(
            "OBS{}",
            json!({"rep":rep,"grid":grid,"fixture_ns":fixture_ns,"transfer_loop_ns":total,"reopen_ns":reopened,
           "observations":obs,"handshakes":s["tls_handshake_attempts"],"inbound_signatures":s["inbound_signature_attempts"],
           "ingress_B":s["ingress_bytes"],"records":s["records"],"same_state":true})
        );
    }
}
