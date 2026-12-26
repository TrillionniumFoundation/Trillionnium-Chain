use super::*;
use std::os::unix::fs::PermissionsExt;

fn export_files(
    files: &[CellResidentFileV1],
    directory: &Path,
    deadline: Instant,
) -> Result<Vec<Value>> {
    fs::create_dir(directory)?;
    fs::set_permissions(directory, fs::Permissions::from_mode(0o700))?;
    let mut rows = Vec::new();
    for file in files {
        check(Instant::now() < deadline, "original export deadline")?;
        let path = directory.join(file.path());
        check(
            path.parent() == Some(directory),
            "this runtime only uses flat model paths",
        )?;
        let mut out = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&path)?;
        let mut size = 0u64;
        let mut hash = Sha256::new();
        for chunk in file.chunks() {
            check(Instant::now() < deadline, "original chunk export deadline")?;
            out.write_all(chunk)?;
            hash.update(chunk);
            size += chunk.len() as u64;
        }
        out.sync_all()?;
        let actual: CellDigestV1 = hash.finalize().into();
        check(
            actual == file.payload_sha256(),
            "every exported file equals resident identity",
        )?;
        fs::set_permissions(&path, fs::Permissions::from_mode(0o400))?;
        rows.push(
            json!({"path":file.path(),"bytes":size,"sha256":hex::encode(actual),
                        "manifest":hex::encode(file.manifest_id()),"mode":"0400"}),
        );
    }
    Ok(rows)
}
pub(super) fn run(args: &BTreeMap<String, String>) -> Result<()> {
    let started = Instant::now();
    let bundle = load_bundle(
        Path::new(arg(args, "--metadata")?),
        arg(args, "--snapshot")?,
        arg(args, "--plan")?,
    )?;
    let peers = read_json(Path::new(arg(args, "--endpoints")?), 1 << 20)?;
    let raw_endpoints = peers["endpoints"]
        .as_array()
        .ok_or("complete member endpoint list")?;
    check(
        raw_endpoints.len() == bundle.plan.bindings().len(),
        "all release members have endpoint records",
    )?;
    let endpoints: Vec<Vec<SocketAddr>> = raw_endpoints
        .iter()
        .map(|row| -> Result<Vec<SocketAddr>> {
            row.as_array()
                .ok_or("per-member endpoint list")?
                .iter()
                .map(|address| Ok(address.as_str().ok_or("endpoint string")?.parse()?))
                .collect()
        })
        .collect::<Result<_>>()?;
    check(
        endpoints
            .iter()
            .all(|row| !row.is_empty() && row.len() <= 2),
        "bounded explicit endpoints",
    )?;
    let minimum_model_suppliers: usize = arg(args, "--model-suppliers")?.parse()?;
    check(
        (1..=2).contains(&minimum_model_suppliers),
        "expected real source count",
    )?;
    let output = PathBuf::from(arg(args, "--output")?);
    check(!output.exists(), "fresh empty consumer directory")?;
    fs::create_dir(&output)?;
    fs::set_permissions(&output, fs::Permissions::from_mode(0o700))?;
    let store_path = output.join("consumer.sqlite");
    let store = CellStoreV1::open(&store_path, config())?;
    let initial = store.cache_usage()?;
    check(
        initial.chunk_rows == 0 && initial.manifest_rows == 0,
        "consumer CAS starts empty",
    )?;
    let deadline = Instant::now() + Duration::from_secs(OPERATION_SECONDS);
    let expected = CellVersionLoaderContextV1 {
        commitment: bundle.plan.version().commitment(),
        model: &bundle.model,
        environment: &bundle.environment,
    };
    let operation = digest(
        format!(
            "smollm-consumer:{}:{}",
            arg(args, "--snapshot")?,
            output.display()
        )
        .as_bytes(),
    );
    let mut owner = CellBep52ReleaseSessionV2::new(
        operation,
        &bundle.plan,
        bundle.plan.commitment(),
        &expected,
        limits(&bundle.plan, deadline),
    )?;
    let policy = CellBep52StorageParallelismV1::new(2, CellBep52StorageRequestWindowV1::new(16)?)?;
    let mut members = Vec::new();
    let run = (|| -> Result<Value> {
        let fetch_begin = Instant::now();
        let mut downloaded = 0u64;
        let mut cache_hits = 0usize;
        for (index, addresses) in endpoints.iter().enumerate() {
            let observed = owner.fetch_member_parallel(
                &store,
                index,
                bundle.plan.commitment(),
                &expected,
                CellBep52ReleaseParallelPeersV1 {
                    endpoints: addresses,
                    local_peer_id: *b"-RM1001-consumer01--",
                    policy,
                },
            )?;
            check(
                observed.fetch.payload_sha256
                    == bundle.plan.bindings()[index].manifest().payload_sha256(),
                "actual member identity",
            )?;
            if index == bundle.tensor_member {
                check(
                    observed.fetch.supplying_peers.len() == minimum_model_suppliers,
                    "actual pretrained model supplier count",
                )?;
            }
            downloaded += observed.fetch.downloaded_bytes;
            cache_hits += observed.fetch.cached_chunks;
            members.push(json!({"member":index,"manifest":hex::encode(observed.fetch.manifest_id),
                "payload_bytes":observed.fetch.payload_bytes,"payload_sha256":hex::encode(observed.fetch.payload_sha256),
                "downloaded_bytes":observed.fetch.downloaded_bytes,"downloaded_chunks":observed.fetch.downloaded_chunks,
                "cached_chunk_references":observed.fetch.cached_chunks,
                "supplying_peers":observed.fetch.supplying_peers.iter().map(ToString::to_string).collect::<Vec<_>>(),
                "peak_active_peers":observed.peak_active_peers,
                "peak_staged_payload_bytes":observed.peak_staged_payload_bytes}));
        }
        let acquisition_ns = fetch_begin.elapsed().as_nanos();
        check(
            downloaded == bundle.plan.payload_bytes(),
            "cold complete model and environment bytes downloaded",
        )?;
        let readback_begin = Instant::now();
        let readback = owner.verify_complete(&store, bundle.plan.commitment(), &expected)?;
        check(
            readback.manifests == bundle.plan.bindings().len()
                && readback.payload_bytes == bundle.plan.payload_bytes(),
            "complete release readback",
        )?;
        let readback_ns = readback_begin.elapsed().as_nanos();
        let resident_begin = Instant::now();
        let cancelled = AtomicBool::new(false);
        let residency = CellResidencyConfigV1 {
            max_resident_bytes: bundle.plan.payload_bytes(),
            max_resident_closures: 2,
            max_chunk_references: bundle.plan.chunks() as usize,
        };
        let mut pool = CellResidencyV1::new(residency)?;
        pool.prepare_cached(
            &store,
            bundle.plan.version().model().closure(),
            &bundle.model,
            deadline,
            &cancelled,
        )?;
        pool.prepare_cached(
            &store,
            bundle.plan.version().environment(),
            &bundle.environment,
            deadline,
            &cancelled,
        )?;
        let snapshot_expected = CellReleaseSnapshotLoaderContextV1 {
            snapshot: bundle.snapshot.commitment(),
            composition_profile: digest(PROFILE.as_bytes()),
            version: CellVersionLoaderContextV1 {
                commitment: bundle.plan.version().commitment(),
                model: &bundle.model,
                environment: &bundle.environment,
            },
        };
        let admitted = pool.admit_local_release_snapshot(
            operation,
            &bundle.snapshot,
            &snapshot_expected,
            residency,
            deadline,
            &cancelled,
        )?;
        let admission_ns = resident_begin.elapsed().as_nanos();
        let inference = admitted.with_local(operation,&snapshot_expected,|view| -> Result<Value> {
            let borrowed_begin=Instant::now();
            check(view.version().commitment()==bundle.plan.version().commitment(),"same complete resident version")?;
            let composition:Vec<u8> = view.composition().chunks().flatten().copied().collect();
            check(composition==COMPOSITION.as_bytes(),"actual declared model composition rules")?;
            let mut typed_tensors=0u64;
            let mut typed_elements=0u64;
            for file in bundle.snapshot.tensors().contract().files() {
                for expected_tensor in &file.tensors {
                    let tensor = view.tensors().tensor(file.file_index,&expected_tensor.name).ok_or("full typed model tensor absent")?;
                    check(tensor.dtype()==expected_tensor.dtype && tensor.shape()==expected_tensor.shape.as_slice(),
                        "actual typed model roster and shape")?;
                    typed_tensors+=1;
                    typed_elements+=expected_tensor.shape.iter().product::<u64>();
                }
            }
            check(typed_elements==134515008,"all pretrained dense weights covered by typed view")?;
            let model_dir=output.join("materialized-model");
            let environment_dir=output.join("materialized-environment");
            let exported_model=export_files(view.version().model().files(),&model_dir,deadline)?;
            let exported_environment=export_files(view.version().environment().files(),&environment_dir,deadline)?;
            let abi=read_json(&environment_dir.join("runtime-abi.json"),1 << 20)?;
            let python=PathBuf::from(arg(args,"--python")?);
            let worker=PathBuf::from(arg(args,"--worker")?);
            check(python.is_absolute() && worker.is_absolute(),"independent absolute runtime paths")?;
            check(hex::encode(file_sha(&worker)?)==WORKER_SHA
                && file_sha(&worker)?==file_sha(&environment_dir.join("inference.py"))?,
                "independently chosen reviewed worker equals environment member")?;
            check(text(&abi,"source_sha256")?==WORKER_SHA && text(&abi,"device")?=="cpu","owned CPU execution ABI")?;
            let child_dir=output.join("actual-inference");
            fs::create_dir(&child_dir)?;
            let stdout=OpenOptions::new().write(true).create_new(true).open(output.join("inference.stdout"))?;
            let stderr=OpenOptions::new().write(true).create_new(true).open(output.join("inference.stderr"))?;
            let label=arg(args,"--label")?;
            check(["consumer","replica"].contains(&label),"finite inference label")?;
            let command=vec![worker.to_string_lossy().to_string(),"infer".into(),
                "--materials".into(),model_dir.to_string_lossy().to_string(),
                "--output".into(),child_dir.to_string_lossy().to_string(),
                "--label".into(),label.into(),"--device".into(),"cpu".into()];
            let child_begin=Instant::now();
            let child_deadline=std::cmp::min(deadline,Instant::now()+Duration::from_secs(120));
            let mut child=Command::new(&python).args(&command).stdin(Stdio::null())
                .stdout(Stdio::from(stdout)).stderr(Stdio::from(stderr))
                .env("HF_HUB_OFFLINE","1").env("TRANSFORMERS_OFFLINE","1")
                .env("PYTHONNOUSERSITE","1").spawn()?;
            let pid=child.id();
            let (status,timed_out)=loop {
                if let Some(status)=child.try_wait()? { break (status,false); }
                if Instant::now()>=child_deadline {
                    child.kill()?;
                    break (child.wait()?,true);
                }
                thread::sleep(Duration::from_millis(100));
            };
            let child_receipt=json!({"python":python,"python_executable_sha256":hex::encode(file_sha(&python)?),
                "argv":command,"pid":pid,"exit_code":status.code(),"timed_out":timed_out,
                "elapsed_ns":child_begin.elapsed().as_nanos(),"borrowed_cts1_view_still_alive_at_child_exit":true,
                "runtime_durable_lease_api_used":false,"gc_api_used":false});
            write_json(&output.join("child-process.json"),&child_receipt)?;
            check(!timed_out && status.success(),"bounded actual model inference child completed")?;
            let actual=read_json(&child_dir.join(format!("{label}.json")),1 << 20)?;
            check(actual["runtime_abi"]==abi,"actual executing runtime ABI matches complete environment declaration")?;
            check(actual["parameter_count"]==134515008_u64 && actual["cases_total"]==4
                && actual["actual_forward_calls"]==32,"actual pretrained model finite forward coverage")?;
            Ok(json!({"typed_tensors":typed_tensors,"typed_elements":typed_elements,
                "all_declared_dense_tensors_present":true,"exported_model":exported_model,
                "exported_environment":exported_environment,"child":child_receipt,
                "actual_inference_result":actual,
                "borrowed_view_scope_ns":borrowed_begin.elapsed().as_nanos(),
                "scope":"CTS1 Rust borrowed view covers private export and entire synchronous child lifetime",
                "durable_cross_process_runtime_lease":false,"gc_api_used":false,
                "disk_copy_owner":"task-specific directory 0700, exported members 0400; retained after child exit"}))
        })??;
        Ok(
            json!({"acquisition_ns":acquisition_ns,"complete_readback_only_ns":readback_ns,
            "resident_preparation_and_admission_ns":admission_ns,
            "downloaded_payload_bytes":downloaded,"cached_chunk_references":cache_hits,
            "complete_readback_payload_bytes":readback.payload_bytes,"complete_readback_members":readback.manifests,
            "complete_readback_chunk_references":readback.chunks,"inference":inference}),
        )
    })();
    let report = json!({"schema":"smollm-complete-bep52-cts1-actual-inference-v1",
        "status":if run.is_ok(){"pass"}else{"fail"},"error":run.as_ref().err().map(ToString::to_string),
        "details":run.as_ref().ok(),"members":members,"wire":wire(owner.usage()),
        "snapshot_pin":arg(args,"--snapshot")?,"plan_pin":arg(args,"--plan")?,
        "version_pin":hex::encode(bundle.plan.version().commitment()),
        "model_root":hex::encode(bundle.plan.version().model().id()),"environment_closure":hex::encode(bundle.plan.version().environment().id()),
        "source_commit":"7d056719c2e906337c65ff17c8c95619ab7cf297",
        "initial_cache_chunks":initial.chunk_rows,"initial_cache_manifests":initial.manifest_rows,
        "cold_scope":"fresh application CAS, not system page cache","total_wall_ns":started.elapsed().as_nanos(),
        "runtime_durable_lease_api_used":false,"gc_api_used":false,"hepta_final_use":false,
        "quality_gain_qualified":false,"independent_operators":false,"public_wan_qualified":false});
    write_json(&output.join("consumer.json"), &report)?;
    println!("{}", serde_json::to_string(&report)?);
    run.map(|_| ())
}
