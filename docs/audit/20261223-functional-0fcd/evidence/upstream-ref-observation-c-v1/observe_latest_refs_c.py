"""Read current upstream refs and PR metadata without mutating either repository."""
from pathlib import Path
import hashlib
import json
import subprocess
import time

BASE = Path('/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223')
OUT = BASE / 'upstream-ref-observation-c-v1'
ORG = 'TrillionniumFoundation'
EXPECTED = {
    'chain-main': ('Trillionnium-Chain', 'main', '59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88'),
    'chain-hia': ('Trillionnium-Chain', 'feature/chain-hia-native', '8089632b9307882fdade69e20d951bcdcf6d3d15'),
    'hepta-main': ('hepta-private-ci', 'main', '8ff72549f6972c29fa4466e1b77be918ad353b83'),
}


def main():
    OUT.mkdir(mode=0o700)
    commands = []
    report = {'schema': 'chain-functional-upstream-ref-observation-v1', 'status': 'FAIL',
              'started_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
              'github_mutations': 0, 'repository_mutations': 0, 'tests_run': 0}

    def command(name, argv):
        result = subprocess.run(argv, cwd=BASE, capture_output=True, timeout=120)
        for stream in ('stdout', 'stderr'):
            (OUT / (name + '.' + stream)).write_bytes(getattr(result, stream))
        commands.append({'name': name, 'argv': argv, 'returncode': result.returncode,
                         'stdout_bytes': len(result.stdout),
                         'stdout_sha256': hashlib.sha256(result.stdout).hexdigest()})
        if result.returncode != 0:
            raise RuntimeError(name + ' failed; original streams preserved')
        return result.stdout

    try:
        login = command('authenticated-account', ['gh', 'api', 'user', '--jq', '.login']).strip()
        assert login == b'ProfHepta'
        refs = {}
        for label, (repository, branch, expected) in EXPECTED.items():
            value = json.loads(command(label, ['gh', 'api',
                f'repos/{ORG}/{repository}/git/ref/heads/{branch}']))
            assert value['ref'] == 'refs/heads/' + branch and value['object']['type'] == 'commit'
            actual = value['object']['sha']
            refs[label] = {'repository': repository, 'branch': branch,
                           'previous_observation': expected, 'observed_head': actual,
                           'unchanged_since_previous_observation': actual == expected}
            if actual != expected:
                comparison = json.loads(command(label + '-compare', ['gh', 'api',
                    f'repos/{ORG}/{repository}/compare/{expected}...{actual}', '--jq',
                    '{status, ahead_by, behind_by, total_commits, files: [.files[] | {filename,status,changes,additions,deletions}]}']))
                refs[label]['comparison'] = comparison
        pr = json.loads(command('chain-pr949', ['gh', 'api',
            f'repos/{ORG}/Trillionnium-Chain/pulls/949', '--jq',
            '{number,state,draft,merged,mergeable,mergeable_state,head:{ref:.head.ref,sha:.head.sha},base:{ref:.base.ref,sha:.base.sha},html_url,updated_at}']))
        assert pr['number'] == 949
        report.update(status='PASS', refs=refs, pull_request=pr,
                      all_upstream_refs_unchanged=all(row['unchanged_since_previous_observation'] for row in refs.values()))
    except BaseException as error:
        report['error'] = {'type': type(error).__name__, 'message': str(error)}
    finally:
        report['commands'] = commands
        report['finished_utc'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        (OUT / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
        print(json.dumps(report), flush=True)
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
