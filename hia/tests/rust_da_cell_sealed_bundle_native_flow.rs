// Only appended to the exact original sealed-loader disposable test module.
#[test]
fn hia_complete_bundle_keeps_same_sealed_members_through_parser_sessions() {
    let fixture = Fixture::new();
    let initial_usage = fixture.pool.usage();
    let expected_lengths = [81,32847,33];
    let root = CellModelReleaseRootV1::new(fixture.closure.clone(), vec![]).unwrap();
    let contract = CellTensorContractV1::new(
        root.id(),
        [(0,3),(1,ELEMENTS)].into_iter().map(|(index,count)| CellTensorFileV1 {
            file_index:index,
            tensors:vec![CellTensorSpecV1 { name:"weights".into(),dtype:CellTensorDTypeV1::F32,
                                            shape:vec![count as u64] }],
        }).collect(),
    ).unwrap();
    let stages = Rc::new(RefCell::new(Vec::new()));
    let captured = Rc::clone(&stages);
    let bundle = with_hook(Box::new(move |index, phase, file| {
        let id = csr_kernel_identity(file);
        let stage = match phase { Stage::BeforeSeal=>0, Stage::Verified=>1 };
        assert_eq!((id.3,id.4), (expected_lengths[index],0));
        if stage==0 {
            assert_eq!(id.6, id.3);
            assert_eq!(id.2 & 0o111, 0);
        } else {
            assert_eq!((id.2,id.5,id.6),(0o100400,47,0));
            let values = captured.borrow();
            let (previous, pstage, fd, original) = values.last().unwrap();
            assert_eq!((*previous,*pstage,*fd),(index,0,file.as_raw_fd()));
            let old: &(u64,u64,u32,u64,u64,u32,u64) = original;
            assert_eq!((id.0,id.1,id.3,id.4),(old.0,old.1,old.3,old.4));
        }
        captured.borrow_mut().push((index,stage,file.as_raw_fd(),id));
        println!("HIA_COMPOSED_HELD {index} {stage} {} {} {} {} {} {} {} {}", file.as_raw_fd(),
                 id.0,id.1,id.2,id.3,id.4,id.5,id.6);
    }), || fixture.bundle());
    assert_eq!(stages.borrow().len(),6);
    assert_eq!(bundle.file_count(),3);
    assert_eq!(bundle.snapshot_bytes(), expected_lengths.iter().sum::<u64>());
    assert_eq!(bundle.closure(),&fixture.closure);
    assert_eq!(bundle.selected_generation(),3);
    let mut held = Vec::new();
    for (index, declared) in fixture.closure.files().iter().enumerate() {
        let mut bound = bundle.file(&declared.path,declared.role).unwrap();
        assert_eq!(bound.path(),declared.path);
        let file = File::from(bound.as_fd().try_clone_to_owned().unwrap());
        let id = csr_kernel_identity(&file);
        assert_eq!(id,stages.borrow()[index*2+1].3);
        assert_eq!(bound.as_fd().as_raw_fd(),stages.borrow()[index*2+1].2);
        let mut check = observe_fd(&file);
        check.fd = bound.as_fd().as_raw_fd();
        let fd = check.fd;
        held.push(check);
        let expected: [u8;64] = Sha512::digest(
            [CONTENT_DOMAIN_V2,&id.3.to_be_bytes(),fixture.payloads[index].as_slice()].concat()
        ).into();
        assert_eq!(bound.payload_sha512(),expected);
        println!("HIA_COMPOSED_PUBLISHED {index} {} {} {} {}",fd,id.0,id.1,id.3);
        if index<2 {
            let original = contract.verify_reader(&root,contract.id(),index as u16,&mut bound,deadline()).unwrap();
            observe_hia_sealed_parser_session(&bundle,&root,&contract,index,&original);
            assert_eq!(csr_kernel_identity(&file),id);
        }
        assert_eq!((fixture.pool.usage(),fixture.pool.selection()),(initial_usage,None));
    }
    drop(bundle);
    assert_closed(&held);
    println!("HIA_COMPOSED_DISPOSED {}",held.len());

    // Real original post-verify cancellation. No altered payload, partial bundle,
    // or parser call. The held original object is allowed to die normally.
    let cancelled = Arc::new(AtomicBool::new(false));
    let signal = Arc::clone(&cancelled);
    let dropped = Rc::new(RefCell::new(Vec::new()));
    let seen = Rc::clone(&dropped);
    println!("HIA_COMPOSED_CANCEL_BEGIN");
    let cancelled_outcome = with_hook(Box::new(move |index,phase,file| {
        assert_eq!(index,0);
        if phase == Stage::Verified {
            let id = csr_kernel_identity(file);
            assert_eq!((id.2,id.3,id.5,id.6),(0o100400,81,47,0));
            seen.borrow_mut().push(observe_fd(file));
            println!("HIA_COMPOSED_UNPUBLISHED {} {} {}",id.0,id.1,id.3);
            signal.store(true,Ordering::Release);
        }
    }), || fixture.pool.seal_declared_loader(
        &fixture.expected,fixture.limits(),deadline(),&cancelled
    ));
    assert!(matches!(cancelled_outcome,Err(CellErrorV1::Invalid("resident operation cancelled"))));
    assert_eq!(dropped.borrow().len(),1);
    assert_closed(&dropped.borrow());
    assert_eq!((fixture.pool.usage(),fixture.pool.selection()),(initial_usage,None));
    println!("HIA_COMPOSED_CANCEL_REAP 1");
}
