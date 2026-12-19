// Held authored only; original SQLite and State owners never cross this ABI.
type SmhTrace = (usize, Vec<(String, u8)>);
thread_local! {
    static SMH_PERSIST: std::cell::RefCell<Option<SmhTrace>> =
        const { std::cell::RefCell::new(None) };
}

fn persistence_smh(left: Option<&str>, right: Option<&str>) -> Result<u8> {
    use std::io::Write;
    use std::process::{Command, Stdio};
    use std::cmp::Ordering;
    if left.is_some_and(|s| s.len() > 160) || right.is_some_and(|s| s.len() > 160) {
        return Ok(match (left,right) {
            (Some(a),Some(b)) => match a.cmp(b) {Ordering::Less=>1,Ordering::Equal=>2,Ordering::Greater=>3},
            (Some(_),None)=>1, (None,Some(_))=>3, (None,None)=>0,
        });
    }
    let mut frame = b"SMH1".to_vec();
    for s in [left,right] { frame.extend(s.map_or(u16::MAX, |s| s.len() as u16).to_le_bytes()); }
    for s in [left,right].into_iter().flatten() { frame.extend(s.as_bytes()); }
    SMH_PERSIST.with_borrow_mut(|t| t.as_mut().unwrap().0 += 1);
    fn protocol() -> Error { Error::from("PRIVATE_NATIVE_ADMISSION_SMH_PROTOCOL").local_integrity() }
    let get = |key| std::env::var_os(key).ok_or_else(protocol);
    let mut worker = Command::new(get("TRNM_TEST_NODE_ADMISSION_SMH_PYTHON")?)
        .args(["-I","-S","-B"])
        .arg(get("TRNM_TEST_NODE_ADMISSION_SMH_WORKER")?)
        .arg(get("TRNM_TEST_NODE_ADMISSION_SMH_IMAGE")?)
        .arg(get("TRNM_TEST_NODE_ADMISSION_SMH_SHA")?)
        .env_clear().stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
        .spawn().map_err(|_| protocol())?;
    let sent = worker.stdin.take().ok_or_else(protocol)?.write_all(&frame);
    let reply = worker.wait_with_output().map_err(|_| protocol())?;
    if sent.is_err() || !reply.status.success() || !reply.stderr.is_empty() {
        return Err(protocol());
    }
    match reply.stdout.as_slice() {
        [1] if left.is_some() => Ok(1),
        [2] if left.is_some() && right.is_some() => Ok(2),
        [3] if right.is_some() => Ok(3),
        _ => Err(protocol()),
    }
}

pub(super) fn persistence_entries<'a>(
    auth: bool, before: &'a State, after: &'a State,
    progress: impl Fn(ExecutionProgress) -> Result<()> + 'a,
) -> Box<dyn Iterator<Item = Result<state_merge::Entry<'a>>> + 'a> {
    if !auth || !SMH_PERSIST.with_borrow(|t| t.is_some()) {
        return Box::new(state_merge::entries(before, after).enumerate().map(move |(index, entry)| {
            progress(ExecutionProgress::PersistenceDelta { index })?;
            Ok(entry)
        }));
    }
    let mut left = before.iter().peekable();
    let mut right = after.iter().peekable();
    let mut index = 0;
    Box::new(std::iter::from_fn(move || {
        let l = left.peek().map(|(key, _)| key.as_str());
        let r = right.peek().map(|(key, _)| key.as_str());
        if l.is_none() && r.is_none() { return None; }
        if let Err(error) = progress(ExecutionProgress::PersistenceDelta { index }) {
            return Some(Err(error));
        }
        index += 1;
        let bounded = l.is_none_or(|s| s.len() <= 160) && r.is_none_or(|s| s.len() <= 160);
        let order = match persistence_smh(l,r) {
            Ok(order) => order,
            Err(error) => return Some(Err(error)),
        };
        let entry = match order {
            1 => left.next().map(|(key,value)| state_merge::Entry { key,before:Some(value),after:None }),
            2 => left.next().zip(right.next()).map(|((key,before),(_,after))| {
                state_merge::Entry { key,before:Some(before),after:Some(after) }
            }),
            3 => right.next().map(|(key,value)| state_merge::Entry { key,before:None,after:Some(value) }),
            _ => None,
        };
        if bounded {
            if let Some(entry) = &entry {
                SMH_PERSIST.with_borrow_mut(|t| t.as_mut().unwrap().1.push((entry.key.clone(),order)));
            }
        }
        Some(entry.ok_or_else(|| Error::from("PRIVATE_NATIVE_ADMISSION_SMH_PROTOCOL").local_integrity()))
    }))
}

fn with_persistence_smh<T>(armed: bool, f: impl FnOnce() -> T) -> (T, Option<SmhTrace>) {
    SMH_PERSIST.with_borrow_mut(|t| {
        assert!(t.is_none());
        *t = armed.then(|| (0,Vec::new()));
    });
    let result = f();
    (result, SMH_PERSIST.with_borrow_mut(|t| t.take()))
}

#[test]
fn private_native_auth_persistence_merge_heads_drive_original_sql() {
    let armed = std::env::var_os("TRNM_TEST_NODE_ADMISSION_SMH_IMAGE").is_some();
    let wrong = std::env::var_os("TRNM_TEST_NODE_ADMISSION_SMH_BAD_PIN").is_some();
    // Bookkeeping fallback only: this fabricated long key never reaches State/SQL.
    let broad = "z".repeat(161);
    let (fallback, fallback_trace) = with_persistence_smh(armed, || {
        persistence_smh(Some(&broad), Some("a"))
    });
    assert_eq!(fallback.unwrap(), 3);
    if let Some(trace) = fallback_trace { assert_eq!(trace, (0, Vec::new())); }
    let settings = Settings::development(Some(1)).unwrap();
    let open = |p: &Path| Node::open_with_authenticated_state_and_fault(p,settings.clone(),1,None);
    let old_dir = tempfile::tempdir().unwrap();
    let held_dir = tempfile::tempdir().unwrap();
    let mut old = open(old_dir.path()).unwrap();
    let mut held = open(held_dir.path()).unwrap();
    let initial = old.read_active().unwrap();
    let tables = |node: &Node| owner_publication_tables(&node.db,true);
    let saved = tables(&old);
    assert_eq!(tables(&held),saved);
    let packet = make(&old,initial.0,1,0,vec![transfer(&old)]);
    let id = packet.id().unwrap();
    let cancel_first = |node: &mut Node| {
        node.admit_work_checked_with_progress(
            WorkCheckedPacket::verify(packet.clone()).unwrap(),100_000,&|point| {
                if point == (ExecutionProgress::PersistenceDelta { index: 0 }) {
                    Err("PUBLIC_REQUEST_CANCELLED".into())
                } else { Ok(()) }
            }).unwrap_err()
    };
    let old_cancel = cancel_first(&mut old);
    let (held_cancel, trace) = with_persistence_smh(armed, || cancel_first(&mut held));
    assert_eq!(old_cancel.to_string(),"PUBLIC_REQUEST_CANCELLED");
    assert_eq!(held_cancel.to_string(),old_cancel.to_string());
    if let Some(trace) = trace { assert_eq!(trace,(0,Vec::new())); }
    assert_eq!(tables(&old),saved);
    assert_eq!(tables(&held),saved);
    if wrong {
        let (result,trace) = with_persistence_smh(armed,|| held.admit(&packet,100_000));
        assert_eq!(result.unwrap_err().to_string(),"PRIVATE_NATIVE_ADMISSION_SMH_PROTOCOL");
        assert_eq!(trace,Some((1,Vec::new())));
        assert_eq!(tables(&held),saved);
        assert!(held.record(id).is_err());
        drop(held);
        let restored = open(held_dir.path()).unwrap();
        assert_eq!(tables(&restored),saved);
        assert_eq!(restored.read_active().unwrap(),initial);
        println!("HIA_AUTH_SMH_CASE cancellation-before-pin-and-pin-rollback");
        return;
    }
    let cut_at = std::sync::Mutex::new(None);
    if armed {
        let (error, trace) = with_persistence_smh(true, || {
            scoped_admission_encode(true, || {
                held.admit_work_checked_with_progress(
                    WorkCheckedPacket::verify(packet.clone()).unwrap(), 100_000, &|point| {
                        if let ExecutionProgress::PersistenceDelta { index } = point {
                            if NATIVE_DELTA_ENCODE.with_borrow(|t| t.as_ref().is_some_and(|v| !v.is_empty())) {
                                *cut_at.lock().unwrap() = Some(index);
                                return Err("PUBLIC_REQUEST_CANCELLED".into());
                            }
                        }
                        Ok(())
                    })
            })
        });
        assert_eq!(error.0.unwrap_err().to_string(),"PUBLIC_REQUEST_CANCELLED");
        assert!(!error.1.unwrap().is_empty());
        let n = (*cut_at.lock().unwrap()).unwrap();
        assert!(n > 0);
        assert_eq!(trace.unwrap().0,n);
        assert_eq!(tables(&held),saved);
        let error = old.admit_work_checked_with_progress(
            WorkCheckedPacket::verify(packet.clone()).unwrap(), 100_000, &|point| {
                if point == (ExecutionProgress::PersistenceDelta { index: n }) {
                    Err("PUBLIC_REQUEST_CANCELLED".into())
                } else { Ok(()) }
            }).unwrap_err();
        assert_eq!(error.to_string(),"PUBLIC_REQUEST_CANCELLED");
        assert_eq!(tables(&old),saved);
    }
    assert_eq!(old.admit(&packet,100_000).unwrap(),id);
    let expected = old.state_at(id).unwrap();
    let archived = tables(&old);
    let ordered = state_merge::entries(&initial.2,&expected).map(|e| {
        (e.key.clone(), match (e.before,e.after) {(Some(_),None)=>1,(Some(_),Some(_))=>2,(None,Some(_))=>3,_=>unreachable!()})
    }).collect::<Vec<_>>();
    let ((((result, archive), snapshot), delta), cursor) = with_persistence_smh(armed, || {
        scoped_admission_encode(armed, || scoped_snapshot_encode(armed, || {
            scoped_auth_archive(armed, || held.admit(&packet,100_000))
        }))
    });
    assert_eq!(result.unwrap(),id);
    if let Some(cursor)=cursor {
        assert_eq!(cursor,(ordered.len(),ordered));
        assert!(!archive.unwrap().is_empty());
        assert_eq!(snapshot.unwrap().len(),1);
        assert!(!delta.unwrap().is_empty());
    }
    assert_eq!(tables(&held),archived);
    assert_eq!(held.state_at(id).unwrap(),expected);
    assert_eq!(held.read_active().unwrap(),initial);
    drop(old);
    drop(held);
    let old = open(old_dir.path()).unwrap();
    let held = open(held_dir.path()).unwrap();
    assert_eq!(tables(&old),tables(&held));
    assert_eq!(old.read_active().unwrap(),held.read_active().unwrap());
    assert_eq!(held.state_at(id).unwrap(),expected);
    println!("HIA_AUTH_SMH_CASE actual-ordered-row-composition-staged-cancel-cold");
}
