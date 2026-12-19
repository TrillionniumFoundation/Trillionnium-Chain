"""Emit the V33 local-mutation object for the existing synchronous boundary.

The archive contains one HIA program. Its carrier reuses the separately admitted
V32 streaming fold and mechanical I/O provider; no second SQLite is linked.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
COMPONENT='hia/platform/generation_streaming_local_mutation_v33/mutate.hepta'
FOLD='hia/platform/generation_streaming_prepare_v32/fold.hepta'
PUBLIC='trnm_g33_mutate_step'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository-root',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--backend',choices=('direct','selfhost'),required=True)
    parser.add_argument('--compiler',type=Path)
    parser.add_argument('--compiler-sha256')
    args=parser.parse_args()
    root=args.repository_root.resolve(strict=True)
    output=args.output.resolve(strict=True)
    if not output.is_dir() or any(output.iterdir()):
        raise ValueError('A fresh empty native object output directory is required')
    sys.path.insert(0,str(root))
    from hia.tools import toolchain
    from hia.platform.generation_streaming_prepare_v32.build_static import public_symbols,run
    if Path(toolchain.__file__).resolve(strict=True)!=root/'hia/tools/toolchain.py':
        raise ValueError('Native toolchain was imported from another source root')
    toolchain.pinned_toolchain()
    source=root/COMPONENT
    if source.is_symlink() or source.read_bytes()!=(HERE/'mutate.hepta').read_bytes():
        raise ValueError('The compiled V33 source differs from this producer')
    pins=json.loads((HERE/'v32-inputs.json').read_bytes())['source_sha256']
    if sha((root/FOLD).read_bytes())!=pins[FOLD]:
        raise ValueError('The required full-state fold is not the pinned V32 interface')
    _,inputs=toolchain.compose_source(source)
    captured={path:raw for path,raw in inputs}
    helper=root/'hia/platform/generation_streaming_prepare_v32/build_static.py'
    captured[helper]=helper.read_bytes()
    private_sources={name:(HERE/name).read_bytes() for name in
        ('build_static.py','mutate.hepta','v32-inputs.json')}
    kwargs={}
    if args.backend=='selfhost':
        if args.compiler is None or args.compiler_sha256 is None:
            raise ValueError('Selfhost requires its explicit compiler path and SHA256')
        kwargs={'compiler':str(args.compiler.resolve(strict=True)),
                'compiler_sha256':args.compiler_sha256}
    elif args.compiler is not None or args.compiler_sha256 is not None:
        raise ValueError('A native compiler argument cannot silently select another backend')
    raw_path=output/'mutation-raw.o';final_path=output/'mutation.o'
    receipt,emitted=toolchain.build_native(source,raw_path,kind='object',byte_exports=('f0',),
                                          backend=args.backend,**kwargs)
    exports=public_symbols(raw_path)
    if 'f0' not in exports:raise ValueError('V33 omitted its synchronous byte entry')
    command=['objcopy','--redefine-sym=f0='+PUBLIC]
    command+=['--localize-symbol='+name for name in exports if name!='f0']
    command+=[str(raw_path),str(final_path)]
    run(command)
    if public_symbols(final_path)!=[PUBLIC]:
        raise ValueError('The V33 static object exposed an unexpected symbol')
    archive=output/'libtrnm_generation_local_mutation_v33.a'
    archive_command=['ar','rcsD',str(archive),str(final_path)]
    run(archive_command)
    for path,raw in captured.items():
        if path.is_symlink() or path.read_bytes()!=raw:
            raise ValueError('A composed native input changed during emission')
    for name,raw in private_sources.items():
        if (HERE/name).is_symlink() or (HERE/name).read_bytes()!=raw:
            raise ValueError('The V33 producer changed during emission')
    report={
        'schema':'trnm.hia.generation-streaming-local-mutation-static.v33',
        'status':'NATIVE_STATIC_ARCHIVE_EMITTED_NOT_EXECUTED','backend':args.backend,
        'compiler_receipt':receipt,'emitted':emitted,
        'raw_sha256':sha(raw_path.read_bytes()),'object_sha256':sha(final_path.read_bytes()),
        'archive_sha256':sha(archive.read_bytes()),'public':PUBLIC,
        'normalization_argv':command,'archive_argv':archive_command,
        'source_sha256':{path.relative_to(root).as_posix():sha(raw) for path,raw in captured.items()},
        'producer_sha256':{name:sha(raw) for name,raw in private_sources.items()},
        'fold_dependency':{'source':FOLD,'sha256':pins[FOLD],'entry':'trnm_g32_fold_step'},
        'sqlite_objects_in_archive':0,'native_consumer_integrated':False,'production_activation':False,
    }
    (output/'v33-native-build.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(json.dumps({key:report[key] for key in ('schema','status','backend','public','object_sha256',
        'archive_sha256','native_consumer_integrated','production_activation')},sort_keys=True))


if __name__=='__main__':main()
