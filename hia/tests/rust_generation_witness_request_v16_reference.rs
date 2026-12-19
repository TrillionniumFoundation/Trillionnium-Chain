//! External actual native FFI observer; original Node retains forbid(unsafe_code).
use serde_json::{json,Value};
use std::{env,fs,io::{self,Read,Write},ffi::{CStr,CString},
    os::{fd::{AsRawFd,FromRawFd},unix::{fs::PermissionsExt,net::UnixStream}},
    path::{Path,PathBuf},sync::{Arc,Mutex,mpsc,atomic::{AtomicBool,Ordering}},thread::{self,JoinHandle},
    time::{Duration,Instant}};
use trnm_crypto_primitives::pq_auth::{PqNativeSigningKey,PqNativeVerifier};
use trnm_pon_node::pq_rollback_witness::{
    Checkpoint,DurableWitness,WitnessBinding,WitnessClient,WitnessTransport,
    ConnectedWitnessTransport,MAX_EXCHANGE};
use trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki;
use trnm_service_settlement::native_generation_budget_v2::sha256;
use zeroize::Zeroizing;
type AnyResult<T>=Result<T,Box<dyn std::error::Error>>;
type EffectFn=unsafe extern "C" fn(*mut libc::c_void,u64,*const u8,usize,*mut u8,usize)->u64;
type AuditFn=unsafe extern "C" fn(*mut libc::c_void,u64,*const u8,usize,*const u8,usize);
type NewFn=unsafe extern "C" fn(*const u8,usize,EffectFn,*mut libc::c_void,Option<AuditFn>,*mut libc::c_void)->*mut libc::c_void;
type RequestFn=unsafe extern "C" fn(*mut libc::c_void,*const u8,usize,*mut u8,usize)->u64;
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
    transcript:Arc<Mutex<Vec<Value>>>,late:Arc<AtomicBool>,
}
impl WitnessTransport for LoggedTransport {
    fn exchange(&mut self,request:&[u8],until:Instant)->trnm_pon_node::Result<Vec<u8>> {
        self.start.send(until).map_err(|_|trnm_pon_node::Error::from("V16_SERVICE_THREAD_CLOSED"))?;
        let began=Instant::now();
        let answer=self.inner.exchange(request,until);
        let delayed=answer.is_ok() && self.late.swap(false,Ordering::SeqCst);
        if delayed {thread::sleep(until.saturating_duration_since(Instant::now())+Duration::from_millis(2));}
        let row=match &answer {
            Ok(reply)=>json!({"client":self.label,"request":hex::encode(request),"reply":hex::encode(reply),
                             "seconds":began.elapsed().as_secs_f64(),"actual_unix_stream":true,"delayed_complete_receipt":delayed}),
            Err(error)=>json!({"client":self.label,"request":hex::encode(request),"error":error.to_string(),
                              "seconds":began.elapsed().as_secs_f64(),"actual_unix_stream":true,"delayed_complete_receipt":delayed}),
        };
        self.transcript.lock().unwrap().push(row);
        answer
    }
}
struct External {
    path:PathBuf,context:[u8;64],pin:[u8;64],
    service:Option<Arc<Mutex<DurableWitness>>>,
    workers:Vec<JoinHandle<Result<usize,String>>>,
    transcript:Arc<Mutex<Vec<Value>>>,completed_service_exchanges:usize,late:Arc<AtomicBool>,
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
            workers:Vec::new(),transcript:Arc::new(Mutex::new(Vec::new())),completed_service_exchanges:0,late:Arc::new(AtomicBool::new(false))})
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
            label:label.into(),transcript:self.transcript.clone(),late:self.late.clone()};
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
    fn inherited_ns(&self,instant:Instant)->u64 {
        u64::try_from(instant.saturating_duration_since(self.epoch).as_nanos()).unwrap_or(u64::MAX)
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
    if owner.captures.len()>=40 {owner.problem=Some("bounded audit capture full".into());return;}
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
}
impl Library {
    fn new(path:&Path,expected:&str)->AnyResult<Self> {
        let bytes=fs::read(path)?;
        require(hex::encode(sha256(&bytes))==expected,"native image SHA256 changed")?;
        let label=CString::new("trnm-witness-request-v16-differential")?;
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
            let name=CString::new(format!("trnm_witness_request_v16_{suffix}"))?;
            let p=unsafe {libc::dlsym(handle,name.as_ptr())};
            require(!p.is_null(),"missing complete native export")?;Ok(p)
        };
        Ok(Self {handle,_sealed_file:file,
            new:unsafe {std::mem::transmute::<*mut libc::c_void,NewFn>(symbol("new")?)},
            request:unsafe {std::mem::transmute::<*mut libc::c_void,RequestFn>(symbol("request")?)},
            unavailable:unsafe {std::mem::transmute::<*mut libc::c_void,GetFn>(symbol("is_unavailable")?)},
            close:unsafe {std::mem::transmute::<*mut libc::c_void,GetFn>(symbol("close")?)} })
    }
}
impl Drop for Library {fn drop(&mut self) {unsafe {libc::dlclose(self.handle);}}}



fn checkpoint_value(point:Option<Checkpoint>)->Value {
    match point {Some(p)=>json!(hex::encode(point_wire(p))),None=>Value::Null}
}
fn state_point(raw:&[u8])->Option<Checkpoint> {
    if le64(raw,56)==0 {None} else {Some(Checkpoint {
        sequence:u64::from_be_bytes(raw[256..264].try_into().unwrap()),
        root:raw[264..328].try_into().unwrap()})}
}
fn native_result(code:u64)->&'static str {
    match code {0=>"OK",109=>"PQ_WITNESS_UNAVAILABLE",117=>"PQ_WITNESS_CHECKPOINT",
        118=>"PQ_WITNESS_OBSERVATION_ROLLBACK",119=>"PQ_WITNESS_DEADLINE",
        120=>"PQ_WITNESS_SEQUENCE",121=>"PQ_WITNESS_CAS",_=>"UNEXPECTED_NATIVE_STATUS"}
}
struct Native<'a> {
    library:&'a Library,owner:*mut libc::c_void,effects:Box<Effects>,audit:Box<Audit>,
}
impl<'a> Native<'a> {
    fn new(library:&'a Library,external:&mut External,label:&str)->AnyResult<Self> {
        let binding=external.binding()?;
        let witness=key(73);
        let verifier=PqNativeVerifier::from_pinned_spki(witness.public_spki(),witness.public_key_id())
            .map_err(|e|io::Error::other(format!("actual verifier construction: {e:?}")))?;
        let bound_writer=ml_dsa_65_key_id_from_spki(key(74).public_spki())
            .map_err(|e|io::Error::other(format!("actual writer identity: {e:?}")))?;
        let writer=key(74);
        let mut input=b"WCN1".to_vec();input.extend(binding.id());
        input.extend(bound_writer);input.extend(writer.public_key_id());
        let captured=input.clone();
        let mut effects=Box::new(Effects {epoch:Instant::now(),writer,verifier,
            transport:external.transport(label)?,rows:Vec::new()});
        let mut audit=Box::new(Audit {captures:Vec::with_capacity(40),problem:None});
        let owner=unsafe {(library.new)(input.as_ptr(),input.len(),effect_callback,
            (&mut *effects as *mut Effects).cast(),Some(audit_callback),(&mut *audit as *mut Audit).cast())};
        require(!owner.is_null() && input==captured,"native constructor/input binding")?;
        require(unsafe {(library.unavailable)(owner)}==0 && effects.rows.is_empty()
                && audit.captures.is_empty(),"constructor state/effect boundary")?;
        Ok(Self {library,owner,effects,audit})
    }
    fn call(&mut self,previous:Option<Checkpoint>,next:Option<Checkpoint>,until:Option<Instant>,
            directory:&Path)->AnyResult<Value> {
        fs::create_dir(directory)?;
        self.audit.captures.clear();self.audit.problem=None;
        let effect_start=self.effects.rows.len();
        let mut packet=b"WRQ1".to_vec();
        packet.extend(if previous.is_some(){2u32}else{1u32}.to_le_bytes());
        packet.extend(u64::from(until.is_some()).to_le_bytes());
        packet.extend(match until {Some(v)=>self.effects.inherited_ns(v),None=>0}.to_le_bytes());
        packet.extend(previous.map_or(vec![0;72],point_wire));
        packet.extend(next.map_or(vec![0;72],point_wire));
        let captured=packet.clone();
        let mut output=vec![0xa5u8;89];
        let began=Instant::now();
        let code=unsafe {(self.library.request)(self.owner,packet.as_ptr(),packet.len(),output.as_mut_ptr(),72)};
        let finished=Instant::now();
        let unavailable=unsafe {(self.library.unavailable)(self.owner)};
        let rows=self.audit.retain(directory)?;
        let effects=&self.effects.rows[effect_start..];
        save_json(&directory.join("effects.json"),&json!(effects))?;
        save_json(&directory.join("audit.json"),&json!(rows))?;
        fs::write(directory.join("request.bin"),&packet)?;
        fs::write(directory.join("output.bin"),&output)?;
        require(packet==captured && output[72..]==[0xa5;17],"native input/output guard")?;
        require(code==0 || output==[0xa5;89],"refusal changed caller output")?;
        require(!self.audit.captures.is_empty(),"actual native audit missing")?;
        let before=&self.audit.captures[0].state;
        let last=self.audit.captures.last().unwrap();
        require(last.event==30 && le64(&last.state,32)==code && le64(&last.state,40)==unavailable,
                "native result differs from actual retained state")?;
        let after=state_point(&last.state);
        if code==0 {require(after.map(point_wire)==Some(output[..72].to_vec()),"successful output differs from actual last_verified")?;}
        let clocks:Vec<_>=effects.iter().filter(|r|r["action"]==1).map(|r|{
            let raw=hex::decode(r["response"].as_str().unwrap()).unwrap();le64(&raw,0)
        }).collect();
        if !clocks.is_empty() {
            let cap=clocks[0].checked_add(250_000_000).unwrap();
            let expected=match until {Some(v)=>cap.min(self.effects.inherited_ns(v)),None=>cap};
            require(le64(&last.state,64)==expected,"inherited deadline was extended/reset")?;
            for row in effects.iter().filter(|r|r["action"]==4) {
                let request=hex::decode(row["request"].as_str().unwrap())?;
                require(le64(&request,0)==expected,"transport epoch/deadline differs")?;
            }
        }
        let stages:Vec<_>=rows.iter().filter(|r|r["event"]==11).collect();
        if code==0 {
            let matching=next.is_some();
            let wanted:Vec<u64>=if matching {vec![1,1,2,3,1,4,5]} else {vec![1,1,2,3,1,4,5,1]};
            let actions:Vec<_>=effects.iter().map(|r|r["action"].as_u64().unwrap()).collect();
            require(actions==wanted && stages.len()==if matching{8}else{9},"actual protocol/effect order")?;
        }
        Ok(json!({"result":native_result(code),"native_code":code,"unavailable":unavailable!=0,
            "before_unavailable":le64(before,40)!=0,"before_last_verified":checkpoint_value(state_point(before)),
            "last_verified":checkpoint_value(after),"native":true,"hia_calls":stages.len(),
            "physical_effects":effects.len(),"elapsed_ns":finished.duration_since(began).as_nanos(),
            "finished_after_inherited":until.is_some_and(|v|finished>=v),"real_clocks":clocks}))
    }
}
impl Drop for Native<'_> {
    fn drop(&mut self) {if !self.owner.is_null(){assert_eq!(unsafe{(self.library.close)(self.owner)},0);self.owner=std::ptr::null_mut();}}
}

struct Client<'a>(Native<'a>);
impl Client<'_> {
    fn call(&mut self,previous:Option<Checkpoint>,next:Option<Checkpoint>,until:Option<Instant>,directory:&Path)->AnyResult<Value> {
        self.0.call(previous,next,until,directory)
    }
}
fn client<'a>(library:Option<&'a Library>,external:&mut External,label:&str)->AnyResult<Client<'a>> {
    Ok(Client(Native::new(library.ok_or("native image required")?,external,label)?))
}
fn new_directory(path:&Path)->AnyResult<()> {
    fs::create_dir(path)?;fs::set_permissions(path,fs::Permissions::from_mode(0o700))?;Ok(())
}
fn durable_state(path:&Path)->AnyResult<Value> {
    let db=rusqlite::Connection::open_with_flags(path,
        rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY|rusqlite::OpenFlags::SQLITE_OPEN_NO_MUTEX)?;
    let value=db.query_row(
        "SELECT singleton,binding,sequence,root,previous_sequence,previous_root FROM witness_v1",[],
        |r|Ok(json!({"singleton":r.get::<_,i64>(0)?,"binding":hex::encode(r.get::<_,Vec<u8>>(1)?),
            "sequence":r.get::<_,i64>(2)?,"root":hex::encode(r.get::<_,Vec<u8>>(3)?),
            "previous_sequence":r.get::<_,i64>(4)?,"previous_root":hex::encode(r.get::<_,Vec<u8>>(5)?)})))?;
    require(db.query_row("SELECT count(*) FROM witness_v1",[],|r|r.get::<_,i64>(0))?==1,"complete singleton table")?;
    db.close().map_err(|(_,e)|e)?;Ok(value)
}
fn observe(client:&mut Client<'_>,external:&External,label:&str,directory:&Path,
    previous:Option<Checkpoint>,next:Option<Checkpoint>,until:Option<Instant>,expected:&str)->AnyResult<Value> {
    let before=durable_state(&external.path)?;
    let calls=external.transcript.lock().unwrap().len();
    let mut row=client.call(previous,next,until,directory)?;
    row["case"]=json!(label);row["durable_before"]=before;
    row["durable_after"]=durable_state(&external.path)?;
    row["transport_calls"]=json!(external.transcript.lock().unwrap().len()-calls);
    row["operation"]=json!(if previous.is_some(){"advance"}else{"current"});
    row["has_inherited_deadline"]=json!(until.is_some());
    require(row["result"]==expected,&format!("{label}: unexpected real result {row}"))?;
    save_json(&directory.join("case.json"),&row)?;Ok(row)
}
fn scenario(path:&Path,library:Option<&Library>)->AnyResult<Value> {
    new_directory(path)?;
    let context=std::array::from_fn(|i|(i as u8).wrapping_mul(19).wrapping_add(41));
    let points:Vec<_>=(1..=7).map(|sequence|Checkpoint::new(sequence,
        std::array::from_fn(|i|(i as u8).wrapping_mul(73).wrapping_add(sequence as u8))).unwrap()).collect();
    let mut external=External::new(&path.join("witness.sqlite"),context,points[0])?;
    let mut rows=Vec::new();
    macro_rules! case {
        ($owner:expr,$label:expr,$previous:expr,$next:expr,$until:expr,$expected:expr)=>{{
            let directory=path.join(format!("{:02}-{}",rows.len(),$label));
            let row=observe($owner,&external,$label,&directory,$previous,$next,$until,$expected)?;
            rows.push(row);
        }};
    }
    let inherited_before_owner=Instant::now();
    let mut owner=client(library,&mut external,"request-hot")?;
    case!(&mut owner,"initial-current",None,None,None,"OK");
    case!(&mut owner,"advance",Some(points[0]),Some(points[1]),None,"OK");
    case!(&mut owner,"bounded-current",None,None,Some(Instant::now()+Duration::from_millis(200)),"OK");
    case!(&mut owner,"exact-retry",Some(points[0]),Some(points[1]),Some(Instant::now()+Duration::from_millis(200)),"OK");
    let invalid=Checkpoint{sequence:0,root:[1;64]};
    case!(&mut owner,"invalid-previous",Some(invalid),Some(points[1]),None,"PQ_WITNESS_CHECKPOINT");
    case!(&mut owner,"invalid-next",Some(points[1]),Some(Checkpoint{sequence:3,root:[0;64]}),None,"PQ_WITNESS_CHECKPOINT");
    case!(&mut owner,"nonconsecutive",Some(points[1]),Some(points[3]),None,"PQ_WITNESS_SEQUENCE");
    case!(&mut owner,"contradictory-previous",Some(Checkpoint{sequence:2,root:[9;64]}),Some(points[2]),None,"PQ_WITNESS_OBSERVATION_ROLLBACK");
    case!(&mut owner,"expired-current",None,None,Some(Instant::now()),"PQ_WITNESS_DEADLINE");
    case!(&mut owner,"deadline-before-owner",None,None,Some(inherited_before_owner),"PQ_WITNESS_DEADLINE");
    case!(&mut owner,"expired-advance",Some(points[1]),Some(points[2]),Some(Instant::now()),"PQ_WITNESS_DEADLINE");
    case!(&mut owner,"bounded-advance",Some(points[1]),Some(points[2]),Some(Instant::now()+Duration::from_millis(200)),"OK");
    {let mut writer=external.client("other-original-writer")?;writer.advance(points[2],points[3])?;}
    case!(&mut owner,"other-writer-observed",None,None,None,"OK");
    case!(&mut owner,"other-writer-exact-retry",Some(points[2]),Some(points[3]),None,"OK");
    case!(&mut owner,"long-inherited-capped",Some(points[3]),Some(points[4]),Some(Instant::now()+Duration::from_secs(5)),"OK");
    case!(&mut owner,"hot-current",None,None,None,"OK");
    drop(owner);external.finish_workers()?;
    external.reopen(points[4])?;
    let mut cold=client(library,&mut external,"request-cold")?;
    case!(&mut cold,"cold-current",None,None,None,"OK");
    drop(cold);external.finish_workers()?;
    let mut late_cas=client(library,&mut external,"late-cas")?;
    case!(&mut late_cas,"before-late-cas",None,None,None,"OK");
    external.late.store(true,Ordering::SeqCst);
    case!(&mut late_cas,"matching-late-cas",Some(points[4]),Some(points[5]),Some(Instant::now()+Duration::from_millis(200)),"OK");
    require(rows.last().unwrap()["finished_after_inherited"]==true,"late matching receipt did not cross actual deadline")?;
    case!(&mut late_cas,"after-late-cas-usable",None,None,None,"OK");
    drop(late_cas);external.finish_workers()?;
    let mut late_current=client(library,&mut external,"late-current")?;
    case!(&mut late_current,"before-late-current",None,None,None,"OK");
    external.late.store(true,Ordering::SeqCst);
    case!(&mut late_current,"late-current-rejected",None,None,Some(Instant::now()+Duration::from_millis(200)),"PQ_WITNESS_DEADLINE");
    require(rows.last().unwrap()["finished_after_inherited"]==true,"late Current did not cross actual deadline")?;
    case!(&mut late_current,"invalid-before-unavailable",Some(invalid),Some(points[6]),None,"PQ_WITNESS_CHECKPOINT");
    case!(&mut late_current,"contradiction-before-unavailable",Some(Checkpoint{sequence:6,root:[9;64]}),Some(points[6]),None,"PQ_WITNESS_OBSERVATION_ROLLBACK");
    case!(&mut late_current,"valid-advance-unavailable",Some(points[5]),Some(points[6]),None,"PQ_WITNESS_UNAVAILABLE");
    case!(&mut late_current,"current-unavailable",None,None,None,"PQ_WITNESS_UNAVAILABLE");
    drop(late_current);external.finish_workers()?;
    let transcript=external.transcript.lock().unwrap();
    require(rows.len()==26 && transcript.len()==16 && external.completed_service_exchanges==16,
            "complete fixed actual corpus/service census")?;
    require(transcript.iter().all(|v|v.get("error").is_none() && v["actual_unix_stream"]==true),
            "actual completed exchanges required")?;
    require(transcript.iter().filter(|v|v["delayed_complete_receipt"]==true).count()==2,
            "exact two actual delayed complete receipts")?;
    save_json(&path.join("actual-transcript.json"),&json!(*transcript))?;
    let report=json!({"schema":"trnm.witness-request-differential.v16","status":"PASS",
        "native":library.is_some(),"cases":rows,"actual_completed_unix_exchanges":16,
        "actual_delayed_complete_receipts":2,"original_max_exchange_ns":MAX_EXCHANGE.as_nanos(),
        "actual_crypto_entropy_clock_transport":true,"constructor_retired":false,
        "all_error_domains_qualified":false,"whole_chain_native":false});
    save_json(&path.join("report.json"),&report)?;Ok(report)
}
fn main()->AnyResult<()> {
    require(MAX_EXCHANGE==Duration::from_millis(250),"original fixed deadline changed")?;
    let output=PathBuf::from(env::var("TRNM_HIA_V16_OUTPUT")?);
    let image:Value=serde_json::from_str(&env::var("TRNM_HIA_V16_IMAGE")?)?;
    let library=Library::new(Path::new(image["path"].as_str().ok_or("missing image")?),image["sha256"].as_str().ok_or("missing hash")?)?;
    let report=scenario(&output,Some(&library))?;
    println!("{}",serde_json::to_string(&report)?);Ok(())
}
