// Included only into the exact ephemeral original Node test module.
use rusqlite::types::ValueRef as OwnerSqlValue;
use sha2::{Digest as OwnerDigest, Sha256 as OwnerSha256};
use std::sync::atomic::Ordering;

fn owner_hash<T:serde::Serialize>(value:&T) -> String {
    format!("{:x}",OwnerSha256::digest(serde_json::to_vec(value).unwrap()))
}

// Whole typed SQL rows, not just counts. Stable complete order includes
// all columns, including the ancestry table without ordinary rowids.
fn owner_publication_tables(db:&Connection) -> BTreeMap<&'static str,(usize,String)> {
    const TABLES:&[&str]= &[
        "active","ancestry_jump","blocks","deltas","events","kv","reorg",
        "reorg_lifecycle_v1","snapshots","steps",
    ];
    TABLES.iter().copied().map(|table| {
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
    staged: BTreeMap<&'static str,(usize,String)>,
    heads:usize,
    head_trace:Vec<(Option<String>,Option<String>,u32)>,
}
struct ArmedOwner {
    selected:Hash,
    observation:Option<OwnerWitness>,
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
    // union. The HIA runner observes it out of process; the original crate
    // keeps its compile-time forbid(unsafe_code) intact.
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
    let staged=owner_publication_tables(db);
    let witness=OwnerWitness {id,verified_before:before.clone(),verified_after:after.clone(),
                            expected_rows,staged,heads:keys.len(),head_trace};
    FULL_OWNER.with(|active| {
        assert!(active.borrow_mut().as_mut().unwrap().observation.replace(witness).is_none());
    });
}

#[test]
fn private_hia_full_owner_observes_commit_and_original_rollback() {
    let mut reports=Vec::new();
    for cancel in [true,false] {
        let dir=tempfile::tempdir().unwrap();
        let settings=Settings::development(Some(1)).unwrap();
        let mut node=Node::open(dir.path(),settings.clone(),2).unwrap();
        let packet=make(&node,settings.genesis(),1,0,vec![transfer(&node)]);
        let checked=WorkCheckedPacket::verify(packet.clone()).unwrap();
        let id=packet.id().unwrap();
        let sender=development_public(0).unwrap();
        let before=node.read_active().unwrap();
        let nonce=node.next_nonce(sender).unwrap();
        let table_before=owner_publication_tables(&node.db);
        FULL_OWNER.with(|active| {
            assert!(active.borrow_mut().replace(ArmedOwner {selected:id,observation:None}).is_none());
        });
        let reached=std::sync::atomic::AtomicBool::new(false);
        let result=node.admit_work_checked_with_progress(checked,1000,&|point| {
            if cancel && point==ExecutionProgress::BeforeDurableCommit {
                reached.store(true,Ordering::Release);
                Err("PUBLIC_REQUEST_CANCELLED".into())
            } else {Ok(())}
        });
        let observed=FULL_OWNER.with(|active|active.borrow_mut().take().unwrap().observation.unwrap());
        assert_eq!(observed.id,id);
        assert_eq!(&observed.verified_before,&before.2);
        assert_eq!(observed.staged["blocks"].0,table_before["blocks"].0+1);
        assert_eq!(observed.staged["deltas"].0,table_before["deltas"].0+observed.expected_rows.len());
        assert!(observed.staged["ancestry_jump"].0>table_before["ancestry_jump"].0);
        let online=owner_publication_tables(&node.db);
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
        let reopened=Node::open(dir.path(),settings,2).unwrap();
        let cold=owner_publication_tables(&reopened.db);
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
    println!("HIA_FULL_OWNER {}",serde_json::json!({"cases":reports}));
}
