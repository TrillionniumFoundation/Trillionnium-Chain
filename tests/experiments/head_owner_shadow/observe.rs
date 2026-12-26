// Local development-only caller. All transport, nonce ownership, accounting,
// store handling and request verification are the original Node library.
use rusqlite::{params, Connection, OpenFlags, OptionalExtension, Params, StatementStatus};
use serde_json::json;
use std::{
    fs::File, path::Path,
    io::{Read, Write},
    net::TcpListener,
    sync::{atomic::{AtomicBool, Ordering}, Arc},
    thread,
    time::{Duration, Instant},
};
use trnm_pon_node::{
    ingress::{call_authenticated, now, serve_authenticated, AuthenticatedClient,
              AuthenticatedServer, DevelopmentIdentity, Metrics, Request},
    Node, Settings,
};
use zeroize::Zeroizing;

const GAP_MS: u64 = 160;


fn fresh_fixture() -> DevelopmentIdentity {
    let mut seed = Zeroizing::new([0_u8; 32]);
    File::open("/dev/urandom").unwrap().read_exact(&mut *seed).unwrap();
    let text = Zeroizing::new(hex::encode(&*seed));
    DevelopmentIdentity::from_secret_hex(&text).unwrap()
}

struct Server {
    stop: Arc<AtomicBool>,
    worker: Option<thread::JoinHandle<Metrics>>,
}
impl Server {
    fn finish(&mut self) -> Metrics {
        self.stop.store(true, Ordering::Release);
        self.worker.take().unwrap().join().unwrap()
    }
}
impl Drop for Server {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Release);
        if let Some(worker) = self.worker.take() {
            let _ = worker.join();
        }
    }
}

const PREFIX: &str = "SELECT COUNT(*) FROM peer_request_audit WHERE session_id=? AND nonce<=? AND status IN (1,2)";
const PENDING: &str = "SELECT COUNT(*) FROM peer_request_audit WHERE session_id=? AND status=0";
const FUTURE: &str = "SELECT COUNT(*) FROM peer_request_audit WHERE session_id=? AND nonce>?";

struct Observer {
    source: Connection,
    local: Connection,
    sid: Option<Vec<u8>>,
    // Cold scan, actual count comparisons, and shadow operations have separate counters.
    cold: i64,
    prefix: i64,
    pending: i64,
    reads: i64,
    updates: i64,
    observations: i64,
}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
struct Phase { done: i64, pending:i64 }

fn count(db:&Connection, sql:&str, args:impl Params, meter:&mut i64) -> i64 {
    let mut stmt=db.prepare_cached(sql).unwrap();
    let answer=stmt.query_row(args,|r| r.get(0)).unwrap();
    let changes=stmt.reset_status(StatementStatus::VmStep);
    assert!(changes>0);
    *meter+=i64::from(changes);
    answer
}

fn apply(db:&Connection, sql:&str, args:impl Params, meter:&mut i64, single:bool) {
    let mut stmt=db.prepare_cached(sql).unwrap();
    let changed=stmt.execute(args).unwrap();
    if single { assert_eq!(changed,1); }
    *meter+=i64::from(stmt.reset_status(StatementStatus::VmStep));
}

impl Observer {
    fn new(path:&Path,done:i64) -> Self {
        let source=Connection::open_with_flags(path.join("native.sqlite"),
            OpenFlags::SQLITE_OPEN_READ_ONLY | OpenFlags::SQLITE_OPEN_NO_MUTEX).unwrap();
        source.execute_batch("PRAGMA trusted_schema=OFF; PRAGMA foreign_keys=ON; PRAGMA query_only=ON;").unwrap();
        assert_eq!(source.query_row("PRAGMA query_only",[],|r|r.get::<_,i64>(0)).unwrap(),1);
        assert_eq!(source.query_row("PRAGMA journal_mode",[],|r|r.get::<_,String>(0)).unwrap(),"wal");
        let local=Connection::open_in_memory().unwrap();
        local.execute_batch("PRAGMA temp_store=MEMORY").unwrap();
        let mut v=Self{source,local,sid:None,cold:0,prefix:0,pending:0,reads:0,updates:0,observations:0};
        v.source.execute_batch("BEGIN").unwrap();
        let st=v.phase();
        assert_eq!(st,Phase{done,pending:0});
        assert_eq!(v.source.query_row("SELECT COUNT(*) FROM peer_replay",[],|r|r.get::<_,i64>(0)).unwrap(),i64::from(done>0));
        let mut bodies=0;
        let mut rows=0;
        {
            let mut stmt=v.source.prepare("SELECT nonce,status,length(payload_digest),payload IS NULL,length(response_digest),response IS NOT NULL FROM peer_request_audit ORDER BY nonce").unwrap();
            {
                let mut rs=stmt.query([]).unwrap();
                while let Some(r)=rs.next().unwrap() {
                    rows+=1;
                    assert_eq!(r.get::<_,i64>(0).unwrap(),rows);
                    let retained=rows>done-16;
                    assert_eq!(r.get::<_,i64>(1).unwrap(),if retained {1}else{2});
                    assert_eq!(r.get::<_,i64>(2).unwrap(),32);
                    assert!(r.get::<_,bool>(3).unwrap());
                    assert_eq!(r.get::<_,i64>(4).unwrap(),32);
                    assert_eq!(r.get::<_,bool>(5).unwrap(),retained);
                    if retained {bodies+=1;}
                }
            }
            v.cold+=i64::from(stmt.reset_status(StatementStatus::VmStep));
        }
        assert_eq!(rows,done);
        assert_eq!(bodies,done.min(16));
        apply(&v.local,"CREATE TEMP TABLE shadow(k INTEGER PRIMARY KEY,done INTEGER,queued INTEGER)",[],&mut v.cold,false);
        apply(&v.local,"INSERT INTO temp.shadow VALUES(1,?,0)",[rows],&mut v.cold,true);
        v.check(st);
        v.source.execute_batch("COMMIT").unwrap();
        v
    }
    fn phase(&mut self) -> Phase {
        let row=self.source.query_row("SELECT session_id,highest_ack,pending_nonce FROM peer_replay",[],
             |r|Ok((r.get::<_,Vec<u8>>(0)?,r.get::<_,i64>(1)?,r.get::<_,Option<i64>>(2)?)))
             .optional().unwrap();
        match row {
            None => {assert!(self.sid.is_none()); Phase{done:0,pending:0}}
            Some((id,done,pending)) => {
                if let Some(sid)=self.sid.as_ref() {assert_eq!(&id,sid);} else {self.sid=Some(id);}
                if let Some(n)=pending {assert_eq!(n,done+1);}
                Phase{done,pending:i64::from(pending.is_some())}
            }
        }
    }
    fn check(&mut self,st:Phase) {
        let Some(id)=&self.sid else {
            assert_eq!(st,Phase{done:0,pending:0});
            assert_eq!(self.source.query_row("SELECT COUNT(*) FROM peer_request_audit",[],|r|r.get::<_,i64>(0)).unwrap(),0);
            return;
        };
        let completed=count(&self.source,PREFIX,params![id,st.done],&mut self.prefix);
        let pending=count(&self.source,PENDING,[id],&mut self.pending);
        assert_eq!(Phase{done:completed,pending},st);
        assert_eq!(self.source.query_row(FUTURE,params![id,st.done+st.pending],|r|r.get::<_,i64>(0)).unwrap(),0);
        let mut stmt=self.local.prepare_cached("SELECT done,queued FROM temp.shadow WHERE k=1").unwrap();
        let agg=stmt.query_row([],|r| Ok(Phase{done:r.get(0)?,pending:r.get(1)?})).unwrap();
        self.reads+=i64::from(stmt.reset_status(StatementStatus::VmStep));
        assert_eq!(agg,st);
        self.observations+=1;
    }
    fn step(&mut self,from:Phase,to:Phase) {
        apply(&self.local,"UPDATE temp.shadow SET done=?,queued=? WHERE k=1 AND done=? AND queued=?",
            params![to.done,to.pending,from.done,from.pending],&mut self.updates,true);
    }
    fn before(&mut self,n:i64) {
        self.source.execute_batch("BEGIN").unwrap();
        let st=self.phase();
        assert_eq!(st,Phase{done:n-1,pending:0});
        self.check(st);
        self.source.execute_batch("COMMIT").unwrap();
    }
    fn during(&mut self,n:i64) -> (bool,i64) {
        for i in 1..=80 {
            self.source.execute_batch("BEGIN").unwrap();
            let st=self.phase();
            if st== (Phase{done:n-1,pending:1}) {
                self.step(Phase{done:n-1,pending:0},st);
                self.check(st);
                self.source.execute_batch("COMMIT").unwrap();
                return (true,i);
            }
            self.source.execute_batch("COMMIT").unwrap();
            if st== (Phase{done:n,pending:0}) {return (false,i);}
            assert_eq!(st,Phase{done:n-1,pending:0});
            thread::sleep(Duration::from_millis(1));
        }
        (false,80)
    }
    fn after(&mut self,n:i64,seen:bool) {
        self.source.execute_batch("BEGIN").unwrap();
        let st=self.phase();
        assert_eq!(st,Phase{done:n,pending:0});
        // A terminal signed reply advances the observed frontier even if the poll missed the middle.
        self.step(Phase{done:n-1,pending:i64::from(seen)},Phase{done:n,pending:0});
        self.check(st);
        let body:i64=self.source.query_row(
            "SELECT COUNT(*) FROM peer_request_audit WHERE response IS NOT NULL",[],
            |r|r.get(0)).unwrap();
        assert_eq!(body,n.min(16));
        self.source.execute_batch("COMMIT").unwrap();
    }
}

fn owner(path:&Path,settings:&Settings,v1:bool) -> Node {
    if v1 {Node::open_with_authenticated_state(path,settings.clone(),1).unwrap()}
    else {Node::open(path,settings.clone(),1).unwrap()}
}

fn check_owner(node:&Node,done:i64) {
    let stats=node.stats().unwrap();
    assert_eq!(stats["height"],0);
    assert_eq!(stats["production_activation"],false);
    assert_eq!(stats["authenticated_sessions"],i64::from(done>0));
    assert_eq!(stats["authenticated_pending"],0);
    assert_eq!(stats["authenticated_audit_rows"],done);
}

fn run(v1:bool) {
    let name=if v1 {"authenticated_v1"}else{"legacy"};
    let dir=tempfile::tempdir().unwrap();
    let settings=Settings::development(Some(now().unwrap()-100)).unwrap();
    let server_key=fresh_fixture();
    let client_key=fresh_fixture();
    let client_public=client_key.public_key().to_owned();
    let client=AuthenticatedClient::new(client_key,server_key.public_key().to_owned(),1).unwrap();
    let mut nonce=1_u64;
    let mut done=0;
    let epoch=Instant::now();
    for limit in [16,64,256] {
        let opened=Instant::now();
        let node=owner(dir.path(),&settings,v1);
        check_owner(&node,done);
        let mut observer=Observer::new(dir.path(),done);
        let open_ns=opened.elapsed().as_nanos();
        let auth=AuthenticatedServer::new(server_key.clone(),[client_public.clone()],1).unwrap();
        let listener=TcpListener::bind("127.0.0.1:0").unwrap();
        let address=listener.local_addr().unwrap();
        assert!(address.ip().is_loopback());
        let stop=Arc::new(AtomicBool::new(false));
        let server_stop=stop.clone();
        let mut server=Server{stop,worker:Some(thread::spawn(move||{
            serve_authenticated(listener,node,Duration::from_secs(60),server_stop,auth).unwrap()
        }))};
        let start=Instant::now();
        for n in done+1..=limit {
            if n>1 {thread::sleep(Duration::from_millis(GAP_MS));}
            observer.before(n);
            let (seen,polls,response,t0,latency)=thread::scope(|scope|{
                let client_task=scope.spawn(||{
                    let started=Instant::now();
                    let r=call_authenticated(address,&Request::Head,&settings,&client,&mut nonce);
                    (r,(started-epoch).as_nanos(),started.elapsed().as_nanos())
                });
                let (seen,polls)=observer.during(n);
                let (response,t0,latency)=client_task.join().unwrap();
                (seen,polls,response,t0,latency)
            });
            if response.is_err() {
                let metrics=server.finish();
                eprintln!("{}",json!({"owner":name,"event":"stopped","seq":n,"metrics":metrics}));
                panic!("signed Head returned an error at request {n}");
            }
            let reply=response.unwrap();
            assert_eq!(reply["height"],0);
            assert_eq!(reply["production_activation"],false);
            assert_eq!(reply["authenticated_sessions"],1);
            assert_eq!(reply["authenticated_pending"],1);
            assert_eq!(reply["authenticated_audit_rows"],n);
            assert_eq!(nonce,n as u64+1);
            observer.after(n,seen);
            println!("{name},{limit},{n},{t0},{latency},{nonce},{},{},{},{},{polls},{},{},{},{},{}",
                reply["authenticated_pending"],reply["authenticated_audit_rows"],
                reply["height"],i64::from(seen),observer.observations,observer.prefix,
                observer.pending,observer.reads,observer.updates);
            std::io::stdout().flush().unwrap();
        }
        let elapsed=start.elapsed().as_nanos();
        let m=server.finish();
        let expected=(limit-done) as u64;
        assert_eq!(m.socket_connections,expected);
        assert_eq!(m.authenticated_requests,expected);
        assert_eq!(m.completed_requests,expected);
        assert_eq!((m.replayed_responses,m.rejected_requests,m.malformed_requests),(0,0,0));
        assert_eq!((m.busy_requests,m.pending_busy_requests,m.work_verifications),(0,0,0));
        eprintln!("{}",json!({"event":"joined","owner":name,"base":done,"limit":limit,"metrics":m,
            "open_check_ns":open_ns,"server_window_ns":elapsed,"cold_partial_steps":observer.cold,
            "comparisons":observer.observations,"prefix_steps":observer.prefix,
            "pending_steps":observer.pending,"shadow_read_steps":observer.reads,
            "shadow_update_steps":observer.updates}));
        drop(observer);
        done=limit;
    }
    let node=owner(dir.path(),&settings,v1);
    check_owner(&node,done);
    let reader=Observer::new(dir.path(),done);
    assert_eq!(reader.observations,1);
    eprintln!("{}",json!({"event":"reopened","owner":name,"sessions":1,"pending":0,"audit":done,
        "retained":16,"height":0,"production_activation":false,
        "sqlite":rusqlite::version(),"cold_partial_steps":reader.cold,
        "prefix_steps":reader.prefix,"pending_steps":reader.pending,
        "shadow_read_steps":reader.reads}));
}

fn main() {
    assert!(cfg!(target_os="linux"));
    assert_eq!(std::env::args_os().count(),1);
    println!("owner,limit,seq,start_ns,call_ns,nonce_after,signed_pending,signed_audit,height,sql_pending_seen,reads,comparisons,prefix_steps,pending_steps,shadow_read_steps,shadow_update_steps");
    run(false);
    run(true);
}
