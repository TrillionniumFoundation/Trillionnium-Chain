//! Safe original in-crate oracle; original request implementation is unchanged.
use serde_json::{json,Value};
use std::{env,fs,io::{self,Write},os::unix::{fs::PermissionsExt,net::UnixStream},
    path::{Path,PathBuf},sync::{Arc,Mutex,mpsc,atomic::{AtomicBool,Ordering}},
    thread::{self,JoinHandle},time::{Duration,Instant}};
use trnm_crypto_primitives::pq_auth::PqNativeSigningKey;
use crate::pq_rollback_witness::{Checkpoint,DurableWitness,WitnessBinding,WitnessClient,WitnessTransport,ConnectedWitnessTransport,MAX_EXCHANGE};
use trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki;
use zeroize::Zeroizing;
type AnyResult<T>=Result<T,Box<dyn std::error::Error>>;
fn checkpoint_value(point:Option<Checkpoint>)->Value {
    match point {Some(p)=>json!(hex::encode(point_wire(p))),None=>Value::Null}
}
fn require(ok: bool, message: &str) -> AnyResult<()> {
    if ok { Ok(()) } else { Err(io::Error::other(message).into()) }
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
    fn exchange(&mut self,request:&[u8],until:Instant)->crate::Result<Vec<u8>> {
        self.start.send(until).map_err(|_|crate::Error::from("V16_SERVICE_THREAD_CLOSED"))?;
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


struct Client {owner:WitnessClient}
impl Client {
    fn call(&mut self,previous:Option<Checkpoint>,next:Option<Checkpoint>,until:Option<Instant>,directory:&Path)->AnyResult<Value> {
        let owner=&mut self.owner;

                fs::create_dir(directory)?;
                let before=owner.last_verified;let before_unavailable=owner.unavailable;
                let began=Instant::now();
                let result=match(previous,next) {
                    (None,None)=>owner.current_until(until).map(|_|()),
                    (Some(a),Some(b))=>owner.advance_until(a,b,until),
                    _=>return Err(io::Error::other("incomplete original operation").into()),
                };
                let finished=Instant::now();
                let status=match result {Ok(())=>"OK".to_string(),Err(e)=>e.to_string()};
                Ok(json!({"result":status,"unavailable":owner.unavailable,
                    "before_unavailable":before_unavailable,"before_last_verified":checkpoint_value(before),
                    "last_verified":checkpoint_value(owner.last_verified),"native":false,
                    "elapsed_ns":finished.duration_since(began).as_nanos(),
                    "finished_after_inherited":until.is_some_and(|v|finished>=v)}))
    }
}
fn client(external:&mut External,label:&str)->AnyResult<Client> {Ok(Client {owner:external.client(label)?})}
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
fn observe(client:&mut Client,external:&External,label:&str,directory:&Path,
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
fn scenario(path:&Path)->AnyResult<Value> {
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
    let mut owner=client(&mut external,"request-hot")?;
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
    let mut cold=client(&mut external,"request-cold")?;
    case!(&mut cold,"cold-current",None,None,None,"OK");
    drop(cold);external.finish_workers()?;
    let mut late_cas=client(&mut external,"late-cas")?;
    case!(&mut late_cas,"before-late-cas",None,None,None,"OK");
    external.late.store(true,Ordering::SeqCst);
    case!(&mut late_cas,"matching-late-cas",Some(points[4]),Some(points[5]),Some(Instant::now()+Duration::from_millis(200)),"OK");
    require(rows.last().unwrap()["finished_after_inherited"]==true,"late matching receipt did not cross actual deadline")?;
    case!(&mut late_cas,"after-late-cas-usable",None,None,None,"OK");
    drop(late_cas);external.finish_workers()?;
    let mut late_current=client(&mut external,"late-current")?;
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
        "native":false,"cases":rows,"actual_completed_unix_exchanges":16,
        "actual_delayed_complete_receipts":2,"original_max_exchange_ns":MAX_EXCHANGE.as_nanos(),
        "actual_crypto_entropy_clock_transport":true,"constructor_retired":false,
        "all_error_domains_qualified":false,"whole_chain_native":false});
    save_json(&path.join("report.json"),&report)?;Ok(report)
}
#[test]
fn original_request_v16_oracle() {
    fn run()->AnyResult<()> {
        require(MAX_EXCHANGE==Duration::from_millis(250),"original fixed deadline changed")?;
        let output=PathBuf::from(env::var("TRNM_HIA_V16_OUTPUT")?);
        let report=scenario(&output)?;println!("{}",serde_json::to_string(&report)?);Ok(())
    }
    run().unwrap();
}
