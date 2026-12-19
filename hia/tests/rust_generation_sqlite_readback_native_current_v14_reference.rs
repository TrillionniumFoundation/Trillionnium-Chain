//! Actual composition of native HIA v11 readback and native HIA v13 Current.
//! The independent oracle is the unchanged separately compiled v11 public adapter.
//! No fault, clock simulation, or caller-authenticated Current result is supplied.
use borsh::{BorshDeserialize,BorshSerialize};
use serde_json::{json,Value};
use std::{env,fs,io::{self,Read,Write},ffi::{CStr,CString},
    os::{fd::{AsRawFd,FromRawFd},unix::{fs::PermissionsExt,net::UnixStream}},
    path::{Path,PathBuf},sync::{Arc,Mutex,mpsc},thread::{self,JoinHandle},time::{Duration,Instant}};
use trnm_crypto_primitives::{sign_hex,signing_key_from_hex,pq_auth::{PqNativeSigningKey,PqNativeVerifier}};
use trnm_mvcc_fee::continuity_v1;
use trnm_pon_node::{development_public,Node,NodeGenerationOwnerV3,OwnedFullGenerationV2,
    OwnedGenerationRuntimeV2,OwnedVerifierRunV2,Settings,pq_rollback_witness::{
        Checkpoint,DurableWitness,WitnessBinding,WitnessClient,WitnessTransport,ConnectedWitnessTransport,MAX_EXCHANGE}};
use trnm_protocol::{pon_wire::{hash,Envelope},pq_frame::ml_dsa_65_key_id_from_spki};
use trnm_service_settlement::native_budget::NativeBudgetErrorV1;
use trnm_service_settlement::native_generation_budget_v2::{
    sha256,ClockCheckpointV2,ConfigurationV2,GenerationEvidenceV2,GenerationLaneV2,
    GenerationReadbackV2,GenerationResourcesV2,GenerationStatementV2,Hash,
    NativeGenerationStoreV2,OriginalDeadlineV2,ProviderJobV2,Result as OwnerResult};
use zeroize::Zeroizing;
type AnyResult<T>=Result<T,Box<dyn std::error::Error>>;
type EffectFn=unsafe extern "C" fn(*mut libc::c_void,u64,*const u8,usize,*mut u8,usize)->u64;
type AuditFn=unsafe extern "C" fn(*mut libc::c_void,u64,*const u8,usize,*const u8,usize);
type NewFn=unsafe extern "C" fn(*const u8,usize,EffectFn,*mut libc::c_void,Option<AuditFn>,*mut libc::c_void)->*mut libc::c_void;
type ReadFn=unsafe extern "C" fn(*mut libc::c_void,*const u8,*mut u8,usize)->u64;
type GetFn=unsafe extern "C" fn(*mut libc::c_void)->u64;

fn require(ok: bool, message: &str) -> AnyResult<()> {
    if ok { Ok(()) } else { Err(io::Error::other(message).into()) }
}



fn put<T: BorshSerialize>(value: &T) -> Vec<u8> {
    borsh::to_vec(value).expect("original public Borsh serialization")
}

fn le64(raw: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(raw[at..at + 8].try_into().unwrap())
}

fn le32(raw: &[u8], at: usize) -> u32 {
    u32::from_le_bytes(raw[at..at + 4].try_into().unwrap())
}

fn identity(raw: &[u8]) -> Value {
    json!({"bytes":raw.len(),"sha256":hex::encode(sha256(raw))})
}

fn save_json(path: &Path, value: &Value) -> AnyResult<()> {
    let mut file = fs::OpenOptions::new().write(true).create_new(true).open(path)?;
    serde_json::to_writer_pretty(&mut file, value)?;
    file.write_all(b"\n")?;
    Ok(())
}

fn clock_now() -> OwnerResult<u64> {
    let mut ts = libc::timespec { tv_sec: 0, tv_nsec: 0 };
    if unsafe { libc::clock_gettime(libc::CLOCK_MONOTONIC, &mut ts) } != 0 {
        return Err(NativeBudgetErrorV1::Owner(io::Error::last_os_error().to_string()));
    }
    let seconds = u64::try_from(ts.tv_sec)
        .map_err(|_| NativeBudgetErrorV1::Invalid("PREPARE_CLOCK_SECONDS"))?;
    let nanos = u64::try_from(ts.tv_nsec)
        .map_err(|_| NativeBudgetErrorV1::Invalid("PREPARE_CLOCK_NANOS"))?;
    if nanos >= 1_000_000_000 {
        return Err(NativeBudgetErrorV1::Invalid("PREPARE_CLOCK_NANOS"));
    }
    seconds.checked_mul(1_000_000_000).and_then(|v| v.checked_add(nanos))
        .ok_or(NativeBudgetErrorV1::Invalid("PREPARE_CLOCK_OVERFLOW"))
}

fn public(who: u64) -> Hash { development_public(who).unwrap() }

fn settings() -> Settings {
    Settings::development_with_profiles(
        Some(1), "native-public-evaluation-dev-v1", continuity_v1::PROFILE,
    ).unwrap()
}

fn signed(s: &Settings, sender: u64, nonce: u64, tag: u8, payload: Vec<u8>) -> Vec<u8> {
    let mut transaction = Envelope {
        network:s.network(), sender:public(sender), nonce, expiry:2000,
        fee_limit:1_000_000, tag, payload, signature:[0;64],
    };
    let material = hash(b"DEV-ONLY-KEY", &[&sender.to_le_bytes()]);
    let key = signing_key_from_hex(&hex::encode(material)).unwrap();
    transaction.signature = hex::decode(sign_hex(&key, &transaction.signing_digest().unwrap()))
        .unwrap().try_into().unwrap();
    transaction.encode().unwrap()
}

fn reserve(s: &Settings, nonce: u64) -> (Hash, Vec<u8>) {
    let task = hash(b"task-instance-v3", &[
        &s.network(), &s.parameters(), &public(0), &nonce.to_le_bytes(), &public(1),
        &1000u64.to_le_bytes(), &20u64.to_le_bytes(),
    ]);
    let mut payload = task.to_vec();
    payload.extend(public(1));
    payload.extend(1000u64.to_le_bytes());
    payload.extend(20u64.to_le_bytes());
    (task, signed(s, 0, nonce, 2, payload))
}

fn mine(node: &mut Node, transactions: Vec<Vec<u8>>) -> AnyResult<Hash> {
    let parent = node.active()?.0;
    let height = node.parent_height(parent)?.checked_add(1).unwrap();
    let proposal = node.make_consensus_maintenance(
        parent, transactions, public(3), 1 + height * 10, 4096,
    )?;
    let block = node.admit(&proposal, 100_000)?;
    node.activate(block)?;
    Ok(block)
}

fn statement(task: Hash, index: u8, domain: Hash, winner: u64) -> GenerationStatementV2 {
    GenerationStatementV2 {
        lane:GenerationLaneV2::FullW1ProofGeneration, task, owner:public(0), provider:public(1),
        input_sha256:[1 + index;32], header_sha256:sha256(b"PREPARE-NORMAL-HEADER"),
        expected_artifacts_sha256:sha256(&[2 + index;64]),
        expected_journal_sha256:[3 + index;32], expected_work_id:[4 + index;32],
        image_id:if index == 2 { [0,17,65535,1_000_000,1,2,3,4_000_000_000] } else { [5;8] },
        guest_sha256:[6 + index;32], verifier_binary_sha256:[7 + index;32],
        execution_source_commitment:[8 + index;32],
        original_deadline:OriginalDeadlineV2 {
            clock_domain:domain, winner_ns:winner, deadline_ns:winner + 600_000_000_000,
        },
        chain_deadline:20, provider_namespace:[10;32],
        provider_operation:[11 + index;32], request_digest:[12 + index;32],
        resource_cap:GenerationResourcesV2 {
            cpu_ns:if index == 2 { 1 << 40 } else { 1000 },
            gpu_ns:if index == 2 { 1 << 35 } else { 0 },
            memory_peak_upper_bound_bytes:if index == 2 { 1 << 36 } else { 8192 },
            receipt_bytes:65536,
        },
    }
}

struct ClockRuntime {
    domain: Hash,
    unexpected_proof_calls: usize,
}
impl ClockRuntime {
    fn new() -> AnyResult<Self> {
        let boot = fs::read("/proc/sys/kernel/random/boot_id")?;
        require(!boot.is_empty() && boot.len() < 128, "actual Linux boot clock identity")?;
        let mut framed = b"trnm-hia-current-v11-qualification-CLOCK_MONOTONIC\0".to_vec();
        framed.extend(boot);
        Ok(Self { domain: sha256(&framed), unexpected_proof_calls: 0 })
    }
}
impl OwnedGenerationRuntimeV2 for ClockRuntime {
    fn clock_checkpoint(&mut self) -> OwnerResult<ClockCheckpointV2> {
        Ok(ClockCheckpointV2 { clock_domain: self.domain, now_ns: clock_now()? })
    }
    fn reconcile_fresh_execution(
        &mut self, _: &GenerationStatementV2, _: &ProviderJobV2,
        _: &GenerationEvidenceV2<'_>,
    ) -> OwnerResult<OwnedFullGenerationV2> {
        self.unexpected_proof_calls += 1;
        Err(NativeBudgetErrorV1::Invalid("CURRENT_READBACK_RUNTIME_HAS_NO_PROOF_EXECUTOR"))
    }
    fn run_independent_verifier(
        &mut self, _: &GenerationStatementV2, _: &GenerationEvidenceV2<'_>,
    ) -> OwnerResult<OwnedVerifierRunV2> {
        self.unexpected_proof_calls += 1;
        Err(NativeBudgetErrorV1::Invalid("CURRENT_READBACK_RUNTIME_HAS_NO_PROOF_VERIFIER"))
    }
}



fn key(seed:u8)->PqNativeSigningKey {
    let seed=Zeroizing::new([seed;32]);
    let spki=PqNativeSigningKey::public_spki_from_seed(&seed);
    let id=ml_dsa_65_key_id_from_spki(&spki).unwrap();
    PqNativeSigningKey::from_owned_seed(seed,id).unwrap()
}
struct LoggedTransport {
    inner:ConnectedWitnessTransport,start:mpsc::Sender<Instant>,label:String,
    transcript:Arc<Mutex<Vec<Value>>>,
}
impl WitnessTransport for LoggedTransport {
    fn exchange(&mut self,request:&[u8],until:Instant)->trnm_pon_node::Result<Vec<u8>> {
        self.start.send(until).map_err(|_|trnm_pon_node::Error::from("V11_SERVICE_THREAD_CLOSED"))?;
        let began=Instant::now();
        let answer=self.inner.exchange(request,until);
        let row=match &answer {
            Ok(reply)=>json!({"client":self.label,"request":hex::encode(request),"reply":hex::encode(reply),
                             "seconds":began.elapsed().as_secs_f64(),"actual_unix_stream":true}),
            Err(error)=>json!({"client":self.label,"request":hex::encode(request),"error":error.to_string(),
                              "seconds":began.elapsed().as_secs_f64(),"actual_unix_stream":true}),
        };
        self.transcript.lock().unwrap().push(row);
        answer
    }
}
struct External {
    path:PathBuf,context:[u8;64],pin:[u8;64],
    service:Option<Arc<Mutex<DurableWitness>>>,
    workers:Vec<JoinHandle<Result<usize,String>>>,
    transcript:Arc<Mutex<Vec<Value>>>,completed_service_exchanges:usize,
}
impl External {
    fn binding(&self)->AnyResult<WitnessBinding> {
        let b=WitnessBinding::generation_v3(self.context,1,key(73).public_spki(),key(74).public_spki())?;
        require(b.id()==self.pin,"independently captured witness binding pin changed")?;
        Ok(b)
    }
    fn new(path:&Path,context:[u8;64],initial:Checkpoint)->AnyResult<Self> {
        let binding=WitnessBinding::generation_v3(context,1,key(73).public_spki(),key(74).public_spki())?;
        let pin=binding.id();
        let service=DurableWitness::register_new(path,binding,initial,key(73))?;
        Ok(Self {path:path.to_path_buf(),context,pin,service:Some(Arc::new(Mutex::new(service))),
            workers:Vec::new(),transcript:Arc::new(Mutex::new(Vec::new())),completed_service_exchanges:0})
    }


    fn transport(&mut self,label:&str)->AnyResult<Box<dyn WitnessTransport>> {
        let (client,mut server)=UnixStream::pair()?;
        let (send,receive)=mpsc::channel::<Instant>();
        let service=self.service.as_ref().unwrap().clone();
        self.workers.push(thread::spawn(move || {
            let mut count=0;
            while let Ok(until)=receive.recv() {
                service.lock().map_err(|e|e.to_string())?.serve_one(&mut server,until).map_err(|e|e.to_string())?;
                count+=1;
            }
            Ok(count)
        }));
        let transport=LoggedTransport {inner:ConnectedWitnessTransport::new(client),start:send,
            label:label.into(),transcript:self.transcript.clone()};
        Ok(Box::new(transport))
    }
    fn client(&mut self,label:&str)->AnyResult<WitnessClient> {
        let transport=self.transport(label)?;
        Ok(WitnessClient::new(self.binding()?,key(74),transport)?)
    }
    fn finish_workers(&mut self)->AnyResult<()> {
        for worker in self.workers.drain(..) {
            let n=worker.join().map_err(|_|io::Error::other("actual witness thread panicked"))?
                .map_err(io::Error::other)?;
            self.completed_service_exchanges+=n;
        }
        Ok(())
    }
    fn reopen(&mut self,retained:Checkpoint)->AnyResult<()> {
        require(self.workers.is_empty(),"connections must close before cold reopen")?;
        let service=self.service.take().unwrap();
        let service=Arc::try_unwrap(service).map_err(|_|io::Error::other("live witness alias"))?
            .into_inner().map_err(|_|io::Error::other("witness mutex poisoned"))?;
        drop(service);
        self.service=Some(Arc::new(Mutex::new(DurableWitness::open_existing(
            &self.path,self.binding()?,retained,key(73))?)));
        Ok(())
    }
}


struct Effects {
    epoch:Instant,writer:PqNativeSigningKey,verifier:PqNativeVerifier,
    transport:Box<dyn WitnessTransport>,rows:Vec<Value>,
}
impl Effects {
    fn ns(&self,instant:Instant)->AnyResult<u64> {
        Ok(u64::try_from(instant.checked_duration_since(self.epoch)
            .ok_or_else(||io::Error::other("actual Instant before epoch"))?.as_nanos())?)
    }
    fn invoke(&mut self,action:u64,request:&[u8],began:Instant)->AnyResult<Vec<u8>> {
        match action {
            1=>{
                require(request.is_empty(),"clock request extent")?;
                Ok(self.ns(began)?.to_le_bytes().to_vec())
            }
            2=>{
                require(request.is_empty(),"entropy request extent")?;
                let mut out=[0u8;32];fs::File::open("/dev/urandom")?.read_exact(&mut out)?;
                Ok(out.to_vec())
            }
            3=>{
                require(request.len()==289,"actual sign input extent")?;
                Ok(self.writer.sign_exact_message(request)
                    .map_err(|e|io::Error::other(format!("actual signer: {e:?}")))?.to_vec())
            }
            4=>{
                require(request.len()==3562,"actual transport packet extent")?;
                let until=self.epoch.checked_add(Duration::from_nanos(le64(request,0)))
                    .ok_or_else(||io::Error::other("actual Instant deadline overflow"))?;
                Ok(self.transport.exchange(&request[8..],until)?)
            }
            5=>{
                require(request.len()==3523,"actual verification packet extent")?;
                let actual=self.verifier.verify_exact_message(&request[..214],&request[214..]);
                let code=if actual.is_ok(){0u64}else{1u64};
                Ok(code.to_le_bytes().to_vec())
            }
            _=>Err(io::Error::other("unknown physical action").into()),
        }
    }
}
unsafe extern "C" fn effect_callback(context:*mut libc::c_void,action:u64,
    raw:*const u8,n:usize,out:*mut u8,capacity:usize)->u64 {
    if context.is_null() || raw.is_null() || out.is_null() || n>4096 || capacity!=4096{return 0;}
    let owner=unsafe {&mut *(context.cast::<Effects>())};
    let request=unsafe {std::slice::from_raw_parts(raw,n)};
    let began=Instant::now();
    let result=owner.invoke(action,request,began);
    let finished=Instant::now();
    let mut row=json!({"action":action,"request":hex::encode(request),
        "start_ns":owner.ns(began).ok(),"end_ns":owner.ns(finished).ok(),
        "elapsed_ns":finished.duration_since(began).as_nanos(),
        "real_instant_epoch":true});
    let count=match result {
        Ok(response) if response.len()<=capacity=>{
            row["response"]=json!(hex::encode(&response));
            unsafe {std::ptr::copy_nonoverlapping(response.as_ptr(),out,response.len());}
            response.len() as u64
        }
        Ok(_)=>{row["error"]=json!("physical response extent");0}
        Err(error)=>{row["error"]=json!(error.to_string());0}
    };
    owner.rows.push(row);count
}

struct WitnessCapture {event:u64,raw:Vec<u8>,state:Vec<u8>}
struct Audit {directory:Option<PathBuf>,rows:Vec<Value>,witness_rows:Vec<Value>,witness_captures:Vec<WitnessCapture>,problem:Option<String>}


unsafe extern "C" fn audit_callback(context:*mut libc::c_void,event:u64,raw:*const u8,n:usize,state:*const u8,sn:usize) {
    if context.is_null() {return;}
    let owner=unsafe {&mut *(context.cast::<Audit>())};
    if event>=1000 {
        if raw.is_null() || state.is_null() || n>4096 || sn!=16384 || owner.directory.is_none() {
            owner.problem=Some("native Current audit borrow extent/lifetime".into());
            return;
        }
        // Match the original v13 observer: copy bounded immutable observations
        // during Current; perform filesystem writes after the native call.
        let raw=unsafe {std::slice::from_raw_parts(raw,n)}.to_vec();
        let state=unsafe {std::slice::from_raw_parts(state,sn)}.to_vec();
        owner.witness_captures.push(WitnessCapture {event:event-1000,raw,state});
        return;
    }
    let result=(||->AnyResult<()> {
        require(!raw.is_null() && !state.is_null() && n<=1048576 && sn==65536,"audit borrow extent")?;
        let raw=unsafe {std::slice::from_raw_parts(raw,n)};
        let state=unsafe {std::slice::from_raw_parts(state,sn)};
        let base=owner.directory.as_ref().ok_or_else(||io::Error::other("audit outside native call"))?;
        let name=format!("{:02}-{event}",owner.rows.len());
        fs::write(base.join(format!("{name}.raw")),raw)?;
        fs::write(base.join(format!("{name}.state")),state)?;
        let telemetry=if event==21 {Some((0..4).map(|i|le64(raw,i*8)).collect::<Vec<_>>())} else {None};
        owner.rows.push(json!({"event":event,"raw_file":format!("{name}.raw"),
            "state_file":format!("{name}.state"),"raw":identity(raw),"state":identity(state),
            "phase":le64(state,0),"action":le64(state,8),"request_bytes":le64(state,16),
            "publication_bytes":le64(state,24),"status":le64(state,32),"fenced":le64(state,40),
            "checkpoint_first":hex::encode(&state[64..136]),"checkpoint_second":hex::encode(&state[136..208]),
            "context":hex::encode(&state[208..272]),"telemetry":telemetry}));
        Ok(())
    })();
    if let Err(error)=result {owner.problem=Some(error.to_string());}
}
struct Library {
    handle:*mut libc::c_void,_sealed_file:fs::File,new:NewFn,read:ReadFn,fenced:GetFn,unavailable:GetFn,close:GetFn,
}
impl Library {
    fn new(path:&Path,expected:&str)->AnyResult<Self> {
        let bytes=fs::read(path)?;
        require(hex::encode(sha256(&bytes))==expected,"native image SHA256 changed")?;
        let label=CString::new("trnm-native-current-v14-normal")?;
        let fd=unsafe {libc::memfd_create(label.as_ptr(),libc::MFD_ALLOW_SEALING|libc::MFD_CLOEXEC)};
        require(fd>=0,"actual image capture")?;
        let mut file=unsafe {fs::File::from_raw_fd(fd)};
        file.write_all(&bytes)?;
        require(unsafe {libc::fcntl(fd,libc::F_ADD_SEALS,15)}==0,"complete image seals")?;
        let path=CString::new(format!("/proc/self/fd/{}",file.as_raw_fd()))?;
        let handle=unsafe {libc::dlopen(path.as_ptr(),libc::RTLD_NOW|libc::RTLD_LOCAL)};
        if handle.is_null() {
            let error=unsafe {libc::dlerror()};
            let text=if error.is_null() {"unknown dlopen error".into()} else {unsafe {CStr::from_ptr(error)}.to_string_lossy().into_owned()};
            return Err(io::Error::other(text).into());
        }
        let symbol=|suffix:&str|->AnyResult<*mut libc::c_void> {
            let name=CString::new(format!("trnm_generation_native_current_v14_{suffix}"))?;
            let p=unsafe {libc::dlsym(handle,name.as_ptr())};
            require(!p.is_null(),"missing complete native export")?;Ok(p)
        };
        Ok(Self {handle,_sealed_file:file,
            new:unsafe {std::mem::transmute::<*mut libc::c_void,NewFn>(symbol("new")?)},
            read:unsafe {std::mem::transmute::<*mut libc::c_void,ReadFn>(symbol("read")?)},
            fenced:unsafe {std::mem::transmute::<*mut libc::c_void,GetFn>(symbol("is_quarantined")?)},
            unavailable:unsafe {std::mem::transmute::<*mut libc::c_void,GetFn>(symbol("is_witness_unavailable")?)},
            close:unsafe {std::mem::transmute::<*mut libc::c_void,GetFn>(symbol("close")?)} })
    }
}
impl Drop for Library {fn drop(&mut self) {unsafe {libc::dlclose(self.handle);}}}


fn fixture_descriptors(path:&Path)->AnyResult<Vec<(String,String)>> {
    let names:Vec<_>=["","-wal","-shm","-journal"].iter().map(|s|format!("{}{s}",path.display())).collect();
    let mut found=Vec::new();
    for entry in fs::read_dir("/proc/self/fd")? {
        let entry=entry?;
        if let Ok(target)=fs::read_link(entry.path()) {
            let text=target.to_string_lossy().into_owned();
            if names.contains(&text) {found.push((entry.file_name().to_string_lossy().into_owned(),text));}
        }
    }
    found.sort();Ok(found)
}
struct NativeOwner<'a> {
    library:&'a Library,owner:*mut libc::c_void,
    effects:Box<Effects>,audit:Box<Audit>,database:PathBuf,
}
impl<'a> NativeOwner<'a> {
    fn new(library:&'a Library,external:&mut External,database:&Path,cfg:&ConfigurationV2,journal:Hash)->AnyResult<Self> {
        require(MAX_EXCHANGE==Duration::from_millis(250),"original fixed Current budget")?;
        let binding=external.binding()?;
        let witness=key(73);
        let verifier=PqNativeVerifier::from_pinned_spki(witness.public_spki(),witness.public_key_id())
            .map_err(|e|io::Error::other(format!("actual verifier construction: {e:?}")))?;
        let bound_writer=ml_dsa_65_key_id_from_spki(key(74).public_spki())
            .map_err(|e|io::Error::other(format!("actual bound writer identity: {e:?}")))?;
        let writer=key(74);
        let mut wcn=b"WCN1".to_vec();wcn.extend(binding.id());
        wcn.extend(bound_writer);wcn.extend(writer.public_key_id());
        require(wcn.len()==132,"actual Witness constructor framing")?;
        let mut effects=Box::new(Effects {epoch:Instant::now(),writer,verifier,
            transport:external.transport("native-current")?,rows:Vec::new()});
        let mut audit=Box::new(Audit {directory:None,rows:Vec::new(),witness_rows:Vec::new(),witness_captures:Vec::new(),problem:None});
        let path=database.to_str().ok_or_else(||io::Error::other("fixture UTF8 path"))?.as_bytes();
        let mut gcn=b"GCN1".to_vec();
        gcn.extend(journal);gcn.extend(put(cfg));gcn.extend([0u8;32]);
        gcn.extend(u32::try_from(path.len())?.to_le_bytes());
        gcn.extend(external.context);gcn.extend(path);
        require(gcn.len()==236+path.len() && !path.is_empty() && path.len()<=512,"constructor framing")?;
        let mut input=b"GC14".to_vec();input.extend(u32::try_from(gcn.len())?.to_le_bytes());
        input.extend(132u32.to_le_bytes());input.extend(0u32.to_le_bytes());input.extend(gcn);input.extend(wcn);
        let captured=input.clone();
        let owner=unsafe {(library.new)(input.as_ptr(),input.len(),effect_callback,
            (&mut *effects as *mut Effects).cast(),Some(audit_callback),(&mut *audit as *mut Audit).cast())};
        require(!owner.is_null() && input==captured,"actual composed native owner constructor")?;
        require(unsafe {(library.fenced)(owner)}==0,"new readback quarantine")?;
        require(unsafe {(library.unavailable)(owner)}==0,"new native Witness availability")?;
        require(effects.rows.is_empty() && audit.rows.is_empty() && audit.witness_rows.is_empty() && audit.witness_captures.is_empty(),
                "constructor unexpectedly ran effects")?;
        Ok(Self {library,owner,effects,audit,database:database.into()})
    }
    fn close(&mut self)->AnyResult<()> {
        if !self.owner.is_null() {
            let code=unsafe {(self.library.close)(self.owner)};
            require(code==0,"actual private native owner close")?;
            self.owner=std::ptr::null_mut();
        }
        Ok(())
    }
    fn read(&mut self,id:Hash,directory:&Path)->AnyResult<Value> {
        fs::create_dir(directory)?;
        let fds=fixture_descriptors(&self.database)?;
        let before=fs::read(&self.database)?;
        let mut input=id.to_vec();input.extend([0xa5;17]);
        let captured=input.clone();
        let mut output=vec![0xa5u8;6221+17];
        self.audit.directory=Some(directory.into());self.audit.rows.clear();self.audit.witness_rows.clear();self.audit.witness_captures.clear();self.audit.problem=None;
        let effect_start=self.effects.rows.len();
        let code=unsafe {(self.library.read)(self.owner,input.as_ptr(),output.as_mut_ptr(),6221)};
        let fenced=unsafe {(self.library.fenced)(self.owner)};
        let unavailable=unsafe {(self.library.unavailable)(self.owner)};
        require(unavailable==0,"ordinary native Current acquired unavailable state")?;
        require(self.audit.problem.is_none(),"actual audit retention failed")?;
        for cap in &self.audit.witness_captures {
            let event=cap.event;
            let raw=&cap.raw;
            let state=&cap.state;
            let name=format!("witness-{:02}-{event}",self.audit.witness_rows.len());
            fs::write(directory.join(format!("{name}.raw")),raw)?;
            fs::write(directory.join(format!("{name}.state")),state)?;
            self.audit.witness_rows.push(json!({"event":event,"raw_file":format!("{name}.raw"),
                "state_file":format!("{name}.state"),"raw":identity(raw),"state":identity(state),
                "phase":le64(state,0),"action":le64(state,8),"request_bytes":le64(state,16),
                "publication_bytes":le64(state,24),"status":le64(state,32),"unavailable":le64(state,40),
                "initialized":le64(state,48),"has_last_verified":le64(state,56),
                "until_ns":le64(state,64),"actual_clock_ns":le64(state,72),
                "transport_entered":le64(state,80),
                "last_verified":hex::encode(&state[256..328]),"candidate":hex::encode(&state[328..400])}));
        }

        require(input==captured,"native changed query or input guard")?;
        require(code>>32==0,"native full return high word")?;
        require(fenced==0,"ordinary current/unknown acquired quarantine")?;
        require(fixture_descriptors(&self.database)?==fds,"native retained a SQLite descriptor")?;
        require(fs::read(&self.database)?==before,"read-only native changed journal bytes")?;
        let effects=&self.effects.rows[effect_start..];
        require(effects.iter().all(|r|r.get("error").is_none()),"actual physical Current effect failed")?;
        require(effects.iter().map(|r|r["action"].as_u64().unwrap()).collect::<Vec<_>>()==[1,1,2,3,1,4,5,1],
                "complete physical Current effect order")?;
        let witness_stages:Vec<_>=self.audit.witness_rows.iter().filter(|r|r["event"]==11).collect();
        require(witness_stages.len()==9 && self.audit.witness_rows.len()==35,"complete real Current audit")?;
        require(witness_stages.iter().map(|r|r["phase"].as_u64().unwrap()).collect::<Vec<_>>()==[1,2,3,4,5,6,7,8,0],
                "actual Current HIA state order")?;
        require(witness_stages[5]["transport_entered"]==0 && witness_stages[6]["transport_entered"]==1,
                "actual Current transport entry latch")?;
        let clock:Vec<_>=effects.iter().filter(|r|r["action"]==1).map(|r| {
            let raw=hex::decode(r["response"].as_str().unwrap()).unwrap();le64(&raw,0)
        }).collect();
        let until=clock[0].checked_add(250_000_000).unwrap();
        require(clock.len()==4 && clock[1..].iter().all(|v|*v<until),"actual original Current deadline")?;
        let transport=hex::decode(effects[5]["request"].as_str().unwrap())?;
        require(le64(&transport,0)==until,"Current transport received another deadline")?;
        let packets:Vec<_>=self.audit.rows.iter().filter(|r|r["event"]==10 && r["raw"]["bytes"]==80).collect();
        require(packets.len()==1,"one actual HIA-framed Current response")?;
        let packet=fs::read(directory.join(packets[0]["raw_file"].as_str().unwrap()))?;
        require(packet.len()==80 && le64(&packet,0)==0,"native HIA callback status packet")?;
        require(witness_stages[8]["last_verified"]==hex::encode(&packet[8..]) &&
                witness_stages[8]["has_last_verified"]==1 && witness_stages[8]["publication_bytes"]==72,
                "callback did not carry this invocation's complete native Current point")?;
        let witness_call=json!({"result":"native_authenticated_current","wire":hex::encode(&packet),
            "hia_calls":witness_stages.len(),"physical_effects":effects.len(),
            "real_clock_readings":clock,"deadline_ns":until,"unavailable":unavailable,
            "actual_sign_and_selfverify":1,"actual_reply_verify":1,"actual_transport":1});
        save_json(&directory.join("witness-effects.json"),&json!(effects))?;
        save_json(&directory.join("witness-audit.json"),&json!(self.audit.witness_rows))?;
        let stages:Vec<_>=self.audit.rows.iter().filter(|r|r["event"]==11).collect();
        require(stages.len()==4,"four actual HIA continuation calls")?;
        let snapshots:Vec<_>=self.audit.rows.iter().filter(|r|r["event"]==20).collect();
        require(snapshots.len()==2 && snapshots[0]["phase"]==1 && snapshots[1]["phase"]==3,"two actual ordered snapshots")?;
        for row in &snapshots {
            let raw=fs::read(directory.join(row["raw_file"].as_str().unwrap()))?;
            require(raw.len()==1048576 && le64(&raw,0)==23 && le64(&raw,8)==3 && le64(&raw,248)==0,"actual closed snapshot terminal")?;
            require((172..=1044480).contains(&le64(&raw,24)),"complete snapshot extent")?;
        }


        let telemetry:Vec<_>=self.audit.rows.iter().filter(|r|r["event"]==21).collect();
        require(telemetry.len()==2,"two provider lifetime receipts")?;
        let mut leaf_calls=0;
        for row in telemetry {
            let t=row["telemetry"].as_array().ok_or_else(||io::Error::other("missing native telemetry"))?;
            require(t.len()==4 && t[0]==1 && t[2]==0 && t[3]==1,"provider new/reset/free failed")?;
            let count=t[1].as_u64().ok_or_else(||io::Error::other("leaf count"))?;
            require((1..=196640).contains(&count),"original readonly leaf budget")?;
            leaf_calls+=count;
        }
        let final_state=stages.last().unwrap();
        require(final_state["phase"]==0 && final_state["fenced"]==0,"persistent HIA terminal state")?;
        require(final_state["checkpoint_first"]==final_state["checkpoint_second"],"HIA second checkpoint differs")?;
        require(final_state["checkpoint_first"]==hex::encode(&packet[8..]),"nested native owners authenticated different checkpoints")?;
        let publication=if code==0 {
            let n=112+le32(&output,4) as usize;
            require((720..=6221).contains(&n) && output[n..].iter().all(|b|*b==0xa5),"public suffix guard")?;
            require(&output[..4]==b"GRB8" && output[80..112]==id,"native publication query identity")?;
            n
        } else {
            require(output.iter().all(|b|*b==0xa5),"refused readback published bytes")?;0
        };
        fs::write(directory.join("query.raw"),&input)?;
        fs::write(directory.join("publication.raw"),&output)?;
        let result=json!({"kind":"native","status":code,"fenced":fenced,
            "query":hex::encode(id),"publication_bytes":publication,
            "body":if publication>0 {hex::encode(&output[112..publication])} else {String::new()},
            "publication":identity(&output),"database":identity(&before),
            "fixture_fds_before":fds,"fixture_fds_after":fixture_descriptors(&self.database)?,
            "native_step_calls":4,"native_leaf_calls":leaf_calls,
            "actual_witness_calls":[witness_call],"native_witness_step_calls":witness_stages.len(),
            "native_physical_effect_calls":effects.len(),"native_current_bridge_packet":identity(&packet),
            "audit":self.audit.rows,"input_and_output_guards":true});
        save_json(&directory.join("result.json"),&result)?;
        self.audit.directory=None;
        Ok(result)
    }
}
impl Drop for NativeOwner<'_> {
    fn drop(&mut self) {
        if !self.owner.is_null() {
            unsafe {(self.library.close)(self.owner);}
            self.owner=std::ptr::null_mut();
        }
    }
}

fn fields(value:&GenerationReadbackV2)->Vec<(&'static str,Vec<u8>)> {
    vec![("statement",put(&value.statement)),("dispatch_intent",put(&value.dispatch_intent)),
        ("job",put(&value.job)),("verified",put(&value.verified)),("failure",put(&value.failure)),
        ("cancellation",put(&value.cancellation)),("settlement",put(&value.settlement)),
        ("historical_payment",put(&value.historical_payment)),("resource_charge",put(&value.resource_charge))]
}
fn observe(writer:&mut NodeGenerationOwnerV3<'_,ClockRuntime>,native:Option<&mut NativeOwner<'_>>,
           query:Hash,path:&Path)->AnyResult<Value> {
    if let Some(owner)=native {return owner.read(query,path);}
    fs::create_dir(path)?;
    let result=match writer.readback_current(query) {
        Ok(value)=>{
            let f=fields(&value);
            let body:Vec<u8>=f.iter().flat_map(|(_,b)|b.iter().copied()).collect();
            let map:serde_json::Map<String,Value>=f.into_iter().map(|(n,b)|(n.into(),Value::String(hex::encode(b)))).collect();
            fs::write(path.join("original-body.raw"),&body)?;
            json!({"kind":"original-public","status":0,"query":hex::encode(query),
                "body":hex::encode(body),"fields":map,"fenced":writer.is_quarantined(),
                "actual_public_api":"NodeGenerationOwnerV3::readback_current"})
        }
        Err(error)=>{
            require(matches!(error,NativeBudgetErrorV1::Invalid("GENERATION_UNKNOWN")),"unexpected original public error")?;
            json!({"kind":"original-public","status":108,"query":hex::encode(query),"body":"",
                "error_variant":"NativeBudgetErrorV1::Invalid","error":"GENERATION_UNKNOWN",
                "fenced":writer.is_quarantined(),"actual_public_api":"NodeGenerationOwnerV3::readback_current"})
        }
    };
    require(!writer.is_quarantined(),"normal original readback quarantined")?;
    save_json(&path.join("result.json"),&result)?;Ok(result)
}


fn new_directory(path:&Path)->AnyResult<()> {
    require(path.is_absolute() && !path.exists(),"absolute fresh disposable fixture path")?;
    fs::create_dir(path)?;fs::set_permissions(path,fs::Permissions::from_mode(0o700))?;Ok(())
}
fn inputs(output:&Path)->AnyResult<()> {
    new_directory(output)?;
    let s=settings();let runtime=ClockRuntime::new()?;let winner=clock_now()?;
    let cfg=ConfigurationV2 {network:s.network(),parameters:s.parameters(),genesis:s.genesis(),max_records:16};
    fs::write(output.join("configuration.borsh"),put(&cfg))?;
    for i in 0..2u8 {
        let st=statement(reserve(&s,u64::from(i)+1).0,i,runtime.domain,winner);
        fs::write(output.join(format!("statement-{i}.borsh")),put(&st))?;
    }
    save_json(&output.join("inputs.json"),&json!({"clock_source":"actual Linux CLOCK_MONOTONIC",
        "clock_domain":hex::encode(runtime.domain),"winner_ns":winner,"profile":"Legacy development continuity",
        "candidate_outputs_present":false}))?;Ok(())
}
fn run_scenario(library:Option<&Library>,input:&Path,output:&Path)->AnyResult<Value> {
    new_directory(output)?;
    let cfg=ConfigurationV2::try_from_slice(&fs::read(input.join("configuration.borsh"))?)?;
    let statements:Vec<GenerationStatementV2>=(0..2).map(|i|->AnyResult<_>{
        Ok(GenerationStatementV2::try_from_slice(&fs::read(input.join(format!("statement-{i}.borsh")))?)?)
    }).collect::<Result<_,_>>()?;
    let s=settings();
    require(cfg.network==s.network() && cfg.parameters==s.parameters() && cfg.genesis==s.genesis(),"original configuration profile")?;
    let node_path=output.join("node.sqlite");
    {let mut node=Node::open(&node_path,s.clone(),1)?;
     mine(&mut node,vec![reserve(&s,1).1,reserve(&s,2).1])?;}
    let database=output.join("generation.sqlite");
    let store=NativeGenerationStoreV2::open(&database,cfg.clone())?;
    let journal=store.journal_identity();let context=store.recovery_context_v3()?;
    let initial=store.recovery_checkpoint_v3()?;drop(store);
    let witness_directory=output.join("witness");new_directory(&witness_directory)?;
    let mut external=External::new(&witness_directory.join("authority.sqlite"),context,
        Checkpoint::new(initial.sequence,initial.root)?)?;
    save_json(&output.join("authority.json"),&json!({"context":hex::encode(context),
        "binding_pin":hex::encode(external.pin),"generation":1,
        "witness_spki":hex::encode(key(73).public_spki()),"writer_spki":hex::encode(key(74).public_spki()),
        "public_fixture_keys":true,"independent_deployment_custody_qualified":false}))?;
    let id=statements[0].id()?;let mut rows=Vec::new();let mut proof_calls=0;


    let retained={
        let mut node=Node::open(&node_path,s.clone(),1)?;let mut runtime=ClockRuntime::new()?;
        let store=NativeGenerationStoreV2::open(&database,cfg.clone())?;
        let client=external.client("original-hot-owner")?;
        let mut writer=NodeGenerationOwnerV3::open(&mut node,&mut runtime,store,client,1,external.pin)?;
        require(writer.prepare(statements[0].clone())?==id,"original fixture prepared identity")?;
        let mut native=match library {
            Some(lib)=>Some(NativeOwner::new(lib,&mut external,&database,&cfg,journal)?),
            None=>None,
        };
        for (index,label) in ["prepared","repeat","append","cancel"].iter().enumerate() {
            if index==2 {writer.prepare(statements[1].clone())?;}
            if index==3 {writer.cancel(id,[91;32])?;}
            let mut row=observe(&mut writer,native.as_mut(),id,&output.join(format!("{index:02}-{label}")))?;
            row["case"]=json!(label);rows.push(row);
        }
        let mut client=external.client("prestop-authenticated-head")?;
        let retained=client.current()?;drop(client);
        if let Some(mut owner)=native.take() {owner.close()?;drop(owner);}
        drop(writer);proof_calls+=runtime.unexpected_proof_calls;retained
    };
    external.finish_workers()?;
    save_json(&output.join("authenticated-prestop-checkpoint.json"),&json!({
        "source":"real WitnessClient::current before closing service",
        "sequence":retained.sequence,"root":hex::encode(retained.root)}))?;
    external.reopen(retained)?;
    {
        let mut node=Node::open(&node_path,s,1)?;let mut runtime=ClockRuntime::new()?;
        let store=NativeGenerationStoreV2::open(&database,cfg.clone())?;
        let client=external.client("original-cold-owner")?;
        let mut writer=NodeGenerationOwnerV3::open(&mut node,&mut runtime,store,client,1,external.pin)?;
        let mut native=match library {
            Some(lib)=>Some(NativeOwner::new(lib,&mut external,&database,&cfg,journal)?),
            None=>None,
        };
        for (offset,label) in ["cold","unknown","known_after_unknown"].iter().enumerate() {
            let query=if offset==1 {[253;32]} else {id};
            let mut row=observe(&mut writer,native.as_mut(),query,&output.join(format!("{:02}-{label}",4+offset)))?;
            row["case"]=json!(label);rows.push(row);
        }
        if let Some(mut owner)=native.take() {owner.close()?;drop(owner);}
        drop(writer);proof_calls+=runtime.unexpected_proof_calls;
    }
    external.finish_workers()?;
    require(proof_calls==0,"readback scenario invoked a proof fixture")?;
    let transcript=external.transcript.lock().unwrap().clone();
    require(transcript.len()==external.completed_service_exchanges,"actual signed exchange/service count differs")?;
    require(transcript.iter().all(|r|r.get("error").is_none()),"ordinary authenticated witness exchange failed")?;
    save_json(&output.join("actual-witness-transcript.json"),&json!(transcript))?;
    let result=json!({"schema":"trnm.native-current-readback-normal.v14","status":"NORMAL_SCENARIO_PASS",
        "candidate":library.is_some(),"cases":rows,"proof_callbacks_executed":proof_calls,
        "real_clock":"Linux CLOCK_MONOTONIC","actual_mldsa65_signing_and_verification":true,
        "actual_unix_stream":true,"actual_durable_witness":true,
        "actual_service_exchanges":external.completed_service_exchanges,
        "actual_cold_service_reopen_with_retained_authenticated_head":true,
        "native_current_calls":if library.is_some(){7}else{0},
        "original_public_current_calls":if library.is_some(){0}else{7},
        "rust_v3_mutation_fixture_retained":true,"authenticated_client_retained":library.is_none(),
        "canonical_auth_constructor_retained":true,"native_current_protocol_in_readback":library.is_some(),
        "retained_rust_current_in_native_readback":false,"current_original_none_only":true,
        "inherited_deadline_migrated":false,
        "external_independent_administration_qualified":false,"current_is_a_lease":false});
    save_json(&output.join("result.json"),&result)?;Ok(result)
}


fn main()->AnyResult<()> {
    let args:Vec<_>=env::args_os().collect();
    let mode=args.get(1).and_then(|s|s.to_str()).ok_or_else(||io::Error::other("mode required"))?;
    if mode=="--inputs" {
        require(args.len()==3,"--inputs FRESH_OUTPUT")?;
        inputs(&PathBuf::from(&args[2]))?;
        println!("{}",json!({"inputs":"PASS"}));return Ok(());
    }
    let result=if mode=="--native" {
        require(args.len()==6,"--native IMAGE SHA INPUTS FRESH_OUTPUT")?;
        let expected=args[3].to_str().ok_or_else(||io::Error::other("image SHA"))?;
        let library=Library::new(&PathBuf::from(&args[2]),expected)?;
        run_scenario(Some(&library),&PathBuf::from(&args[4]),&PathBuf::from(&args[5]))?
    } else {
        require(mode=="--original" && args.len()==4,"--original INPUTS FRESH_OUTPUT")?;
        run_scenario(None,&PathBuf::from(&args[2]),&PathBuf::from(&args[3]))?
    };
    println!("{}",serde_json::to_string(&result)?);Ok(())
}
