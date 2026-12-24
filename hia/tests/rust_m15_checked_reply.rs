// Public inert Request/Reply fixtures; never sign, connect, or apply owner state.
use std::io::{self, Write};
struct FixtureConfiguration {namespace:Digest32}
struct CheckedReplyOwner {
    config:FixtureConfiguration,
    floor:u64,
    last_frontier:Option<Option<Frontier>>,
}
fn fixture_leaf(n:u64)->Frontier {
    Frontier {schema_version:1,namespace:[11;32],generation:n,
              previous:if n==1{[0;32]}else{[22;32]},index:[33;32]}
}
fn operation_tag(o:wire::Operation)->u8 {
    match o {wire::Operation::Clock=>0,wire::Operation::Load=>1,wire::Operation::CompareAndSet=>2}
}
fn frontier_bytes(out:&mut Vec<u8>,x:Option<&Frontier>) {
    if let Some(v)=x {
        out.extend(v.schema_version.to_le_bytes());
        out.extend(v.namespace);
        out.extend(v.generation.to_le_bytes());
        out.extend(v.previous);
        out.extend(v.index);
    } else {out.extend([0;108]);}
}
fn main()->io::Result<()> {
    use wire::Operation::*;
    let mut sink=io::BufWriter::new(io::stdout().lock());
    for case in 0u32..230 {
        let kind=match case {226=>0,227=>1,228|229=>2,_=>case%28};
        let operation=match kind {0|3|20=>Clock, 2|22|25=>CompareAndSet,_=>Load};
        let base=fixture_leaf(2);
        let mut owner=CheckedReplyOwner {
            config:FixtureConfiguration{namespace:[11;32]},floor:if case%2==0{100}else{u64::MAX-2},
            last_frontier:match kind {1|5|19=>Some(None),0|2|20|24=>None,_=>Some(Some(base.clone()))},
        };
        let challenge=[((case%251)+1) as u8;32];
        let mut transcript=wire::Request {
            schema_version:1,operation,binding:[14;32],namespace:owner.config.namespace,challenge,
            expected:if operation==CompareAndSet{Some(base.clone())}else{None},
            next:if operation==CompareAndSet{Some(fixture_leaf(3))}else{None},
            validity:if operation==CompareAndSet{Some(wire::Validity{not_before:8,expires_at:10})}else{None},
        };
        if case==229 {
            // Decimal-width upper bound: fixed schema=1; every fixed byte
            // takes three decimal digits, every u64 takes twenty; CAS has
            // both frontier slots and validity. These bytes are not a signature.
            let leaf=Frontier {schema_version:1,namespace:[255;32],generation:u64::MAX,
                previous:[255;32],index:[255;32]};
            transcript.binding=[255;32];
            transcript.namespace=[255;32];
            transcript.challenge=[255;32];
            transcript.expected=Some(Frontier{generation:u64::MAX-1,..leaf.clone()});
            transcript.next=Some(leaf);
            transcript.validity=Some(wire::Validity{not_before:u64::MAX-1,expires_at:u64::MAX});
        }
        let challenge=transcript.challenge;
        let raw=match case {
            // Bounded hashing control bytes only; these are not wire packets.
            224=>vec![b'A'],
            225=>vec![b'B';8192],
            226..=229=>wire::canonical(&wire::Signed {body:transcript,
                signature:if case==229{vec![255;3309]}else{PUBLIC_SIGNATURE.to_vec()}})?,
            _=>serde_json::to_vec(&transcript).map_err(io::Error::other)?,
        };
        let mut reply=wire::Reply {
            schema_version:1,request:wire::request_digest(&raw),challenge,operation,
            namespace:owner.config.namespace,now_seconds:owner.floor,accepted:true,
            frontier:match kind {0|1|4|20=>None,2|22|24|25=>Some(fixture_leaf(3)),_=>Some(base.clone())},
        };
        if case==229 {
            owner.config.namespace=[255;32];
            reply.namespace=owner.config.namespace;
            reply.frontier=Some(Frontier{schema_version:1,namespace:[255;32],generation:u64::MAX,
                previous:[255;32],index:[255;32]});
        }
        match kind {
            6=>reply.schema_version=2,
            7=>reply.request[0]^=1,
            8=>reply.challenge[0]^=1,
            9=>reply.operation=Clock,
            10=>reply.namespace[0]^=1,
            11=>reply.accepted=false,
            12=>reply.now_seconds=owner.floor-1,
            13=>reply.frontier.as_mut().unwrap().schema_version=2,
            14=>reply.frontier.as_mut().unwrap().namespace[0]^=1,
            15=>reply.frontier.as_mut().unwrap().generation=0,
            16=>reply.frontier.as_mut().unwrap().index=[0;32],
            17=>reply.frontier.as_mut().unwrap().previous=[0;32],
            18=>reply.frontier=Some(fixture_leaf(1)),
            19=>reply.frontier=Some(fixture_leaf(1)),
            21=>reply.frontier.as_mut().unwrap().index[3]^=1,
            23=>{reply.frontier=None;reply.accepted=false;},
            25=>{owner.config.namespace=[0;32];reply.namespace=[0;32];},
            26=>{reply.frontier.as_mut().unwrap().index=[0;32];reply.now_seconds-=1;},
            27=>{reply.now_seconds=u64::MAX;},
            _=>{},
        };
        let verdict=match owner.checked_reply(&raw,challenge,operation,&reply) {
            Ok(())=>0u32,
            Err(e)=>match e.to_string().as_str() {
                "M15 signed response binding, rejection, or clock rollback"=>1,
                "clock response contains a frontier"=>2,
                "invalid M15 owner frontier"=>3,
                "M15 frontier disappeared"=>4,
                "M15 external frontier regressed or equivocated"=>5,
                other=>panic!("unmapped original verdict {other}"),
            },
        };
        let mut frame=b"MRB1".to_vec();
        frame.extend([operation_tag(operation),operation_tag(reply.operation),u8::from(reply.accepted),
                      u8::from(reply.frontier.is_some()),u8::from(owner.last_frontier.as_ref().is_some_and(Option::is_some))]);
        frame.extend(owner.floor.to_le_bytes());
        frame.extend(reply.now_seconds.to_le_bytes());
        frame.extend(reply.schema_version.to_le_bytes());
        frame.extend(owner.config.namespace);
        frame.extend(reply.namespace);
        frame.extend(challenge);
        frame.extend(reply.challenge);
        frame.extend(reply.request);
        frontier_bytes(&mut frame,reply.frontier.as_ref());
        frontier_bytes(&mut frame,owner.last_frontier.as_ref().and_then(Option::as_ref));
        assert_eq!(frame.len(),405);
        frame.extend(&raw);
        sink.write_all(&verdict.to_le_bytes())?;
        sink.write_all(&(frame.len() as u32).to_le_bytes())?;
        sink.write_all(&frame)?;
    }
    sink.flush()
}
