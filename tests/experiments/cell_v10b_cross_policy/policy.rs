// Separate term, child and parent gates over a read-only, already rebuilt local receiver.
fn meter(scan: &CellContentReadSessionV2) -> Value {
    let u = scan.usage();
    json!([
        u.attempted_scans,
        u.reserved_chunks,
        u.reserved_payload_bytes
    ])
}

fn gated(
    owner: &Value,
    p: &CellRetainedShardPlanV1,
    h: u64,
    now: u64,
    seq: u64,
    dl: Instant,
) -> R<Value> {
    let read = CellStoreV1::open_read_only(Path::new("receiver.sqlite"))?;
    let mut result = json!({"term":null,"sequence":seq,"now":now,"cache":usage(&read)?,
        "cpv4":[0,0,0],"scanned":[]});
    if let Err(why) = allowed(owner, p, h)? {
        result["term"] = json!(why);
        return Ok(result);
    }
    result["term"] = json!("current");
    let pins = CellPqKeyPinsV2::decode(&fs::read("roster.bin")?)?;
    assert_eq!(pins.pins().count(), 1);
    let key = pins.pins().next().unwrap();
    let v = [
        CellVersionContentV2::decode(&fs::read("packed")?)?,
        CellVersionContentV2::decode(&fs::read("parent")?)?,
    ];
    let m = v
        .each_ref()
        .map(|x| context(x.version().model().closure(), true));
    let env = v
        .each_ref()
        .map(|x| context(x.version().environment(), false));
    let names = ["child", "parent"];
    let sequences = [seq, 1];
    let expected: [CellPqContentExpectationV4<'_>; 2] =
        std::array::from_fn(|i| CellPqContentExpectationV4 {
            authority: CellPqReleaseExpectationV2 {
                network: NETWORK,
                parameters: PARAMETERS,
                key,
                sequence: sequences[i],
                now,
            },
            loader: CellVersionLoaderContextV1 {
                commitment: bytes(&owner[names[i]]["version"]),
                model: &m[i],
                environment: &env[i],
            },
            content: bytes(&owner[names[i]]["tcv2"]),
        });
    let mut scan = CellContentReadSessionV2::new(
        CellReleaseLimitsV1 {
            deadline: dl,
            max_payload_bytes: 131312,
            max_chunks: 14,
        },
        2,
    )?;
    let mut verified = vec![];
    for i in 0..2 {
        let statement = CellPqContentAuthorizationV4::decode(&fs::read(format!(
            "statement-{}.bin",
            sequences[i]
        ))?)?;
        assert_eq!(statement.statement().sequence, sequences[i]);
        assert_eq!(statement.statement().content, v[i].commitment());
        let verdict =
            statement.verify_cached_at_with_pins(&v[i], &read, &expected[i], &mut scan, &pins);
        result["cpv4"] = meter(&scan);
        match verdict {
            Ok(content) => {
                assert_eq!(content.content_at(&expected[i])?, &v[i]);
                result["scanned"]
                    .as_array_mut()
                    .unwrap()
                    .push(json!(names[i]));
                verified.push(content);
            }
            Err(CellErrorV1::Invalid(reason)) => {
                result["reason"] = json!(reason);
                return Ok(result);
            }
            Err(e) => return Err(e.into()),
        }
    }
    let lineage = restore(owner, p, &[0, 1, 4, 5], dl, true, h)?;
    result["lineage"] = lineage;
    for i in 0..2 {
        assert_eq!(verified[i].content_at(&expected[i])?, &v[i]);
    }
    result["typed"] = json!([use_tensor(dl, 0, owner)?, use_tensor(dl, 1, owner)?]);
    assert_eq!(result["cache"], usage(&read)?);
    Ok(result)
}

fn main() -> R<()> {
    let argv: Vec<_> = std::env::args().collect();
    let dl = Instant::now() + Duration::from_secs(110);
    if argv[1] == "issue" {
        let owner: Value = serde_json::from_slice(&fs::read("owner8.json")?)?;
        let input = json!({"a":owner["parent"]["tcv2"],"b":owner["child"]["tcv2"]});
        let issued = issue(&input);
        println!(
            "{}",
            json!({"issued":issued,"roster_bytes":fs::metadata("roster.bin")?.len()})
        );
        return Ok(());
    }
    assert_eq!(argv[1], "read");
    let g: u64 = argv[2].parse()?;
    assert!([7, 8].contains(&g));
    let h: u64 = argv[3].parse()?;
    let now: u64 = argv[4].parse()?;
    let seq: u64 = argv[5].parse()?;
    let owner: Value = serde_json::from_slice(&fs::read(format!("owner{g}.json"))?)?;
    let file = CellRetainedShardPlanFileV1::open(
        &std::env::current_dir()?.join(format!("plan-{g}.crp1")),
        bytes(&owner["plan"]),
        dl,
    )?;
    let mut out = gated(&owner, file.plan(), h, now, seq, dl)?;
    out["plan"] = json!(hex::encode(file.commitment()));
    out["generation"] = json!(g);
    out["height"] = json!(h);
    println!("{out}");
    Ok(())
}
