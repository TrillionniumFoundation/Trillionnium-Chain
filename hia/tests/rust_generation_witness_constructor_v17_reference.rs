//! Actual public Current protocol comparison; no fault or synthetic clock.
use serde_json::{json,Value};
use std::{env,fs,io::{self,Read,Write},ffi::{CStr,CString},
    os::{fd::{AsRawFd,FromRawFd},unix::{fs::PermissionsExt,net::UnixStream}},
    path::{Path,PathBuf},sync::{Arc,Mutex,mpsc},thread::{self,JoinHandle},
    time::{Duration,Instant}};
use trnm_crypto_primitives::pq_auth::PqNativeSigningKey;
use trnm_pon_node::pq_rollback_witness::{
    Checkpoint,DurableWitness,WitnessBinding,WitnessClient,WitnessTransport,
    ConnectedWitnessTransport,MAX_EXCHANGE};
use trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki;
use trnm_service_settlement::native_generation_budget_v2::sha256;
use zeroize::Zeroizing;
type AnyResult<T>=Result<T,Box<dyn std::error::Error>>;
type EffectFn=unsafe extern "C" fn(*mut libc::c_void,u64,*const u8,usize,*mut u8,usize)->u64;
type AuditFn=unsafe extern "C" fn(*mut libc::c_void,u64,*const u8,usize,*const u8,usize);
type GetFn=unsafe extern "C" fn(*mut libc::c_void)->u64;
fn require(ok: bool, message: &str) -> AnyResult<()> {
    if ok { Ok(()) } else { Err(io::Error::other(message).into()) }
}



fn le64(raw: &[u8], at: usize) -> u64 {
    u64::from_le_bytes(raw[at..at + 8].try_into().unwrap())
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


fn key(seed:u8)->PqNativeSigningKey {
    let seed=Zeroizing::new([seed;32]);
    let spki=PqNativeSigningKey::public_spki_from_seed(&seed);
    let id=ml_dsa_65_key_id_from_spki(&spki).unwrap();
    PqNativeSigningKey::from_owned_seed(seed,id).unwrap()
}
fn point_wire(point:Checkpoint)->Vec<u8> {
    let mut out=point.sequence.to_be_bytes().to_vec();out.extend(point.root);out
}
struct LoggedTransport {
    inner:ConnectedWitnessTransport,start:mpsc::Sender<Instant>,label:String,
    transcript:Arc<Mutex<Vec<Value>>>,
}
impl WitnessTransport for LoggedTransport {
    fn exchange(&mut self,request:&[u8],until:Instant)->trnm_pon_node::Result<Vec<u8>> {
        self.start.send(until).map_err(|_|trnm_pon_node::Error::from("V13_SERVICE_THREAD_CLOSED"))?;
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



use std::sync::atomic::{AtomicUsize,Ordering};
#[repr(C)]
struct PqResult {status:u64,value:*mut libc::c_void}
#[repr(C)]
struct PublicView {data:*const u8,bytes:usize}
type SeedFn=unsafe extern "C" fn(*const u8,usize)->PqResult;
type SigningFn=unsafe extern "C" fn(*mut libc::c_void,*const u8)->PqResult;
type ViewFn=unsafe extern "C" fn(*mut libc::c_void)->PublicView;
type ReleaseFn=unsafe extern "C" fn(*mut libc::c_void);
#[repr(C)]
struct OwnedInputs {
    signing:*mut libc::c_void,physical:EffectFn,context:*mut libc::c_void,
    release:ReleaseFn,audit:Option<AuditFn>,audit_context:*mut libc::c_void,
}
type NewFn=unsafe extern "C" fn(*const u8,usize,*const u8,*const u8,*const u8,*const OwnedInputs)->PqResult;
type RequestFn=unsafe extern "C" fn(*mut libc::c_void,*const u8,usize,*mut u8,usize)->u64;

struct Effects {
    epoch:Instant,transport:Box<dyn WitnessTransport>,
    rows:Arc<Mutex<Vec<Value>>>,drops:Arc<AtomicUsize>,
}
impl Drop for Effects {fn drop(&mut self){self.drops.fetch_add(1,Ordering::SeqCst);}}
impl Effects {
    fn ns(&self,instant:Instant)->AnyResult<u64> {
        Ok(u64::try_from(instant.checked_duration_since(self.epoch)
            .ok_or_else(||io::Error::other("actual Instant before epoch"))?.as_nanos())?)
    }
    fn invoke(&mut self,action:u64,request:&[u8],began:Instant)->AnyResult<Vec<u8>> {
        match action {
            1=>{require(request.is_empty(),"clock extent")?;Ok(self.ns(began)?.to_le_bytes().to_vec())}
            2=>{require(request.is_empty(),"entropy extent")?;
                let mut out=[0u8;32];fs::File::open("/dev/urandom")?.read_exact(&mut out)?;Ok(out.to_vec())}
            4=>{require(request.len()==3562,"actual transport extent")?;
                let until=self.epoch.checked_add(Duration::from_nanos(le64(request,0)))
                    .ok_or_else(||io::Error::other("actual Instant deadline overflow"))?;
                Ok(self.transport.exchange(&request[8..],until)?)}
            _=>Err(io::Error::other("native signing/verification cannot call the physical provider").into()),
        }
    }
}
unsafe extern "C" fn effect_callback(context:*mut libc::c_void,action:u64,
    raw:*const u8,n:usize,out:*mut u8,capacity:usize)->u64 {
    if context.is_null() || raw.is_null() || out.is_null() || n>4096 || capacity!=4096{return 0;}
    let owner=unsafe{&mut *context.cast::<Effects>()};
    let request=unsafe{std::slice::from_raw_parts(raw,n)};let began=Instant::now();
    let answer=owner.invoke(action,request,began);let finished=Instant::now();
    let mut row=json!({"action":action,"request":hex::encode(request),
        "start_ns":owner.ns(began).ok(),"end_ns":owner.ns(finished).ok(),
        "elapsed_ns":finished.duration_since(began).as_nanos(),"real_instant_epoch":true});
    let count=match answer {
        Ok(response) if response.len()<=capacity=>{row["response"]=json!(hex::encode(&response));
            unsafe{std::ptr::copy_nonoverlapping(response.as_ptr(),out,response.len());}response.len() as u64}
        Ok(_)=>{row["error"]=json!("physical response extent");0}
        Err(error)=>{row["error"]=json!(error.to_string());0}
    };
    owner.rows.lock().unwrap().push(row);count
}
unsafe extern "C" fn release_effects(context:*mut libc::c_void) {
    if !context.is_null(){unsafe{drop(Box::from_raw(context.cast::<Effects>()));}}
}
struct Capture {event:u64,raw:Vec<u8>,state:Vec<u8>}
struct Audit {captures:Vec<Capture>,problem:Option<String>}
unsafe extern "C" fn audit_callback(context:*mut libc::c_void,event:u64,
    raw:*const u8,n:usize,state:*const u8,sn:usize) {
    if context.is_null(){return;}
    let owner=unsafe {&mut *(context.cast::<Audit>())};
    if raw.is_null() || state.is_null() || n>4096 || sn!=16384 {
        owner.problem=Some("audit extent".into());return;
    }
    let raw=unsafe {std::slice::from_raw_parts(raw,n)}.to_vec();
    let state=unsafe {std::slice::from_raw_parts(state,sn)}.to_vec();
    owner.captures.push(Capture {event,raw,state});
}
impl Audit {
    fn retain(&self,directory:&Path)->AnyResult<Vec<Value>> {
        require(self.problem.is_none(),"audit capture failed")?;
        let mut rows=Vec::new();
        for (i,cap) in self.captures.iter().enumerate() {
            let name=format!("{i:02}-{}",cap.event);
            fs::write(directory.join(format!("{name}.raw")),&cap.raw)?;
            fs::write(directory.join(format!("{name}.state")),&cap.state)?;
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
        Ok(rows)
    }
}
struct Library {
    handle:*mut libc::c_void,_sealed_file:fs::File,new:NewFn,request:RequestFn,unavailable:GetFn,close:GetFn,
    seed_copy:SeedFn,signing:SigningFn,kind:GetFn,drop_value:GetFn,binding:ViewFn,canonical:ViewFn,
}
impl Library {
    fn new(path:&Path,expected:&str)->AnyResult<Self> {
        let bytes=fs::read(path)?;
        require(hex::encode(sha256(&bytes))==expected,"native image SHA256 changed")?;
        let label=CString::new("trnm-witness-constructor-v17-normal")?;
        let fd=unsafe {libc::memfd_create(label.as_ptr(),libc::MFD_ALLOW_SEALING|libc::MFD_CLOEXEC)};
        require(fd>=0,"actual image capture")?;
        let mut file=unsafe {fs::File::from_raw_fd(fd)};
        file.write_all(&bytes)?;
        require(unsafe {libc::fcntl(fd,libc::F_ADD_SEALS,15)}==0,"complete image seals")?;
        require(unsafe {libc::fcntl(fd,libc::F_GET_SEALS)}==15,"actual image seal readback")?;
        let path=CString::new(format!("/proc/self/fd/{}",file.as_raw_fd()))?;
        let handle=unsafe {libc::dlopen(path.as_ptr(),libc::RTLD_NOW|libc::RTLD_LOCAL)};
        if handle.is_null() {
            let error=unsafe {libc::dlerror()};
            let text=if error.is_null() {"unknown dlopen error".into()} else {unsafe {CStr::from_ptr(error)}.to_string_lossy().into_owned()};
            return Err(io::Error::other(text).into());
        }
        let symbol=|suffix:&str|->AnyResult<*mut libc::c_void> {
            let name=CString::new(suffix)?;
            let p=unsafe {libc::dlsym(handle,name.as_ptr())};
            require(!p.is_null(),"missing complete native export")?;Ok(p)
        };
        Ok(Self {handle,_sealed_file:file,
            new:unsafe {std::mem::transmute::<*mut libc::c_void,NewFn>(symbol("trnm_witness_constructor_v17_new")?)},
            request:unsafe {std::mem::transmute::<*mut libc::c_void,RequestFn>(symbol("trnm_witness_constructor_v17_request")?)},
            unavailable:unsafe {std::mem::transmute::<*mut libc::c_void,GetFn>(symbol("trnm_witness_constructor_v17_is_unavailable")?)},
            close:unsafe {std::mem::transmute::<*mut libc::c_void,GetFn>(symbol("trnm_witness_constructor_v17_close")?)},
            seed_copy:unsafe {std::mem::transmute::<*mut libc::c_void,SeedFn>(symbol("trnm_pq_seed_copy")?)},
            signing:unsafe {std::mem::transmute::<*mut libc::c_void,SigningFn>(symbol("trnm_pq_signing_from_owned_seed")?)},
            kind:unsafe {std::mem::transmute::<*mut libc::c_void,GetFn>(symbol("trnm_pq_kind")?)},
            drop_value:unsafe {std::mem::transmute::<*mut libc::c_void,GetFn>(symbol("trnm_pq_drop")?)},
            binding:unsafe {std::mem::transmute::<*mut libc::c_void,ViewFn>(symbol("trnm_witness_constructor_v17_binding_id")?)},
            canonical:unsafe {std::mem::transmute::<*mut libc::c_void,ViewFn>(symbol("trnm_witness_constructor_v17_canonical")?)},
        })
    }
}
impl Drop for Library {fn drop(&mut self) {unsafe {libc::dlclose(self.handle);}}}



struct NativeCurrent<'a> {
    library:&'a Library,owner:*mut libc::c_void,rows:Arc<Mutex<Vec<Value>>>,
    drops:Arc<AtomicUsize>,audit:Box<Audit>,close_path:PathBuf,
}
impl<'a> NativeCurrent<'a> {
    fn new(library:&'a Library,external:&mut External,label:&str)->AnyResult<Self> {
        let witness=key(73);let writer=key(74);
        let witness_pin=witness.public_key_id();let writer_pin=writer.public_key_id();
        let seed=unsafe{(library.seed_copy)([74u8;32].as_ptr(),32)};
        require(seed.status==0 && !seed.value.is_null(),"actual native seed copy")?;
        let signing=unsafe{(library.signing)(seed.value,writer_pin.as_ptr())};
        if signing.status!=0 || signing.value.is_null() || unsafe{(library.kind)(signing.value)}!=2 {
            if !signing.value.is_null(){unsafe{(library.drop_value)(signing.value);}}
            return Err(io::Error::other("actual native seed-consuming signing owner").into());
        }
        let mut input=b"GWB15V1\0".to_vec();input.extend(0u64.to_le_bytes());input.extend(1u64.to_be_bytes());
        input.extend(external.context);input.extend(1974u64.to_le_bytes());input.extend(1974u64.to_le_bytes());
        input.extend(witness.public_spki());input.extend(writer.public_spki());
        require(input.len()==4052,"actual generation binding request extent")?;let captured=input.clone();
        let rows=Arc::new(Mutex::new(Vec::new()));let drops=Arc::new(AtomicUsize::new(0));
        let effects=Box::new(Effects{epoch:Instant::now(),transport:external.transport(label)?,
            rows:rows.clone(),drops:drops.clone()});
        let context=Box::into_raw(effects).cast::<libc::c_void>();
        let mut audit=Box::new(Audit{captures:Vec::new(),problem:None});
        let descriptor=OwnedInputs{signing:signing.value,physical:effect_callback,context,
            release:release_effects,audit:Some(audit_callback),audit_context:(&mut *audit as *mut Audit).cast()};
        let answer=unsafe{(library.new)(input.as_ptr(),input.len(),external.pin.as_ptr(),
            witness_pin.as_ptr(),writer_pin.as_ptr(),&descriptor)};
        if answer.status==199 {unsafe{(library.drop_value)(signing.value);release_effects(context);}}
        require(answer.status==0 && !answer.value.is_null(),"actual owned native constructor")?;
        let owner=Self{library,owner:answer.value,rows,drops,audit,
            close_path:external.path.parent().unwrap().parent().unwrap().join(format!("owner-{label}.close.json"))};
        require(input==captured && owner.drops.load(Ordering::SeqCst)==0 && owner.rows.lock().unwrap().is_empty()
            && owner.audit.captures.is_empty(),"actual constructor input/ownership interval")?;
        require(unsafe{(library.unavailable)(owner.owner)}==0,"actual initialized availability")?;
        let id=unsafe{(library.binding)(owner.owner)};let canonical=unsafe{(library.canonical)(owner.owner)};
        require(!id.data.is_null() && id.bytes==64 && !canonical.data.is_null() && canonical.bytes==4071,
            "actual native owned public binding views")?;
        require(unsafe{std::slice::from_raw_parts(id.data,id.bytes)}==external.pin,
            "actual native binding differs from independent service pin")?;
        let persisted=durable_state(&external.path)?;
        require(hex::encode(unsafe{std::slice::from_raw_parts(canonical.data,canonical.bytes)})==persisted["binding"],
            "actual native canonical differs from original SQLite authority")?;
        Ok(owner)
    }
    fn close(&mut self)->AnyResult<()> {
        if !self.owner.is_null() {
            let code=unsafe{(self.library.close)(self.owner)};
            if code==0 || code==118 {self.owner=std::ptr::null_mut();}
            require(code==0,"actual native owner close")?;
            require(self.drops.load(Ordering::SeqCst)==1,"actual physical transport destructor exactly once")?;
            save_json(&self.close_path,&json!({"close_status":code,"physical_context_destructors":1,
                "physical_calls":self.rows.lock().unwrap().len(),"actual_native_key_and_verifier_owners":true,
                "private_owner_closed_before_physical_context":true}))?;
        }Ok(())
    }
    fn perform(&mut self,operation:u32,previous:Option<Checkpoint>,next:Option<Checkpoint>,
        directory:&Path)->AnyResult<(Checkpoint,Value)> {
        new_directory(directory)?;self.audit.captures.clear();self.audit.problem=None;
        let start=self.rows.lock().unwrap().len();
        let mut request=b"WRQ1".to_vec();request.extend(operation.to_le_bytes());request.extend([0u8;16]);
        request.extend(previous.map_or(vec![0;72],point_wire));request.extend(next.map_or(vec![0;72],point_wire));
        require(request.len()==168,"actual v16 request wrapper")?;let captured=request.clone();
        let mut output=vec![0xa5u8;89];let began=Instant::now();
        let code=unsafe{(self.library.request)(self.owner,request.as_ptr(),request.len(),output.as_mut_ptr(),72)};
        let elapsed=began.elapsed();let unavailable=unsafe{(self.library.unavailable)(self.owner)};
        let rows=self.audit.retain(directory)?;let effects=self.rows.lock().unwrap()[start..].to_vec();
        save_json(&directory.join("effects.json"),&json!(effects))?;
        save_json(&directory.join("audit.json"),&json!(rows))?;
        fs::write(directory.join("input.bin"),&request)?;fs::write(directory.join("output.bin"),&output)?;
        require(code==0 && unavailable==0 && request==captured,"actual native normal result/input")?;
        require(output[72..]==[0xa5u8;17],"native publication output guard")?;
        let stages:Vec<_>=rows.iter().filter(|r|r["event"]==11).collect();
        let phases:Vec<_>=stages.iter().map(|r|r["phase"].as_u64().unwrap()).collect();
        let actions:Vec<_>=effects.iter().map(|r|r["action"].as_u64().unwrap()).collect();
        let expected_phases=if operation==1{vec![1,2,3,4,5,6,7,8,0]}else{vec![1,2,3,4,5,6,7,0]};
        let expected_actions=if operation==1{vec![1,1,2,1,4,1]}else{vec![1,1,2,1,4]};
        let expected_events=if operation==1{35}else{31};
        require(phases==expected_phases && actions==expected_actions
            && rows.len()==expected_events,"actual native protocol/provider order")?;
        require(effects.iter().all(|r|r.get("error").is_none()),"actual physical operation failed")?;
        let native_crypto:Vec<_>=rows.iter().filter(|r|r["event"]==20)
            .map(|r|r["action"].as_u64().unwrap()).filter(|n|*n==3 || *n==5).collect();
        require(native_crypto==[3,5],"both actual native crypto effect branches required")?;
        require(stages[5]["transport_entered"]==0 && stages[6]["transport_entered"]==1,
            "actual request owner transport latch")?;
        let clocks:Vec<_>=effects.iter().filter(|r|r["action"]==1).map(|r|{
            let raw=hex::decode(r["response"].as_str().unwrap()).unwrap();le64(&raw,0)
        }).collect();
        let until=clocks[0].checked_add(250_000_000).unwrap();
        let expected_clocks=if operation==1{4}else{3};
        require(clocks.len()==expected_clocks
            && clocks[1..].iter().all(|v|*v<until),"actual immutable epoch/deadline")?;
        let packet=hex::decode(effects[4]["request"].as_str().unwrap())?;
        require(le64(&packet,0)==until,"same deadline passed to actual transport")?;
        require(stages.last().unwrap()["last_verified"]==hex::encode(&output[..72])
            && stages.last().unwrap()["has_last_verified"]==1
            && stages.last().unwrap()["publication_bytes"]==72,"actual owned checkpoint retention")?;
        let point=Checkpoint::new(u64::from_be_bytes(output[..8].try_into()?),output[8..72].try_into()?)?;
        if let Some(expected)=next {require(point==expected,"native matching CAS receipt")?;}
        Ok((point,json!({"candidate":true,"operation":operation,"code":code,"unavailable":unavailable,
            "checkpoint":hex::encode(&output[..72]),"hia_calls":stages.len(),"physical_effects":effects.len(),
            "native_crypto_actions":native_crypto,"real_clock_readings":clocks,"deadline_ns":until,
            "elapsed_ns":elapsed.as_nanos(),"actual_transport":1,"output_guard_unchanged":true,
            "host_signing_or_verification_callbacks":0})))
    }
    fn current(&mut self,directory:&Path)->AnyResult<(Checkpoint,Value)> {
        self.perform(1,None,None,directory)
    }
    fn advance(&mut self,previous:Checkpoint,next:Checkpoint,directory:&Path)->AnyResult<Value> {
        Ok(self.perform(2,Some(previous),Some(next),directory)?.1)
    }
}
impl Drop for NativeCurrent<'_>{fn drop(&mut self){let _=self.close();}}
fn new_directory(path:&Path)->AnyResult<()> {
    fs::create_dir(path)?;fs::set_permissions(path,fs::Permissions::from_mode(0o700))?;Ok(())
}
fn durable_state(path:&Path)->AnyResult<Value> {
    let db=rusqlite::Connection::open_with_flags(path,
        rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY|rusqlite::OpenFlags::SQLITE_OPEN_NO_MUTEX)?;
    let value=db.query_row(
        "SELECT singleton,binding,sequence,root,previous_sequence,previous_root FROM witness_v1",
        [],|r|Ok(json!({"singleton":r.get::<_,i64>(0)?,
            "binding":hex::encode(r.get::<_,Vec<u8>>(1)?),"sequence":r.get::<_,i64>(2)?,
            "root":hex::encode(r.get::<_,Vec<u8>>(3)?),"previous_sequence":r.get::<_,i64>(4)?,
            "previous_root":hex::encode(r.get::<_,Vec<u8>>(5)?)})))?;
    require(db.query_row("SELECT count(*) FROM witness_v1",[],|r|r.get::<_,i64>(0))?==1,
            "complete actual singleton table")?;
    db.close().map_err(|(_,e)|e)?;Ok(value)
}
fn make_inputs(directory:&Path)->AnyResult<()> {
    new_directory(directory)?;
    let context:[u8;64]=std::array::from_fn(|i|(i as u8).wrapping_mul(19).wrapping_add(41));
    let points:Vec<_>=(1..=4).map(|sequence| {
        let root=std::array::from_fn(|i|(i as u8).wrapping_mul(73).wrapping_add(sequence as u8));
        Checkpoint::new(sequence,root).unwrap()
    }).collect();
    save_json(&directory.join("inputs.json"),&json!({"schema":"trnm.witness-current-normal-inputs.v13",
        "context":hex::encode(context),"points":points.into_iter().map(|p|hex::encode(point_wire(p))).collect::<Vec<_>>(),
        "public_fixture_key_material":true,"actual_max_exchange_ns":MAX_EXCHANGE.as_nanos()}))
}
fn read_inputs(directory:&Path)->AnyResult<([u8;64],Vec<Checkpoint>)> {
    let value:Value=serde_json::from_slice(&fs::read(directory.join("inputs.json"))?)?;
    require(value["schema"]=="trnm.witness-current-normal-inputs.v13","normal input schema")?;
    let context: [u8;64]=hex::decode(value["context"].as_str().unwrap())?.try_into()
        .map_err(|_|io::Error::other("context extent"))?;
    let mut points=Vec::new();
    for raw in value["points"].as_array().unwrap() {
        let raw=hex::decode(raw.as_str().unwrap())?;
        require(raw.len()==72,"point fixture extent")?;
        points.push(Checkpoint::new(u64::from_be_bytes(raw[..8].try_into()?),raw[8..].try_into()?)?);
    }
    require(points.len()==4 && points.iter().enumerate().all(|(i,p)|p.sequence==i as u64+1),
            "ordinary sequential service fixture")?;
    require(MAX_EXCHANGE==Duration::from_millis(250) &&
            value["actual_max_exchange_ns"]==250_000_000u64,"original exchange budget")?;
    Ok((context,points))
}
enum Client<'a> {Native(NativeCurrent<'a>),Original(WitnessClient)}
impl Client<'_> {
    fn current(&mut self,directory:&Path)->AnyResult<(Checkpoint,Value)> {
        match self {
            Self::Native(owner)=>owner.current(directory),
            Self::Original(owner)=>{
                new_directory(directory)?;
                let began=Instant::now();let point=owner.current()?;let elapsed=began.elapsed();
                let wire=point_wire(point);fs::write(directory.join("output.bin"),&wire)?;
                Ok((point,json!({"candidate":false,"checkpoint":hex::encode(wire),
                    "actual_original_public_current":true,"elapsed_ns":elapsed.as_nanos()})))
            }
        }
    }
    fn advance(&mut self,previous:Checkpoint,next:Checkpoint,directory:&Path)->AnyResult<Value> {
        match self {
            Self::Native(owner)=>owner.advance(previous,next,directory),
            Self::Original(owner)=>{new_directory(directory)?;let began=Instant::now();
                owner.advance(previous,next)?;
                Ok(json!({"candidate":false,"operation":2,"actual_original_public_advance":true,
                    "elapsed_ns":began.elapsed().as_nanos()}))}
        }
    }
    fn close(&mut self)->AnyResult<()> {
        if let Self::Native(owner)=self {owner.close()?;}Ok(())
    }
}
fn create_client<'a>(library:Option<&'a Library>,external:&mut External,label:&str)->AnyResult<Client<'a>> {
    match library {
        Some(lib)=>Ok(Client::Native(NativeCurrent::new(lib,external,label)?)),
        None=>Ok(Client::Original(external.client(label)?)),
    }
}
fn observe(client:&mut Client<'_>,external:&External,label:&str,directory:&Path)->AnyResult<Value> {
    let before=durable_state(&external.path)?;let bytes=fs::read(&external.path)?;
    let (point,mut row)=client.current(directory)?;
    let after=durable_state(&external.path)?;
    require(before==after && fs::read(&external.path)?==bytes,
            "Current changed actual durable witness bytes or complete state")?;
    row["case"]=json!(label);row["checkpoint"]=json!(hex::encode(point_wire(point)));
    row["durable_before"]=before;row["durable_after"]=after;
    row["durable_bytes_unchanged"]=json!(true);
    save_json(&directory.join("result.json"),&row)?;Ok(row)
}

fn observe_advance(client:&mut Client<'_>,external:&External,label:&str,
    previous:Checkpoint,next:Checkpoint,directory:&Path)->AnyResult<Value> {
    let before=durable_state(&external.path)?;
    let mut row=client.advance(previous,next,directory)?;
    let after=durable_state(&external.path)?;
    let sequence=after["sequence"].as_u64().ok_or_else(||io::Error::other("actual durable sequence"))?;
    let mut wire=sequence.to_be_bytes().to_vec();
    wire.extend(hex::decode(after["root"].as_str().ok_or_else(||io::Error::other("actual durable root"))?)?);
    if row["candidate"]==true {require(row["checkpoint"]==hex::encode(&wire),"native CAS receipt differs from original durable row")?;}
    row["checkpoint"]=json!(hex::encode(wire));row["case"]=json!(label);
    row["durable_before"]=before;row["durable_after"]=after;
    save_json(&directory.join("result.json"),&row)?;Ok(row)
}

fn run_scenario(library:Option<&Library>,inputs:&Path,output:&Path)->AnyResult<Value> {
    new_directory(output)?;
    let (context,points)=read_inputs(inputs)?;
    let wd=output.join("witness");new_directory(&wd)?;
    let mut external=External::new(&wd.join("authority.sqlite"),context,points[0])?;
    save_json(&output.join("authority.json"),&json!({"context":hex::encode(context),
        "binding_pin":hex::encode(external.pin),"generation":1,
        "witness_spki":hex::encode(key(73).public_spki()),"writer_spki":hex::encode(key(74).public_spki()),
        "public_fixture_keys":true,"independent_custody_qualified":false}))?;
    let mut rows=Vec::new();let mut advances=Vec::new();
    let retained={
        let mut advancer=create_client(library,&mut external,"state-advancer")?;
        let mut client=create_client(library,&mut external,"current-hot")?;
        for (index,label) in ["fresh","unchanged","advanced","unchanged_advanced","multi_advanced"].iter().enumerate() {
            if index==2 {advances.push(observe_advance(&mut advancer,&external,"advance-1",points[0],points[1],&output.join("advance-1"))?);}
            if index==4 {
                advances.push(observe_advance(&mut advancer,&external,"advance-2",points[1],points[2],&output.join("advance-2"))?);
                advances.push(observe_advance(&mut advancer,&external,"advance-3",points[2],points[3],&output.join("advance-3"))?);
            }
            rows.push(observe(&mut client,&external,label,&output.join(format!("{index:02}-{label}")))?);
        }
        let mut pin=external.client("independent-authenticated-cold-pin")?;
        let retained=pin.current()?;
        drop(pin);client.close()?;advancer.close()?;drop(client);drop(advancer);retained
    };
    external.finish_workers()?;
    save_json(&output.join("authenticated-cold-pin.json"),&json!({
        "source":"separate original WitnessClient::current before service retirement",
        "checkpoint":hex::encode(point_wire(retained))}))?;
    external.reopen(retained)?;
    {
        let mut client=create_client(library,&mut external,"current-cold")?;
        for (offset,label) in ["cold","cold_unchanged"].iter().enumerate() {
            rows.push(observe(&mut client,&external,label,&output.join(format!("{:02}-{label}",offset+5)))?);
        }
        client.close()?;drop(client);
    }
    external.finish_workers()?;
    let transcript=external.transcript.lock().unwrap().clone();
    require(transcript.len()==11 && transcript.len()==external.completed_service_exchanges,
            "actual Current/CAS/service exchange counts")?;
    require(transcript.iter().all(|r|r.get("error").is_none()),"ordinary signed exchange failed")?;
    let ops:Vec<_>=transcript.iter().map(|r| {
        let raw=hex::decode(r["request"].as_str().unwrap()).unwrap();raw[4]
    }).collect();
    require(ops.iter().filter(|v|**v==1).count()==8 &&
            ops.iter().filter(|v|**v==2).count()==3,"ordinary protocol fixture operation counts")?;
    save_json(&output.join("actual-witness-transcript.json"),&json!(transcript))?;
    let final_state=durable_state(&external.path)?;
    let result=json!({"schema":"trnm.witness-constructor-normal.v17","status":"NORMAL_SCENARIO_PASS",
        "candidate":library.is_some(),"cases":rows,"advances":advances,"final_durable_state":final_state,
        "native_current_calls":if library.is_some(){7}else{0},
        "original_public_current_comparison_calls":if library.is_some(){0}else{7},
        "separate_original_cold_pin_calls":1,"native_advance_calls":if library.is_some(){3}else{0},
        "original_public_advance_comparison_calls":if library.is_some(){0}else{3},
        "native_hia_calls":if library.is_some(){87}else{0},
        "native_physical_callback_calls":if library.is_some(){57}else{0},
        "native_crypto_effects":if library.is_some(){20}else{0},"native_effects_total":if library.is_some(){77}else{0},
        "actual_native_owner_context_closes":if library.is_some(){3}else{0},
        "actual_service_exchanges":external.completed_service_exchanges,
        "actual_mldsa65_signing_selfverify_and_verification":true,
        "actual_unix_stream":true,"actual_durable_witness":true,
        "actual_cold_reopen_with_authenticated_retained_point":true,
        "real_clock":"std::time::Instant with immutable epoch",
        "original_deadline_ns":250_000_000u64,
        "current_and_advance_original_none_only":true,"inherited_deadline_migrated":false,
        "matching_cas_path_executed":true,"late_receipt_timing_experiment":false,"current_is_a_lease":false,
        "original_witness_client_constructor_used_in_native_client":false,
        "original_binding_retained_for_independent_service_authority":true,
        "native_constructor_handles_composed":library.is_some(),"full_original_constructor_retired":false,"external_independent_administration_qualified":false});
    save_json(&output.join("result.json"),&result)?;Ok(result)
}
fn main()->AnyResult<()> {
    let args:Vec<_>=env::args_os().collect();
    let mode=args.get(1).and_then(|v|v.to_str()).ok_or_else(||io::Error::other("mode required"))?;
    if mode=="--inputs" {
        require(args.len()==3,"--inputs FRESH_OUTPUT")?;
        make_inputs(&PathBuf::from(&args[2]))?;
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
