include!("fixture.rs");
// Independent generic arithmetic/data specification, not an existing Chain owner.
fn ref_fold(v:u8,flag:bool)->u8 {
 let signed_delta:i16=if flag{17}else{-17};
 (i16::from(v)+signed_delta).rem_euclid(256) as u8
}
fn ref_lt(a:i16,b:i16)->bool { (i32::from(a)-i32::from(b)).is_negative() }
fn ref_f0(i:&[u8],o:&mut[u8],w:&mut[u8])->u64 {
 if i.len()!=1||o.is_empty()||w.is_empty(){return 7;}
 let v=i[0];o[0]=ref_fold(v,true);w[0]=v;0
}
fn main(){run_fixture(ref_fold,ref_lt,ref_f0);}
