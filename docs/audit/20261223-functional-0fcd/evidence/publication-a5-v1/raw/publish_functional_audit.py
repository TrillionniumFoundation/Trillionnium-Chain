"""Publish the verified audit branch through the existing ProfHepta gh account.

No PR, workflow dispatch, main merge, policy change, force push or activation.
An evidence-only descendant may reuse A's test evidence only while all captured
compiled inputs and all 58 source-gate inputs remain byte-identical to A.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import subprocess
import time
import traceback

ROOT = Path('/home/qian-qi/chain-audit-0fcd639f67e3-20261223')
EVIDENCE = Path('/home/qian-qi/chain-audit-0fcd639f67e3-evidence-20261223')
CODE = 'a5c88c2d22a23b5a613ad8369684fb3bd09b8362'
BRANCH = 'fix/chain-functional-audit-20261223-0fcd'
AUDIT = 'docs/audit/20261223-functional-0fcd/'
ORIGINS = {'https://github.com/TrillionniumFoundation/Trillionnium-Chain',
           'https://github.com/TrillionniumFoundation/Trillionnium-Chain.git'}


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(path):
    require(path.is_file() and not path.is_symlink(), 'Not a regular file: ' + str(path))
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expected-head', required=True)
    parser.add_argument('--output-label', required=True)
    args = parser.parse_args()
    require(re.fullmatch('[0-9a-f]{40}', args.expected_head), 'Exact HEAD required')
    require(re.fullmatch('[a-z0-9-]+', args.output_label), 'Invalid output label')
    out = EVIDENCE / args.output_label
    out.mkdir(mode=0o700)
    report = {'status': 'FAIL', 'pushed': False, 'published_head': args.expected_head,
              'tests_executed_at': CODE, 'tests_run_by_this_script': False,
              'branch': BRANCH, 'production_activation': False,
              'pr_created': False, 'workflow_dispatched': False}
    env = dict(os.environ)
    require(not any(env.get(k) for k in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_INDEX_FILE')),
            'Unexpected Git worktree/index environment')
    env['GIT_OPTIONAL_LOCKS'] = '0'
    env['GH_HOST'] = 'github.com'

    def save(name, value):
        with (out / name).open('x') as stream:
            json.dump(value, stream, indent=2)
            stream.write('\n')

    def command(name, argv, stdin=None, check=True, timeout=600):
        started = time.monotonic()
        try:
            result = subprocess.run(argv, cwd=ROOT, env=env, input=stdin,
                                    capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired as error:
            (out / (name + '.stdout')).write_bytes(error.stdout or b'')
            (out / (name + '.stderr')).write_bytes(error.stderr or b'')
            save(name + '.json', {'argv': argv, 'timeout': True,
                                  'seconds': time.monotonic() - started})
            raise
        (out / (name + '.stdout')).write_bytes(result.stdout)
        (out / (name + '.stderr')).write_bytes(result.stderr)
        save(name + '.json', {'argv': argv, 'returncode': result.returncode,
                              'seconds': time.monotonic() - started})
        require(not check or result.returncode == 0, name + ' failed; raw output retained')
        return result

    def git(name, *argv, **kwargs):
        return command(name, ['git', '--no-replace-objects', *argv], **kwargs)

    def check_inputs():
        require(git('head-' + str(len(checks)), 'rev-parse', 'HEAD').stdout.strip().decode()
                == args.expected_head, 'HEAD changed')
        require(not git('status-' + str(len(checks)), 'status', '--porcelain=v1',
                        '--untracked-files=all').stdout, 'Worktree is not clean')
        for name, pin in inputs.items():
            actual = identity(ROOT / name)
            require(all(actual[key] == pin[key] for key in ('bytes', 'sha256', 'git_blob')),
                    'Verified input changed: ' + name)
        index = git('index-' + str(len(checks)), 'ls-files', '--stage', '-z').stdout
        checks.append({'input_count': len(inputs), 'index_sha256': hashlib.sha256(index).hexdigest()})

    checks = []
    try:
        command('preflight-before', ['bash', 'scripts/project-preflight.sh', '--dev'])
        require(git('branch', 'branch', '--show-current').stdout.strip().decode() == BRANCH,
                'Unexpected branch')
        origin = git('origin', 'remote', 'get-url', 'origin').stdout.strip().decode()
        require(origin in ORIGINS, 'Unexpected HTTPS repository')
        require(command('github-login', ['gh', 'api', 'user', '--jq', '.login']).stdout.strip()
                == b'ProfHepta', 'Unexpected authenticated GitHub account')
        git('descends-from-tested-code', 'merge-base', '--is-ancestor', CODE, args.expected_head)
        changed = git('changes-from-tested-code', 'diff', '--name-only', '--no-renames',
                      CODE, args.expected_head, '--').stdout.decode().splitlines()
        require(all(name.startswith(AUDIT) for name in changed),
                'A descendant includes changes outside the audit evidence directory')
        native_dir = EVIDENCE / 'final-native-qualification-v3'
        gates_dir = EVIDENCE / 'final-source-gates-a5-v1'
        native = json.loads((native_dir / 'summary.json').read_bytes())
        gates = json.loads((gates_dir / 'summary.json').read_bytes())
        require(identity(native_dir / 'summary.json')['sha256']
                == 'f17d6fa90fe2cf5c62b002aaa53801a82c4637c2fcbd9a41803b732064f56277',
                'Native final summary changed')
        require(identity(gates_dir / 'summary.json')['sha256']
                == 'ba1367b9f3d2cd470d8c669646aa1675f978feb5750b705294c10a282517d095',
                'Source-gate final summary changed')
        require(native['status'] == 'PASS' and native['complete'] and native['all_passed']
                and native['code_head'] == CODE and len(native['stages']) == 18
                and native['source_count'] == 2254 and native['manifest_files'] == 23,
                'Native qualification did not finish on the tested code')
        require(gates['result'] == 'PASS' and gates['observed_head'] == CODE
                and gates['expected_head'] == CODE and gates['tests_executed'] == 98
                and not gates['failed_stages'] and not gates['not_run_stages'],
                '98 source gates did not finish on the tested code')
        before = json.loads((native_dir / 'sources.before.json').read_bytes())
        after = json.loads((native_dir / 'sources.after.json').read_bytes())
        require(before['files'] == after['sources'] and after['unchanged_elf_count'] == 6,
                'Native source interval or six original ELF identities changed')
        inputs = dict(before['files'])
        reviewed = json.loads((gates_dir / 'reviewed-inputs.json').read_bytes())
        require(len(reviewed) == 58, 'Source-gate input roster changed')
        for name, pin in reviewed.items():
            require(name not in inputs or inputs[name] == pin, 'Conflicting source identity')
            inputs[name] = pin
        check_inputs()
        require(identity(EVIDENCE / 'push-workflow-review.json')['sha256']
                == '6fc4dc9e7dbe0aded2b89e6ba9b6bb67e2d0538fcf06a1a60ce818e65c624ea5',
                'Reviewed workflow manifest changed')
        review = json.loads((EVIDENCE / 'push-workflow-review.json').read_bytes())
        require(review['branch'] == BRANCH and not review['matching_push_workflows']
                and review['workflow_count'] == 77, 'Unreviewed push trigger')
        tracked = git('workflow-paths', 'ls-tree', '-r', '--name-only', 'HEAD', '--',
                      '.github/workflows').stdout.decode().splitlines()
        tracked = [name for name in tracked if name.endswith(('.yml', '.yaml'))]
        require(set(tracked) == {row['path'] for row in review['files']}, 'Workflow roster changed')
        for row in review['files']:
            actual = identity(ROOT / row['path'])
            require(actual['bytes'] == row['bytes'] and actual['sha256'] == row['sha256']
                    and row['branch_matches'] is False, 'Workflow source or trigger changed')
        save('input-verification.json', {'inputs': inputs, 'checks': checks,
                                         'evidence_only_changed_paths': changed})
        auth = ['-c', 'credential.helper=', '-c', 'credential.helper=!gh auth git-credential']
        ref = 'refs/heads/' + BRANCH
        remote_before = git('remote-before', *auth, 'ls-remote', '--heads', 'origin', ref).stdout.decode().strip()
        if remote_before:
            rows = remote_before.splitlines()
            require(len(rows) == 1 and rows[0].split()[1] == ref, 'Ambiguous remote branch')
            old = rows[0].split()[0]
            git('fast-forward-check', 'merge-base', '--is-ancestor', old, args.expected_head)
        else:
            old = '0' * 40
        update = f'{ref} {args.expected_head} {ref} {old}\n'.encode()
        command('original-prepush-gate', ['bash', 'scripts/project-preflight.sh',
                                        '--push', 'origin', origin], stdin=update)
        configured = git('configured-hooks', 'config', '--path', '--get', 'core.hooksPath', check=False)
        require(configured.returncode in (0, 1), 'Could not inspect configured hooks')
        hook_path = configured.stdout.decode().strip()
        require(not hook_path or hook_path in ('.githooks', str(ROOT / '.githooks')),
                'Additional hook path requires review; no hook bypass performed')
        default_hook = ROOT / '.git/hooks/pre-push'
        require(not default_hook.exists() or default_hook.read_bytes()
                == (ROOT / '.githooks/pre-push').read_bytes(),
                'Additional default pre-push hook requires review')
        if old != args.expected_head:
            git('push', '-c', 'core.hooksPath=.githooks', *auth, 'push', 'origin',
                'HEAD:' + ref, timeout=1800)
            report['pushed'] = True
        remote_after = git('remote-after', *auth, 'ls-remote', '--heads', 'origin', ref).stdout.decode().strip()
        require(remote_after.split() == [args.expected_head, ref], 'Published ref readback differs')
        check_inputs()
        require(checks[0] == checks[1], 'Source/index changed during publication')
        report.update(status='PASS', remote_verified=True, authenticated_account='ProfHepta',
                      native_code_stages_passed=18, source_code_tests_passed=98,
                      checks=checks, evidence_only_descendant=args.expected_head != CODE)
    except BaseException as error:
        report['error'] = {'type': type(error).__name__, 'message': str(error),
                           'traceback': traceback.format_exc()}
    finally:
        save('publication.json', report)
        print(json.dumps(report, ensure_ascii=False), flush=True)
    return 0 if report['status'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
