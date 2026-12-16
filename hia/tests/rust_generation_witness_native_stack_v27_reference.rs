#![recursion_limit = "256"]

//! Actual V24 cached signing, V25 owned transport and V26 native Linux I/O.
//! Physical callbacks are direct native symbols; Rust retains read-only audit bytes.
//! Independent original processes never supply a candidate decision or reply.
use serde_json::{Value, json};
use std::{
    env,
    ffi::{CStr, CString},
    fs,
    io::{self, Read, Write},
    os::{
        fd::{AsRawFd, FromRawFd},
        unix::{fs::PermissionsExt, net::UnixStream},
    },
    path::{Path, PathBuf},
    sync::{
        Arc, Mutex,
        atomic::{AtomicUsize, Ordering},
        mpsc,
    },
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};
use trnm_crypto_primitives::pq_auth::PqNativeSigningKey;
use trnm_pon_node::pq_rollback_witness::{
    Checkpoint, ConnectedWitnessTransport, DurableWitness, MAX_EXCHANGE, WitnessBinding,
    WitnessClient, WitnessTransport,
};
use trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki;
use trnm_service_settlement::native_generation_budget_v2::sha256;
use zeroize::Zeroizing;
type AnyResult<T> = Result<T, Box<dyn std::error::Error>>;
type EffectFn =
    unsafe extern "C" fn(*mut libc::c_void, u64, *const u8, usize, *mut u8, usize) -> u64;
type AuditFn = unsafe extern "C" fn(*mut libc::c_void, u64, *const u8, usize, *const u8, usize);
type GetFn = unsafe extern "C" fn(*mut libc::c_void) -> u64;
type LastFn = unsafe extern "C" fn(*mut libc::c_void, *mut u8, usize) -> u64;
fn require(ok: bool, message: &str) -> AnyResult<()> {
    if ok {
        Ok(())
    } else {
        Err(io::Error::other(message).into())
    }
}

fn le64(raw: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(raw[at..at + 8].try_into().unwrap())
}

fn identity(raw: &[u8]) -> Value {
    json!({"bytes":raw.len(),"sha256":hex::encode(sha256(raw))})
}

fn save_json(path: &Path, value: &Value) -> AnyResult<()> {
    let mut file = fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)?;
    serde_json::to_writer_pretty(&mut file, value)?;
    file.write_all(b"\n")?;
    Ok(())
}

fn key(seed: u8) -> PqNativeSigningKey {
    let seed = Zeroizing::new([seed; 32]);
    let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
    let id = ml_dsa_65_key_id_from_spki(&spki).unwrap();
    PqNativeSigningKey::from_owned_seed(seed, id).unwrap()
}
fn point_wire(point: Checkpoint) -> Vec<u8> {
    let mut out = point.sequence.to_be_bytes().to_vec();
    out.extend(point.root);
    out
}
struct LoggedTransport {
    inner: ConnectedWitnessTransport,
    start: mpsc::Sender<Instant>,
    label: String,
    transcript: Arc<Mutex<Vec<Value>>>,
}
impl WitnessTransport for LoggedTransport {
    fn exchange(&mut self, request: &[u8], until: Instant) -> trnm_pon_node::Result<Vec<u8>> {
        self.start
            .send(until)
            .map_err(|_| trnm_pon_node::Error::from("V13_SERVICE_THREAD_CLOSED"))?;
        let began = Instant::now();
        let answer = self.inner.exchange(request, until);
        let row = match &answer {
            Ok(reply) => {
                json!({"client":self.label,"request":hex::encode(request),"reply":hex::encode(reply),
                             "seconds":began.elapsed().as_secs_f64(),"actual_unix_stream":true})
            }
            Err(error) => {
                json!({"client":self.label,"request":hex::encode(request),"error":error.to_string(),
                              "seconds":began.elapsed().as_secs_f64(),"actual_unix_stream":true})
            }
        };
        self.transcript.lock().unwrap().push(row);
        answer
    }
}
struct External {
    path: PathBuf,
    context: [u8; 64],
    pin: [u8; 64],
    service: Option<Arc<Mutex<DurableWitness>>>,
    workers: Vec<JoinHandle<Result<usize, String>>>,
    transcript: Arc<Mutex<Vec<Value>>>,
    completed_service_exchanges: usize,
    provider_closes: Arc<Mutex<Vec<Value>>>,
}
impl External {
    fn binding(&self) -> AnyResult<WitnessBinding> {
        let b = WitnessBinding::generation_v3(
            self.context,
            1,
            key(73).public_spki(),
            key(74).public_spki(),
        )?;
        require(
            b.id() == self.pin,
            "independently captured witness binding pin changed",
        )?;
        Ok(b)
    }
    fn new(path: &Path, context: [u8; 64], initial: Checkpoint) -> AnyResult<Self> {
        let binding = WitnessBinding::generation_v3(
            context,
            1,
            key(73).public_spki(),
            key(74).public_spki(),
        )?;
        let pin = binding.id();
        let service = DurableWitness::register_new(path, binding, initial, key(73))?;
        Ok(Self {
            path: path.to_path_buf(),
            context,
            pin,
            service: Some(Arc::new(Mutex::new(service))),
            workers: Vec::new(),
            transcript: Arc::new(Mutex::new(Vec::new())),
            completed_service_exchanges: 0,
            provider_closes: Arc::new(Mutex::new(Vec::new())),
        })
    }

    fn transport(&mut self, label: &str) -> AnyResult<Box<dyn WitnessTransport>> {
        let (client, mut server) = UnixStream::pair()?;
        let (send, receive) = mpsc::channel::<Instant>();
        let service = self.service.as_ref().unwrap().clone();
        self.workers.push(thread::spawn(move || {
            let mut count = 0;
            while let Ok(until) = receive.recv() {
                service
                    .lock()
                    .map_err(|e| e.to_string())?
                    .serve_one(&mut server, until)
                    .map_err(|e| e.to_string())?;
                count += 1;
            }
            Ok(count)
        }));
        let transport = LoggedTransport {
            inner: ConnectedWitnessTransport::new(client),
            start: send,
            label: label.into(),
            transcript: self.transcript.clone(),
        };
        Ok(Box::new(transport))
    }

    fn native_transport(&mut self, label: &str) -> AnyResult<UnixStream> {
        let expected = match label {
            "state-advancer" => 3,
            "current-hot" => 5,
            "current-cold" => 2,
            _ => return Err(io::Error::other("unknown ordinary native fixture owner").into()),
        };
        let (client, mut server) = UnixStream::pair()?;
        let service = self.service.as_ref().unwrap().clone();
        let closes = self.provider_closes.clone();
        let label = label.to_owned();
        self.workers.push(thread::spawn(move || {
            let mut count = 0;
            while count < expected {
                // Independent peer supervision only. The client receives no
                // relaxed deadline: V16 supplies its original 250 ms to V26.
                // Wait before taking the shared authority lock, so a dormant
                // Advance connection cannot obstruct the active Current peer.
                let until = Instant::now() + Duration::from_secs(5);
                loop {
                    if Instant::now() >= until {
                        return Err("independent service readiness supervision expired".into());
                    }
                    let mut poll = libc::pollfd {
                        fd: server.as_raw_fd(), events: libc::POLLIN, revents: 0,
                    };
                    let code = unsafe { libc::poll(&mut poll, 1, 50) };
                    if code < 0 {
                        let error = io::Error::last_os_error();
                        if error.kind() == io::ErrorKind::Interrupted { continue; }
                        return Err(error.to_string());
                    }
                    if code > 0 { break; }
                }
                service.lock().map_err(|e| e.to_string())?
                    .serve_one(&mut server, Instant::now() + Duration::from_secs(5))
                    .map_err(|e| e.to_string())?;
                count += 1;
            }
            // V25 first releases its native provider duplicate. The fixture
            // then closes the independently retained caller descriptor. EOF
            // proves there is no remaining duplicate keeping this peer open.
            server.set_read_timeout(Some(Duration::from_secs(5))).map_err(|e| e.to_string())?;
            let mut byte = [0u8; 1];
            let bytes = server.read(&mut byte).map_err(|e| e.to_string())?;
            if bytes != 0 { return Err("unexpected exchange after the ordinary roster".into()); }
            closes.lock().map_err(|e| e.to_string())?.push(json!({
                "client": label, "actual_service_exchanges": count, "peer_eof_after_owner_and_caller_close": true
            }));
            Ok(count)
        }));
        Ok(client)
    }
    fn client(&mut self, label: &str) -> AnyResult<WitnessClient> {
        let transport = self.transport(label)?;
        Ok(WitnessClient::new(self.binding()?, key(74), transport)?)
    }
    fn finish_workers(&mut self) -> AnyResult<()> {
        for worker in self.workers.drain(..) {
            let n = worker
                .join()
                .map_err(|_| io::Error::other("actual witness thread panicked"))?
                .map_err(io::Error::other)?;
            self.completed_service_exchanges += n;
        }
        Ok(())
    }
    fn reopen(&mut self, retained: Checkpoint) -> AnyResult<()> {
        require(
            self.workers.is_empty(),
            "connections must close before cold reopen",
        )?;
        let service = self.service.take().unwrap();
        let service = Arc::try_unwrap(service)
            .map_err(|_| io::Error::other("live witness alias"))?
            .into_inner()
            .map_err(|_| io::Error::other("witness mutex poisoned"))?;
        drop(service);
        self.service = Some(Arc::new(Mutex::new(DurableWitness::open_existing(
            &self.path,
            self.binding()?,
            retained,
            key(73),
        )?)));
        Ok(())
    }
}

#[repr(C)]
struct PqResult {
    status: u64,
    value: *mut libc::c_void,
}
#[repr(C)]
struct PublicView {
    data: *const u8,
    bytes: usize,
}
type SeedFn = unsafe extern "C" fn(*const u8, usize) -> PqResult;
type SigningFn = unsafe extern "C" fn(*mut libc::c_void, *const u8) -> PqResult;
type ViewFn = unsafe extern "C" fn(*mut libc::c_void) -> PublicView;
type ReleaseFn = unsafe extern "C" fn(*mut libc::c_void);
#[repr(C)]
struct PhysicalResult {
    kind: u64,
    phase: u64,
    errno_value: u64,
    sent_bytes: u64,
    received_bytes: u64,
    observed_ns: u64,
}
type TypedFn = unsafe extern "C" fn(
    *mut libc::c_void,
    *const u8,
    usize,
    u64,
    *mut u8,
    usize,
    *mut PhysicalResult,
);
#[repr(C)]
struct OwnedInputs {
    signing: *mut libc::c_void,
    clock_entropy: EffectFn,
    transport: TypedFn,
    context: *mut libc::c_void,
    release: ReleaseFn,
    audit: Option<AuditFn>,
    audit_context: *mut libc::c_void,
}
type NewFn = unsafe extern "C" fn(
    *const u8,
    usize,
    *const u8,
    *const u8,
    *const u8,
    *const OwnedInputs,
) -> PqResult;
type RequestFn = unsafe extern "C" fn(*mut libc::c_void, *const u8, usize, *mut u8, usize) -> u64;
type ProviderNewFn = unsafe extern "C" fn(i64) -> PqResult;
struct Capture {
    event: u64,
    raw: Vec<u8>,
    state: Vec<u8>,
}
struct Audit {
    captures: Vec<Capture>,
    problem: Option<String>,
}
unsafe extern "C" fn audit_callback(
    context: *mut libc::c_void,
    event: u64,
    raw: *const u8,
    n: usize,
    state: *const u8,
    sn: usize,
) {
    if context.is_null() {
        return;
    }
    let owner = unsafe { &mut *(context.cast::<Audit>()) };
    let valid = match event {
        10 | 11 | 20 | 21 | 30 => n <= 4096 && sn == 16384,
        230 | 231 => (96..=3577).contains(&n) && sn == 3561,
        250 | 251 => n == 224 && sn == 192,
        _ => false,
    };
    if raw.is_null() || state.is_null() || !valid {
        owner.problem = Some(format!("audit extent event={event} raw={n} state={sn}"));
        return;
    }
    let raw = unsafe { std::slice::from_raw_parts(raw, n) }.to_vec();
    let state = unsafe { std::slice::from_raw_parts(state, sn) }.to_vec();
    owner.captures.push(Capture { event, raw, state });
}
impl Audit {
    fn retain(&self, directory: &Path) -> AnyResult<Vec<Value>> {
        save_json(&directory.join("audit-problem.json"), &json!(self.problem))?;
        let mut rows = Vec::new();
        for (i, cap) in self.captures.iter().enumerate() {
            let name = format!("{i:02}-{}", cap.event);
            fs::write(directory.join(format!("{name}.raw")), &cap.raw)?;
            fs::write(directory.join(format!("{name}.state")), &cap.state)?;
            if cap.event >= 230 {
                let mut value = json!({"event":cap.event,"raw_file":format!("{name}.raw"),
                    "state_file":format!("{name}.state"),"raw":identity(&cap.raw),"state":identity(&cap.state)});
                if cap.event == 231 {
                    value["typed_code"] = json!(le64(&cap.state, 0));
                    value["typed_next_action"] = json!(le64(&cap.state, 24));
                    value["typed_complete_bytes"] = json!(le64(&cap.state, 72));
                }
                if cap.event == 251 {
                    value["status"] = json!(le64(&cap.state, 0));
                    value["unavailable"] = json!(le64(&cap.state, 8));
                    value["requires_cas_reconciliation"] = json!(le64(&cap.state, 16));
                    value["underlying_status"] = json!(le64(&cap.state, 24));
                    value["fatal"] = json!(le64(&cap.state, 184));
                }
                rows.push(value);
                continue;
            }
            rows.push(json!({"event":cap.event,"raw_file":format!("{name}.raw"),
                "state_file":format!("{name}.state"),"raw":identity(&cap.raw),"state":identity(&cap.state),
                "phase":le64(&cap.state,0),"action":le64(&cap.state,8),
                "request_bytes":le64(&cap.state,16),"publication_bytes":le64(&cap.state,24),
                "status":le64(&cap.state,32),"unavailable":le64(&cap.state,40),
                "initialized":le64(&cap.state,48),"has_last_verified":le64(&cap.state,56),
                "until_ns":le64(&cap.state,64),"actual_clock_ns":le64(&cap.state,72),
                "transport_entered":le64(&cap.state,80),
                "last_verified":hex::encode(&cap.state[256..328]),
                "candidate":hex::encode(&cap.state[328..400])}));
        }
        require(self.problem.is_none(), "audit capture failed")?;
        Ok(rows)
    }
}

struct SealedImage {
    handle: *mut libc::c_void,
    _file: fs::File,
    captured_identity: Value,
}
impl SealedImage {
    fn new(path: &Path, expected: &str) -> AnyResult<Self> {
        let bytes = fs::read(path)?;
        require(
            hex::encode(sha256(&bytes)) == expected,
            "actual image SHA256 changed",
        )?;
        let label = CString::new("trnm-v24-v25-v26-normal")?;
        let fd = unsafe {
            libc::memfd_create(label.as_ptr(), libc::MFD_ALLOW_SEALING | libc::MFD_CLOEXEC)
        };
        require(fd >= 0, "actual native image capture")?;
        let mut file = unsafe { fs::File::from_raw_fd(fd) };
        file.write_all(&bytes)?;
        require(
            unsafe { libc::fcntl(fd, libc::F_ADD_SEALS, 15) } == 0
                && unsafe { libc::fcntl(fd, libc::F_GET_SEALS) } == 15,
            "actual full native image seals",
        )?;
        let captured = CString::new(format!("/proc/self/fd/{}", file.as_raw_fd()))?;
        let handle = unsafe { libc::dlopen(captured.as_ptr(), libc::RTLD_NOW | libc::RTLD_LOCAL) };
        if handle.is_null() {
            let error = unsafe { libc::dlerror() };
            let text = if error.is_null() {
                "unknown dlopen error".into()
            } else {
                unsafe { CStr::from_ptr(error) }
                    .to_string_lossy()
                    .into_owned()
            };
            return Err(io::Error::other(text).into());
        }
        Ok(Self {
            handle,
            _file: file,
            captured_identity: identity(&bytes),
        })
    }
    fn symbol(&self, name: &str) -> AnyResult<*mut libc::c_void> {
        let name = CString::new(name)?;
        let pointer = unsafe { libc::dlsym(self.handle, name.as_ptr()) };
        require(!pointer.is_null(), "missing actual native function")?;
        Ok(pointer)
    }
}
impl Drop for SealedImage {
    fn drop(&mut self) {
        unsafe {
            libc::dlclose(self.handle);
        }
    }
}
struct Provider {
    _image: SealedImage,
    new: ProviderNewFn,
    local: EffectFn,
    transport: TypedFn,
    release: ReleaseFn,
    close: GetFn,
}
impl Provider {
    fn new(path: &Path, expected: &str) -> AnyResult<Self> {
        let image = SealedImage::new(path, expected)?;
        Ok(Self {
            new: unsafe {
                std::mem::transmute::<*mut libc::c_void, ProviderNewFn>(
                    image.symbol("trnm_witness_linux_io_v26_new")?,
                )
            },
            local: unsafe {
                std::mem::transmute::<*mut libc::c_void, EffectFn>(
                    image.symbol("trnm_witness_linux_io_v26_local")?,
                )
            },
            transport: unsafe {
                std::mem::transmute::<*mut libc::c_void, TypedFn>(
                    image.symbol("trnm_witness_linux_io_v26_transport")?,
                )
            },
            release: unsafe {
                std::mem::transmute::<*mut libc::c_void, ReleaseFn>(
                    image.symbol("trnm_witness_linux_io_v26_release")?,
                )
            },
            close: unsafe {
                std::mem::transmute::<*mut libc::c_void, GetFn>(
                    image.symbol("trnm_witness_linux_io_v26_close")?,
                )
            },
            _image: image,
        })
    }
}
struct Library {
    _image: SealedImage,
    provider: Provider,
    new: NewFn,
    request: RequestFn,
    unavailable: GetFn,
    close: GetFn,
    cas: GetFn,
    last: LastFn,
    seed_copy: SeedFn,
    signing: SigningFn,
    kind: GetFn,
    drop_value: GetFn,
    binding: ViewFn,
    canonical: ViewFn,
}
impl Library {
    fn new(
        path: &Path,
        expected: &str,
        provider_path: &Path,
        provider_sha: &str,
    ) -> AnyResult<Self> {
        let image = SealedImage::new(path, expected)?;
        let provider = Provider::new(provider_path, provider_sha)?;
        let symbol = |name: &str| image.symbol(name);
        Ok(Self {
            provider,
            new: unsafe {
                std::mem::transmute::<*mut libc::c_void, NewFn>(symbol(
                    "trnm_witness_owned_transport_v25_new",
                )?)
            },
            request: unsafe {
                std::mem::transmute::<*mut libc::c_void, RequestFn>(symbol(
                    "trnm_witness_owned_transport_v25_request",
                )?)
            },
            unavailable: unsafe {
                std::mem::transmute::<*mut libc::c_void, GetFn>(symbol(
                    "trnm_witness_owned_transport_v25_is_unavailable",
                )?)
            },
            close: unsafe {
                std::mem::transmute::<*mut libc::c_void, GetFn>(symbol(
                    "trnm_witness_owned_transport_v25_close",
                )?)
            },
            cas: unsafe {
                std::mem::transmute::<*mut libc::c_void, GetFn>(symbol(
                    "trnm_witness_owned_transport_v25_requires_cas_reconciliation",
                )?)
            },
            last: unsafe {
                std::mem::transmute::<*mut libc::c_void, LastFn>(symbol(
                    "trnm_witness_owned_transport_v25_last_result",
                )?)
            },
            seed_copy: unsafe {
                std::mem::transmute::<*mut libc::c_void, SeedFn>(symbol("trnm_pq_seed_copy")?)
            },
            signing: unsafe {
                std::mem::transmute::<*mut libc::c_void, SigningFn>(symbol(
                    "trnm_pq_signing_from_owned_seed",
                )?)
            },
            kind: unsafe {
                std::mem::transmute::<*mut libc::c_void, GetFn>(symbol("trnm_pq_kind")?)
            },
            drop_value: unsafe {
                std::mem::transmute::<*mut libc::c_void, GetFn>(symbol("trnm_pq_drop")?)
            },
            binding: unsafe {
                std::mem::transmute::<*mut libc::c_void, ViewFn>(symbol(
                    "trnm_witness_owned_transport_v25_binding_id",
                )?)
            },
            canonical: unsafe {
                std::mem::transmute::<*mut libc::c_void, ViewFn>(symbol(
                    "trnm_witness_owned_transport_v25_canonical",
                )?)
            },
            _image: image,
        })
    }
}

struct DescriptorLifecycle {
    path: PathBuf,
    socket_device: u64,
    socket_inode: u64,
    caller_fd: i32,
    stages: Vec<Value>,
}
impl DescriptorLifecycle {
    fn new(stream: &UnixStream, close_path: &Path) -> AnyResult<Self> {
        let caller_fd = stream.as_raw_fd();
        let mut stat = std::mem::MaybeUninit::<libc::stat>::uninit();
        if unsafe { libc::fstat(caller_fd, stat.as_mut_ptr()) } != 0 {
            return Err(io::Error::last_os_error().into());
        }
        let stat = unsafe { stat.assume_init() };
        require(
            stat.st_mode & libc::S_IFMT == libc::S_IFSOCK,
            "descriptor census requires an actual socket",
        )?;
        let mut census = Self {
            path: close_path.with_file_name("owner-failure.descriptors.json"),
            socket_device: stat.st_dev,
            socket_inode: stat.st_ino,
            caller_fd,
            stages: Vec::new(),
        };
        census.capture("before_constructor")?;
        Ok(census)
    }
    fn capture(&mut self, phase: &str) -> AnyResult<()> {
        // Close the read-only procfs directory before taking any fstat snapshots.
        // No descriptor is duplicated by this observer and no request is running.
        let candidates: Vec<i32> = fs::read_dir("/proc/self/fd")?
            .map(|entry| {
                let entry = entry?;
                Ok(entry
                    .file_name()
                    .to_str()
                    .and_then(|name| name.parse().ok()))
            })
            .collect::<io::Result<Vec<Option<i32>>>>()?
            .into_iter()
            .flatten()
            .collect();
        let mut fds = Vec::new();
        for fd in candidates {
            let mut stat = std::mem::MaybeUninit::<libc::stat>::uninit();
            if unsafe { libc::fstat(fd, stat.as_mut_ptr()) } != 0 {
                let error = io::Error::last_os_error();
                if error.raw_os_error() == Some(libc::EBADF) {
                    continue;
                }
                return Err(error.into());
            }
            let stat = unsafe { stat.assume_init() };
            if stat.st_mode & libc::S_IFMT == libc::S_IFSOCK
                && stat.st_dev == self.socket_device
                && stat.st_ino == self.socket_inode
            {
                fds.push(fd);
            }
        }
        fds.sort_unstable();
        let stage = json!({"phase":phase,"fds":fds,"count":fds.len()});
        save_json(
            &self
                .path
                .with_file_name(format!("owner-failure.descriptors.{phase}.json")),
            &stage,
        )?;
        self.stages.push(stage);
        Ok(())
    }
    fn finish(&self) -> AnyResult<()> {
        let phases = [
            "before_constructor",
            "after_constructor",
            "after_native_close",
            "after_caller_drop",
        ];
        let counts = [1, 2, 1, 0];
        let passed = self.stages.len() == 4
            && self.stages.iter().enumerate().all(|(index, stage)| {
                stage["phase"] == phases[index]
                    && stage["count"] == counts[index]
                    && stage["fds"].as_array().is_some_and(|fds| {
                        fds.len() == counts[index] as usize
                            && fds
                                .windows(2)
                                .all(|pair| pair[0].as_i64() < pair[1].as_i64())
                            && (if index == 3 {
                                fds.is_empty()
                            } else {
                                fds.contains(&json!(self.caller_fd))
                            })
                    })
            });
        let result = json!({
            "schema":"trnm.witness-native-linux-descriptor-lifecycle.v27.2",
            "status":if passed { "PASS" } else { "FAIL" },
            "socket_device":self.socket_device,"socket_inode":self.socket_inode,
            "caller_fd":self.caller_fd,"readonly_procfs_fstat":true,
            "inside_request_timing":false,"stages":self.stages
        });
        save_json(&self.path, &result)?;
        require(
            passed,
            "actual native duplicate descriptor release lifecycle",
        )
    }
}

struct NativeCurrent<'a> {
    library: &'a Library,
    owner: *mut libc::c_void,
    caller_stream: Option<UnixStream>,
    caller_flags: i32,
    audit: Box<Audit>,
    close_path: PathBuf,
    transcript: Arc<Mutex<Vec<Value>>>,
    label: String,
    physical_calls: usize,
    descriptor_lifecycle: Option<DescriptorLifecycle>,
}
impl<'a> NativeCurrent<'a> {
    fn new(library: &'a Library, external: &mut External, label: &str) -> AnyResult<Self> {
        let caller_stream = external.native_transport(label)?;
        Self::construct(library, external, label, caller_stream, false)
    }
    fn with_stream(
        library: &'a Library,
        external: &mut External,
        label: &str,
        caller_stream: UnixStream,
    ) -> AnyResult<Self> {
        Self::construct(library, external, label, caller_stream, true)
    }
    fn construct(
        library: &'a Library,
        external: &mut External,
        label: &str,
        caller_stream: UnixStream,
        retain_descriptors: bool,
    ) -> AnyResult<Self> {
        let close_path = external
            .path
            .parent()
            .unwrap()
            .parent()
            .unwrap()
            .join(format!("owner-{label}.close.json"));
        let descriptor_lifecycle = if retain_descriptors {
            Some(DescriptorLifecycle::new(&caller_stream, &close_path)?)
        } else {
            None
        };
        let caller_flags = unsafe { libc::fcntl(caller_stream.as_raw_fd(), libc::F_GETFL) };
        require(caller_flags >= 0, "actual retained caller descriptor")?;
        let witness = key(73);
        let writer = key(74);
        let witness_pin = witness.public_key_id();
        let writer_pin = writer.public_key_id();
        let seed = unsafe { (library.seed_copy)([74u8; 32].as_ptr(), 32) };
        require(
            seed.status == 0 && !seed.value.is_null(),
            "actual native seed copy",
        )?;
        let signing = unsafe { (library.signing)(seed.value, writer_pin.as_ptr()) };
        if signing.status != 0
            || signing.value.is_null()
            || unsafe { (library.kind)(signing.value) } != 2
        {
            if !signing.value.is_null() {
                unsafe {
                    (library.drop_value)(signing.value);
                }
            }
            return Err(io::Error::other("actual native cached signing owner").into());
        }
        let provider = unsafe { (library.provider.new)(i64::from(caller_stream.as_raw_fd())) };
        if provider.status != 0 || provider.value.is_null() {
            unsafe {
                (library.drop_value)(signing.value);
            }
            return Err(io::Error::other(format!(
                "actual native physical constructor {}",
                provider.status
            ))
            .into());
        }
        let mut input = b"GWB15V1\0".to_vec();
        input.extend(0u64.to_le_bytes());
        input.extend(1u64.to_be_bytes());
        input.extend(external.context);
        input.extend(1974u64.to_le_bytes());
        input.extend(1974u64.to_le_bytes());
        input.extend(witness.public_spki());
        input.extend(writer.public_spki());
        require(
            input.len() == 4052,
            "actual generation binding request extent",
        )?;
        let captured = input.clone();
        let mut audit = Box::new(Audit {
            captures: Vec::new(),
            problem: None,
        });
        let descriptor = OwnedInputs {
            signing: signing.value,
            clock_entropy: library.provider.local,
            transport: library.provider.transport,
            context: provider.value,
            release: library.provider.release,
            audit: Some(audit_callback),
            audit_context: (&mut *audit as *mut Audit).cast(),
        };
        let answer = unsafe {
            (library.new)(
                input.as_ptr(),
                input.len(),
                external.pin.as_ptr(),
                witness_pin.as_ptr(),
                writer_pin.as_ptr(),
                &descriptor,
            )
        };
        if answer.status == 199 {
            unsafe {
                (library.drop_value)(signing.value);
                (library.provider.close)(provider.value);
            }
        }
        require(
            answer.status == 0 && !answer.value.is_null(),
            "actual native composite owner",
        )?;
        let mut owner = Self {
            library,
            owner: answer.value,
            caller_stream: Some(caller_stream),
            caller_flags,
            audit,
            transcript: external.transcript.clone(),
            label: label.into(),
            physical_calls: 0,
            close_path,
            descriptor_lifecycle,
        };
        if let Some(census) = owner.descriptor_lifecycle.as_mut() {
            census.capture("after_constructor")?;
        }
        require(
            input == captured
                && owner.audit.captures.is_empty()
                && owner.current_flags()? == caller_flags,
            "actual constructor preserves input and caller flags",
        )?;
        require(
            unsafe { (library.unavailable)(owner.owner) } == 0,
            "actual initialized availability",
        )?;
        let id = unsafe { (library.binding)(owner.owner) };
        let canonical = unsafe { (library.canonical)(owner.owner) };
        require(
            !id.data.is_null()
                && id.bytes == 64
                && !canonical.data.is_null()
                && canonical.bytes == 4071,
            "actual native binding views",
        )?;
        require(
            unsafe { std::slice::from_raw_parts(id.data, id.bytes) } == external.pin,
            "actual native binding differs from independent authority",
        )?;
        let persisted = durable_state(&external.path)?;
        require(
            hex::encode(unsafe { std::slice::from_raw_parts(canonical.data, canonical.bytes) })
                == persisted["binding"],
            "native canonical differs from complete original authority row",
        )?;
        save_json(
            &owner
                .close_path
                .with_file_name(format!("owner-{label}.constructor.json")),
            &json!({
                "status": answer.status, "physical_status": provider.status,
                "caller_fd_retained": true, "caller_flags": caller_flags,
                "direct_native_local_transport_release": true, "rust_physical_callback_functions": 0,
                "native_cached_signing_owner": true, "binding": hex::encode(external.pin)
            }),
        )?;
        Ok(owner)
    }
    fn current_flags(&self) -> AnyResult<i32> {
        let stream = self
            .caller_stream
            .as_ref()
            .ok_or_else(|| io::Error::other("caller already closed"))?;
        let flags = unsafe { libc::fcntl(stream.as_raw_fd(), libc::F_GETFL) };
        require(flags >= 0, "provider consumed the caller descriptor")?;
        Ok(flags)
    }
    fn close(&mut self) -> AnyResult<()> {
        if !self.owner.is_null() {
            let before = self.current_flags()?;
            let code = unsafe { (self.library.close)(self.owner) };
            if code == 0 || code == 118 {
                self.owner = std::ptr::null_mut();
            }
            let after = self.current_flags()?;
            save_json(
                &self.close_path,
                &json!({
                    "close_status":code, "caller_flags_before":before, "caller_flags_after":after,
                    "caller_fd_retained_after_native_close":true,
                    "direct_native_local_transport_release":true, "rust_physical_callback_functions":0,
                    "physical_calls":self.physical_calls, "actual_native_key_and_verifier_owners":true
                }),
            )?;
            if let Some(census) = self.descriptor_lifecycle.as_mut() {
                census.capture("after_native_close")?;
            }
            require(
                code == 0 && before == self.caller_flags && after == before,
                "actual native close or retained caller status flags",
            )?;
            drop(self.caller_stream.take());
            if let Some(census) = self.descriptor_lifecycle.as_mut() {
                census.capture("after_caller_drop")?;
                census.finish()?;
            }
        }
        Ok(())
    }
    fn observed_effects(&self) -> AnyResult<Vec<Value>> {
        let mut effects = Vec::new();
        let mut pending = None;
        for cap in &self.audit.captures {
            if cap.event == 20 {
                require(pending.is_none(), "nested audit effect")?;
                pending = Some((le64(&cap.state, 8), cap.raw.clone()));
            } else if cap.event == 21 {
                let (action, request) = pending
                    .take()
                    .ok_or_else(|| io::Error::other("unpaired effect return"))?;
                require(
                    le64(&cap.state, 8) == action,
                    "effect state changed outside native step",
                )?;
                if action == 3 || action == 5 {
                    continue;
                }
                require(
                    [1, 2, 4].contains(&action),
                    "unexpected native physical action",
                )?;
                let mut row = json!({"action":action,"request":hex::encode(request),
                    "response":hex::encode(&cap.raw),"provider":"native-linux-v26",
                    "read_only_audit":true,"host_callback":false});
                if action == 4 {
                    let typed: Vec<_> = self
                        .audit
                        .captures
                        .iter()
                        .filter(|v| v.event == 230)
                        .collect();
                    require(
                        typed.len() == 1 && typed[0].raw.len() == 3577,
                        "actual complete native physical descriptor audit",
                    )?;
                    let raw = &typed[0].raw;
                    row["typed"] = json!({"kind":le64(raw,48),"phase":le64(raw,56),
                        "errno":le64(raw,64),"sent_bytes":le64(raw,72),"received_bytes":le64(raw,80),
                        "observed_ns":le64(raw,40)});
                    row["typed_callback"] = json!(true);
                }
                effects.push(row);
            }
        }
        require(pending.is_none(), "incomplete native effect audit")?;
        Ok(effects)
    }

    fn observed_failure_effects(&self) -> AnyResult<Vec<Value>> {
        let mut effects = Vec::new();
        let mut pending = None;
        for cap in &self.audit.captures {
            if cap.event == 20 {
                require(pending.is_none(), "nested audit effect")?;
                pending = Some((le64(&cap.state, 8), cap.raw.clone()));
            } else if cap.event == 21 {
                let (action, request) = pending
                    .take()
                    .ok_or_else(|| io::Error::other("unpaired effect return"))?;
                require(
                    le64(&cap.state, 8) == action,
                    "effect state changed outside native step",
                )?;
                if action == 3 || action == 5 {
                    continue;
                }
                require(
                    [1, 2, 4].contains(&action),
                    "unexpected native physical action",
                )?;
                let mut row = json!({"action":action,"request":hex::encode(request),
                    "response":hex::encode(&cap.raw),"provider":"native-linux-v26",
                    "read_only_audit":true,"host_callback":false});
                if action == 4 {
                    let typed: Vec<_> = self
                        .audit
                        .captures
                        .iter()
                        .filter(|v| v.event == 230)
                        .collect();
                    let returned: Vec<_> = self
                        .audit
                        .captures
                        .iter()
                        .filter(|v| v.event == 231)
                        .collect();
                    require(
                        typed.len() == 1 && returned.len() == 1,
                        "actual native physical descriptor audit pair",
                    )?;
                    let raw = &typed[0].raw;
                    require(
                        (96..=3577).contains(&raw.len()),
                        "actual native typed raw extent",
                    )?;
                    require(
                        raw.len() == 96 + le64(raw, 88) as usize
                            && le64(raw, 88) == le64(raw, 80)
                            && returned[0].raw == *raw,
                        "actual native typed received prefix extent",
                    )?;
                    let kind = le64(raw, 48);
                    // V25 only forwards a complete successful V23 reply into V16.
                    // A partial physical prefix remains in the read-only typed audit.
                    row["response"] = json!(hex::encode(&raw[96..]));
                    row["v16_effect_response"] = json!(hex::encode(&cap.raw));
                    row["typed"] = json!({"kind":kind,"phase":le64(raw,56),
                        "errno":le64(raw,64),"sent_bytes":le64(raw,72),
                        "received_bytes":le64(raw,80),"observed_ns":le64(raw,40)});
                    row["typed_callback"] = json!(true);
                }
                effects.push(row);
            }
        }
        require(pending.is_none(), "incomplete native effect audit")?;
        Ok(effects)
    }
    fn audited_physical_count(&self) -> usize {
        self.audit
            .captures
            .iter()
            .filter(|capture| capture.event == 20 && [1, 2, 4].contains(&le64(&capture.state, 8)))
            .count()
    }
    fn perform(
        &mut self,
        operation: u32,
        previous: Option<Checkpoint>,
        next: Option<Checkpoint>,
        directory: &Path,
    ) -> AnyResult<(Checkpoint, Value)> {
        new_directory(directory)?;
        self.audit.captures.clear();
        self.audit.problem = None;
        let flags_before = self.current_flags()?;
        let mut request = b"WRQ1".to_vec();
        request.extend(operation.to_le_bytes());
        request.extend([0u8; 16]);
        request.extend(previous.map_or(vec![0; 72], point_wire));
        request.extend(next.map_or(vec![0; 72], point_wire));
        require(request.len() == 168, "actual v16 request wrapper")?;
        let captured = request.clone();
        let mut output = vec![0xa5u8; 89];
        let began = Instant::now();
        let code = unsafe {
            (self.library.request)(
                self.owner,
                request.as_ptr(),
                request.len(),
                output.as_mut_ptr(),
                72,
            )
        };
        let elapsed = began.elapsed();
        let unavailable = unsafe { (self.library.unavailable)(self.owner) };
        let cas = unsafe { (self.library.cas)(self.owner) };
        let mut diagnostic = [0xa5u8; 144];
        let diagnostic_code =
            unsafe { (self.library.last)(self.owner, diagnostic.as_mut_ptr(), 112) };
        fs::write(directory.join("input.bin"), &request)?;
        fs::write(directory.join("output.bin"), &output)?;
        fs::write(directory.join("diagnostic.bin"), diagnostic)?;
        save_json(
            &directory.join("raw-return.json"),
            &json!({"code":code,"unavailable":unavailable,
            "requires_cas_reconciliation":cas,"diagnostic_code":diagnostic_code,
            "elapsed_ns":elapsed.as_nanos(),"output":identity(&output),"diagnostic":identity(&diagnostic),
            "audit_problem":self.audit.problem}),
        )?;
        let rows = self.audit.retain(directory)?;
        save_json(&directory.join("audit.json"), &json!(rows))?;
        let transient =
            unsafe { std::slice::from_raw_parts(self.owner.cast::<u8>().add(320), 16384 - 320) }
                .to_vec();
        fs::write(directory.join("transient.bin"), &transient)?;
        save_json(
            &directory.join("call.json"),
            &json!({"code":code,"unavailable":unavailable,
            "requires_cas_reconciliation":cas,"diagnostic_code":diagnostic_code,
            "elapsed_ns":elapsed.as_nanos(),"output":identity(&output),
            "output_guard_unchanged":output[72..]==[0xa5u8;17],
            "whole_output_unchanged":output==[0xa5u8;89],
            "transient_erased":transient.iter().all(|b|*b==0)}),
        )?;
        let effects = self.observed_effects()?;
        self.physical_calls += effects.len();
        let flags_after = self.current_flags()?;
        save_json(&directory.join("effects.json"), &json!(effects))?;
        require(
            code == 0 && unavailable == 0 && request == captured,
            "actual native normal result/input",
        )?;
        require(
            cas == 0
                && diagnostic_code == 0
                && diagnostic[112..] == [0xa5u8; 32]
                && le64(&diagnostic, 0) == 0
                && le64(&diagnostic, 8) == 0
                && le64(&diagnostic, 16) == 0
                && le64(&diagnostic, 24) == 0
                && le64(&diagnostic, 32) == 198
                && le64(&diagnostic, 56) == 5
                && le64(&diagnostic, 104) == 3481,
            "actual pending typed receipt followed by native authenticated terminal",
        )?;
        require(
            output[72..] == [0xa5u8; 17],
            "native publication output guard",
        )?;
        let stages: Vec<_> = rows.iter().filter(|r| r["event"] == 11).collect();
        let phases: Vec<_> = stages
            .iter()
            .map(|r| r["phase"].as_u64().unwrap())
            .collect();
        let actions: Vec<_> = effects
            .iter()
            .map(|r| r["action"].as_u64().unwrap())
            .collect();
        let expected_phases = if operation == 1 {
            vec![1, 2, 3, 4, 5, 6, 7, 8, 0]
        } else {
            vec![1, 2, 3, 4, 5, 6, 7, 0]
        };
        let expected_actions = if operation == 1 {
            vec![1, 1, 2, 1, 4, 1]
        } else {
            vec![1, 1, 2, 1, 4]
        };
        let expected_events = if operation == 1 { 39 } else { 35 };
        require(
            phases == expected_phases
                && actions == expected_actions
                && rows.len() == expected_events,
            "actual native protocol/provider order",
        )?;
        require(
            effects.iter().all(|r| r.get("error").is_none()),
            "actual physical operation failed",
        )?;
        let native_crypto: Vec<_> = rows
            .iter()
            .filter(|r| r["event"] == 20)
            .map(|r| r["action"].as_u64().unwrap())
            .filter(|n| *n == 3 || *n == 5)
            .collect();
        require(
            native_crypto == [3, 5],
            "both actual native crypto effect branches required",
        )?;
        require(
            stages[5]["transport_entered"] == 0 && stages[6]["transport_entered"] == 1,
            "actual request owner transport latch",
        )?;
        let clocks: Vec<_> = effects
            .iter()
            .filter(|r| r["action"] == 1)
            .map(|r| {
                let raw = hex::decode(r["response"].as_str().unwrap()).unwrap();
                le64(&raw, 0)
            })
            .collect();
        let until = clocks[0].checked_add(250_000_000).unwrap();
        let expected_clocks = if operation == 1 { 4 } else { 3 };
        require(
            clocks.len() == expected_clocks && clocks[1..].iter().all(|v| *v < until),
            "actual immutable epoch/deadline",
        )?;
        let packet = hex::decode(effects[4]["request"].as_str().unwrap())?;
        require(
            le64(&packet, 0) == until,
            "same deadline passed to actual transport",
        )?;
        require(
            stages.last().unwrap()["last_verified"] == hex::encode(&output[..72])
                && stages.last().unwrap()["has_last_verified"] == 1
                && stages.last().unwrap()["publication_bytes"] == 72,
            "actual owned checkpoint retention",
        )?;

        require(
            flags_before == self.caller_flags && flags_after == flags_before,
            "native provider changed caller descriptor flags",
        )?;
        let wire = hex::decode(effects[4]["request"].as_str().unwrap())?;
        self.transcript
            .lock()
            .unwrap()
            .push(json!({"client":self.label,
            "request":hex::encode(&wire[8..]),"reply":effects[4]["response"],
            "typed":effects[4]["typed"],"actual_unix_stream":true,
            "fcntl_before":flags_before,"fcntl_after":flags_after,
            "read_only_native_audit":true,"host_physical_callback":false}));
        let point = Checkpoint::new(
            u64::from_be_bytes(output[..8].try_into()?),
            output[8..72].try_into()?,
        )?;
        if let Some(expected) = next {
            require(point == expected, "native matching CAS receipt")?;
        }
        Ok((
            point,
            json!({"candidate":true,"operation":operation,"code":code,"unavailable":unavailable,
            "checkpoint":hex::encode(&output[..72]),"hia_calls":stages.len(),"physical_effects":effects.len(),
            "native_crypto_actions":native_crypto,"real_clock_readings":clocks,"deadline_ns":until,
            "elapsed_ns":elapsed.as_nanos(),"actual_transport":1,"output_guard_unchanged":true,
            "host_signing_or_verification_callbacks":0,"host_physical_callbacks":0,
            "native_physical_provider":"v26","cached_signing_profile":"v24"}),
        ))
    }
    fn current(&mut self, directory: &Path) -> AnyResult<(Checkpoint, Value)> {
        self.perform(1, None, None, directory)
    }

    fn failure(
        &mut self,
        operation: u32,
        previous: Checkpoint,
        next: Checkpoint,
        directory: &Path,
    ) -> AnyResult<Value> {
        new_directory(directory)?;
        self.audit.captures.clear();
        self.audit.problem = None;
        let flags_before = self.current_flags()?;
        let mut request = b"WRQ1".to_vec();
        request.extend(operation.to_le_bytes());
        request.extend([0u8; 16]);
        request.extend(if operation == 2 {
            point_wire(previous)
        } else {
            vec![0; 72]
        });
        request.extend(if operation == 2 {
            point_wire(next)
        } else {
            vec![0; 72]
        });
        let original = request.clone();
        let mut output = [0xa5u8; 104];
        let began = Instant::now();
        let code = unsafe {
            (self.library.request)(
                self.owner,
                request.as_ptr(),
                request.len(),
                output.as_mut_ptr(),
                72,
            )
        };
        let elapsed = began.elapsed();
        let unavailable = unsafe { (self.library.unavailable)(self.owner) };
        let cas = unsafe { (self.library.cas)(self.owner) };
        let mut diagnostic = [0xa5u8; 144];
        let diagnostic_code =
            unsafe { (self.library.last)(self.owner, diagnostic.as_mut_ptr(), 112) };
        fs::write(directory.join("input.bin"), &request)?;
        fs::write(directory.join("output.bin"), output)?;
        fs::write(directory.join("diagnostic.bin"), diagnostic)?;
        save_json(
            &directory.join("raw-return.json"),
            &json!({
                "code":code,"unavailable":unavailable,"requires_cas_reconciliation":cas,
                "diagnostic_code":diagnostic_code,"elapsed_ns":elapsed.as_nanos(),
                "output":identity(&output),"diagnostic":identity(&diagnostic),"audit_problem":self.audit.problem
            }),
        )?;
        let transient =
            unsafe { std::slice::from_raw_parts(self.owner.cast::<u8>().add(320), 16384 - 320) }
                .to_vec();
        let transient_erased = transient.iter().all(|byte| *byte == 0);
        fs::write(directory.join("transient.bin"), &transient)?;
        self.physical_calls += self.audited_physical_count();
        let audit = self.audit.retain(directory)?;
        save_json(&directory.join("audit.json"), &json!(audit))?;
        let effects = self.observed_failure_effects()?;
        save_json(&directory.join("effects.json"), &json!(effects))?;
        let flags_after = self.current_flags()?;
        let physical: Vec<_> = effects
            .iter()
            .filter(|value| value["action"] == 4)
            .cloned()
            .collect();
        for effect in &physical {
            let wire = hex::decode(
                effect["request"]
                    .as_str()
                    .ok_or_else(|| io::Error::other("native request hex"))?,
            )?;
            let request = wire
                .get(8..)
                .ok_or_else(|| io::Error::other("native request deadline prefix"))?;
            let mut transcript = json!({
                "client":self.label,"request":hex::encode(request),"reply":effect["response"],
                "typed":effect["typed"],"seconds":elapsed.as_secs_f64(),
                "elapsed_scope":"complete_native_request","actual_unix_stream":true,
                "fcntl_before":flags_before,"fcntl_after":flags_after,
                "read_only_native_audit":true,"host_physical_callback":false
            });
            if effect["typed"]["kind"] != 0 {
                transcript["error"] = effect["typed"].clone();
            }
            self.transcript.lock().unwrap().push(transcript);
        }
        // Followups are separate native requests. Count only observed physical
        // audit entries; neither malformed input nor unavailable may call V26.
        self.audit.captures.clear();
        let effect_count = self.physical_calls;
        let followup_directory = directory.join("followups");
        new_directory(&followup_directory)?;
        let mut invalid = [0u8; 168];
        invalid[..4].copy_from_slice(b"WRQ1");
        invalid[4] = 2;
        invalid[96..].copy_from_slice(&point_wire(next));
        let mut guard = [0xa5u8; 104];
        let local_code = unsafe {
            (self.library.request)(self.owner, invalid.as_ptr(), 168, guard.as_mut_ptr(), 72)
        };
        let local_cas = unsafe { (self.library.cas)(self.owner) };
        let local_effect_count = effect_count + self.audited_physical_count();
        let local_guard_unchanged = guard == [0xa5; 104];
        fs::write(followup_directory.join("invalid-input.bin"), invalid)?;
        fs::write(followup_directory.join("local-output.bin"), guard)?;
        let mut current = [0u8; 168];
        current[..4].copy_from_slice(b"WRQ1");
        current[4] = 1;
        let unavailable_code = if unavailable == 1 {
            unsafe {
                (self.library.request)(self.owner, current.as_ptr(), 168, guard.as_mut_ptr(), 72)
            }
        } else {
            u64::MAX
        };
        let after_cas = unsafe { (self.library.cas)(self.owner) };
        let final_effect_count = effect_count + self.audited_physical_count();
        self.physical_calls = final_effect_count;
        fs::write(followup_directory.join("current-input.bin"), current)?;
        fs::write(followup_directory.join("unavailable-output.bin"), guard)?;
        fs::write(followup_directory.join("transient.bin"), unsafe {
            std::slice::from_raw_parts(self.owner.cast::<u8>().add(320), 16384 - 320)
        })?;
        save_json(
            &followup_directory.join("raw-return.json"),
            &json!({
                "local_code":local_code,"unavailable_code":unavailable_code,
                "cas_before":cas,"cas_after_local":local_cas,"cas_after_unavailable":after_cas,
                "physical_before":effect_count,"physical_after_local":local_effect_count,
                "physical_after_unavailable":final_effect_count
            }),
        )?;
        let followup_audit = self.audit.retain(&followup_directory)?;
        save_json(
            &followup_directory.join("audit.json"),
            &json!(followup_audit),
        )?;
        let row = json!({"candidate":true,"operation":operation,"code":code,"unavailable":unavailable,
            "requires_cas_reconciliation":cas,"underlying_code":le64(&diagnostic,24),
            "typed_decision_code":le64(&diagnostic,32),"typed_next_action":le64(&diagnostic,56),
            "typed_kind":le64(&diagnostic,64),"typed_errno":le64(&diagnostic,72),
            "typed_phase":le64(&diagnostic,80),"sent_bytes":le64(&diagnostic,88),
            "received_bytes":le64(&diagnostic,96),"diagnostic_code":diagnostic_code,
            "diagnostic_guard_unchanged":diagnostic[112..]==[0xa5;32],
            "whole_output_unchanged":output==[0xa5;104],"input_unchanged":request==original,
            "transient_erased":transient_erased,"elapsed_ns":elapsed.as_nanos(),
            "physical_calls":effects.len(),"typed_calls":physical.len(),"physical":physical,
            "local_followup_code":local_code,"unavailable_followup_code":unavailable_code,
            "unavailable_followup_skipped":unavailable!=1,
            "followup_outputs_unchanged":local_guard_unchanged && guard==[0xa5;104],
            "followups_no_physical":final_effect_count==effect_count,
            "followup_cas_flag":after_cas,"host_signing_or_verification_callbacks":0,
            "host_physical_callbacks":0,"native_physical_provider":"v26","cached_signing_profile":"v24",
            "caller_flags_unchanged":flags_before==flags_after && flags_before==self.caller_flags});
        save_json(&directory.join("result.json"), &row)?;
        Ok(row)
    }
    fn advance(
        &mut self,
        previous: Checkpoint,
        next: Checkpoint,
        directory: &Path,
    ) -> AnyResult<Value> {
        Ok(self.perform(2, Some(previous), Some(next), directory)?.1)
    }
}
impl Drop for NativeCurrent<'_> {
    fn drop(&mut self) {
        let _ = self.close();
    }
}
fn new_directory(path: &Path) -> AnyResult<()> {
    fs::create_dir(path)?;
    fs::set_permissions(path, fs::Permissions::from_mode(0o700))?;
    Ok(())
}
fn durable_state(path: &Path) -> AnyResult<Value> {
    let db = rusqlite::Connection::open_with_flags(
        path,
        rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY | rusqlite::OpenFlags::SQLITE_OPEN_NO_MUTEX,
    )?;
    let value = db.query_row(
        "SELECT singleton,binding,sequence,root,previous_sequence,previous_root FROM witness_v1",
        [],
        |r| {
            Ok(json!({"singleton":r.get::<_,i64>(0)?,
            "binding":hex::encode(r.get::<_,Vec<u8>>(1)?),"sequence":r.get::<_,i64>(2)?,
            "root":hex::encode(r.get::<_,Vec<u8>>(3)?),"previous_sequence":r.get::<_,i64>(4)?,
            "previous_root":hex::encode(r.get::<_,Vec<u8>>(5)?)}))
        },
    )?;
    require(
        db.query_row("SELECT count(*) FROM witness_v1", [], |r| {
            r.get::<_, i64>(0)
        })? == 1,
        "complete actual singleton table",
    )?;
    db.close().map_err(|(_, e)| e)?;
    Ok(value)
}
fn make_inputs(directory: &Path) -> AnyResult<()> {
    new_directory(directory)?;
    let context: [u8; 64] = std::array::from_fn(|i| (i as u8).wrapping_mul(19).wrapping_add(41));
    let points: Vec<_> = (1..=4)
        .map(|sequence| {
            let root =
                std::array::from_fn(|i| (i as u8).wrapping_mul(73).wrapping_add(sequence as u8));
            Checkpoint::new(sequence, root).unwrap()
        })
        .collect();
    save_json(
        &directory.join("inputs.json"),
        &json!({"schema":"trnm.witness-current-normal-inputs.v13",
        "context":hex::encode(context),"points":points.into_iter().map(|p|hex::encode(point_wire(p))).collect::<Vec<_>>(),
        "public_fixture_key_material":true,"actual_max_exchange_ns":MAX_EXCHANGE.as_nanos()}),
    )
}
fn read_inputs(directory: &Path) -> AnyResult<([u8; 64], Vec<Checkpoint>)> {
    let value: Value = serde_json::from_slice(&fs::read(directory.join("inputs.json"))?)?;
    require(
        value["schema"] == "trnm.witness-current-normal-inputs.v13",
        "normal input schema",
    )?;
    let context: [u8; 64] = hex::decode(value["context"].as_str().unwrap())?
        .try_into()
        .map_err(|_| io::Error::other("context extent"))?;
    let mut points = Vec::new();
    for raw in value["points"].as_array().unwrap() {
        let raw = hex::decode(raw.as_str().unwrap())?;
        require(raw.len() == 72, "point fixture extent")?;
        points.push(Checkpoint::new(
            u64::from_be_bytes(raw[..8].try_into()?),
            raw[8..].try_into()?,
        )?);
    }
    require(
        points.len() == 4
            && points
                .iter()
                .enumerate()
                .all(|(i, p)| p.sequence == i as u64 + 1),
        "ordinary sequential service fixture",
    )?;
    require(
        MAX_EXCHANGE == Duration::from_millis(250)
            && value["actual_max_exchange_ns"] == 250_000_000u64,
        "original exchange budget",
    )?;
    Ok((context, points))
}
enum Client<'a> {
    Native(NativeCurrent<'a>),
    Original(WitnessClient),
}
impl Client<'_> {
    fn current(&mut self, directory: &Path) -> AnyResult<(Checkpoint, Value)> {
        match self {
            Self::Native(owner) => owner.current(directory),
            Self::Original(owner) => {
                new_directory(directory)?;
                let began = Instant::now();
                let point = owner.current()?;
                let elapsed = began.elapsed();
                let wire = point_wire(point);
                fs::write(directory.join("output.bin"), &wire)?;
                Ok((
                    point,
                    json!({"candidate":false,"checkpoint":hex::encode(wire),
                    "actual_original_public_current":true,"elapsed_ns":elapsed.as_nanos()}),
                ))
            }
        }
    }
    fn advance(
        &mut self,
        previous: Checkpoint,
        next: Checkpoint,
        directory: &Path,
    ) -> AnyResult<Value> {
        match self {
            Self::Native(owner) => owner.advance(previous, next, directory),
            Self::Original(owner) => {
                new_directory(directory)?;
                let began = Instant::now();
                owner.advance(previous, next)?;
                Ok(
                    json!({"candidate":false,"operation":2,"actual_original_public_advance":true,
                    "elapsed_ns":began.elapsed().as_nanos()}),
                )
            }
        }
    }
    fn close(&mut self) -> AnyResult<()> {
        if let Self::Native(owner) = self {
            owner.close()?;
        }
        Ok(())
    }
}
fn create_client<'a>(
    library: Option<&'a Library>,
    external: &mut External,
    label: &str,
) -> AnyResult<Client<'a>> {
    match library {
        Some(lib) => Ok(Client::Native(NativeCurrent::new(lib, external, label)?)),
        None => Ok(Client::Original(external.client(label)?)),
    }
}
fn observe(
    client: &mut Client<'_>,
    external: &External,
    label: &str,
    directory: &Path,
) -> AnyResult<Value> {
    let before = durable_state(&external.path)?;
    let bytes = fs::read(&external.path)?;
    let (point, mut row) = client.current(directory)?;
    let after = durable_state(&external.path)?;
    require(
        before == after && fs::read(&external.path)? == bytes,
        "Current changed actual durable witness bytes or complete state",
    )?;
    row["case"] = json!(label);
    row["checkpoint"] = json!(hex::encode(point_wire(point)));
    row["durable_before"] = before;
    row["durable_after"] = after;
    row["durable_bytes_unchanged"] = json!(true);
    save_json(&directory.join("result.json"), &row)?;
    Ok(row)
}

fn observe_advance(
    client: &mut Client<'_>,
    external: &External,
    label: &str,
    previous: Checkpoint,
    next: Checkpoint,
    directory: &Path,
) -> AnyResult<Value> {
    let before = durable_state(&external.path)?;
    let mut row = client.advance(previous, next, directory)?;
    let after = durable_state(&external.path)?;
    let sequence = after["sequence"]
        .as_u64()
        .ok_or_else(|| io::Error::other("actual durable sequence"))?;
    let mut wire = sequence.to_be_bytes().to_vec();
    wire.extend(hex::decode(
        after["root"]
            .as_str()
            .ok_or_else(|| io::Error::other("actual durable root"))?,
    )?);
    if row["candidate"] == true {
        require(
            row["checkpoint"] == hex::encode(&wire),
            "native CAS receipt differs from original durable row",
        )?;
    }
    row["checkpoint"] = json!(hex::encode(wire));
    row["case"] = json!(label);
    row["durable_before"] = before;
    row["durable_after"] = after;
    save_json(&directory.join("result.json"), &row)?;
    Ok(row)
}

fn run_scenario(library: Option<&Library>, inputs: &Path, output: &Path) -> AnyResult<Value> {
    new_directory(output)?;
    if let Some(library) = library {
        save_json(
            &output.join("native-images.json"),
            &json!({
                "owner":library._image.captured_identity,
                "provider":library.provider._image.captured_identity,
                "owner_sealed_memfd":true,"provider_sealed_memfd":true,
                "direct_native_local_transport_release":true,"host_physical_callback_functions":0
            }),
        )?;
    }
    let (context, points) = read_inputs(inputs)?;
    let wd = output.join("witness");
    new_directory(&wd)?;
    let mut external = External::new(&wd.join("authority.sqlite"), context, points[0])?;
    save_json(
        &output.join("authority.json"),
        &json!({"context":hex::encode(context),
        "binding_pin":hex::encode(external.pin),"generation":1,
        "witness_spki":hex::encode(key(73).public_spki()),"writer_spki":hex::encode(key(74).public_spki()),
        "public_fixture_keys":true,"independent_custody_qualified":false}),
    )?;
    let mut rows = Vec::new();
    let mut advances = Vec::new();
    let retained = {
        let mut advancer = create_client(library, &mut external, "state-advancer")?;
        let mut client = create_client(library, &mut external, "current-hot")?;
        for (index, label) in [
            "fresh",
            "unchanged",
            "advanced",
            "unchanged_advanced",
            "multi_advanced",
        ]
        .iter()
        .enumerate()
        {
            if index == 2 {
                advances.push(observe_advance(
                    &mut advancer,
                    &external,
                    "advance-1",
                    points[0],
                    points[1],
                    &output.join("advance-1"),
                )?);
            }
            if index == 4 {
                advances.push(observe_advance(
                    &mut advancer,
                    &external,
                    "advance-2",
                    points[1],
                    points[2],
                    &output.join("advance-2"),
                )?);
                advances.push(observe_advance(
                    &mut advancer,
                    &external,
                    "advance-3",
                    points[2],
                    points[3],
                    &output.join("advance-3"),
                )?);
            }
            rows.push(observe(
                &mut client,
                &external,
                label,
                &output.join(format!("{index:02}-{label}")),
            )?);
        }
        let raw = hex::decode(rows.last().unwrap()["checkpoint"].as_str().unwrap())?;
        let retained = Checkpoint::new(
            u64::from_be_bytes(raw[..8].try_into()?),
            raw[8..].try_into()?,
        )?;
        client.close()?;
        advancer.close()?;
        drop(client);
        drop(advancer);
        retained
    };
    external.finish_workers()?;
    save_json(
        &output.join("authenticated-cold-pin.json"),
        &json!({
        "source":"actual successful checkpoint from the active client before service retirement",
        "checkpoint":hex::encode(point_wire(retained))}),
    )?;
    external.reopen(retained)?;
    {
        let mut client = create_client(library, &mut external, "current-cold")?;
        for (offset, label) in ["cold", "cold_unchanged"].iter().enumerate() {
            rows.push(observe(
                &mut client,
                &external,
                label,
                &output.join(format!("{:02}-{label}", offset + 5)),
            )?);
        }
        client.close()?;
        drop(client);
    }
    external.finish_workers()?;
    let transcript = external.transcript.lock().unwrap().clone();
    require(
        transcript.len() == 10 && transcript.len() == external.completed_service_exchanges,
        "actual Current/CAS/service exchange counts",
    )?;
    require(
        transcript.iter().all(|r| r.get("error").is_none()),
        "ordinary signed exchange failed",
    )?;
    let ops: Vec<_> = transcript
        .iter()
        .map(|r| {
            let raw = hex::decode(r["request"].as_str().unwrap()).unwrap();
            raw[4]
        })
        .collect();
    require(
        ops.iter().filter(|v| **v == 1).count() == 7
            && ops.iter().filter(|v| **v == 2).count() == 3,
        "ordinary protocol fixture operation counts",
    )?;
    save_json(
        &output.join("actual-witness-transcript.json"),
        &json!(transcript),
    )?;
    let final_state = durable_state(&external.path)?;
    let result = json!({"schema":"trnm.witness-owned-linux-cached-normal.v24-v25-v26","status":"NORMAL_SCENARIO_PASS",
        "candidate":library.is_some(),"cases":rows,"advances":advances,"final_durable_state":final_state,
        "native_current_calls":if library.is_some(){7}else{0},
        "original_public_current_comparison_calls":if library.is_some(){0}else{7},
        "separate_original_cold_pin_calls":0,"native_advance_calls":if library.is_some(){3}else{0},
        "original_public_advance_comparison_calls":if library.is_some(){0}else{3},
        "native_v16_hia_calls":if library.is_some(){87}else{0},
        "native_v23_hia_calls":if library.is_some(){10}else{0},"native_terminal_hia_calls":if library.is_some(){10}else{0},
        "native_physical_callback_calls":if library.is_some(){57}else{0},
        "native_typed_transport_calls":if library.is_some(){10}else{0},
        "native_crypto_effects":if library.is_some(){20}else{0},"native_effects_total":if library.is_some(){77}else{0},
        "actual_native_owner_context_closes":if library.is_some(){3}else{0},
        "actual_service_exchanges":external.completed_service_exchanges,
        "actual_mldsa65_signing_selfverify_and_verification":true,
        "actual_unix_stream":true,"actual_durable_witness":true,
        "actual_cold_reopen_with_authenticated_retained_point":true,
        "real_clock":if library.is_some(){"CLOCK_MONOTONIC with immutable native epoch"}else{"std::time::Instant with immutable epoch"},
        "native_physical_provider":library.is_some(),"cached_native_signing":library.is_some(),
        "host_physical_callback_functions":0,"read_only_native_audit":library.is_some(),
        "independent_peer_supervision_ms":if library.is_some(){5000}else{250},
        "provider_closes":external.provider_closes.lock().unwrap().clone(),
        "original_deadline_ns":250_000_000u64,
        "current_and_advance_original_none_only":true,"inherited_deadline_migrated":false,
        "matching_cas_path_executed":true,"late_receipt_timing_experiment":false,"current_is_a_lease":false,
        "original_witness_client_constructor_used_in_native_client":false,
        "original_binding_retained_for_independent_service_authority":true,
        "native_constructor_handles_composed":library.is_some(),"full_original_constructor_retired":false,"external_independent_administration_qualified":false});
    save_json(&output.join("result.json"), &result)?;
    Ok(result)
}

struct CountedTransport {
    inner: ConnectedWitnessTransport,
    entered: Arc<AtomicUsize>,
    label: String,
    transcript: Arc<Mutex<Vec<Value>>>,
}
impl WitnessTransport for CountedTransport {
    fn exchange(&mut self, request: &[u8], until: Instant) -> trnm_pon_node::Result<Vec<u8>> {
        self.entered.fetch_add(1, Ordering::SeqCst);
        let began = Instant::now();
        let answer = self.inner.exchange(request, until);
        let mut row = json!({"client":self.label,"request":hex::encode(request),
            "seconds":began.elapsed().as_secs_f64(),"actual_unix_stream":true});
        match &answer {
            Ok(reply) => row["reply"] = json!(hex::encode(reply)),
            Err(error) => row["error"] = error_value(error),
        }
        self.transcript.lock().unwrap().push(row);
        answer
    }
}
fn fault_socket(mode: &str, point: Checkpoint) -> AnyResult<(UnixStream, JoinHandle<Value>)> {
    let (client, mut server) = UnixStream::pair()?;
    if mode == "epipe" {
        client.shutdown(std::net::Shutdown::Write)?;
    }
    server.set_read_timeout(Some(Duration::from_secs(3)))?;
    let mode = mode.to_owned();
    let worker = thread::spawn(move || {
        let mut request = vec![0u8; 3554];
        let mut received = 0;
        let mut problem = None;
        while received < request.len() {
            match server.read(&mut request[received..]) {
                Ok(0) => break,
                Ok(n) => received += n,
                Err(error) => {
                    problem = Some(error.to_string());
                    break;
                }
            }
        }
        let mut reply = Vec::new();
        if received == 3554 {
            match mode.as_str() {
                "partial_eof" | "partial_deadline" => reply = vec![0x51; 7],
                "context" => reply = vec![0; 3481],
                "signature" => {
                    reply.extend(b"PWS1");
                    reply.extend(&request[5..69]);
                    reply.extend(point_wire(point));
                    reply.extend(&request[213..245]);
                    reply.extend([0u8; 3309]);
                }
                _ => {}
            }
            if !reply.is_empty() {
                if let Err(error) = server.write_all(&reply) {
                    problem = Some(error.to_string());
                }
            }
            if mode == "deadline" || mode == "partial_deadline" {
                thread::sleep(Duration::from_millis(300));
            }
        }
        json!({"mode":mode,"received":received,"request":hex::encode(&request[..received]),
            "reply":hex::encode(reply),"error":problem,"actual_unix_peer":true,
            "trusted_witness_service":false})
    });
    Ok((client, worker))
}
fn error_value(error: &trnm_pon_node::Error) -> Value {
    let errno = std::error::Error::source(error)
        .and_then(|e| e.downcast_ref::<io::Error>())
        .and_then(io::Error::raw_os_error);
    json!({"display":error.to_string(),"code":error.code().map(|c|c.as_str()),
        "kind":format!("{:?}",error.kind()),"os_errno":errno})
}
fn run_faults(library: Option<&Library>, inputs: &Path, output: &Path) -> AnyResult<Value> {
    new_directory(output)?;
    if let Some(library) = library {
        save_json(
            &output.join("native-images.json"),
            &json!({
                "owner":library._image.captured_identity,
                "provider":library.provider._image.captured_identity,
                "owner_sealed_memfd":true,"provider_sealed_memfd":true,
                "direct_native_local_transport_release":true,"host_physical_callback_functions":0
            }),
        )?;
    }
    let (context, points) = read_inputs(inputs)?;
    let mut cases = Vec::new();
    for operation in [1u32, 2] {
        for (mode, expected_code, expected_kind, expected_received) in [
            ("eof", 2301u64, 2u64, 0u64),
            ("partial_eof", 2301, 2, 7),
            ("epipe", 2303, 4, 0),
            ("deadline", 119, 1, 0),
            ("partial_deadline", 119, 1, 7),
            ("context", 115, 0, 3481),
            ("signature", 116, 0, 3481),
        ] {
            let label = format!("{operation}-{mode}");
            let directory = output.join(&label);
            new_directory(&directory)?;
            let wd = directory.join("witness");
            new_directory(&wd)?;
            let mut external = External::new(&wd.join("authority.sqlite"), context, points[0])?;
            let before = durable_state(&external.path)?;
            let db_before = fs::read(&external.path)?;
            fs::write(directory.join("database-before.bin"), &db_before)?;
            save_json(
                &directory.join("authority.json"),
                &json!({
                "context":hex::encode(external.context),"pin":hex::encode(external.pin),
                "public_fixture_key_material":true,"independent_key_custody":false}),
            )?;
            let (stream, peer) = fault_socket(mode, points[0])?;
            let mut row = if let Some(lib) = library {
                let mut client = NativeCurrent::with_stream(lib, &mut external, "failure", stream)?;
                client.label = label.clone();
                let mut row =
                    client.failure(operation, points[0], points[1], &directory.join("call"))?;
                client.close()?;
                row["close"] = serde_json::from_slice(&fs::read(&client.close_path)?)?;
                drop(client);
                row
            } else {
                let entered = Arc::new(AtomicUsize::new(0));
                let fd = stream.as_raw_fd();
                let flags_before = unsafe { libc::fcntl(fd, libc::F_GETFL) };
                let transport = CountedTransport {
                    inner: ConnectedWitnessTransport::new(stream),
                    entered: entered.clone(),
                    label: label.clone(),
                    transcript: external.transcript.clone(),
                };
                let mut client =
                    WitnessClient::new(external.binding()?, key(74), Box::new(transport))?;
                let began = Instant::now();
                let result = if operation == 1 {
                    client.current().map(|_| ())
                } else {
                    client.advance(points[0], points[1])
                };
                let elapsed = began.elapsed();
                let first_entered = entered.load(Ordering::SeqCst);
                let failure = result.err().map(|e| error_value(&e));
                let malformed = client
                    .advance(
                        Checkpoint {
                            sequence: 0,
                            root: [0; 64],
                        },
                        points[1],
                    )
                    .err()
                    .map(|e| error_value(&e));
                let unavailable = if first_entered == 1 {
                    client.current().err().map(|e| error_value(&e))
                } else {
                    None
                };
                let flags_after = unsafe { libc::fcntl(fd, libc::F_GETFL) };
                let followup_entered = entered.load(Ordering::SeqCst);
                drop(client);
                json!({"candidate":false,"operation":operation,"error":failure,
                    "transport_entered":first_entered,"local_followup":malformed,
                    "unavailable_followup":unavailable,"followups_no_transport":followup_entered==first_entered,
                    "fcntl_before":flags_before,"fcntl_after":flags_after,"elapsed_ns":elapsed.as_nanos()})
            };
            let observed_peer = peer
                .join()
                .map_err(|_| io::Error::other("actual Unix fault peer panicked"))?;
            let after = durable_state(&external.path)?;
            let db_after = fs::read(&external.path)?;
            fs::write(directory.join("database-after.bin"), &db_after)?;
            save_json(
                &directory.join("actual-witness-transcript.json"),
                &json!(*external.transcript.lock().unwrap()),
            )?;
            let db_unchanged = before == after && db_before == db_after;
            let original_matches = if mode == "epipe" {
                row["error"]["os_errno"] == libc::EPIPE
            } else if mode == "signature" {
                row["error"]["display"]
                    .as_str()
                    .is_some_and(|s| s.starts_with("PQ_WITNESS_CRYPTO:"))
            } else {
                row["error"]["display"]
                    == match mode {
                        "eof" | "partial_eof" => "PQ_WITNESS_EOF",
                        "deadline" | "partial_deadline" => "PQ_WITNESS_DEADLINE",
                        _ => "PQ_WITNESS_REPLY_CONTEXT",
                    }
            };
            let matched = if library.is_some() {
                row["code"] == expected_code
                    && row["unavailable"] == 1
                    && row["requires_cas_reconciliation"] == u64::from(operation == 2)
                    && row["followup_cas_flag"] == u64::from(operation == 2)
                    && row["typed_calls"] == 1
                    && row["typed_kind"] == expected_kind
                    && row["received_bytes"] == expected_received
                    && row["local_followup_code"] == 117
                    && row["unavailable_followup_code"] == 109
                    && row["diagnostic_code"] == 0
                    && row["close"]["close_status"] == 0
                    && row["close"]["physical_calls"] == 5
                    && row["close"]["direct_native_local_transport_release"] == true
                    && row["close"]["rust_physical_callback_functions"] == 0
                    && row["close"]["actual_native_key_and_verifier_owners"] == true
                    && row["caller_flags_unchanged"] == true
                    && serde_json::from_slice::<Value>(&fs::read(
                        directory.join("owner-failure.descriptors.json"),
                    )?)?["status"]
                        == "PASS"
                    && [
                        "whole_output_unchanged",
                        "input_unchanged",
                        "diagnostic_guard_unchanged",
                        "transient_erased",
                        "followup_outputs_unchanged",
                        "followups_no_physical",
                    ]
                    .iter()
                    .all(|k| row[k] == true)
                    && (mode != "epipe" || row["typed_errno"] == libc::EPIPE)
                    && (expected_kind == 0 || row["underlying_code"] == 114)
            } else {
                original_matches
                    && row["transport_entered"] == 1
                    && row["followups_no_transport"] == true
                    && row["local_followup"]["display"] == "PQ_WITNESS_CHECKPOINT"
                    && row["unavailable_followup"]["display"] == "PQ_WITNESS_UNAVAILABLE"
                    && row["fcntl_before"] == row["fcntl_after"]
            };
            row["mode"] = json!(mode);
            row["expected_native_code"] = json!(expected_code);
            row["durable_before"] = before;
            row["durable_after"] = after;
            row["durable_unchanged"] = json!(db_unchanged);
            row["peer"] = observed_peer;
            row["case_matches"] = json!(matched && db_unchanged);
            save_json(&directory.join("result.json"), &row)?;
            cases.push(row);
        }
    }
    let passed = cases.len() == 14 && cases.iter().all(|r| r["case_matches"] == true);
    let result = json!({"schema":"trnm.witness-native-linux-typed-unix-errors.v27.2",
        "status":if passed{"UNIX_TYPED_ERRORS_PASS"}else{"FAIL"},"candidate":library.is_some(),
        "cases":cases,"fixed_cases":14,"no_adaptive_retries":true,"fake_clocks":false,
        "real_clock":if library.is_some(){"CLOCK_MONOTONIC with immutable native epoch"}else{"std::time::Instant with immutable epoch"},
        "native_physical_provider":library.is_some(),"cached_native_signing":library.is_some(),
        "read_only_native_audit":library.is_some(),"host_physical_callback_functions":0,
        "original_max_exchange_ns":250_000_000u64,
        "current_and_advance_original_none_only":true,"inherited_deadline_migrated":false,
        "late_receipt_timing_experiment":false,
        "actual_write_zero_qualified":false,"all_error_domains_qualified":false,
        "production_syscall_provider_retired":false,"whole_chain_native":false});
    save_json(&output.join("result.json"), &result)?;
    Ok(result)
}

fn main() -> AnyResult<()> {
    let arguments: Vec<_> = env::args_os().collect();
    match arguments.get(1).and_then(|v| v.to_str()) {
        Some("--inputs") if arguments.len() == 3 => make_inputs(Path::new(&arguments[2])),
        Some("--original") if arguments.len() == 4 => {
            let result = run_scenario(None, Path::new(&arguments[2]), Path::new(&arguments[3]))?;
            println!("{}", json!({"status":result["status"],"mode":"original"}));
            Ok(())
        }
        Some("--faults-original") if arguments.len() == 4 => {
            let result = run_faults(None, Path::new(&arguments[2]), Path::new(&arguments[3]))?;
            println!("{}", json!({"status":result["status"],"mode":"original-errors"}));
            require(result["status"] == "UNIX_TYPED_ERRORS_PASS", "actual fixed original Unix error corpus failed")
        }
        Some("--faults-native") if arguments.len() == 8 => {
            let image = Path::new(&arguments[2]);
            let expected = arguments[3].to_str().ok_or_else(|| io::Error::other("owner image hash"))?;
            let provider_image = Path::new(&arguments[4]);
            let provider_hash = arguments[5].to_str().ok_or_else(|| io::Error::other("provider hash"))?;
            let library = Library::new(image, expected, provider_image, provider_hash)?;
            let result = run_faults(Some(&library), Path::new(&arguments[6]), Path::new(&arguments[7]))?;
            println!("{}", json!({"status":result["status"],"mode":"native-errors",
                "native_physical_provider":true,"cached_native_signing":true}));
            require(result["status"] == "UNIX_TYPED_ERRORS_PASS", "actual fixed native Unix error corpus failed")
        }
        Some("--native") if arguments.len() == 8 => {
            let image = Path::new(&arguments[2]);
            let expected = arguments[3].to_str().ok_or_else(|| io::Error::other("owner image hash"))?;
            let provider_image = Path::new(&arguments[4]);
            let provider_hash = arguments[5].to_str().ok_or_else(|| io::Error::other("provider hash"))?;
            let library = Library::new(image, expected, provider_image, provider_hash)?;
            let output = Path::new(&arguments[7]);
            let result = run_scenario(Some(&library), Path::new(&arguments[6]), output)?;
            println!("{}", json!({"status":result["status"],"mode":"native",
                "native_physical_provider":true,"cached_native_signing":true}));
            Ok(())
        }
        _ => Err(io::Error::other("expected --inputs DIR, --original/--faults-original INPUTS OUT, or --native/--faults-native OWNER SHA PROVIDER SHA INPUTS OUT").into()),
    }
}
