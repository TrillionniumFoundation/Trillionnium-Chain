//! Same externally driven legacy receipt path as receiver_costs.
include!("common.rs");
use std::{fs, path::PathBuf};

fn path(batch: u64) -> PathBuf {
    PathBuf::from(format!("archive-{batch}"))
}

fn prepare(batch: u64) {
    let dir = path(batch);
    fs::create_dir(&dir).unwrap();
    let cfg = Settings::development(None).unwrap();
    let mut source = Node::open(&dir.join("store"), cfg.clone(), 1).unwrap();
    let mut frames = Vec::new();
    let mut entries: Vec<Vec<(Hash, Hash)>> = Vec::new();
    let mut tip = cfg.genesis();
    for i in 0..16usize {
        let h = (i+1) as u64;
        let now = cfg.genesis_time()+10*h;
        let txs = transfers(&cfg, (h-1)*batch, if i < 10 {batch} else {0});
        let packet = source.make(tip, txs, development_public(77).unwrap(), now, 4096).unwrap();
        tip = source.admit(&packet, now).unwrap();
        assert_eq!(source.activate_observed(tip, now).unwrap(), tip);
        entries.push(packet.transactions.iter().map(|raw| (hash(b"tx-id", &[raw]), tip)).collect());
        let oracle = if i>=6 {
            let actual = source.confirmations(&entries[i-6], now).unwrap();
            serde_json::to_vec(&actual.observations).unwrap()
        } else {
            b"[]".to_vec()
        };
        fs::write(dir.join(format!("answers-{h}")), oracle).unwrap();
        if matches!(h, 1|7|11|16) {
            fs::write(dir.join(format!("state-{h}")),
                      serde_json::to_vec(&source.read_active().unwrap()).unwrap()).unwrap();
        }
        frames.push((hex::encode(tip), packet.encode().unwrap().len()));
    }
    fs::write(dir.join("frames"), serde_json::to_vec(&frames).unwrap()).unwrap();
    println!("{}", json!(frames));
}

fn counters(node: &Node) -> Value {
    let data = node.native_history_arithmetic_observation();
    let sql = &data["sql_commit"];
    assert_eq!(data["stage_observation_failed"], false);
    assert_eq!(sql["observation_failed"], false);
    assert_eq!(sql["has_consensus_authority"], false);
    let mut table = serde_json::Map::new();
    for row in sql["sites"].as_array().unwrap() {
        let t = &row["totals"];
        let n = t["calls_started"].as_u64().unwrap();
        assert_eq!(row["calls_in_flight"], 0);
        assert_eq!(t["calls_succeeded"], n);
        assert_eq!(t["calls_returned"], n);
        assert_eq!(t["calls_failed"], 0);
        assert_eq!(t["calls_abandoned"], 0);
        assert_eq!(t["calls_unwinding"], 0);
        assert_eq!(t["wall_unknown_calls"], 0);
        table.insert(row["site"].as_str().unwrap().to_string(),
                     json!([n, t["wall_ns"], t["cpu_ns"], t["cpu_unknown_calls"]]));
    }
    json!({"schema":sql["schema"],"sites":table})
}

fn measure(batch: u64, enabled: bool) {
    let dir = path(batch);
    let cfg = Settings::development(None).unwrap();
    let source = Node::open(&dir.join("store"), cfg.clone(), 1).unwrap();
    let index: Vec<(String,usize)> = serde_json::from_slice(&fs::read(dir.join("frames")).unwrap()).unwrap();
    assert_eq!(index.len(),16);
    let mut frames = Vec::new();
    let mut entries: Vec<Vec<(Hash, Hash)>> = Vec::new();
    for (i,(encoded,size)) in index.iter().enumerate() {
        let id: Hash = hex::decode(encoded).unwrap().try_into().unwrap();
        let packet = source.packet(id).unwrap();
        let raw = packet.encode().unwrap();
        assert_eq!(*size,raw.len());
        entries.push(packet.transactions.iter().map(|tx| (hash(b"tx-id", &[tx]), id)).collect());
        let queries = if i>=6 {entries[i-6].clone()} else {Vec::new()};
        let oracle = fs::read(dir.join(format!("answers-{}",i+1))).unwrap();
        frames.push(Frame{id,raw,queries,oracle});
    }
    let expected = source.read_active().unwrap();
    drop(source);
    let target = tempfile::tempdir().unwrap();
    let mut node = Node::open(target.path(), cfg.clone(), 1).unwrap();
    if enabled {
        assert!(node.enable_native_legacy_reorg_observation());
    }
    let before = counters(&node);
    let result = trial(&mut node, &cfg, &frames, 1);
    let after = counters(&node);
    assert_eq!(result["confirmed"], batch*10);
    let mut totals = [0u64;20];
    for row in result["rows"].as_array().unwrap() {
        for (i,total) in totals.iter_mut().enumerate() {
            *total += row[i].as_u64().unwrap();
        }
    }
    drop(node);
    let dest = Node::open(target.path(),cfg,1).unwrap();
    assert_eq!(dest.read_active().unwrap(),expected);
    println!("{}",json!({"batch":batch,"enabled":enabled,"confirmed":result["confirmed"],
                         "totals":totals,"before":before,"after":after}));
}

// Untimed, clean owner restart after admission and before publication.
fn restart(batch: u64, enabled: bool) {
    let dir = path(batch);
    let cfg = Settings::development(None).unwrap();
    let source = Node::open(&dir.join("store"), cfg.clone(), 1).unwrap();
    let index: Vec<(String,usize)> = serde_json::from_slice(&fs::read(dir.join("frames")).unwrap()).unwrap();
    let target = tempfile::tempdir().unwrap();
    let open = || {
        let node = Node::open(target.path(), cfg.clone(), 1).unwrap();
        if enabled {
            assert!(node.enable_native_legacy_reorg_observation());
        }
        node
    };
    let mut dest = open();
    let mut history = Vec::new();
    let mut records = Vec::new();
    for (i,(encoded,size)) in index.iter().enumerate() {
        let id: Hash = hex::decode(encoded).unwrap().try_into().unwrap();
        let raw = source.packet(id).unwrap().encode().unwrap();
        let packet = Packet::decode(&raw).unwrap();
        assert_eq!(raw.len(), *size);
        let h = i as u64+1;
        let now = cfg.genesis_time()+10*h;
        let prior = dest.read_active().unwrap();
        assert_eq!(prior.0, packet.header.parent);
        assert_eq!(dest.admit(&packet, now).unwrap(), id);
        assert_eq!(dest.read_active().unwrap(), prior);
        assert_eq!(dest.packet(id).unwrap().encode().unwrap(), raw);
        if matches!(h, 1|7|11|16) {
            drop(dest);
            dest = open();
            let recovered = dest.read_active().unwrap();
            assert_eq!(recovered.0, id);
            assert_eq!(recovered.1, prior.1+1);
            assert_eq!(serde_json::to_vec(&recovered).unwrap(),
                       fs::read(dir.join(format!("state-{h}"))).unwrap());
            assert_eq!(dest.packet(id).unwrap().encode().unwrap(), raw);
            records.push((h, hex::encode(prior.0), hex::encode(id), prior.1, recovered.1));
        }
        assert_eq!(dest.activate_observed(id, now).unwrap(), id);
        let q: Vec<_> = packet.transactions.iter().map(|tx| (hash(b"tx-id", &[tx]), id)).collect();
        history.push(q);
        if i>=6 {
            let answer = dest.confirmations(&history[i-6], now).unwrap();
            let expected = fs::read(dir.join(format!("answers-{h}"))).unwrap();
            assert_eq!(serde_json::to_vec(&answer.observations).unwrap(), expected);
        }
    }
    drop(dest);
    assert_eq!(source.read_active().unwrap(), open().read_active().unwrap());
    println!("{}", json!(records));
}

fn main() {
    let args: Vec<_> = std::env::args().collect();
    assert_eq!(args.len(),3);
    let batch = args[2].parse::<u64>().unwrap();
    assert!(matches!(batch,64|256));
    match args[1].as_str() {
        "prepare" => prepare(batch),
        "resume-on" => restart(batch,true),
        "resume-off" => restart(batch,false),
        "on" => measure(batch,true),
        "off" => measure(batch,false),
        _ => unreachable!(),
    }
}
