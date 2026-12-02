// Integration fixture: all four existing native boundaries in one original Node.
type HeldMarkerId = (u64, u64, u64);
thread_local! {
    static COMPOSE_MARKER: std::cell::RefCell<Option<Vec<(bool,HeldMarkerId)>>> =
        const { std::cell::RefCell::new(None) };
}

fn composed_marker_inode(writer: bool, metadata: std::fs::Metadata) {
    COMPOSE_MARKER.with(|scope| {
        if let Some(events) = scope.borrow_mut().as_mut() {
            events.push((writer,(metadata.dev(),metadata.ino(),metadata.nlink())));
        }
    });
}

#[test]
fn private_composed_native_marker_lifecycle_preserves_original_context_and_commit() {
    let matching = Settings::development(Some(1)).unwrap();
    let different = Settings::development(Some(2)).unwrap();
    assert_ne!(matching.genesis(),different.genesis());
    for authenticated in [false,true] {
        let open = |root: &std::path::Path, settings: &Settings, hook: Option<&mut Hook<'_>>| {
            if authenticated {
                Node::open_with_authenticated_state_and_fault(root,settings.clone(),1,hook)
            } else {
                Node::open_with_fault(root,settings.clone(),1,hook)
            }
        };
        let transact = |root: &std::path::Path, stock: bool| {
            let marker=root.join("initializing.json");
            let db=root.join("native.sqlite");
            let marker_identity=|| {
                let m=std::fs::symlink_metadata(&marker).unwrap();
                assert!(m.is_file());
                (m.dev(),m.ino(),m.nlink())
            };
            let mut cut = |name: &str| {
                if name=="init-intent" {
                    assert!(marker.exists() && !db.exists());
                    if stock { println!("HIA_COMPOSE_INTENT"); }
                    Err(Error::from("TEST_COMPOSED_INTENT"))
                } else { Ok(()) }
            };
            assert_eq!(open(root,&matching,Some(&mut cut)).err().unwrap().to_string(),"TEST_COMPOSED_INTENT");
            let body=std::fs::read(&marker).unwrap();
            let inode=marker_identity();
            assert_eq!((body.len(),inode.2),(234,1));

            let refused=open(root,&different,None).err().expect("different original context must fail");
            assert_eq!(refused.to_string(),"INITIALIZATION_CONTEXT");
            assert!(!db.exists());
            assert_eq!(marker_identity(),inode);
            assert_eq!(std::fs::read(&marker).unwrap(),body);
            if stock { println!("HIA_COMPOSE_REFUSED_BEFORE_SQLITE"); }

            let mut commit=false;
            let mut check_commit=|name: &str| {
                if name=="init-committed" {
                    assert!(!commit && marker.exists());
                    commit=true;
                    assert_eq!(marker_identity(),inode);
                    if stock { println!("HIA_COMPOSE_COMMITTED_MARKER_STILL_PRESENT"); }
                }
                Ok(())
            };
            let recovered=open(root,&matching,Some(&mut check_commit)).unwrap();
            assert!(commit && !marker.exists() && db.is_file());
            let active=recovered.read_active().unwrap();
            assert_eq!(active,(matching.genesis(),0,matching.initial.clone()));
            drop(recovered);
            if stock { println!("HIA_COMPOSE_RECOVERED"); }
            let initialized=open(root,&matching,None).unwrap();
            assert_eq!(initialized.read_active().unwrap(),active);
            assert!(!marker.exists());
            if stock { println!("HIA_COMPOSE_REOPENED"); }
            (body,inode,active)
        };
        let baseline=tempfile::tempdir().unwrap();
        let original=transact(baseline.path(),false);
        let native=tempfile::tempdir().unwrap();
        let directory=std::fs::canonicalize(native.path()).unwrap();
        let meta=std::fs::metadata(&directory).unwrap();
        assert!(!ENCODE_INIT_MARKER.with(|a|a.replace(true)));
        assert!(!WRITE_INIT_MARKER.with(|a|a.replace(true)));
        assert!(!OBSERVE_INIT_PREFIX.with(|a|a.replace(true)));
        assert!(SYNC_INIT_DIR.with(|s|s.replace(Some((directory.clone(),meta.dev(),meta.ino(),0)))).is_none());
        assert!(COMPOSE_MARKER.with(|s|s.replace(Some(Vec::new()))).is_none());
        let result=transact(&directory,true);
        assert!(ENCODE_INIT_MARKER.with(|a|a.replace(false)));
        assert!(WRITE_INIT_MARKER.with(|a|a.replace(false)));
        assert!(OBSERVE_INIT_PREFIX.with(|a|a.replace(false)));
        let dirsync=SYNC_INIT_DIR.with(|s|s.take().unwrap());
        let markers=COMPOSE_MARKER.with(|s|s.take().unwrap());
        assert_eq!(dirsync.3,2);
        assert_eq!(markers,vec![(true,result.1),(false,result.1),(false,result.1)]);
        assert_eq!((result.0,result.2),(original.0,original.2));
        println!("HIA_COMPOSE_PROFILE {}",if authenticated {"authenticated"} else {"legacy"});
    }
}

#[test]
fn private_composed_native_marker_recovers_after_original_committed_return() {
    let matching = Settings::development(Some(1)).unwrap();
    let different = Settings::development(Some(2)).unwrap();
    assert_ne!(matching.genesis(),different.genesis());
    for authenticated in [false,true] {
        let open = |root: &std::path::Path, settings: &Settings, hook: Option<&mut Hook<'_>>| {
            if authenticated {
                Node::open_with_authenticated_state_and_fault(root,settings.clone(),1,hook)
            } else {
                Node::open_with_fault(root,settings.clone(),1,hook)
            }
        };
        let run = |root: &std::path::Path, stock: bool| {
            let marker=root.join("initializing.json");
            let db=root.join("native.sqlite");
            let stamp=|path: &std::path::Path| {
                let m=std::fs::symlink_metadata(path).unwrap();
                assert!(m.is_file());
                (m.dev(),m.ino(),m.nlink())
            };
            let mut commit_cut=false;
            let mut cut=|name: &str| {
                if name=="init-committed" {
                    assert!(!commit_cut && marker.is_file() && db.is_file());
                    commit_cut=true;
                    if stock { println!("HIA_COMPOSE_LATE_RETURN"); }
                    Err(Error::from("TEST_COMPOSED_POSTCOMMIT"))
                } else { Ok(()) }
            };
            let result=open(root,&matching,Some(&mut cut)).err().expect("original must return an error after commit");
            assert!(commit_cut);
            assert_eq!(result.to_string(),"TEST_COMPOSED_POSTCOMMIT");
            let marker_id=stamp(&marker);
            let db_id=stamp(&db);
            let body=std::fs::read(&marker).unwrap();
            assert_eq!((body.len(),marker_id.2,db_id.2),(234,1,1));

            let persisted=|| {
                let conn=rusqlite::Connection::open_with_flags(&db,rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY).unwrap();
                conn.query_row("SELECT active.tip,blocks.height FROM active JOIN blocks ON blocks.id=active.tip WHERE active.singleton=1",[],|r|
                    Ok((r.get::<_,Vec<u8>>(0)?,r.get::<_,i64>(1)?))).unwrap()
            };
            assert_eq!(persisted(),(matching.genesis().to_vec(),0));
            if stock { println!("HIA_COMPOSE_LATE_SQLITE_COMMITTED"); }

            let refused=open(root,&different,None).err().expect("wrong context must not clean a committed marker");
            assert_eq!(refused.to_string(),"INITIALIZATION_CONTEXT");
            assert_eq!(stamp(&marker),marker_id);
            assert_eq!(stamp(&db),db_id);
            assert_eq!(std::fs::read(&marker).unwrap(),body);
            assert_eq!(persisted(),(matching.genesis().to_vec(),0));
            if stock { println!("HIA_COMPOSE_LATE_WRONG_CONTEXT"); }

            let mut unexpected=|name: &str| {
                assert_ne!(name,"init-committed","recovery must not reinitialize committed data");
                Ok(())
            };
            let cold=open(root,&matching,Some(&mut unexpected)).unwrap();
            assert!(!marker.exists());
            assert_eq!(stamp(&db),db_id);
            let active=cold.read_active().unwrap();
            assert_eq!(active,(matching.genesis(),0,matching.initial.clone()));
            drop(cold);
            if stock { println!("HIA_COMPOSE_LATE_RECOVERED"); }
            assert_eq!(open(root,&matching,None).unwrap().read_active().unwrap(),active);
            if stock { println!("HIA_COMPOSE_LATE_REOPENED"); }
            (body,marker_id,active)
        };
        let baseline=tempfile::tempdir().unwrap();
        let original=run(baseline.path(),false);
        let native=tempfile::tempdir().unwrap();
        let root=std::fs::canonicalize(native.path()).unwrap();
        let identity=std::fs::metadata(&root).unwrap();
        assert!(!ENCODE_INIT_MARKER.with(|a|a.replace(true)));
        assert!(!WRITE_INIT_MARKER.with(|a|a.replace(true)));
        assert!(!OBSERVE_INIT_PREFIX.with(|a|a.replace(true)));
        assert!(SYNC_INIT_DIR.with(|s|s.replace(Some((root.clone(),identity.dev(),identity.ino(),0)))).is_none());
        assert!(COMPOSE_MARKER.with(|s|s.replace(Some(Vec::new()))).is_none());
        let observed=run(&root,true);
        assert!(ENCODE_INIT_MARKER.with(|a|a.replace(false)));
        assert!(WRITE_INIT_MARKER.with(|a|a.replace(false)));
        assert!(OBSERVE_INIT_PREFIX.with(|a|a.replace(false)));
        assert_eq!(SYNC_INIT_DIR.with(|s|s.take().unwrap()).3,2);
        assert_eq!(COMPOSE_MARKER.with(|s|s.take().unwrap()),
                   vec![(true,observed.1),(false,observed.1),(false,observed.1),(false,observed.1)]);
        assert_eq!((observed.0,observed.2),(original.0,original.2));
        println!("HIA_COMPOSE_LATE_PROFILE {}",if authenticated {"authenticated"} else {"legacy"});
    }
}
