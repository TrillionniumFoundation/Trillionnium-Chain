"""Synthetic generic arithmetic/borrowed contract controls; no product owner."""
from dataclasses import replace
import hashlib,json,sys
from pathlib import Path
from hepta.hia_agent_assembly import assemble_program
from hepta import hia_program_llvm as stock
from hepta import hia_program_llvm_byte_probe as old
from hepta import hia_program_llvm_mixed_probe as mixed

d,clang=map(Path,sys.argv[1:]); raw=(d/'generic.hepta').read_bytes(); p=assemble_program(raw)
exports=('fold_u8','lt_i16'); loans=(('f0',64),);targets=(stock.TARGET,stock.TARGET_AARCH64)
assert p.scalar_entrypoints==frozenset(exports)
controls=[]
def refuse(name,call,reason):
    try:call()
    except Exception as e:
        assert reason in str(e),(name,type(e),str(e))
        controls.append({'name':name,'message':str(e)})
    else:raise AssertionError(name+' accepted')
for target in targets:
    emit=lambda **kw:mixed.emit_mixed_probe(p,target=target,borrowed_exports=kw.get('loans',loans),scalar_exports=kw.get('scalars',exports))
    # Existing byte-only admission must still reject this exact unchanged mixed source.
    refuse(target+'/old-byte-only',lambda:old.emit_byte_probe(p,target=target,exports=loans),'probe cannot extend a scalar or nominal export contract')
    legacy=stock.emit_program_llvm(p,target=target)
    assert legacy.exports==exports
    for name,x in [('empty',()),('omitted',('fold_u8',)),('extra',('fold_u8','lt_i16','z')),
                   ('duplicate',('fold_u8','fold_u8','lt_i16')),('unsorted',('lt_i16','fold_u8')),
                   ('mutable',['fold_u8','lt_i16']),('f0-in-scalar',('f0','fold_u8','lt_i16'))]:
        refuse(target+'/'+name,lambda x=x:emit(scalars=x),'complete immutable canonical Core scalar roster required')
    for name,x in [('no-loan',()),('wrong-name',(('fold_u8',64),)),('extra-loan',(('f0',64),('f0',64))),
                   ('mutable-loan',[('f0',64)]),('extent-zero',(('f0',0),)),('extent-too-large',(('f0',(1<<20)+1),)),
                   ('bool-extent',(('f0',True),))]:
        refuse(target+'/'+name,lambda x=x:emit(loans=x),'exact immutable single f0 borrowed roster required')
    multi=assemble_program(raw+b'\nfn pair(a:u64,b:u64) -> (u64,u64) effects(read,write,trap) entry(entry)\nblock entry(a:u64,b:u64)\n  ret(a,b)\nend\n')
    assert 'pair' in multi.scalar_entrypoints
    refuse(target+'/multi-return',lambda:mixed.emit_mixed_probe(multi,target=target,borrowed_exports=loans,scalar_exports=('fold_u8','lt_i16','pair')),'scalar contract not representable as one C result')
    # Alter source only in independent synthetic negative; original generic source untouched.
    prefix,rest=raw.split(b'\n',1); first,tail=rest.split(b'fn fold_u8',1)
    reordered=assemble_program(prefix+b'\nfn fold_u8'+tail+first)
    refuse(target+'/f0-not-first',lambda:mixed.emit_mixed_probe(reordered,target=target,borrowed_exports=loans,scalar_exports=exports),'exact first three-loan f0 required')
    from hepta.hia_program import verify_program
    explicit=p.as_dict();explicit["exports"]=["fold_u8","lt_i16"]
    explicit=verify_program(explicit)
    refuse(target+'/explicit-export-contract',lambda:mixed.emit_mixed_probe(explicit,target=target,borrowed_exports=loans,scalar_exports=exports),'only implicit standalone primitive Core v8 admitted')
    refuse(target+'/nonverified-dict',lambda:mixed.emit_mixed_probe(p.as_dict(),target=target,borrowed_exports=loans,scalar_exports=exports),'immutable VerifiedProgram')
    # The valid but unreachable private owner allocation may not evade whole-module scope.
    alloc=assemble_program(raw+b'\nfn private_alloc(r:readbuf) -> (u32) effects(alloc,trap) entry(entry)\nblock entry(r:readbuf)\n  n:usize = const() {"value":1}\n  b:buffer = buffer.new(n)\n  _ = owner.drop(b)\n  ok:u32 = const() {"value":0}\n  ret(ok)\nend\n')
    assert alloc.scalar_entrypoints==frozenset(exports)
    refuse(target+'/unreachable-owner-allocation',lambda:mixed.emit_mixed_probe(alloc,target=target,borrowed_exports=loans,scalar_exports=exports),'whole module must remain nonallocating primitive scalar/borrowed data')
    ir=emit()
    # Both scalar wrappers must be exact stock lowering text, borrowed wrapper exact
    # reviewed helper for the same Core index and extent (no rewritten guards).
    doc=p.as_dict()
    b=old._ByteEmitter(doc,target,64); original_borrow=b.wrapper(doc['functions'][0],0)
    assert original_borrow in ir.text
    s=stock._Emitter(doc,target,p.scalar_entrypoints,layout='canonical')
    for i,fn in enumerate(doc['functions']):
        wrapper=s.wrapper(fn,i)
        if wrapper:assert wrapper in ir.text
    assert tuple(sorted(s.exports))==exports
    forged=d/(target+'.forged.o')
    refuse(target+'/forged-ir',lambda:mixed.compile_mixed_probe(replace(ir,text=ir.text+'\n; forged'),program=p,output=forged,clang=str(clang)),'mixed IR differs from independent regeneration');assert not forged.exists()
    refuse(target+'/forged-export',lambda:mixed.compile_mixed_probe(replace(ir,exports=('f0',)),program=p,output=forged,clang=str(clang)),'mixed IR differs from independent regeneration');assert not forged.exists()
    out=d/(target+'.o'); receipt=mixed.compile_mixed_probe(ir,program=p,output=out,clang=str(clang))
    assert receipt['binary_inventory']['defined']==list(ir.exports) and set(receipt['binary_inventory']['undefined'])<=stock._IMPORTS
    assert receipt['artifact_sha256']==hashlib.sha256(out.read_bytes()).hexdigest()
    (d/(target+'.ll')).write_text(ir.text,encoding='ascii')
    (d/(target+'-compile.json')).write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
    refuse(target+'/already-existing',lambda:mixed.compile_mixed_probe(ir,program=p,output=out,clang=str(clang)),'new output path required')
refuse('unsupported-target',lambda:mixed.emit_mixed_probe(p,target='riscv64-unknown-linux-gnu',borrowed_exports=loans,scalar_exports=exports),'explicit GNU/Linux x86-64 or AArch64 LP64 target required')
assert (d/'generic.hepta').read_bytes()==raw
(d/'strict-controls.json').write_text(json.dumps({'status':'PASS_EXACT_MIXED_GENERIC_ADMISSION_CONTROLS','count':len(controls),'controls':controls,'old_byte_only_refusal_preserved':True,'stock_scalar_wrapper_exact':True,'borrowed_wrapper_exact':True},sort_keys=True,indent=2)+'\n')
print('strict controls',len(controls),'actual x64/ARM object emit; exact stock and old borrowed wrapper')
