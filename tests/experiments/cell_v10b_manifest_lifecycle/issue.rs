//! Issue only the fixed public experiment from upstream test fixture material.
include!("common.inc");
include!("fixtures.inc");

fn export_root(r:&PqReleaseRootV1)->Value {
    let keys=|x:&PqReleaseRoleKeysV1| x.keys.iter().map(|(id,p)|[hex::encode(id),hex::encode(p)]).collect::<Vec<_>>();
    let mut groups=vec![keys(&r.offline_root)];
    groups.extend(ROLES.into_iter().map(|k|keys(&r.roles[&k])));
    json!(groups)
}

fn export_sigs(s:&[PqReleaseSignatureV1])->Value {
    json!(s.iter().map(|v|[hex::encode(v.key_id),hex::encode(&v.signature)]).collect::<Vec<_>>())
}

fn main(){
    let args:Vec<_>=std::env::args().skip(1).collect();
    let n:usize=args[0].parse().unwrap();
    let first=fixture(0);
    let pin=first.root.digest().unwrap();
    let mut second=fixture(20);
    second.root.generation=2;
    second.root.previous_root_digest=pin;
    let (a,v)=if n==0 {
        (PqReleaseAuthorityV1::bootstrap_pinned(first.root.clone(),pin,10).unwrap(),export_root(&first.root))
    } else {
        let i=n-1;
        let mut a=restore(pin,digest(&args[1]),i);
        if i==2 {
            let msg=second.root.signing_message().unwrap();
            let old=signatures(&first,&first.root.offline_root,&msg);
            let new=signatures(&second,&second.root.offline_root,&msg);
            a.rotate_root(second.root.clone(),&old,&new,TIMES[i]).unwrap();
            (a,json!([export_root(&second.root),export_sigs(&old),export_sigs(&new)]))
        } else {
            let f=if i<2 {&first}else{&second};
            let m=publication(&a,i);
            let rows=signatures(f,&f.root.roles[&m.role],&m.signing_message());
            a.accept(&m,&rows,TIMES[i]).unwrap();
            (a,export_sigs(&rows))
        }
    };
    println!("{}",json!([hex::encode(pin),hex::encode(a.checkpoint()),v]));
}
