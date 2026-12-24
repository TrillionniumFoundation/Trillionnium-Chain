"""V7 public relative receipt locators: raw native emissions stay private.

Only the original compiler receipt output path is projected. Exact object
bytes, actual raw receipt fields and all nested native manifests are verified
before a fresh canonical public binding is rendered. No historical reader is
changed and no missing or unknown absolute locator is accepted.
"""
from __future__ import annotations
from pathlib import Path
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_current_v1 import install_publication as prior
from hia.platform.node_initialization_successor_v6 import rebind as r6

INIT_OUTPUTS={
 'node_init_schema_validation':'node_init_schema_validation.original.o',
 'node_init_guard_validation':'prior-eight/node_init_guard_validation.original.o',
 'node_init_path_validation':'prior-eight/prior-seven/node_init_path_validation.original.o',
 'node_init_marker_validation':'prior-eight/prior-seven/prior-six/node_init_marker_validation.original.o',
 'node_init_cleanup_step':'prior-eight/prior-seven/prior-six/prior-five/node_init_cleanup_step.original.o',
 'node_init_io_step':'prior-eight/prior-seven/prior-six/prior-five/prior-three/node_init_io_step.original.o',
 'node_init_marker_encode':'prior-eight/prior-seven/prior-six/prior-five/prior-three/node_init_marker_encode.original.o',
}
LEVELS=((),('prior_eight_manifest',),('prior_eight_manifest','prior_seven_manifest'),
 ('prior_eight_manifest','prior_seven_manifest','prior_six_manifest'),
 ('prior_eight_manifest','prior_seven_manifest','prior_six_manifest','prior_five_manifest'),
 ('prior_eight_manifest','prior_seven_manifest','prior_six_manifest','prior_five_manifest','prior_three_manifest'))
LEVEL_STEMS=(
 tuple(sorted(INIT_OUTPUTS)),
 ('node_init_cleanup_step','node_init_guard_validation','node_init_io_step','node_init_marker_encode','node_init_marker_validation','node_init_path_validation'),
 ('node_init_cleanup_step','node_init_io_step','node_init_marker_encode','node_init_marker_validation','node_init_path_validation'),
 ('node_init_cleanup_step','node_init_io_step','node_init_marker_encode','node_init_marker_validation'),
 ('node_init_cleanup_step','node_init_io_step','node_init_marker_encode'),
 ('node_init_io_step','node_init_marker_encode'),
)
INIT_FIELDS={level+('build_records',stem,'receipt','output'):INIT_OUTPUTS[stem] for level,stems in zip(LEVELS,LEVEL_STEMS) for stem in stems}
DIRECTORY_FIELDS={('step_receipt','output'):'node_directory_sync_step.original.o'}

def _absolute_string(value):
    # This is a privacy admission, not a replacement matcher. Any unexpected
    # absolute/file URI value stops publication rather than being erased.
    return isinstance(value,str) and (value.startswith(('/','file://','\\')) or
             (len(value)>2 and value[0].isalpha() and value[1]==':' and value[2] in ('/','\\')))

def _strings(value,path=()):
    if type(value) is dict:
        for key,item in value.items():
            a.require(not _absolute_string(key),'absolute manifest mapping key refused')
            yield from _strings(item,path+(key,))
    elif type(value) is list:
        for i,item in enumerate(value):yield from _strings(item,path+(str(i),))
    elif isinstance(value,str):yield path,value

def _parent(obj,field):
    x=obj
    for key in field[:-1]:
        a.require(type(x) is dict and key in x,'exact receipt field path absent')
        x=x[key]
    a.require(type(x) is dict and field[-1] in x,'exact receipt output field absent')
    return x

def project_manifest(raw,folder,fields):
    folder=Path(folder).absolute();a.require(folder.resolve()==folder and folder.is_dir() and not folder.is_symlink(),'actual fresh compiler output directory not canonical')
    original=a.json_exact(raw);projected=a.json_exact(raw)
    absolute={path for path,value in _strings(original) if _absolute_string(value)}
    a.require(absolute==set(fields),'unexpected or missing exact native receipt absolute output field')
    observations=[]
    for key,relative in sorted(fields.items()):
        a.safe_path(relative);record=_parent(original,key);copy=_parent(projected,key);value=record[key[-1]]
        actual=Path(value)
        a.require(actual==folder/relative and actual.is_absolute() and actual.resolve()==actual,
                  'exact native receipt original output locator is not canonical actual artifact')
        artifact=a.read_regular(folder,relative)[0];i=a.identity(artifact)
        a.require(record['schema']=='trnm.hia.selfhost-build.v1' and record['status']=='native_emitted_not_executed' and record['ok'] is True
                and record['artifact_bytes']==i['bytes'] and record['artifact_sha256']==record['object_sha256']==i['sha256'],
                'actual original native receipt artifact bytes/hash/status differs')
        copy[key[-1]]=relative
        observations.append({'field':list(key),'output_relative_to_actual_producer_root':relative,'artifact':i})
    a.require(not any(_absolute_string(value) for _,value in _strings(projected)),'public native receipt still contains absolute locator')
    # Prove the transform is exactly the reviewed leaf fields and reversible
    # within the private raw validation interval. No other receipt value changes.
    restored=prior._json(prior.canonical_json(projected),'public receipt relative projection')
    for key in fields:_parent(restored,key)[key[-1]]=_parent(original,key)[key[-1]]
    a.require(restored==original,'public relative projection modified non-locator authority')
    public=prior.canonical_json(projected)
    return public,{'raw_private_manifest':a.identity(raw),'public_manifest':a.identity(public),'relative_output_fields':observations,
                   'absolute_locator_fields_after':0,'other_fields_preserved_exactly':True}

def project_dual(root,init_dir,directory_dir,files,source_map,callers,self):
    _,historical,elf,directory=prior._modules(root)
    init=files[prior.INIT_NAMES[1]];dmanifest=files[prior.DIRECTORY_NAMES[1]]
    init_public,ip=project_manifest(init,init_dir,INIT_FIELDS)
    dir_public,dp=project_manifest(dmanifest,directory_dir,DIRECTORY_FIELDS)
    a.require(len(ip['relative_output_fields'])==27 and len(dp['relative_output_fields'])==1,'exact 27+1 receipt locator roster differs')
    # Retained original structural/receipt/archive checks on the public
    # representation as well. The original raw native validation already
    # ran over actual compiler output, including all object receipt bytes.
    init_data=prior._json(init_public,'current public relative initialization manifest')
    r6.validate_current_initialization_manifest(root,historical,init_data,source_map,callers)
    iarc,parsed=elf.validate_archive(files[prior.INIT_NAMES[0]],init_data)
    a.require(iarc==prior.read_regular(init_dir,'libtrnm_node_init_io_hia.a') and len(parsed)==9,'public relative initialization archive differs')
    ddata=prior._json(dir_public,'current public relative directory manifest')
    da,dm=directory.validate_directory_archive(files[prior.DIRECTORY_NAMES[0]],ddata)
    a.require(ddata['sources']==source_map and da==prior.read_regular(directory_dir,'libtrnm_node_directory_sync_hia.a') and len(dm)==2,'public relative directory archive/source differs')
    files=dict(files);files[prior.INIT_NAMES[1]]=init_public;files[prior.DIRECTORY_NAMES[1]]=dir_public
    files[prior.INIT_NAMES[2]]=r6.render_current_initialization_binding(root,historical,init_public,source_map).replace(
        b"// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py.",("// Generated by "+self+".").encode(),1)
    files[prior.DIRECTORY_NAMES[2]]=prior.render_directory_binding(dir_public,source_map,directory).replace(
        b"// Generated by hia/platform/node_initialization_current_v1/install_publication.py.",("// Generated by "+self+".").encode(),1)
    projection={'schema':'trnm.node-initialization.public-relative-compiler-receipt-projection.v1',
                'initialization':ip,'directory':dp,'raw_native_validation_preceded_public_projection':True,
                'original_compiler_receipts_retained_privately':True,'actual_machine_archives_changed':False,
                'historical_reader_modified':False,'absolute_locator_fields_after':0}
    return files,projection
