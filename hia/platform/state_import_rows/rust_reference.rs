// Appended to an exact captured copy of the complete original M13 lib.rs.
// Actual original row validation / tuple validation / row hashing / Merkle root
// / target rows commitment; no VerifiedExport or finality fixture is created.
fn hia_rowset_u64(raw: &[u8], cursor: &mut usize) -> u64 {
 let end=cursor.checked_add(8).expect("fixture extent");
 let result=u64::from_le_bytes(raw[*cursor..end].try_into().expect("fixture word"));
 *cursor=end;result
}
fn hia_rowset_bytes(raw: &[u8], cursor: &mut usize, n: usize) -> Vec<u8> {
 let end=cursor.checked_add(n).expect("fixture extent");let result=raw[*cursor..end].to_vec();*cursor=end;result
}
fn hia_rowset_status(error: MigrationErrorV0) -> u64 {
 match error {
  MigrationErrorV0::InvalidExportRow | MigrationErrorV0::InvalidTargetRow => 80,
  MigrationErrorV0::ForbiddenAuthorityState => 81,
  MigrationErrorV0::RowsNotStrictlyOrdered => 82,
  MigrationErrorV0::TargetRowsOutOfBounds => 83,
  other => panic!("unexpected actual original row error: {other:?}"),
 }
}
fn main() {
 use std::io::{Read,Write};
 let mut input=Vec::new();std::io::stdin().read_to_end(&mut input).unwrap();assert!(input.len()>=9);
 let mode=input[0];assert!(mode==1 || mode==2);let mut cursor=1;
 let count=hia_rowset_u64(&input,&mut cursor);assert!(count<=MAX_EXPORT_ROWS_V0);
 let mut target=Vec::new();let mut leaves=Vec::new();let mut first_error=None;
 for _ in 0..count {
  let n=usize::try_from(hia_rowset_u64(&input,&mut cursor)).unwrap();
  let k=usize::try_from(hia_rowset_u64(&input,&mut cursor)).unwrap();
  let v=usize::try_from(hia_rowset_u64(&input,&mut cursor)).unwrap();
  let namespace=hia_rowset_bytes(&input,&mut cursor,n);
  let key=hia_rowset_bytes(&input,&mut cursor,k);
  let value=hia_rowset_bytes(&input,&mut cursor,v);
  let computed=ExportRowV0::canonical_digest(&namespace,&key,&value);
  if mode==1 {
   let supplied=Digest32V0(hia_rowset_bytes(&input,&mut cursor,32).try_into().unwrap());
   let row=ExportRowV0 {namespace:namespace.clone(),key:key.clone(),value:value.clone(),row_digest:supplied};
   if first_error.is_none() {first_error=row.validate().err().map(hia_rowset_status);}
  }
  target.push(TargetRowV0 {namespace,key,value});leaves.push(computed);
  if first_error.is_none() {
   let begin=target.len().saturating_sub(2);
   first_error=validate_target_rows_v0(&target[begin..]).err().map(hia_rowset_status);
  }
 }
 assert_eq!(cursor,input.len());
 if first_error.is_none() {first_error=validate_target_rows_v0(&target).err().map(hia_rowset_status);}
 let mut output=Vec::new();output.extend_from_slice(&first_error.unwrap_or(0).to_le_bytes());
 if first_error.is_none() {
  output.extend_from_slice(&merkle_root_v0(&leaves).0);
  let mut ordered=Sha256::new();ordered.update(b"trnm.migration.ordered-rows.v0");
  for leaf in &leaves {ordered.update(leaf.0);}
  output.extend_from_slice(&ordered.finalize());
  output.extend_from_slice(&target_rows_digest_v0(&target).0);
 }
 std::io::stdout().write_all(&output).unwrap();
}
