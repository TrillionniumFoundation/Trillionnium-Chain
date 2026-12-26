//! Independent SQLite model. A run owns a new directory, no path arguments,
//! no network and no access to a node or any existing database.
mod upstream;
use rusqlite::{params, Connection, Params, Row, StatementStatus};
use std::{path::Path, time::Instant};
use upstream::*;

const CACHE: &str = "CREATE TEMP TABLE local_counts(
    id BLOB PRIMARY KEY, done INTEGER NOT NULL CHECK(done>=0),
    queued INTEGER NOT NULL CHECK(queued IN (0,1))) WITHOUT ROWID";
const GET: &str = "SELECT done,queued FROM temp.local_counts WHERE id=?";
const SET_PENDING: &str =
    "UPDATE temp.local_counts SET queued=1 WHERE id=? AND done=? AND queued=0";
const SET_DONE: &str =
    "UPDATE temp.local_counts SET done=done+1,queued=0 WHERE id=? AND done=? AND queued=1";
const RETIRE_ONE: &str =
    "UPDATE peer_request_audit SET response=NULL,status=2 WHERE session_id=? AND nonce=? AND status=1";
const ALL: &str = "SELECT nonce,payload_digest,payload,response_digest,response,status
    FROM peer_request_audit WHERE session_id=? ORDER BY nonce";
const COLD: usize = 0;
const TX: usize = 1;
const META: usize = 2;
const PREFIX: usize = 3;
const PEND: usize = 4;
const FUT: usize = 5;
const WRITES: usize = 6;
const RETIREMENT: usize = 7;
const TEMP: usize = 8;
const EPOCH: usize = 9;
const DUAL: usize = 10;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Mode { Original, Prefix, Pending, Point }
impl Mode {
    fn cached(self) -> bool { self != Self::Original }
}
#[derive(Clone, Copy, PartialEq, Eq)]
enum Action { Commit, Savepoint, Rollback }

#[derive(Default, Clone, Copy)]
struct Meter {
    steps: [i64; 11],
    statements: i64,
    prefix_calls: i64,
    comparisons: i64,
    rebuilt: i64,
    full_scans: i64,
    scanned: i64,
    rollbacks: i64,
    savepoints: i64,
    foreign_commits: i64,
    cold_pending: i64,
    verified_bodies: i64,
    wall_cold_ns: u128,
    invalidations: i64,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
struct State { done: i64, queued: i64 }
impl State {
    fn next(self) -> State {
        State { done: self.done + self.queued, queued: 1-self.queued }
    }
}

// Opaque fixture labels. They stand for SQL equality only.
fn label(kind: u8, s: u8, n: i64) -> [u8; 32] {
    let mut a = [0u8; 32];
    a[0] = kind;
    a[1] = s;
    a[2..10].copy_from_slice(&n.to_le_bytes());
    a
}
fn sid(s: u8) -> [u8; 32] { label(1,s,0) }

struct Db {
    db: Connection,
    mode: Mode,
    sessions: u8,
    m: Meter,
    epoch: Option<(i64,u64)>,
}

impl Db {
    fn exec(&mut self, group: usize, sql: &str, args: impl Params) -> usize {
        let mut stmt = self.db.prepare_cached(sql).unwrap();
        let changed = stmt.execute(args).unwrap();
        let steps = stmt.reset_status(StatementStatus::VmStep);
        assert!(steps > 0);
        self.m.steps[group] += i64::from(steps);
        self.m.statements += 1;
        changed
    }
    fn one<T>(&mut self, group: usize, sql: &str, args: impl Params,
              read: impl FnOnce(&Row<'_>) -> T) -> T {
        let mut stmt = self.db.prepare_cached(sql).unwrap();
        let output = {
            let mut result = stmt.query(args).unwrap();
            let output = read(result.next().unwrap().unwrap());
            assert!(result.next().unwrap().is_none());
            output
        };
        let steps = stmt.reset_status(StatementStatus::VmStep);
        assert!(steps > 0);
        self.m.steps[group] += i64::from(steps);
        self.m.statements += 1;
        output
    }
    fn int(&mut self, group:usize, sql:&str, args:impl Params) -> i64 {
        self.one(group,sql,args, |r| r.get(0).unwrap())
    }
    fn open(path: &Path, mode: Mode, sessions:u8, fresh: bool, m: Meter) -> Self {
        let start = Instant::now();
        assert_eq!(path.exists(), !fresh);
        let db = Connection::open(path).unwrap();
        db.set_prepared_statement_cache_capacity(48);
        let mut x = Self { db, mode, sessions, m, epoch:None };
        x.exec(COLD,"PRAGMA trusted_schema=OFF",[]);
        x.exec(COLD,"PRAGMA foreign_keys=ON",[]);
        x.exec(COLD,"PRAGMA temp_store=MEMORY",[]);
        let wal: String = x.one(COLD,"PRAGMA journal_mode=WAL",[],|r|r.get(0).unwrap());
        assert_eq!(wal,"wal");
        x.exec(COLD,"PRAGMA synchronous=FULL",[]);
        assert_eq!(x.int(COLD,"PRAGMA synchronous",[]),2);
        assert_eq!(x.int(COLD,"PRAGMA foreign_keys",[]),1);
        assert_eq!(x.int(COLD,"PRAGMA trusted_schema",[]),0);
        x.exec(COLD,"BEGIN IMMEDIATE",[]);
        if fresh {
            x.exec(COLD,DDL0,[]);
            x.exec(COLD,DDL1,[]);
            for s in 1..=sessions {
                assert_eq!(x.exec(COLD,
                    "INSERT INTO peer_replay VALUES(?,?,?,?,?,1,0,NULL,NULL,NULL)",
                    params![sid(s),label(2,s,0),label(3,s,0),label(4,s,0),label(5,s,0)]),1);
            }
        }
        assert_eq!(x.int(COLD,"SELECT COUNT(*) FROM main.sqlite_schema WHERE type='table'",[]),2);
        assert_eq!(x.int(COLD,"SELECT COUNT(*) FROM temp.sqlite_schema WHERE type='table'",[]),0);
        if mode.cached() {
            x.exec(COLD,CACHE,[]);
        }
        let dv = x.int(COLD, "PRAGMA main.data_version", []);
        x.rebuild();
        x.exec(COLD,"COMMIT",[]);
        x.epoch = Some((dv,x.db.total_changes()));
        x.m.wall_cold_ns += start.elapsed().as_nanos();
        x
    }
    fn reopen(self,path:&Path) -> Self {
        let (mode, sessions, m) = (self.mode, self.sessions,self.m);
        drop(self);
        Self::open(path,mode,sessions,false,m)
    }
    fn state(&mut self,s:u8,group:usize) -> State {
        self.one(group,STATE,[sid(s)],|r| {
            for (i,k) in [2,3,4,1,5].into_iter().enumerate() {
                assert_eq!(r.get::<_,Vec<u8>>(i).unwrap(),label(k,s,0));
            }
            assert_eq!(r.get::<_,i64>(5).unwrap(),1);
            let done: i64 = r.get(6).unwrap();
            let pending: Option<i64> = r.get(7).unwrap();
            let digest: Option<Vec<u8>> = r.get(8).unwrap();
            let size: Option<i64> = r.get(9).unwrap();
            if let Some(n) = pending {
                assert_eq!(n,done+1);
                assert_eq!(digest.unwrap(),label(6,s,n));
                assert_eq!(size,Some(32));
            } else {
                assert_eq!((digest,size),(None,None));
            }
            State {done, queued:i64::from(pending.is_some())}
        })
    }
    fn pending_frame(&mut self,s:u8,n:i64,group:usize) {
        self.one(group, FRAME, params![sid(s),n],|r| {
            assert_eq!(r.get::<_,Vec<u8>>(0).unwrap(),label(6,s,n));
            assert_eq!(r.get::<_,Vec<u8>>(1).unwrap(),label(7,s,n));
            assert_eq!(r.get::<_,i64>(2).unwrap(),0);
        });
    }
    fn scan(&mut self,s:u8,st:State) -> State {
        let mut stmt = self.db.prepare_cached(ALL).unwrap();
        let mut done = 0;
        let mut queued = 0;
        let mut bodies = 0;
        {
            let mut rows = stmt.query([sid(s)]).unwrap();
            while let Some(r) = rows.next().unwrap() {
                let n:i64 = r.get(0).unwrap();
                assert_eq!(n,done+queued+1);
                assert_eq!(r.get::<_,Vec<u8>>(1).unwrap(),label(6,s,n));
                let body: Option<Vec<u8>> = r.get(2).unwrap();
                let response_tag: Option<Vec<u8>> = r.get(3).unwrap();
                let response: Option<Vec<u8>> = r.get(4).unwrap();
                let status: i64 = r.get(5).unwrap();
                if n <= st.done {
                    done += 1;
                    assert!(body.is_none());
                    assert_eq!(response_tag.unwrap(),label(8,s,n));
                    if n > st.done - 16 {
                        assert_eq!(status,1);
                        assert_eq!(response.unwrap(),label(9,s,n));
                        bodies += 1;
                    } else {
                        assert_eq!(status,2);
                        assert!(response.is_none());
                    }
                } else {
                    queued += 1;
                    assert_eq!(status,0);
                    assert_eq!(body.unwrap(),label(7,s,n));
                    assert!(response_tag.is_none() && response.is_none());
                }
            }
        }
        assert_eq!(State {done,queued},st);
        assert_eq!(bodies,st.done.min(16));
        self.m.scanned += done+queued;
        self.m.cold_pending += queued;
        self.m.verified_bodies += bodies;
        self.m.statements += 1;
        self.m.steps[COLD] += i64::from(stmt.reset_status(StatementStatus::VmStep));
        State {done,queued}
    }
    // Every cold open and every invalidation recomputes from canonical audit rows.
    fn rebuild(&mut self) {
        self.m.full_scans += 1;
        if self.mode.cached() {
            self.exec(COLD,"DELETE FROM temp.local_counts",[]);
            self.m.rebuilt += 1;
        }
        assert_eq!(self.int(COLD,"SELECT COUNT(*) FROM peer_replay",[]),i64::from(self.sessions));
        let mut row_count = 0;
        for s in 1..=self.sessions {
            let st = self.state(s,COLD);
            assert_eq!(self.int(COLD, COMPLETED, params![sid(s),st.done]),st.done);
            assert_eq!(self.int(COLD, PENDING, [sid(s)]),st.queued);
            if st.queued == 1 { self.pending_frame(s,st.done+1,COLD); }
            assert_eq!(self.int(COLD, FUTURE, params![sid(s),st.done+st.queued]),0);
            let actual = self.scan(s,st);
            row_count += actual.done + actual.queued;
            if self.mode.cached() {
                assert_eq!(self.exec(COLD,"INSERT INTO temp.local_counts VALUES(?,?,?)",
                    params![sid(s),actual.done,actual.queued]),1);
            }
        }
        assert_eq!(self.int(COLD,"SELECT COUNT(*) FROM peer_request_audit",[]),row_count);
    }
    fn begin(&mut self) -> i64 {
        self.exec(TX,"BEGIN IMMEDIATE",[]);
        if !self.mode.cached() {return 0;}
        let dv = self.int(EPOCH,"PRAGMA main.data_version",[]);
        let epoch = (dv,self.db.total_changes());
        if self.epoch != Some(epoch) {
            self.m.invalidations += 1;
            if self.epoch.is_some_and(|(prior,_)| prior != dv) { self.m.foreign_commits += 1; }
            let start = Instant::now();
            self.rebuild();
            self.m.wall_cold_ns += start.elapsed().as_nanos();
        }
        dv
    }
    fn check(&mut self,s:u8,expected:State,dual:bool) {
        let st = self.state(s,META);
        assert_eq!(st,expected);
        let use_pending = matches!(self.mode,Mode::Pending|Mode::Point);
        let cache = if self.mode.cached() {
            let summary = self.one(TEMP,GET,[sid(s)], |r| State{
                done:r.get(0).unwrap(), queued:r.get(1).unwrap()
            });
            assert_eq!(summary,st);
            Some(summary)
        } else {None};
        if dual || cache.is_none() {
            let count = self.int(if dual { DUAL } else { PREFIX },
                                 COMPLETED,params![sid(s),st.done]);
            assert_eq!(count,st.done);
            if let Some(c)=cache { assert_eq!(count,c.done); }
            self.m.prefix_calls += 1;
        }
        if dual || (st.queued == 0 && !use_pending) {
            let count = self.int(if dual { DUAL } else { PEND },PENDING,[sid(s)]);
            assert_eq!(count,st.queued);
            if let Some(c)=cache { assert_eq!(count,c.queued); }
        }
        if st.queued==1 { self.pending_frame(s,st.done+1,PEND); }
        assert_eq!(self.int(FUT,FUTURE,params![sid(s),st.done+st.queued]),0);
        if dual {
            assert!(self.mode.cached());
            self.m.comparisons += 1;
        }
    }
    fn write(&mut self,s:u8,st:State) {
        let n = st.done + 1;
        let before = self.db.total_changes();
        let retire = st.queued == 1 && n > 16;
        if st.queued == 0 {
            assert_eq!(self.exec(WRITES,RESERVE,params![sid(s),label(2,s,0),label(3,s,0),
                label(4,s,0),label(5,s,0),1,st.done,n,label(6,s,n),32]),1);
            assert_eq!(self.exec(WRITES,APPEND,
                params![sid(s),n,label(6,s,n),label(7,s,n)]),1);
        } else {
            assert_eq!(self.exec(WRITES,FINISH,
                params![label(8,s,n),label(9,s,n),sid(s),n,label(6,s,n)]),1);
            assert_eq!(self.exec(WRITES,ADVANCE,params![n,sid(s)]),1);
            if retire {
                let sql = if self.mode==Mode::Point { RETIRE_ONE } else { RETIRE };
                assert_eq!(self.exec(RETIREMENT,sql,params![sid(s),n-16]),1);
            }
        }
        if self.mode.cached() {
            let sql = if st.queued==0 { SET_PENDING } else { SET_DONE };
            assert_eq!(self.exec(TEMP,sql,params![sid(s),st.done]),1);
        }
        let expected = 2 + u64::from(retire) + u64::from(self.mode.cached());
        assert_eq!(self.db.total_changes()-before,expected);
    }
    fn apply(&mut self,s:u8,st:State,action:Action,dual:bool) {
        let dv = self.begin();
        self.check(s,st,dual);
        if action==Action::Savepoint { self.exec(TX,"SAVEPOINT partial",[]); }
        self.write(s,st);
        if dual { self.check(s,st.next(),true); }
        match action {
            Action::Commit => {
                self.exec(TX,"COMMIT",[]);
                self.epoch = Some((dv,self.db.total_changes()));
            }
            Action::Savepoint => {
                self.exec(TX,"ROLLBACK TO partial",[]);
                self.exec(TX,"RELEASE partial",[]);
                self.check(s,st,true);
                self.exec(TX,"COMMIT",[]);
                self.epoch = None;
                self.m.savepoints += 1;
            }
            Action::Rollback => {
                self.exec(TX,"ROLLBACK",[]);
                // Verify TEMP rollback before requesting the next full recomputation.
                self.exec(TX,"BEGIN IMMEDIATE",[]);
                self.check(s,st,true);
                self.exec(TX,"COMMIT",[]);
                self.epoch = None;
                self.m.rollbacks += 1;
            }
        }
    }
    fn final_check(&mut self,n:i64,dual:bool) {
        let _ = self.begin();
        for s in 1..=self.sessions {
            self.check(s,State{done:n,queued:0},dual);
        }
        self.exec(TX,"COMMIT",[]);
    }
}

fn cpu_ns() -> u128 {
    use rustix::time::{clock_gettime_dynamic, ClockId, DynamicClockId};
    let t = clock_gettime_dynamic(DynamicClockId::Known(ClockId::ProcessCPUTime)).unwrap();
    u128::try_from(t.tv_sec).unwrap()*1_000_000_000+u128::try_from(t.tv_nsec).unwrap()
}

fn run(mode:Mode,n:i64,every:i64,repeat:i64,dual:bool) {
    let sessions=if dual {3} else {1};
    let temp=tempfile::tempdir().unwrap();
    let path=temp.path().join("synthetic.sqlite");
    let start=Instant::now();
    let start_cpu=cpu_ns();
    let mut db=Db::open(&path,mode,sessions,true,Meter::default());
    let mut opens=1;
    for i in 1..=n {
        for queued in [0,1] {
            let st=State {done:i-1,queued};
            for s in 1..=sessions {
                if dual && [1,16,17,32,33,64].contains(&i) {
                    db.apply(s,st,Action::Savepoint,true);
                }
                if dual && [2,15,18,31,34,63].contains(&i) {
                    db.apply(s,st,Action::Rollback,true);
                }
                if dual && [19,53].contains(&i) && s==2 {
                    // An orderly writer handoff. No overlap and no shared TEMP schema.
                    let mut other=Db::open(&path,Mode::Original,sessions,false,Meter::default());
                    other.apply(s,st,Action::Commit,false);
                    drop(other);
                    let dv=db.begin();
                    db.check(s,st.next(),true);
                    db.exec(TX,"COMMIT",[]);
                    db.epoch=Some((dv,db.db.total_changes()));
                } else {
                    db.apply(s,st,Action::Commit,dual);
                }
            }
            let mid = dual && ((queued==0 && [1,17,32,64].contains(&i)) ||
                                (queued==1 && [16,18,33].contains(&i)));
            let scheduled = !dual && queued==1 && every>0 && i%every==0 && i<n;
            if mid || scheduled {
                db=db.reopen(&path);
                opens+=1;
                if dual {
                    let dv=db.begin();
                    for s in 1..=sessions {db.check(s,st.next(),true);}
                    db.exec(TX,"COMMIT",[]);
                    db.epoch=Some((dv,db.db.total_changes()));
                }
            }
        }
    }
    db=db.reopen(&path);
    opens+=1;
    db.final_check(n,dual);
    let m=db.m;
    drop(db);
    let cpu=cpu_ns()-start_cpu;
    let wall=start.elapsed().as_nanos();
    let bytes=path.metadata().unwrap().len();
    let total:i64=m.steps.iter().sum();
    let steps=m.steps.map(|v|v.to_string()).join(",");
    if dual {
        assert_eq!((m.foreign_commits,m.rollbacks,m.savepoints),(4,36,36));
        assert!(m.cold_pending>0);
    } else {
        assert_eq!(m.comparisons,0);
        assert_eq!(m.prefix_calls,if mode.cached(){0}else{2*n+1});
        assert_eq!(m.full_scans,opens);
    }
    println!("{},{mode:?},{dual},{repeat},{sessions},{n},{every},{opens},{bytes},{wall},{cpu},{},{},{total},{steps},{},{},{},{},{},{},{},{},{},{},{}",
        rusqlite::version(),m.wall_cold_ns,m.statements,m.prefix_calls,m.comparisons,
        m.rebuilt,m.full_scans,m.scanned,m.rollbacks,m.savepoints,m.foreign_commits,
        m.cold_pending,m.verified_bodies,m.invalidations);
}

fn main() {
    assert_eq!(std::env::args_os().len(),1);
    println!("sqlite,mode,dual,repeat,sessions,n,reopen_every,opens,main_bytes,wall_ns,cpu_ns,cold_ns,statements,total_steps,cold,tx,meta,prefix,pending,future,mutations,retire,temp,epoch,dual_reference,prefix_calls,comparisons,rebuilds,full_scans,scanned_rows,rollbacks,savepoints,foreign_commits,cold_pending,cold_bodies,invalidations");
    let modes=[Mode::Original,Mode::Prefix,Mode::Pending,Mode::Point];
    for mode in &modes[1..] {run(*mode,64,0,0,true);}
    for (n,every) in [(4,0),(16,0),(64,0),(256,0),(1024,0),(256,32),(64,1)] {
        for repeat in 1..=4 {
            for offset in 0..4 {
                let idx = (offset+repeat-1)%4;
                run(modes[idx],n,every,repeat as i64,false);
            }
        }
    }
}
