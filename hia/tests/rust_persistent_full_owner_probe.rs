// Included only into the exact ephemeral original Node test module.
use rusqlite::types::ValueRef as OwnerSqlValue;
use sha2::{Digest as OwnerDigest, Sha256 as OwnerSha256};
use std::sync::atomic::Ordering;

fn owner_hash<T:serde::Serialize>(value:&T) -> String {
    format!("{:x}",OwnerSha256::digest(serde_json::to_vec(value).unwrap()))
}

// Whole typed SQL rows, not just counts. Stable complete order includes
// all columns, including the ancestry table without ordinary rowids.
fn owner_publication_tables(db:&Connection, authenticated:bool) -> BTreeMap<&'static str,(usize,String)> {
    const TABLES:&[&str]= &[
        "active","ancestry_jump","blocks","deltas","events","kv","reorg",
        "reorg_lifecycle_v1","snapshots","steps",
    ];
    TABLES.iter().copied().chain(authenticated.then_some([
        "archive_nodes","native_state_commitments",
    ]).into_iter().flatten()).map(|table| {
        let select = format!("SELECT * FROM {table}");
        let width = db.prepare(&select).unwrap().column_count();
        let order = (1..=width).map(|column|column.to_string()).collect::<Vec<_>>().join(",");
        let mut stmt = db.prepare(&format!("{select} ORDER BY {order}")).unwrap();
        let mut rows = stmt.query([]).unwrap();
        let mut digest = OwnerSha256::new();
        let mut count = 0;
        while let Some(row)=rows.next().unwrap() {
            count += 1;
            digest.update((width as u64).to_le_bytes());
            for column in 0..width {
                let value = row.get_ref(column).unwrap();
                let mut field = |tag:u8,bytes:&[u8]| {
                    digest.update([tag]);
                    digest.update((bytes.len() as u64).to_le_bytes());
                    digest.update(bytes);
                };
                match value {
                    OwnerSqlValue::Null => field(0,&[]),
                    OwnerSqlValue::Integer(n) => field(1,&n.to_le_bytes()),
                    OwnerSqlValue::Real(x) => field(2,&x.to_bits().to_le_bytes()),
                    OwnerSqlValue::Text(text) => field(3,text),
                    OwnerSqlValue::Blob(blob) => field(4,blob),
                }
            }
        }
        (table,(count,format!("{:x}",digest.finalize())))
    }).collect()
}

struct OwnerWitness {
    id:Hash,
    verified_before:State,
    verified_after:State,
    expected_rows:Vec<Delta>,
    staged_rows:Vec<Delta>,
    staged: BTreeMap<&'static str,(usize,String)>,
    heads:usize,
    head_trace:Vec<(Option<String>,Option<String>,u32)>,
}
struct ArmedOwner {
    selected:Hash,
    observation:Option<OwnerWitness>,
    authenticated:bool,
    exchange:Option<OwnerExchange>,
}
const OWNER_FRAME_LIMIT:usize=65536;
const OWNER_TIMEOUT:std::time::Duration=std::time::Duration::from_secs(3);

struct OwnerExchange {
    mode:String,
    pair:String,
    child:std::process::Child,
    io:Option<std::thread::JoinHandle<()>>,
    request:Option<std::sync::mpsc::SyncSender<Vec<u8>>>,
    receiver:std::sync::mpsc::Receiver<Vec<u8>>,
    outcome:Option<std::result::Result<usize,&'static str>>,
}

impl OwnerExchange {
    fn start(mode:&str)->Self {
        use std::io::{BufRead,BufReader,Read,Write};
        use std::process::{Command,Stdio};
        #[derive(serde::Deserialize)]
        #[serde(deny_unknown_fields)]
        struct Ready {pair:String,artifacts_and_sources:[(String,String);2],libraries:[String;2]}
        let mut child=Command::new(std::env::var_os("TRNM_TEST_OWNER_PYTHON").unwrap())
            .args(["-B","-m","hia.tests.persistent_full_owner_worker"])
            .arg(std::env::var_os("TRNM_TEST_OWNER_BACKEND").unwrap())
            .current_dir(std::env::var_os("TRNM_TEST_OWNER_ROOT").unwrap())
            .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::inherit()).spawn().unwrap();
        let mut input=child.stdin.take().unwrap();
        let mut output=BufReader::new(child.stdout.take().unwrap());
        let (request,requests)=std::sync::mpsc::sync_channel::<Vec<u8>>(1);
        let (send,receiver)=std::sync::mpsc::sync_channel(1);
        let io=std::thread::spawn(move || {
            let mut read_frame=|limit| {
                let mut data=Vec::new();
                output.by_ref().take(limit).read_until(b'\n',&mut data).ok()?;
                if data.len()==limit as usize || !data.ends_with(b"\n") {return None;}
                Some(data)
            };
            let Some(ready)=read_frame(4096) else {return;};
            if send.send(ready).is_err() {return;}
            let Ok(payload)=requests.recv() else {return;};
            if input.write_all(&payload).is_err() {return;}
            drop(input);
            if let Some(receipt)=read_frame((OWNER_FRAME_LIMIT+1) as u64) {let _=send.send(receipt);}
        });
        let mut result=Self {mode:mode.into(),pair:String::new(),child,io:Some(io),
                            request:Some(request),receiver,outcome:None};
        let raw=result.receiver.recv_timeout(std::time::Duration::from_secs(90)).unwrap();
        let ready:Ready=serde_json::from_slice(&raw).unwrap();
        let mut digest=OwnerSha256::new();
        let src=std::path::PathBuf::from(std::env::var_os("TRNM_TEST_OWNER_ROOT").unwrap());
        for ((source,(elf,source_hash)),library) in [
            "hia/src/node/persistent_state_merge_head.hepta","hia/src/node/native_delta_row.hepta"
        ].into_iter().zip(ready.artifacts_and_sources).zip(ready.libraries) {
            let source=std::fs::read(src.join(source)).unwrap();
            let source_digest=OwnerSha256::digest(source);
            assert_eq!(format!("{:x}",source_digest),source_hash);
            let artifact_digest=OwnerSha256::digest(std::fs::read(library).unwrap());
            assert_eq!(format!("{:x}",artifact_digest),elf);
            digest.update(artifact_digest);
            digest.update(source_digest);
        }
        result.pair=format!("{:x}",digest.finalize());
        assert_eq!(ready.pair,result.pair);
        result
    }

    fn finish(&mut self) {
        // Only this test helper process is controlled here, never the owner.
        if self.mode=="timeout" { let _=self.child.kill(); }
        let status=self.child.wait().unwrap();
        if self.mode!="timeout" {assert!(status.success());}
    }
}
impl Drop for OwnerExchange {
    fn drop(&mut self) {
        drop(self.request.take());
        let _=self.child.kill();
        let _=self.child.wait();
        if let Some(io)=self.io.take() { let _=io.join(); }
    }
}

fn owner_spans(mut frame:Vec<u8>,spans:&[Option<&[u8]>])->Vec<u8> {
    for part in spans {
        frame.extend(part.map_or(u16::MAX,|p|u16::try_from(p.len()).unwrap()).to_le_bytes());
    }
    for part in spans.iter().flatten() {frame.extend(*part);}
    frame
}

fn owner_live_receipt(exchange:&mut OwnerExchange,witness:&OwnerWitness)->std::result::Result<usize,&'static str> {
    type Frame=Vec<u8>;
    type Reply=(u32,Frame,Frame,Frame);
    #[derive(serde::Deserialize)]
    #[serde(deny_unknown_fields)]
    struct Receipt {pair:String,packet:Hash,mode:String,answers:Vec<Vec<Reply>>}
    let epoch=std::time::Instant::now()+OWNER_TIMEOUT;
    let remaining=|| epoch.checked_duration_since(std::time::Instant::now())
                             .filter(|d|!d.is_zero()).ok_or("timeout");
    if !(1..=32).contains(&witness.head_trace.len()) || !(1..=32).contains(&witness.expected_rows.len()) {
        return Err("extent");
    }
    if witness.staged_rows.iter().any(|(key,before,after)| key.len()>160 ||
        before.as_ref().is_some_and(|value|value.len()>4096) ||
        after.as_ref().is_some_and(|value|value.len()>4096)) {
        return Err("extent");
    }
    let heads:Vec<Frame>=witness.head_trace.iter().map(|(a,b,_)|
        owner_spans(b"SMH1".to_vec(),&[a.as_deref().map(str::as_bytes),b.as_deref().map(str::as_bytes)])
    ).collect();
    let rows:Vec<Frame>=witness.staged_rows.iter().enumerate().map(|(i,(key,before,after))| {
        let mut prefix=b"TDY1".to_vec();
        prefix.extend(u32::try_from(i).unwrap().to_le_bytes());
        owner_spans(prefix,&[i.checked_sub(1).map(|p|witness.staged_rows[p].0.as_bytes()),
            Some(key.as_bytes()),before.as_deref(),after.as_deref()])
    }).collect();
    let mut request=serde_json::to_vec(&serde_json::json!({
        "mode":exchange.mode,"pair":exchange.pair,"packet":witness.id,"heads":heads,"rows":rows,
    })).unwrap();
    request.push(b'\n');
    if request.len()>OWNER_FRAME_LIMIT {return Err("extent");}
    exchange.request.take().unwrap().try_send(request).map_err(|_|"missing")?;
    let raw=exchange.receiver.recv_timeout(remaining()?).map_err(|e|match e {
        std::sync::mpsc::RecvTimeoutError::Timeout=>"timeout",
        std::sync::mpsc::RecvTimeoutError::Disconnected=>"missing",
    })?;
    remaining()?;
    let receipt:Receipt=serde_json::from_slice(&raw).map_err(|_|"wrong")?;
    if receipt.pair!=exchange.pair || receipt.packet!=witness.id || receipt.mode!=exchange.mode ||
       receipt.answers.iter().map(Vec::len).collect::<Vec<_>>()!=[heads.len(),rows.len()] {
        return Err("wrong");
    }
    let expected_codes=witness.head_trace.iter().map(|(_,_,code)|*code)
                              .chain(std::iter::repeat_n(0,rows.len()));
    for ((code,input,pad,scratch),(expected,frame)) in receipt.answers.into_iter().flatten()
                  .zip(expected_codes.zip(heads.iter().chain(&rows))) {
        remaining()?;
        if code!=expected || input!=*frame || pad!=[0x9a;7] || scratch!=[0xce;11] {
            return Err("wrong");
        }
    }
    Ok(heads.len()+rows.len())
}


std::thread_local! {
    static FULL_OWNER:std::cell::RefCell<Option<ArmedOwner>>=const { std::cell::RefCell::new(None) };
}

// No authority, commit, state substitute or original iterator result returned.
pub(super) fn observe_private_hia_full_owner(db:&Connection,id:Hash,before:&State,after:&State) {
    let selected = FULL_OWNER.with(|active|active.borrow().as_ref().map(|wanted|wanted.selected));
    if selected!=Some(id) {return;}
    assert!(!db.is_autocommit());
    assert_eq!(db.query_row("PRAGMA journal_mode",[],|r|r.get::<_,String>(0)).unwrap(),"wal");

    // Membership oracle is independent from both the writer iterator and
    // its expected_deltas vector. These States were already executed by the
    // original owner, before it created any row for this new packet.
    let keys:std::collections::BTreeSet<_> = before.keys().chain(after.keys()).collect();
    let expected_rows:Vec<Delta> = keys.iter().filter_map(|&key| {
        let left = before.get(key);
        let right = after.get(key);
        if left==right {return None;}
        let encode = |x:Option<&serde_json::Value>| x.map(|v|serde_json::to_vec(v).unwrap());
        let a=encode(left);
        let b=encode(right);
        (a!=b).then(||(key.clone(),a,b))
    }).collect();
    assert!(!expected_rows.is_empty());

    // Form the complete typed head trace against the independently sorted
    // union. The HIA test worker can receive it synchronously, while
    // the original crate keeps its compile-time forbid(unsafe_code) intact.
    let mut left=before.keys().peekable();
    let mut right=after.keys().peekable();
    let mut head_trace=Vec::new();
    for &key in &keys {
        let a=left.peek().copied();
        let b=right.peek().copied();
        assert!(a.is_none_or(|x|x.len()<=160) && b.is_none_or(|x|x.len()<=160));
        let code=match (a==Some(key),b==Some(key)) {
            (true,false)=>1,
            (true,true)=>2,
            (false,true)=>3,
            _=>panic!("independent key union diverged from typed heads"),
        };
        head_trace.push((a.cloned(),b.cloned(),code));
        if code==1 || code==2 {assert_eq!(left.next(),Some(key));}
        if code==3 || code==2 {assert_eq!(right.next(),Some(key));}
    }
    assert!(left.next().is_none() && right.next().is_none());
    head_trace.push((None,None,0));

    let staged_rows=native_authenticated::deltas(db,id).unwrap();
    assert_eq!(staged_rows,expected_rows);
    let authenticated=FULL_OWNER.with(|active|active.borrow().as_ref().unwrap().authenticated);
    let staged=owner_publication_tables(db,authenticated);
    let witness=OwnerWitness {id,verified_before:before.clone(),verified_after:after.clone(),
                            expected_rows,staged_rows,staged,heads:keys.len(),head_trace};
    FULL_OWNER.with(|active| {
        let mut armed=active.borrow_mut();
        let armed=armed.as_mut().unwrap();
        if let Some(exchange)=armed.exchange.as_mut() {
            exchange.outcome=Some(owner_live_receipt(exchange,&witness));
        }
        assert!(armed.observation.replace(witness).is_none());
    });
}

#[test]
fn private_hia_full_owner_observes_commit_and_original_rollback() {
    let mut reports=Vec::new();
    let mut receipts=Vec::new();
    let authenticated=match std::env::var("TRNM_TEST_OWNER_STORAGE").ok().as_deref() {
        None=>false,
        Some("authenticated-v1")=>true,
        _=>panic!("unexpected fixture storage mode"),
    };
    let open=|path:&std::path::Path,settings| {
        if authenticated {Node::open_with_authenticated_state(path,settings,2)}
        else {Node::open(path,settings,2)}
    };
    let live_mode=std::env::var("TRNM_TEST_OWNER_MODE").ok();
    let modes=if let Some(mode)=live_mode.as_deref() { vec![mode] } else { vec!["cancel","ok"] };
    for mode in modes {
        let cancel=mode!="ok";
        let dir=tempfile::tempdir().unwrap();
        let settings=Settings::development(Some(1)).unwrap();
        let mut node=open(dir.path(),settings.clone()).unwrap();
        let packet=make(&node,settings.genesis(),1,0,vec![transfer(&node)]);
        let checked=WorkCheckedPacket::verify(packet.clone()).unwrap();
        let id=packet.id().unwrap();
        let sender=development_public(0).unwrap();
        let before=node.read_active().unwrap();
        let nonce=node.next_nonce(sender).unwrap();
        let table_before=owner_publication_tables(&node.db,authenticated);
        let exchange=live_mode.as_ref().map(|_|OwnerExchange::start(mode));
        FULL_OWNER.with(|active| {
            assert!(active.borrow_mut().replace(ArmedOwner {selected:id,observation:None,authenticated,exchange}).is_none());
        });
        let reached=std::sync::atomic::AtomicBool::new(false);
        let result=node.admit_work_checked_with_progress(checked,1000,&|point| {
            // AuthenticatedV1 also calls BeforeDurableCommit while building and
            // verifying its archive; don't cancel until the real staged observation.
            let reject=FULL_OWNER.with(|active| {
                let armed=active.borrow();
                let armed=armed.as_ref().unwrap();
                armed.observation.is_some() && armed.exchange.as_ref()
                    .map_or(cancel,|worker|matches!(worker.outcome,Some(Err(_))))
            });
            if reject && point==ExecutionProgress::BeforeDurableCommit {
                reached.store(true,Ordering::Release);
                Err("PUBLIC_REQUEST_CANCELLED".into())
            } else {Ok(())}
        });
        let armed=FULL_OWNER.with(|active|active.borrow_mut().take().unwrap());
        let observed=armed.observation.unwrap();
        if let Some(mut exchange)=armed.exchange {
            let outcome=exchange.outcome.expect("no live receipt at staged owner fence");
            if mode=="ok" {
                assert_eq!(outcome,Ok(observed.head_trace.len()+observed.expected_rows.len()));
            } else {
                assert_eq!(outcome,Err(mode));
            }
            exchange.finish();
            receipts.push((mode,outcome,exchange.pair.clone()));
        }
        assert_eq!(observed.id,id);
        assert_eq!(&observed.verified_before,&before.2);
        assert_eq!(observed.staged["blocks"].0,table_before["blocks"].0+1);
        assert_eq!(observed.staged["deltas"].0,table_before["deltas"].0+observed.expected_rows.len());
        assert!(observed.staged["ancestry_jump"].0>table_before["ancestry_jump"].0);
        assert_eq!(table_before.len(),if authenticated {12} else {10});
        if authenticated {
            assert!(observed.staged["archive_nodes"].0>table_before["archive_nodes"].0);
            assert_eq!(observed.staged["native_state_commitments"].0,
                       table_before["native_state_commitments"].0+1);
        }
        let online=owner_publication_tables(&node.db,authenticated);
        let status = if cancel {
            let error=result.unwrap_err();
            assert_eq!(error.to_string(),"PUBLIC_REQUEST_CANCELLED");
            assert!(reached.load(Ordering::Acquire));
            assert_eq!(online,table_before);
            assert!(node.record(id).is_err());
            assert_eq!(node.read_active().unwrap(),before);
            assert_eq!(node.next_nonce(sender).unwrap(),nonce);
            "rolled-back"
        } else {
            assert_eq!(result.unwrap(),id);
            assert_eq!(online,observed.staged);
            assert_eq!(node.state_at(id).unwrap(),observed.verified_after);
            "committed"
        };
        let active_online=node.read_active().unwrap();
        let nonce_online=node.next_nonce(sender).unwrap();
        drop(node);
        let reopened=open(dir.path(),settings).unwrap();
        let cold=owner_publication_tables(&reopened.db,authenticated);
        let active_cold=reopened.read_active().unwrap();
        let nonce_cold=reopened.next_nonce(sender).unwrap();
        let cold_rows=native_authenticated::deltas(&reopened.db,id).unwrap();
        let changed=cold.iter().filter(|(table,image)| Some(*image)!=online.get(*table))
                                   .map(|(table,_)|*table).collect::<Vec<_>>();
        if cancel {
            assert_eq!(cold,online);
            assert_eq!(active_cold,active_online);
            assert_eq!(nonce_cold,nonce_online);
            assert!(cold_rows.is_empty());
            assert!(reopened.record(id).is_err());
        } else {
            // Cold open runs the unchanged original recover() and activates
            // best committed work. Validate its effects rather than suppressing
            // the legitimate activation or treating it as precommit mutation.
            assert_eq!(changed,vec!["active","events","kv"]);
            assert_eq!(active_cold.0,id);
            assert_eq!(active_cold.1,active_online.1+1);
            assert_eq!(active_cold.2,observed.verified_after);
            assert_eq!(nonce_cold,nonce_online+1);
            assert_eq!(cold["events"].0,online["events"].0+1);
            let event_block:Vec<u8>=reopened.db.query_row(
                "SELECT block FROM events WHERE generation=? AND ordinal=0",
                [active_cold.1],|row|row.get(0)).unwrap();
            assert_eq!(event_block,id);
            assert_eq!(cold_rows,observed.expected_rows);
            assert_eq!(reopened.packet(id).unwrap().id().unwrap(),id);
            assert_eq!(reopened.state_at(id).unwrap(),observed.verified_after);
        }
        reports.push(serde_json::json!({
            "status":status,"packet":id,"before":table_before,"staged":observed.staged,
            "after_admission":online,"reopened":cold,"reopened_changed_tables":changed,
            "active_online_sha256":owner_hash(&active_online),"nonce_online":nonce_online,
            "active_cold_sha256":owner_hash(&active_cold),"nonce_cold":nonce_cold,
            "heads":observed.heads,"rows":observed.expected_rows.len(),
            "head_trace":observed.head_trace,"staged_rows":observed.expected_rows,"cold_rows":cold_rows,
            "expected_rows_sha256":owner_hash(&observed.expected_rows),
            "before_state_sha256":owner_hash(&observed.verified_before),
            "after_state_sha256":owner_hash(&observed.verified_after),
            "cold_rows_sha256":owner_hash(&cold_rows),
        }));
    }
    println!("HIA_FULL_OWNER {}",serde_json::json!({"cases":reports,"live_receipts":receipts}));
}
