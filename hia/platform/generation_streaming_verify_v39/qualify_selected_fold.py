"""Execute the actual V39 archive with the consumer-selected V34 fold archive."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

from hia.platform.generation_streaming_verify_v39 import qualify_static, qualify_verify
from hia.platform.generation_streaming_bulk_fold_v34 import build_static, qualify_static as fold_reader

need = qualify_static.need
identity = qualify_static.identity


def qualify(output, backend, verify_image, verify_result, verify_result_sha256,
            compiler=None, compiler_sha256=None):
    output = Path(output).resolve(strict=True)
    need(output.is_dir() and not any(output.iterdir()), "A fresh empty selected-fold output is required")
    verify_image, verify_result = Path(verify_image).resolve(strict=True), Path(verify_result).resolve(strict=True)
    before = qualify_static.snapshot()
    old_result_raw = verify_result.read_bytes()
    need(qualify_static.sha(old_result_raw) == verify_result_sha256, "The actual completed V39 receipt differs")
    old = json.loads(old_result_raw)
    need(old['status'] == 'ACTUAL_STATIC_ARCHIVE_NATIVE81_AND_MACHINE_READBACK_PASS'
         and old['backend'] == backend and old['sources_unchanged']
         and old['native_executed'] and old['cases'] == 81 and old['native_calls'] == 17202,
         "An actual same-backend completed V39 static observation is required")
    image_before = identity(verify_image)
    need(image_before == {key: old['archive_linked_readback'][key] for key in ('bytes', 'sha256')},
         "The retained V39 archive image differs from the completed execution")
    need(build_static.PUBLIC == 'trnm_g34_fold_step'
         and build_static.COMPOSED_SHA256 == '6ff351f260fcc97f2ad119718e8b4390500d9b71e05a2bb58b92d60db0860a45'
         and build_static.CORE_SHA256 == '4791b1aad06eb4e9c7dc495a911e91b50bc07e8edb21002b6c039aba98597b63',
         "The consumer-selected checked fold authority differs")
    result = {'schema': 'trnm.v39.selected-checked-fold.v1', 'status': 'RUNNING', 'backend': backend,
              'verify_reemitted': False, 'fold_reemitted': False, 'native_executed': False,
              'original_rust_compared': False, 'rust_consumer_qualified': False,
              'public_node_qualified': False, 'production_activation': False,
              'retained_verify_image': image_before, 'retained_verify_result': identity(verify_result)}
    try:
        directory = output / 'fold'
        directory.mkdir()
        built = build_static.build(ROOT, directory, backend, compiler, compiler_sha256)
        result['fold_build'] = built
        result['fold_reemitted'] = True
        archive = directory / 'libtrnm_generation_bulk_fold_v34.a'
        result['fold_archive_readback'] = fold_reader.object_readback(
            directory, 'fold', build_static.PUBLIC, built['compiler_receipt'], archive)
        linked = fold_reader.bridge(directory, build_static.PUBLIC, archive)
        result['fold_linked_readback'] = linked
        controls = result['fold_archive_readback']['rejected_data_controls'] + linked['rejected_data_controls']
        need(len(controls) == 9 and all(row['rejected'] for row in controls),
             "The actual fold archive/readback mutation controls differ")
        with (output / 'cases.jsonl').open('x') as log:
            def progress(case):
                log.write(json.dumps({'status': 'PASSED', 'case': case}, sort_keys=True) + '\n')
                log.flush()
            def started(name):
                log.write(json.dumps({'status': 'STARTED', 'name': name}, sort_keys=True) + '\n')
                log.flush()
            observed = qualify_verify.observe(verify_image, linked['image'], progress=progress, started_case=started)
        need(len(observed['cases']) == 81 and observed['native_calls'] == 17202,
             "The selected-fold execution does not cover the complete V39 matrix")
        need(observed['cases'] == old['observations']['cases'],
             "The consumer-selected fold changed complete V39 case observations")
        need(identity(verify_image) == image_before and verify_result.read_bytes() == old_result_raw,
             "A retained V39 image or comparison input changed")
        need(identity(Path(linked['image'])) == linked['identity'], "The executed checked fold image changed")
        result.update(status='SELECTED_CHECKED_FOLD_NATIVE81_PASS', cases=81,
                      native_calls=observed['native_calls'], native_executed=True,
                      case_stream=identity(output / 'cases.jsonl'), observations=observed)
    except BaseException as error:
        result.update(status='FAIL', failure=repr(error))
        raise
    finally:
        after = qualify_static.snapshot()
        result['source_before'], result['source_after'] = before, after
        result['sources_unchanged'] = before == after
        if before != after:
            result['status'] = 'FAIL'
        (output / 'result.json').write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
    need(result['status'] == 'SELECTED_CHECKED_FOLD_NATIVE81_PASS', 'The selected-fold source interval changed')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--backend', choices=('direct', 'selfhost'), required=True)
    parser.add_argument('--verify-image', type=Path, required=True)
    parser.add_argument('--verify-result', type=Path, required=True)
    parser.add_argument('--verify-result-sha256', required=True)
    parser.add_argument('--compiler', type=Path)
    parser.add_argument('--compiler-sha256')
    args = parser.parse_args()
    result = qualify(args.output, args.backend, args.verify_image, args.verify_result,
                     args.verify_result_sha256, args.compiler, args.compiler_sha256)
    print(json.dumps({key: result[key] for key in ('status', 'backend', 'cases', 'native_calls',
        'sources_unchanged', 'rust_consumer_qualified', 'public_node_qualified')}))


if __name__ == '__main__':
    main()
