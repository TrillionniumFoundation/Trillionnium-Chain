"""V7 explicit DA manifest/SPKI and public-verifier bridge machine roles.
Actual current raw Cargo sources, bin-only links, static bridge output and
ordinary selected tests required. Historical source evidence is not current.
"""
from __future__ import annotations
from pathlib import Path
from collections import Counter
import re
from hia.platform.node_initialization_successor_v3 import admission as a
SPECS={'manifest': {'path': 'trillionnium/crates/trnm-data-availability/native/manifest_hash32_selfhost.hex', 'archive': {'bytes': 5070, 'sha256': 'c5d615ed06aec35174818f37e4894facb71009f07f1ced7f1a4b03736e5a4cf5'}, 'members': {'fixed_hash32_text.o': {'bytes': 4824, 'sha256': 'dc8c75d94c6e31162f1328ede5427e72d94e70d01049b938f9a61c4bd98a5a38'}}, 'library': 'libtrnm_manifest_hash32_hia.a'}, 'spki': {'path': 'trillionnium/crates/trnm-data-availability/native/pq_public_spki_id_selfhost.hex', 'archive': {'bytes': 186180, 'sha256': 'e4fbee7fb578cf9a120b20280f1c28dd135356ea6abc9035425bdd8200c4d1a3'}, 'members': {'pq_frame_keyid.o': {'bytes': 185936, 'sha256': '138a7d9e74b4cfa67e20511638915375048ad95241c9853048a1a61cfd473a0d'}}, 'library': 'libtrnm_pq_public_spki_id_hia.a'}, 'bridge': {'path': 'trillionnium/crates/trnm-pq-public-verify-bridge/native/pq_public_signature_selfhost.hex', 'archive': {'bytes': 125204, 'sha256': 'b4311a673d47ca6b6383dec282d086172a74a1ee2498a778029a6f5b1641a7e4'}, 'members': {'pq_public_signature.o': {'bytes': 124944, 'sha256': '419b10b61f074338e4fcbae9b58e56f99b34c7efcc9811a13bba95676725e21e'}}, 'library': 'libtrnm_pq_public_signature_verify_hia.a'}}
DA_BUILD='trillionnium/crates/trnm-data-availability/build.rs'
BRIDGE_BUILD='trillionnium/crates/trnm-pq-public-verify-bridge/build.rs'
ORDERED_PATHS={'trillionnium/crates/trnm-data-availability/build.rs': ['hia/platform/fixed_hash32_text_caller_v1/build_static.py', 'hia/src/crypto/fixed_hash32_text.hepta', 'hia/components.json', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'trillionnium/crates/trnm-data-availability/src/cell.rs', 'trillionnium/crates/trnm-data-availability/Cargo.toml', 'trillionnium/crates/trnm-data-availability/src/bin/trnm-cell.rs', 'trillionnium/crates/trnm-data-availability/src/bin/cell_manifest_hash32_native/mod.rs', 'trillionnium/crates/trnm-data-availability/native/manifest_hash32_selfhost.hex', 'hia/platform/pq_spki_id_caller_v1/build_static.py', 'hia/components.json', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'hia/src/crypto/pq_frame.hepta', 'hia/src/crypto/keccak_stream.hepta', 'hia/src/crypto/ml_dsa.hepta', 'hia/src/crypto/ml_dsa_poly.hepta', 'hia/src/crypto/ml_dsa_keygen.hepta', 'hia/src/crypto/sha256_stream.hepta', 'hia/src/crypto/sha512_arena.hepta', 'hia/src/crypto/sha512_stream.hepta', 'trillionnium/Cargo.lock', 'trillionnium/crates/trnm-protocol/src/pq_frame.rs', 'trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs', 'trillionnium/crates/trnm-data-availability/Cargo.toml', 'trillionnium/crates/trnm-data-availability/src/bin/trnm-cell.rs', 'trillionnium/crates/trnm-data-availability/src/bin/cell_pq/mod.rs', 'trillionnium/crates/trnm-data-availability/src/bin/cell_pq_spki_id_native/mod.rs', 'trillionnium/crates/trnm-data-availability/native/pq_public_spki_id_selfhost.hex'], 'trillionnium/crates/trnm-pq-public-verify-bridge/build.rs': ['hia/platform/pq_public_verify_caller_v1/build_static.py', 'hia/components.json', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'hia/src/crypto/pq_auth_verify.hepta', 'hia/src/crypto/ml_dsa.hepta', 'hia/src/crypto/keccak_stream.hepta', 'hia/src/crypto/ml_dsa_poly.hepta', 'trillionnium/Cargo.toml', 'trillionnium/Cargo.lock', 'trillionnium/crates/trnm-protocol/src/pq_frame.rs', 'trillionnium/crates/trnm-protocol/src/crypto_profile.rs', 'trillionnium/crates/trnm-crypto-primitives/Cargo.toml', 'trillionnium/crates/trnm-crypto-primitives/src/lib.rs', 'trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs', 'trillionnium/crates/trnm-crypto-primitives/src/pq_public_verify_observation.rs', 'trillionnium/crates/trnm-data-availability/Cargo.toml', 'trillionnium/crates/trnm-data-availability/src/cell/pq.rs', 'trillionnium/crates/trnm-pq-public-verify-bridge/Cargo.toml', 'trillionnium/crates/trnm-pq-public-verify-bridge/src/lib.rs', 'trillionnium/crates/trnm-pq-public-verify-bridge/native/pq_public_signature_selfhost.hex']}

def verify_artifacts(root,records,expected_map):
    a.require(set(records)==set(SPECS),'exact three DA/bridge native artifact roles differ')
    for role,record in records.items():
        spec=SPECS[role];a.require(set(record)=={'path','encoded','archive','members'} and record['path']==spec['path'],
             'exact current DA/bridge artifact role path differs '+role)
        encoded=a.read_regular(root,spec['path'])[0];raw=bytes.fromhex(encoded.decode('ascii'))
        a.require(a.identity(encoded)==record['encoded']==expected_map[spec['path']]
                  and a.identity(raw)==record['archive']==spec['archive'] and a.archive_members(raw)==record['members']==spec['members'],
                  'exact current native DA/bridge machine archive/member differs '+role)
    return {s['path'] for s in SPECS.values()}

def verify_dynamic_current(root,artifact_records,expected_map,role,loc,report):
    a.require(role in ('da','bridge') and set(loc)=={'producer_root','output','cargo_output'},'exact current DA/bridge dynamic role/locator differs')
    build=DA_BUILD if role=='da' else BRIDGE_BUILD;package=build.rsplit('/',1)[0]
    cp=Path(loc['cargo_output']);cargo=a.read_regular(cp.parent,cp.name)[0]
    a.require(a.identity(cargo)==report['cargo_raw'],'actual current DA/bridge Cargo JSON stream differs')
    rows=[a.json_exact(l.encode()) for l in cargo.decode().splitlines()]
    actual=[x for x in rows if x['reason']=='build-script-executed' and x['package_id']=='path+file://'+loc['producer_root']+'/'+package+'#0.1.0']
    a.require(len(actual)==1 and sum(x['reason']=='build-finished' and x['success'] is True for x in rows)==1
              and len(rows)==report['cargo_record_count'] and dict(Counter(x['reason'] for x in rows))==report['cargo_record_types'],
              'exact current selected DA/bridge Cargo raw records differ')
    selected=actual[0];out=Path(selected['out_dir']).parent/'output'
    libraries=[] if role=='da' else ['static=trnm_pq_public_signature_verify_hia']
    a.require(out==Path(loc['output']) and selected['cfgs']==report['cfgs']==[]
              and sorted(selected['linked_libs'])==sorted(report['linked_libs'])==libraries,
              'current selected DA/bridge exact actual cfg/link scope differs')
    raw=a.read_regular(out.parent,out.name)[0];a.require(a.identity(raw)==report['build_output'],'actual selected DA/bridge build output differs')
    observed=[];links=[];env=set();names=set()
    for line in raw.decode().splitlines():
        x=re.fullmatch(r'cargo::?rerun-if-changed=(.*)',line)
        if x:
            n=a.resolve_rerun(loc['producer_root'],package,x[1]);identity=a.identity(a.read_regular(root,n)[0])
            a.require(n in expected_map and identity==expected_map[n]==a.identity(a.read_regular(Path(loc['producer_root']),n)[0]),
                      'current exact DA/bridge dynamic source drift '+n)
            observed.append({'path':n,**identity});names.add(n)
        x=re.fullmatch(r'cargo::?rustc-link-arg-bin=(.+)=(.+)',line)
        if x:links.append(x.groups())
        x=re.fullmatch(r'cargo::?rerun-if-env-changed=(.*)',line)
        if x:env.add(x[1])
    a.require([x['path'] for x in observed]==ORDERED_PATHS[build] and observed==report['rerun_rows'],
              'current selected DA/bridge exact ordered dynamic source rows differ')
    out_dir=Path(selected['out_dir'])
    if role=='da':
        a.require(len(links)==2 and all(x[0]=='trnm-cell' and Path(x[1]).parent==out_dir for x in links)
                  and {Path(x[1]).name for x in links}=={SPECS[k]['library'] for k in ('manifest','spki')},
                  'both DA native static links must remain exact trnm-cell bin-only')
        a.require({'CARGO_FEATURE_HIA_MANIFEST_HASH32_NATIVE','CARGO_FEATURE_HIA_PQ_PUBLIC_KEY_ID_NATIVE'}<=env,
                  'exact DA selected feature gate environment absent')
        selected_roles=('manifest','spki')
    else:
        a.require(not links and 'CARGO_FEATURE_SELFHOST_LINUX_X64_V1' in env,
                  'exact bridge feature gate/static library scope differs')
        selected_roles=('bridge',)
    for n in selected_roles:
        spec=SPECS[n];arc=out_dir/spec['library'];a.require(a.identity(a.read_regular(arc.parent,arc.name)[0])==spec['archive']==artifact_records[n]['archive'],
              'actual selected DA/bridge OUT_DIR archive bytes differ '+n)
    return names

CURRENT_REPORT='hia/qualification/da-pq-wave12-combined-c6cc-dot/report.json'
INDEPENDENT_REPORT='hia/platform/pq_combined_caller_v7/qualification.json'
CURRENT_CARGO_ROLES={
 'selected-cli-raw':{'trnm-data-availability':'da-cli','trnm-pq-public-verify-bridge':'bridge-cli'},
 'selected-bridge-raw':{'trnm-pq-public-verify-bridge':'bridge-only'},
 'selected-crypto-raw':{'trnm-pq-public-verify-bridge':'bridge-crypto'}}
def verify_current_report(root,scope,expected_map,locators,parent,tree):
    records={n:scope[n] for n in SPECS};names=verify_artifacts(root,records,expected_map)
    rec=scope['report'];a.require(rec['path']==CURRENT_REPORT,'exact current DA public selected combined report path differs')
    raw=a.read_regular(root,CURRENT_REPORT)[0];j=a.json_exact(raw)
    a.require(a.identity(raw)==rec['identity'] and all(j.get(k)==v for k,v in rec['fields'].items())
              and j['schema']=='trnm.da-pq-wave12-combined-c6cc-qualification.v1'
              and j['status']=='PASS_EXPLICIT_DA_PUBLIC_SCOPED' and j['parent_commit']==parent and j['parent_tree']==tree
              and j['ordinary_default_cli']==3 and j['ordinary_selected_all_cli']==6
              and j['ordinary_default_offline_owner']==8 and j['ordinary_selected_offline_owner']==9
              and j['strict_selected_cli'] is True
              and all(j[k] is False for k in ('production_activation','retirement_accepted','whole_node_qualified')),
              'exact current DA public scoped runtime/authority report differs')
    lock='trillionnium/Cargo.lock';a.require(j['cargo_lock']==a.identity(a.read_regular(root,lock)[0])==expected_map[lock],
              'exact final current DA lock differs')
    independent=j['independent_actual_combined'];a.require(independent['path']==INDEPENDENT_REPORT,'exact independently qualified DA public caller report path')
    data=a.read_regular(root,INDEPENDENT_REPORT)[0];v=a.json_exact(data)
    a.require(a.identity(data)=={k:independent[k] for k in ('bytes','sha256')}==expected_map[INDEPENDENT_REPORT]
              and v['schema']=='trnm.pq.combined-public-callers-v7.independent-qualification.v1'
              and v['parent_commit']==parent and v['parent_tree']==tree and v['historical_qualification_relabelled'] is False
              and v['actual_locked_total_top_level_tests']==59 and v['static_wycheproof_cases']=={'accepted':77,'cases':210,'refused':133}
              and v['generated_selected_crypto_cases']==12
              and v['strict_all_three_da_binary_tests_clippy']==v['strict_selected_libraries_clippy']==v['strict_static_signature_test_clippy']=='pass',
              'exact independently actual current DA crypto source qualification differs')
    authority=v['scope_limits'];a.require(all(authority[k] is True for k in ('default_behavior_unchanged','original_forbid_unsafe_preserved','original_rust_owner_mandatory'))
             and all(authority[k] is False for k in ('consensus_authority','final_v7_node_composition_qualified','full_crypto_gate_qualified',
               'm05_transport_final_dynamic_source_gate_qualified_here','network_retained_verifier_or_deadline_changed','private_key_native','production_activation',
               'root_migration_checker_update_qualified_here','selected_fallback','timing_or_side_channel_qualification')),
               'independent actual public observation cannot authorize native/network/production')
    for label,role in (('manifest','manifest'),('spki','spki'),('signature','bridge')):
        x=v['native_archives_fresh'][label];a.require(x['archive']==records[role]['archive'] and x['earlier_archive_byte_identical'] is True,
               'independent actual reemitted native archive machine identity differs '+label)
    sig=v['fresh_differentials']['signature']['receipt'];spki=v['fresh_differentials']['spki']['receipt']
    a.require(sig['cases']==5787 and spki['corpus']==5899
              and {n:r['matched'] for n,r in sig['backends'].items()}=={'direct':5787,'selfhost':5787}
              and {n:r['matched'] for n,r in spki['backend_comparisons'].items()}=={'direct':5899,'selfhost':5899}
              and sig['full_cryptography_gate_qualified'] is False and sig['production_activation'] is False
              and spki['cryptographic_authority_qualified'] is False,
              'independent exact direct/selfhost actual original outcome counts differ')
    a.require(set(v['selected_build_pins'])==set(ORDERED_PATHS) and set(v['source_build_script_identities'])==set(ORDERED_PATHS),
              'independent actual selected source pin rosters differ')
    for build in ORDERED_PATHS:
        a.require(v['source_build_script_identities'][build]==a.identity(a.read_regular(root,build)[0])==expected_map[build],
                  'current exact independently qualified build script differs '+build)
        observed=v['selected_build_pins'][build]
        a.require([x['path'] for x in observed]==ORDERED_PATHS[build],'independent source pins order differs '+build)
        for row in observed:
            n=row['path'];a.require(a.identity(a.read_regular(root,n)[0])==expected_map[n]=={k:row[k] for k in ('bytes','sha256')},
                   'independent current source pin bytes differ '+n)
            names.add(n)
    a.require(set(j['raw_roles'])==set(CURRENT_CARGO_ROLES) and set(locators)=={n for x in CURRENT_CARGO_ROLES.values() for n in x.values()},
              'exact current three Cargo raw role/four actual selected build roster differs')
    for role,packages in CURRENT_CARGO_ROLES.items():
        entry=j['raw_roles'][role];a.require(set(entry['builds'])==set(packages),'actual current selected DA/bridge package build roster differs')
        for package,label in packages.items():
            row=entry['builds'][package];kind='da' if package=='trnm-data-availability' else 'bridge'
            expected_archives={SPECS[n]['library']:SPECS[n]['archive'] for n in (('manifest','spki') if kind=='da' else ('bridge',))}
            expected_bin=[{'archive':SPECS[n]['library'],'bin':'trnm-cell',**SPECS[n]['archive']} for n in ('manifest','spki')] if kind=='da' else []
            a.require(row['archives']==expected_archives and row['bin_native_links']==expected_bin,'actual selected current exact bin/ordinary archive scope differs '+label)
            report={'cargo_raw':entry['raw'],'cargo_record_count':entry['record_count'],'cargo_record_types':entry['reason_counts'],
                    **{k:row[k] for k in ('cfgs','linked_libs','build_output','rerun_rows')}}
            names.update(verify_dynamic_current(root,records,expected_map,kind,locators[label],report))
    return names|{CURRENT_REPORT,INDEPENDENT_REPORT,lock,DA_BUILD,BRIDGE_BUILD}
