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
