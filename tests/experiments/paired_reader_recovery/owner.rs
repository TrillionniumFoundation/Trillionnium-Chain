//! A standalone archive builder or one independent, local native ledger.
use serde_json::{json, Value};
use std::{fs, io::{self, BufRead, Write}, path::Path};
use trnm_crypto_primitives::{sign_hex, signing_key_from_hex};
use trnm_pon_node::{development_public, Node, Packet, Settings};
use trnm_protocol::pon_wire::{hash, Envelope, Hash};
include!("transfers.rs");
include!("archive.rs");

fn emit(value: &Value) {
    let mut out = io::stdout().lock();
    serde_json::to_writer(&mut out, value).unwrap();
    writeln!(out).unwrap();
    out.flush().unwrap();
}

fn build_archive(archive: &Path) {
    fs::create_dir(archive).unwrap();
    let mut rows = Vec::new();
    let s = Settings::development(None).unwrap();
    let frames = prepare();
    for (i,frame) in frames.iter().enumerate() {
        let h = i+1;
        assert_eq!(frame.queries.len(),if h<=6 {0} else {BATCH});
        fs::write(archive.join(format!("packet-{h}")), &frame.raw).unwrap();
        fs::write(archive.join(format!("state-{h}")), &frame.active).unwrap();
        let response = if h<=6 {b"null".as_slice()} else {frame.response.as_slice()};
        fs::write(archive.join(format!("answers-{h}")),response).unwrap();
        rows.push((hex::encode(frame.id),frame.raw.len()));
    }
    let index = json!({"genesis":hex::encode(s.genesis()),"blocks":rows});
    fs::write(archive.join("index"),serde_json::to_vec(&index).unwrap()).unwrap();
    emit(&index);
}

fn active(node: &Node, archive: &Path, index: &Value) -> usize {
    let state = node.read_active().unwrap();
    let h = usize::try_from(state.1).unwrap();
    if h==0 {
        assert_eq!(hex::encode(state.0),index["genesis"]);
    } else {
        assert!(h<=16);
        assert_eq!(hex::encode(state.0),index["blocks"][h-1][0]);
        assert_eq!(serde_json::to_vec(&state).unwrap(),
                   fs::read(archive.join(format!("state-{h}"))).unwrap());
        assert_eq!(node.packet(state.0).unwrap().encode().unwrap(),
                   fs::read(archive.join(format!("packet-{h}"))).unwrap());
    }
    h
}

fn serve(archive: &Path, name: &str) {
    let index:Value = serde_json::from_slice(&fs::read(archive.join("index")).unwrap()).unwrap();
    let cfg = Settings::development(None).unwrap();
    let mut node = match name {
        "legacy" => Node::open(Path::new(name),cfg.clone(),1).unwrap(),
        "authenticated" => Node::open_with_authenticated_state(Path::new(name),cfg.clone(),1).unwrap(),
        _ => unreachable!(),
    };
    let mut height = active(&node,archive,&index);
    emit(&json!([name,height,hex::encode(node.active().unwrap().0)]));
    for line in io::stdin().lock().lines() {
        let h = line.unwrap().parse::<usize>().unwrap();
        assert!((1..=16).contains(&h) && (h==height || h==height+1));
        let now = cfg.genesis_time()+10*h as u64;
        let applied = h==height+1;
        let raw = fs::read(archive.join(format!("packet-{h}"))).unwrap();
        let packet = Packet::decode(&raw).unwrap();
        let id = packet.id().unwrap();
        assert_eq!(hex::encode(id),index["blocks"][h-1][0]);
        if applied {
            assert_eq!(packet.header.parent,node.active().unwrap().0);
            assert_eq!(node.admit(&packet,now).unwrap(),id);
            assert_eq!(node.activate_observed(id,now).unwrap(),id);
        } else {
            assert_eq!(node.active().unwrap().0,id);
            node.check_observed_history(id,now).unwrap();
        }
        height = active(&node,archive,&index);
        assert_eq!(height,h);
        let result = if h>=7 {
            let earlier = Packet::decode(
                &fs::read(archive.join(format!("packet-{}",h-6))).unwrap()).unwrap();
            let origin = earlier.id().unwrap();
            assert_eq!(hex::encode(origin),index["blocks"][h-7][0]);
            assert_eq!(node.packet(origin).unwrap().encode().unwrap(),earlier.encode().unwrap());
            let queries:Vec<_> = earlier.transactions.iter()
                .map(|tx|(hash(b"tx-id",&[tx]),origin)).collect();
            assert_eq!(queries.len(),BATCH);
            let batch = node.confirmations(&queries,now).unwrap();
            assert_eq!(batch.ancestry_checked,h as u64);
            assert_eq!(batch.distinct_bodies_checked,1);
            assert_eq!(batch.observations.len(),BATCH);
            assert_eq!(serde_json::to_vec(&batch).unwrap(),
                       fs::read(archive.join(format!("answers-{h}"))).unwrap());
            for (o,(tx,block)) in batch.observations.iter().zip(&queries) {
                assert_eq!(o.transaction,hex::encode(tx));
                assert_eq!(o.included_block,hex::encode(block));
                assert_eq!(o.observed_tip,hex::encode(id));
                assert_eq!(o.observed_now,now);
                assert_eq!(o.included_height+6,h as u64);
                assert_eq!(o.observed_height,h as u64);
                assert_eq!(o.depth,Some(6));
                assert_eq!(o.work_delta,Some(format!("{:0128x}",12)));
                assert_eq!(o.required_work_delta,format!("{:0128x}",12));
                assert!(o.confirmed && !o.finalized && !o.execution_authority && !o.reorged);
            }
            serde_json::to_value(&batch).unwrap()
        } else {Value::Null};
        emit(&json!([name,h,hex::encode(id),applied,result]));
    }
}

fn main() {
    let args:Vec<_> = std::env::args().collect();
    assert_eq!(args.len(),3);
    let archive = Path::new(&args[2]);
    if args[1]=="prepare" {build_archive(archive);} else {serve(archive,&args[1]);}
}
