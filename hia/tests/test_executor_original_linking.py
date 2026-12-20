"""Cargo JSON and rustc command controls; these tests do not execute Rust."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.tools import qualify_executor_original as qualifier


def artifact(name, filenames, kind='lib', package=None):
    return {'reason': 'compiler-artifact',
            'package_id': package or 'fixture#'+name+'@1.0.0',
            'target': {'name': name, 'kind': [kind], 'crate_types': [kind]},
            'filenames': [str(path) for path in filenames]}


class CargoLibraryDiscovery(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='trnm-executor-link-test-')
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.target = self.work/'target'
        self.profile = self.target/'debug'
        self.deps = self.profile/'deps'
        self.executor = self.profile/'libtrnm_executor.rlib'
        self.types = self.deps/'libtrnm_types-7fcc731398f5304c.rlib'
        self.events = [
            artifact('serde', [self.deps/'libserde-9a8d1b937236b4c3.rlib',
                               self.deps/'libserde-9a8d1b937236b4c3.rmeta']),
            artifact('trnm_types', [self.types, self.types.with_suffix('.rmeta')]),
            artifact('trnm_executor', [self.executor,
                                      self.deps/'libtrnm_executor-db55e9633c1deb42.rmeta']),
            {'reason': 'build-finished', 'success': True},
        ]

    def raw(self, events=None):
        return ''.join(json.dumps(event)+'\n' for event in
                       (self.events if events is None else events))

    def test_profile_root_rlib_does_not_hide_transitive_deps_directory(self):
        artifacts, directories = qualifier.cargo_link_inputs(self.raw(), self.target)
        self.assertEqual(artifacts, {'trnm_executor': self.executor, 'trnm_types': self.types})
        self.assertEqual(directories, [self.profile, self.deps])
        self.assertNotEqual(directories, [self.executor.parent])

    def test_all_reported_library_outputs_contribute_without_assuming_debug_deps(self):
        other = self.target/'aarch64-unknown-linux-gnu'/'custom-profile'/'reported-libraries'
        macro = self.target/'host-profile'/'macro-artifacts'
        events = self.events[:-1]+[
            artifact('a_dependency', [other/'libdependency-123.rlib', other/'libdependency-123.rmeta']),
            artifact('derive_helper', [macro/'libderive_helper-456.so'], kind='proc-macro'),
            self.events[-1],
        ]
        with (patch.object(Path, 'glob', side_effect=AssertionError('no cache scan')),
              patch.object(Path, 'rglob', side_effect=AssertionError('no cache scan'))):
            _, directories = qualifier.cargo_link_inputs(self.raw(events), self.target)
        self.assertEqual(directories, sorted([self.profile, self.deps, other, macro], key=str))

    def test_repeated_dependency_names_for_distinct_versions_are_not_extern_ambiguity(self):
        events = self.events[:-1]+[
            artifact('syn', [self.deps/'libsyn-v2.rlib'], package='registry#syn@2.0.117'),
            artifact('syn', [self.deps/'libsyn-v3.rlib'], package='registry#syn@3.0.9'),
            self.events[-1],
        ]
        _, directories = qualifier.cargo_link_inputs(self.raw(events), self.target)
        self.assertEqual(directories, [self.profile, self.deps])

    def test_build_script_and_binary_outputs_do_not_add_dependency_directories(self):
        ignored = self.work/'not-a-library'
        events = self.events[:-1]+[
            artifact('build-script-build', [ignored/'build-script-build'], kind='custom-build'),
            artifact('tool', [ignored/'tool'], kind='bin'),
            {'reason': 'build-script-executed', 'out_dir': str(ignored)}, self.events[-1],
        ]
        _, directories = qualifier.cargo_link_inputs(self.raw(events), self.target)
        self.assertEqual(directories, [self.profile, self.deps])

    def test_repeated_required_target_is_refused_even_when_filename_matches(self):
        for different_path in (False, True):
            duplicate = copy.deepcopy(self.events[2])
            if different_path:
                duplicate['package_id'] = 'unexpected#trnm_executor@99.0.0'
                duplicate['filenames'] = [str(self.deps/'libtrnm_executor-other.rlib')]
            events = self.events[:-1]+[duplicate, self.events[-1]]
            with self.subTest(different_path=different_path), self.assertRaisesRegex(
                    AssertionError, 'duplicate or ambiguous'):
                qualifier.cargo_link_inputs(self.raw(events), self.target)

    def test_multiple_rlibs_or_duplicate_filenames_are_refused(self):
        for filename in (self.executor, self.deps/'libtrnm_executor-second.rlib'):
            events = copy.deepcopy(self.events)
            events[2]['filenames'].append(str(filename))
            with self.subTest(filename=filename), self.assertRaises(AssertionError):
                qualifier.cargo_link_inputs(self.raw(events), self.target)

    def test_missing_required_library_or_rlib_is_refused(self):
        events = copy.deepcopy(self.events)
        events[2]['filenames'] = [str(self.executor.with_suffix('.rmeta'))]
        for data in (self.events[:1]+self.events[2:], events):
            with self.assertRaises(AssertionError):
                qualifier.cargo_link_inputs(self.raw(data), self.target)

    def test_missing_failed_or_repeated_build_completion_is_refused(self):
        for events in (self.events[:-1], self.events[:-1]+[{'reason':'build-finished','success':False}],
                       self.events+[self.events[-1]]):
            with self.assertRaises(AssertionError):
                qualifier.cargo_link_inputs(self.raw(events), self.target)

    def test_outside_relative_and_parent_traversal_library_paths_are_refused(self):
        for path in (self.work/'old-cache/libserde.rlib', Path('target/debug/libserde.rlib'),
                     self.target/'debug/../old/libserde.rlib'):
            events = copy.deepcopy(self.events)
            events[0]['filenames'] = [str(path)]
            with self.subTest(path=path), self.assertRaisesRegex(AssertionError, 'outside this build target'):
                qualifier.cargo_link_inputs(self.raw(events), self.target)

    def test_malformed_library_metadata_is_refused(self):
        for field, value in [('target', None), ('filenames', []), ('filenames', 'not a list')]:
            events = copy.deepcopy(self.events)
            events[0][field] = value
            with self.assertRaises(AssertionError):
                qualifier.cargo_link_inputs(self.raw(events), self.target)
        for field, value in [('name', []), ('kind', ['lib', 3])]:
            events = copy.deepcopy(self.events)
            events[0]['target'][field] = value
            with self.assertRaises(AssertionError):
                qualifier.cargo_link_inputs(self.raw(events), self.target)

    def test_compile_command_uses_reported_directories_and_preserves_logs_and_budgets(self):
        # Only subprocess plumbing is mocked. No compiled-Rust result is claimed.
        for path in (self.executor, self.types):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(('fixture artifact '+path.name).encode())
        cargo = subprocess.CompletedProcess(['fixture-cargo'], 0, self.raw(), 'cargo diagnostic\n')
        rustc = subprocess.CompletedProcess(['fixture-rustc'], 0, '', 'rustc diagnostic\n')
        with patch.object(qualifier.subprocess, 'run', side_effect=[cargo, rustc]) as run:
            executable, artifacts = qualifier.compile_original(self.work/'repository', self.work,
                                                                'fixture-cargo', 'fixture-rustc', build_env={'RUSTUP_TOOLCHAIN':'1.95.0','RUSTC':'fixture-rustc'})
        self.assertEqual(executable, self.work/'executor-original')
        self.assertEqual(set(artifacts), {'trnm_executor', 'trnm_types'})
        cargo_call, rustc_call = run.call_args_list
        self.assertIn('--locked', cargo_call.args[0])
        self.assertEqual(cargo_call.kwargs['cwd'], self.work/'repository/trillionnium')
        self.assertEqual(rustc_call.kwargs['cwd'], cargo_call.kwargs['cwd'])
        self.assertEqual(cargo_call.kwargs['env'], rustc_call.kwargs['env'])
        self.assertEqual(cargo_call.kwargs['env']['RUSTUP_TOOLCHAIN'], '1.95.0')
        self.assertEqual(cargo_call.args[0][cargo_call.args[0].index('--profile')+1], 'dev')
        self.assertEqual(cargo_call.kwargs['timeout'], 600)
        self.assertEqual(rustc_call.kwargs['timeout'], 120)
        command = rustc_call.args[0]
        self.assertEqual([command[i+1] for i, value in enumerate(command) if value == '-L'],
                         ['dependency='+str(self.profile), 'dependency='+str(self.deps)])
        self.assertEqual([command[i+1] for i, value in enumerate(command) if value == '--extern'],
                         ['trnm_executor='+str(self.executor), 'trnm_types='+str(self.types)])
        self.assertIn('overflow-checks=yes', command)
        self.assertIn('debug-assertions=yes', command)
        self.assertEqual(json.loads((self.work/'adapter-build.command.json').read_text()), command)
        self.assertEqual((self.work/'cargo-build.jsonl').read_text(), self.raw())
        self.assertEqual((self.work/'cargo-build.stderr').read_text(), 'cargo diagnostic\n')
        self.assertEqual((self.work/'adapter-build.stderr').read_text(), 'rustc diagnostic\n')

    def test_cargo_failure_or_ambiguous_output_never_invokes_rustc(self):
        for status, output in [(1, ''), (0, self.raw(self.events[:-1]+[self.events[2], self.events[-1]]))]:
            result = subprocess.CompletedProcess(['fixture-cargo'], status, output, 'original failure\n')
            with (patch.object(qualifier.subprocess, 'run', return_value=result) as run,
                  self.assertRaises((AssertionError, RuntimeError))):
                qualifier.compile_original(self.work/'repository', self.work, 'fixture-cargo', 'fixture-rustc', build_env={'RUSTUP_TOOLCHAIN':'1.95.0','RUSTC':'fixture-rustc'})
            self.assertEqual(run.call_count, 1)
            self.assertEqual((self.work/'cargo-build.stderr').read_text(), 'original failure\n')


class FixedOriginalToolchain(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='trnm-executor-toolchain-test-')
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.repository = self.base/'candidate'
        self.repository.mkdir()
        self.original = self.base/'original'
        (self.original/'trillionnium').mkdir(parents=True)
        self.manifest = b'[toolchain]\nchannel = "1.95.0"\n'
        (self.repository/'rust-toolchain.toml').write_bytes(self.manifest)
        self.bin = self.base/'fixed/bin'
        self.bin.mkdir(parents=True)
        self.tools = {}
        for name in ('cargo','rustc'):
            path = self.bin/name
            path.write_bytes(('unexecuted compiler fixture '+name).encode())
            self.tools[name] = path
        self.rust_version = ('rustc 1.95.0 (fixture)\nrelease: 1.95.0\n'
                             'host: x86_64-unknown-linux-gnu\n')
        environment = patch.dict(os.environ, {}, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        home = patch.object(Path, 'home', return_value=self.base/'test-home')
        home.start()
        self.addCleanup(home.stop)
        runner = patch.object(qualifier.subprocess, 'run', side_effect=self.command)
        self.run = runner.start()
        self.addCleanup(runner.stop)

    def command(self, argv, **kwargs):
        if argv[0] == 'git':
            return subprocess.CompletedProcess(argv, 0, self.manifest, b'')
        if argv[0] == 'fixture-rustup':
            return subprocess.CompletedProcess(argv, 0, str(self.tools[argv[-1]])+'\n', '')
        if argv[0] == str(self.tools['cargo']):
            return subprocess.CompletedProcess(argv, 0, 'cargo 1.95.0 (fixture)\n', '')
        if argv[0] == str(self.tools['rustc']):
            return subprocess.CompletedProcess(argv, 0, self.rust_version, '')
        raise AssertionError('unexpected command')

    def select(self):
        return qualifier.select_original_toolchain(self.repository, self.original, 'fixture-rustup')

    def test_installed_fixed_tools_and_both_subprocess_contexts_are_recorded(self):
        cargo, rustc, env, record = self.select()
        self.assertEqual((cargo,rustc), (str(self.tools['cargo']),str(self.tools['rustc'])))
        self.assertEqual(env['RUSTC'], rustc)
        self.assertEqual(env['RUSTUP_TOOLCHAIN'], '1.95.0')
        self.assertEqual(env['CARGO_BUILD_JOBS'], '1')
        self.assertEqual(record['cargo_profile'], 'dev')
        self.assertEqual(record['cwd'], str(self.original/'trillionnium'))
        self.assertFalse(record['ambient_cargo_config_present'])
        for invocation in self.run.call_args_list[1:]:
            self.assertEqual(invocation.kwargs['cwd'], self.original/'trillionnium')
            self.assertEqual(invocation.kwargs['env']['RUSTUP_TOOLCHAIN'], '1.95.0')
        self.assertEqual(self.run.call_count, 5)

    def test_modified_current_toolchain_policy_is_refused_before_selection(self):
        (self.repository/'rust-toolchain.toml').write_bytes(self.manifest+b'# uncommitted\n')
        with self.assertRaisesRegex(AssertionError, 'manifest differs'):
            self.select()
        self.assertEqual(self.run.call_count, 1)

    def test_floating_channel_never_becomes_the_frozen_compiler(self):
        self.manifest = b'[toolchain]\nchannel = "stable"\n'
        (self.repository/'rust-toolchain.toml').write_bytes(self.manifest)
        with self.assertRaisesRegex(AssertionError, 'manifest differs'):
            self.select()

    def test_ambient_profile_flags_and_compiler_overrides_are_refused(self):
        for name in ('RUSTFLAGS','CARGO_PROFILE_DEV_OPT_LEVEL','RUSTC',
                     'CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUSTFLAGS'):
            with self.subTest(name=name), patch.dict(os.environ, {name:'unbound'}):
                with self.assertRaisesRegex(AssertionError, 'build overrides'):
                    self.select()

    def test_ancestor_cargo_config_never_silently_changes_the_profile(self):
        config = self.original/'.cargo/config.toml'
        config.parent.mkdir()
        config.write_text('[profile.dev]\nopt-level = 3\n')
        with self.assertRaisesRegex(AssertionError, 'config-free'):
            self.select()

    def test_cargo_home_has_one_absolute_interpretation_in_both_contexts(self):
        with patch.dict(os.environ, {'CARGO_HOME':'relative-cache'}):
            with self.assertRaisesRegex(AssertionError, 'absolute declared'):
                self.select()
        explicit = self.base/'declared-cache'
        with patch.dict(os.environ, {'CARGO_HOME':str(explicit)}):
            _,_,env,record = self.select()
        self.assertEqual(env['CARGO_HOME'], str(explicit))
        self.assertEqual(record['explicit_environment']['CARGO_HOME'], str(explicit))

    def test_mixed_compiler_installations_are_refused(self):
        replacement = self.base/'other/bin/rustc'
        replacement.parent.mkdir(parents=True)
        replacement.write_bytes(b'unexecuted other fixture')
        self.tools['rustc'] = replacement
        with self.assertRaisesRegex(AssertionError, 'different installations'):
            self.select()

    def test_actual_rustc_release_and_host_must_match_the_fixed_selection(self):
        for version in ('release: 1.94.0\nhost: x86_64-unknown-linux-gnu\n',
                        'release: 1.95.0\nhost: aarch64-unknown-linux-gnu\n'):
            with self.subTest(version=version):
                self.rust_version = version
                with self.assertRaisesRegex(AssertionError, 'release or host'):
                    self.select()

    def test_missing_installed_fixed_toolchain_is_not_a_source_or_native_result(self):
        original = self.command
        def unavailable(argv, **kwargs):
            if argv[0] == 'fixture-rustup':
                return subprocess.CompletedProcess(argv, 1, '', 'not installed')
            return original(argv, **kwargs)
        self.run.side_effect = unavailable
        with self.assertRaises(qualifier.OriginalToolchainUnavailable):
            self.select()
        self.assertEqual(self.run.call_count, 2)


if __name__ == '__main__':
    unittest.main()
