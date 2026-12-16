"""Fresh two-backend native Linux I/O qualification on ordinary Unix sockets."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from hia.platform.generation_witness_linux_io_v26.build import build, identity, sources, need
from hia.platform.generation_witness_linux_io_v26.worker import SCENARIOS


def qualify(output):
    output = Path(output)
    need(output.is_absolute() and output.resolve() == output and not output.exists()
         and not output.is_relative_to(ROOT), 'Fresh external qualification output required')
    output.mkdir(parents=True, mode=0o700)
    before = sources()
    report = {'schema':'trnm.witness-linux-io-qualification.v26','status':'FAIL',
        'backends':[], 'executions':[], 'runtime_c_carrier':False,
        'host_physical_callback':False, 'whole_chain_native':False,
        'owned_authentication_qualified':False, 'production_activation':False,
        'clock_scope':'actual immutable constructor epoch',
        'physical_reply_scope':'complete physical bytes remain unauthenticated'}
    try:
        need(not sys.flags.optimize and not os.environ.get('PYTHONOPTIMIZE'),
             'Ordinary Python validation required')
        for backend in ('selfhost','direct'):
            image, built = build(backend, output/backend)
            report['backends'].append({'backend':backend, 'build_path':backend+'/build.json',
                                      'image_identity':identity(image)})
            for scenario in SCENARIOS:
                stem = backend+'-'+scenario
                payload = {'image':str(image),'sha256':identity(image)['sha256'],
                           'scenario':scenario}
                input_path=output/(stem+'.stdin.json')
                input_path.write_text(json.dumps(payload,sort_keys=True)+'\n')
                command=[sys.executable,'-I','-S','-B',str(HERE/'worker.py')]
                row={'backend':backend,'scenario':scenario,'argv':command,
                     'input':{'path':input_path.name,**identity(input_path)}}
                began=time.monotonic()
                stdout=stderr=b''
                try:
                    result=subprocess.run(command,input=input_path.read_bytes(),cwd=ROOT,
                                          capture_output=True,timeout=15)
                    stdout,stderr=result.stdout,result.stderr
                    row.update(returncode=result.returncode,timed_out=False)
                except subprocess.TimeoutExpired as error:
                    stdout,stderr=error.stdout or b'',error.stderr or b''
                    row.update(returncode=None,timed_out=True)
                    raise
                finally:
                    row['elapsed_seconds']=time.monotonic()-began
                    for name,data in (('stdout',stdout),('stderr',stderr)):
                        path=output/(stem+'.'+name+'.raw');path.write_bytes(data)
                        row[name]={'path':path.name,**identity(path)}
                    report['executions'].append(row)
                result.check_returncode()
                observed=json.loads(stdout)
                need(observed['status']=='PASS' and observed['actual_native_execution'] is True
                     and observed['sealed_memfd'] is True and not stderr,
                     'Independent native worker did not qualify')
                row['observed']=observed
        need(sources()==before,'Source interval changed during native execution')
        report.update(status='PASS',sources=before,source_interval_unchanged=True,
                      actual_socket_execution_qualified=True,ordinary_exchanges=12,
                      source_implementation='HIA-emitted ISA object with independent assembly reference')
    except BaseException as error:
        report['error']=repr(error)
        (output/'failure.txt').write_text(traceback.format_exc())
        raise
    finally:
        (output/'qualification.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    report=qualify(args.output)
    print(json.dumps({k:report[k] for k in ('status','ordinary_exchanges',
          'actual_socket_execution_qualified','owned_authentication_qualified',
          'whole_chain_native')},sort_keys=True))
