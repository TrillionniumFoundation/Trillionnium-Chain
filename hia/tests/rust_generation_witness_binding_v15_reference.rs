//! Original public constructor observations for the isolated HIA v15 draft.
//! Native code and native results never enter this process.
use serde_json::{json,Value};
use std::{env,fs,io,os::unix::{fs::PermissionsExt,net::UnixStream},path::{Path,PathBuf}};
use trnm_crypto_primitives::pq_auth::PqNativeSigningKey;
use trnm_pon_node::pq_rollback_witness::{
    Checkpoint,ConnectedWitnessTransport,DurableWitness,WitnessBinding,WitnessClient};
use trnm_protocol::pq_frame::ml_dsa_65_key_id_from_spki;
use zeroize::Zeroizing;
type AnyResult<T> = Result<T,Box<dyn std::error::Error>>;

fn require(ok:bool,message:&str)->AnyResult<()> {
    if ok {Ok(())} else {Err(io::Error::other(message).into())}
}
fn key(seed:u8)->AnyResult<PqNativeSigningKey> {
    let owned=Zeroizing::new([seed;32]);
    let spki=PqNativeSigningKey::public_spki_from_seed(&owned);
    let id=ml_dsa_65_key_id_from_spki(&spki)
        .map_err(|e|io::Error::other(format!("{e:?}")))?;
    Ok(PqNativeSigningKey::from_owned_seed(owned,id)?)
}
fn new_dir(path:&Path)->AnyResult<()> {
    require(path.is_absolute(),"fresh absolute output required")?;
    fs::create_dir(path)?;
    fs::set_permissions(path,fs::Permissions::from_mode(0o700))?;
    require(path.canonicalize()?==path,"canonical output path required")
}
fn save(path:&Path,value:&Value)->AnyResult<()> {
    use std::io::Write;
    let mut f=fs::OpenOptions::new().write(true).create_new(true).open(path)?;
    serde_json::to_writer_pretty(&mut f,value)?;f.write_all(b"\n")?;Ok(())
}
fn number(value:&Value,name:&str)->AnyResult<u64> {
    value[name].as_u64().ok_or_else(||io::Error::other(format!("missing integer {name}")).into())
}
fn text<'a>(value:&'a Value,name:&str)->AnyResult<&'a str> {
    value[name].as_str().ok_or_else(||io::Error::other(format!("missing text {name}")).into())
}
fn bytes(value:&Value,name:&str)->AnyResult<Vec<u8>> {Ok(hex::decode(text(value,name)?)?)}
fn base_case(id:&str,generation:u64,context:[u8;64],witness:u8,writer:u8)->AnyResult<Value> {
    let w=key(witness)?;let r=key(writer)?;
    Ok(json!({"case":id,"op":0,"generation":generation,"context":hex::encode(context),
        "witness_seed":witness,"writer_seed":writer,
        "witness_spki":hex::encode(w.public_spki()),"writer_spki":hex::encode(r.public_spki())}))
}
fn pin_case(id:&str,witness:u8,writer:u8,custody:u8)->AnyResult<Value> {
    let mut row=base_case(id,1,[31;64],witness,writer)?;
    let bound=key(writer)?;let actual=key(custody)?;
    row["op"]=json!(1);row["custody_seed"]=json!(custody);
    row["expected_writer_id"]=json!(hex::encode(bound.public_key_id()));
    row["actual_writer_id"]=json!(hex::encode(actual.public_key_id()));
    Ok(row)
}
fn mutated(id:&str,template:&Value,field:&str,how:u8)->AnyResult<Value> {
    let mut row=template.clone();row["case"]=json!(id);
    let mut raw=bytes(&row,field)?;
    match how {0=>{raw.pop();},1=>raw.push(0),2=>raw[0]^=1,_=>return Err(io::Error::other("mutation kind").into())}
    row[field]=json!(hex::encode(raw));Ok(row)
}
fn inputs(output:&Path)->AnyResult<()> {
    new_dir(output)?;
    let context=std::array::from_fn(|i|u8::try_from(i+1).unwrap());
    let base=base_case("generation_one",1,context,73,74)?;
    let mut last=[0;64];last[63]=1;
    let mut first=[0;64];first[0]=1;
    let mut rows=vec![base.clone(),
        base_case("generation_two",2,context,73,74)?,
        base_case("generation_256",256,context,73,74)?,
        base_case("generation_i64_max",i64::MAX as u64,context,73,74)?,
        base_case("last_context_byte",17,last,73,74)?,
        base_case("role_order_reversed",1,context,74,73)?,
        base_case("second_key_pair",3,[85;64],91,92)?,
        base_case("first_context_byte",1,first,73,74)?,
        base_case("context_zero",1,[0;64],73,74)?,
        base_case("generation_zero",0,context,73,74)?,
        base_case("generation_above_i64",1u64<<63,context,73,74)?,
        base_case("generation_u64_max",u64::MAX,context,73,74)?];
    for (label,field) in [("witness","witness_spki"),("writer","writer_spki")] {
        for (suffix,how) in [("truncated",0),("appended",1),("der_prefix",2)] {
            rows.push(mutated(&format!("{label}_{suffix}"),&base,field,how)?);
        }
    }
    rows.push(base_case("identity_not_separated",1,context,73,73)?);
    let mut both=mutated("witness_before_writer",&base,"witness_spki",2)?;
    let mut wrong=bytes(&both,"writer_spki")?;wrong[0]^=1;
    both["writer_spki"]=json!(hex::encode(wrong));rows.push(both.clone());
    both["case"]=json!("context_before_der");both["context"]=json!(hex::encode([0;64]));rows.push(both);
    let equal=base_case("writer_der_before_separation",1,context,73,73)?;
    rows.push(mutated("writer_der_before_separation",&equal,"writer_spki",2)?);
    rows.push(base_case("generation_before_identity",0,context,73,73)?);
    rows.push(pin_case("writer_pin_matches",73,74,74)?);
    rows.push(pin_case("writer_pin_mismatch",73,74,75)?);
    rows.push(pin_case("second_writer_pin_matches",91,92,92)?);
    rows.push(pin_case("second_writer_pin_mismatch",91,92,73)?);
    require(rows.len()==27,"fixed semantic corpus census")?;
    save(&output.join("cases.json"),&json!({
        "schema":"trnm.generation-witness-binding-inputs.v15","cases":rows,
        "public_deterministic_fixture_keys":true,"oracle_results_included":false,
        "actual_original_key_provisioning":true,"production_authority_pins":false}))?;
    Ok(())
}
fn original_error(error:&dyn std::error::Error,witness:&[u8],writer:&[u8])->AnyResult<(u32,String)> {
    let message=error.to_string();
    let code=match message.as_str() {
        "GENERATION_WITNESS_CONTEXT"=>101,
        "PQ_WITNESS_IDENTITY_SEPARATION"=>104,
        _ if message.starts_with("PQ_WITNESS_CRYPTO:")=>{
            // Use actual original strict-DER helpers to identify which original
            // operand failed; no DER validator or hash implementation is copied.
            if ml_dsa_65_key_id_from_spki(witness).is_err(){102}
            else if ml_dsa_65_key_id_from_spki(writer).is_err(){103}
            else{return Err(io::Error::other(format!("retained verifier failure outside semantic corpus: {message}")).into());}
        }
        _=>return Err(io::Error::other(format!("unmapped original constructor error: {message}")).into()),
    };
    Ok((code,message))
}
fn observe_binding(row:&Value,output:&Path)->AnyResult<Value> {
    let id=text(row,"case")?;
    let context:[u8;64]=bytes(row,"context")?.try_into().map_err(|_|io::Error::other("context extent"))?;
    let generation=number(row,"generation")?;
    let witness=bytes(row,"witness_spki")?;let writer=bytes(row,"writer_spki")?;
    match WitnessBinding::generation_v3(context,generation,&witness,&writer) {
        Err(error)=>{
            let (code,message)=original_error(&error,&witness,&writer)?;
            Ok(json!({"case":id,"op":0,"status":code,"original_error":message,
                "original_generation_constructor":true,"canonical_persisted":false}))
        }
        Ok(binding)=>{
            let binding_id=binding.id();
            let witness_id=ml_dsa_65_key_id_from_spki(&witness)
                .map_err(|e|io::Error::other(format!("{e:?}")))?;
            let writer_id=ml_dsa_65_key_id_from_spki(&writer)
                .map_err(|e|io::Error::other(format!("{e:?}")))?;
            let signer=key(u8::try_from(number(row,"witness_seed")?)?)?;
            require(signer.public_spki().as_slice()==witness.as_slice() && signer.public_key_id()==witness_id,
                    "actual original service signer differs from admitted key")?;
            let directory=output.join(id);new_dir(&directory)?;
            let database=directory.join("witness.sqlite");
            let owner=DurableWitness::register_new(&database,binding,
                Checkpoint::new(1,[81;64])?,signer)?;
            require(owner.storage_path()==database.as_path(),"actual original storage path")?;
            drop(owner);
            let db=rusqlite::Connection::open_with_flags(&database,rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY)?;
            let canonical:Vec<u8>=db.query_row(
                "SELECT binding FROM witness_v1 WHERE singleton=1",[],|r|r.get(0))?;
            let count:i64=db.query_row("SELECT count(*) FROM witness_v1",[],|r|r.get(0))?;
            require(count==1 && canonical.len()==4071,"complete original persisted canonical binding")?;
            drop(db);
            fs::write(directory.join("original-canonical.bin"),&canonical)?;
            Ok(json!({"case":id,"op":0,"status":0,
                "binding_id":hex::encode(binding_id),"witness_id":hex::encode(witness_id),
                "writer_id":hex::encode(writer_id),"canonical":hex::encode(canonical),
                "original_generation_constructor":true,"canonical_persisted":true,
                "actual_original_verifier_expansion":true,"actual_original_durable_registration":true}))
        }
    }
}
fn observe_pin(row:&Value)->AnyResult<Value> {
    let id=text(row,"case")?;
    let context:[u8;64]=bytes(row,"context")?.try_into().map_err(|_|io::Error::other("context extent"))?;
    let witness=bytes(row,"witness_spki")?;let writer=bytes(row,"writer_spki")?;
    let expected=ml_dsa_65_key_id_from_spki(&writer)
        .map_err(|e|io::Error::other(format!("{e:?}")))?;
    let custody=key(u8::try_from(number(row,"custody_seed")?)?)?;
    require(bytes(row,"expected_writer_id")?==expected && bytes(row,"actual_writer_id")?==custody.public_key_id(),
            "public fixture IDs differ from actual original key owners")?;
    let binding=WitnessBinding::generation_v3(context,number(row,"generation")?,&witness,&writer)?;
    let (stream,peer)=UnixStream::pair()?;
    let transport=Box::new(ConnectedWitnessTransport::new(stream));
    let (status,error)=match WitnessClient::new(binding,custody,transport) {
        Ok(client)=>{drop(client);(0,None)},
        Err(error)=>{
            let message=error.to_string();
            require(message=="PQ_WITNESS_WRITER_PIN","unexpected original owned-client error")?;
            (105,Some(message))
        }
    };
    drop(peer);
    Ok(json!({"case":id,"op":1,"status":status,"original_error":error,
        "actual_original_client_constructor":true,"actual_owned_signing_key":true,
        "actual_unix_stream_owner":true,"transport_exchanges":0,
        "expected_writer_id":row["expected_writer_id"],"actual_writer_id":row["actual_writer_id"]}))
}
fn oracle(inputs:&Path,output:&Path)->AnyResult<Value> {
    new_dir(output)?;
    let input:Value=serde_json::from_slice(&fs::read(inputs.join("cases.json"))?)?;
    require(input["schema"]=="trnm.generation-witness-binding-inputs.v15" &&
            input["oracle_results_included"]==false,"original fixture schema")?;
    let cases=input["cases"].as_array().ok_or_else(||io::Error::other("cases required"))?;
    require(cases.len()==27,"original semantic corpus census")?;
    let mut rows=Vec::new();
    for row in cases {
        let value=match number(row,"op")? {0=>observe_binding(row,output)?,1=>observe_pin(row)?,
            _=>return Err(io::Error::other("unknown fixture operation").into())};
        rows.push(value);
    }
    let result=json!({"schema":"trnm.generation-witness-binding-original.v15",
        "status":"ORIGINAL_OBSERVED","cases":rows,"actual_original_public_methods":true,
        "candidate_image_loaded":false,"candidate_results_read":false,
        "canonical_source":"actual DurableWitness::register_new persisted SQLite binding row",
        "verifier_expansion_retained":true,"signing_key_custody_retained":true,
        "transport_owner_retained":true,"production_authority_pins":false});
    save(&output.join("result.json"),&result)?;Ok(result)
}
fn main()->AnyResult<()> {
    let args:Vec<_>=env::args_os().collect();
    let mode=args.get(1).and_then(|s|s.to_str()).ok_or_else(||io::Error::other("mode required"))?;
    if mode=="--inputs" {
        require(args.len()==3,"--inputs FRESH_OUTPUT")?;
        inputs(&PathBuf::from(&args[2]))?;
        println!("{}",json!({"input_cases":27,"oracle_results_included":false}));return Ok(());
    }
    require(mode=="--oracle" && args.len()==4,"--oracle INPUTS FRESH_OUTPUT")?;
    let result=oracle(&PathBuf::from(&args[2]),&PathBuf::from(&args[3]))?;
    println!("{}",serde_json::to_string(&result)?);Ok(())
}
