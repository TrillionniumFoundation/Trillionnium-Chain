"""Original-deadline controls for Darwin's nonreaping exit transition.

Controlled wait/census sequences distinguish pending exit from denied cleanup.
The two integration controls use real local children, not a Darwin kernel claim.
"""
import ctypes
import errno
import os
import signal
import sys
import types
import unittest
from unittest import mock

import ci.bounded_process_current as owner


class Clock:
    def __init__(self):
        self.value = 10.0
        self.sleeps = []
        self.after_sleep = None

    def now(self):
        return self.value

    def sleep(self, duration):
        assert 0 < duration <= .005
        self.sleeps.append(duration)
        self.value += duration
        if self.after_sleep is not None:
            self.after_sleep()


class DarwinExitTransitionTests(unittest.TestCase):
    def status(self, child, *, pid=None, code=None):
        return types.SimpleNamespace(si_pid=child.pid if pid is None else pid,
                                     si_code=os.CLD_EXITED if code is None else code,
                                     si_status=0)

    def observe(self, sequence, *, members=None, size=None, error=0,
                deadline=10.02, reaped_during_sleep=False, platform='darwin'):
        child = types.SimpleNamespace(pid=43210, returncode=None)
        clock, events, observations = Clock(), [], []
        if reaped_during_sleep:
            clock.after_sleep = lambda: setattr(child, 'returncode', 0)
        if members is None:
            members = [child.pid]
        def wait(kind, pid, options):
            self.assertIsNone(child.returncode)
            self.assertEqual((kind, pid, options),
                             (os.P_PID, child.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT))
            item = sequence[min(len(observations), len(sequence) - 1)]
            observations.append(item)
            events.append('wait')
            if isinstance(item, BaseException):
                raise item
            return item(child, clock) if callable(item) else item
        def census(kind, pgid, buffer, capacity):
            self.assertIsNone(child.returncode)
            self.assertEqual((kind, pgid, capacity), (2, child.pid, 8))
            self.assertEqual(ctypes.get_errno(), 0)
            events.append('census')
            for index, pid in enumerate(members[:2]):
                buffer[index] = pid
            ctypes.set_errno(error)
            return len(members) * 4 if size is None else size
        census_call = mock.Mock(side_effect=census)
        with mock.patch.object(owner.sys, 'platform', platform), \
                mock.patch.object(owner.os, 'waitid', side_effect=wait) as wait_call, \
                mock.patch.object(owner.time, 'monotonic', side_effect=clock.now), \
                mock.patch.object(owner.time, 'sleep', side_effect=clock.sleep), \
                mock.patch.object(ctypes, 'CDLL', return_value=types.SimpleNamespace(proc_listpids=census_call)) as load:
            result = owner._darwin_only_exited_leader(child, deadline)
        return result, clock, events, wait_call, census_call, load

    def exited(self, child, clock):
        return self.status(child)

    def test_pending_to_exit_keeps_nonreaping_identity_and_complete_census(self):
        result, clock, events, wait, census, load = self.observe([None, None, self.exited])
        self.assertTrue(result)
        self.assertEqual(wait.call_count, 3)
        self.assertEqual(events, ['wait', 'wait', 'wait', 'census'])
        self.assertEqual(clock.sleeps, [.005, .005])
        census.assert_called_once()
        load.assert_called_once_with('/usr/lib/libproc.dylib', use_errno=True)

    def test_interrupted_then_pending_exit_uses_original_remaining_budget(self):
        result, clock, _, wait, census, _ = self.observe([InterruptedError(), None, self.exited], deadline=10.011)
        self.assertTrue(result)
        self.assertEqual(wait.call_count, 3)
        self.assertLess(clock.value, 10.011)
        self.assertEqual(clock.sleeps, [.005, .005])
        census.assert_called_once()

    def test_pending_or_interrupted_through_deadline_never_loads_census(self):
        for observation in (None, InterruptedError()):
            with self.subTest(observation=type(observation).__name__):
                result, clock, _, wait, census, load = self.observe([observation], deadline=10.012)
                self.assertFalse(result)
                self.assertGreater(wait.call_count, 1)
                self.assertAlmostEqual(clock.value, 10.012)
                self.assertAlmostEqual(sum(clock.sleeps), .012)
                census.assert_not_called()
                load.assert_not_called()

    def test_expired_deadline_does_not_retry_pending_observation(self):
        result, clock, _, wait, census, load = self.observe([None], deadline=9.0)
        self.assertFalse(result)
        wait.assert_called_once()
        self.assertEqual(clock.sleeps, [])
        census.assert_not_called()
        load.assert_not_called()

    def test_exit_observed_only_after_pending_deadline_remains_refused(self):
        def late(child, clock):
            clock.value = 11.0
            return self.status(child)
        result, clock, _, wait, census, load = self.observe([None, late])
        self.assertFalse(result)
        self.assertEqual(wait.call_count, 2)
        self.assertEqual(clock.sleeps, [.005])
        census.assert_not_called()
        load.assert_not_called()

    def test_already_exited_still_allows_immediate_strict_cleanup_proof(self):
        result, clock, _, wait, census, _ = self.observe([self.exited], deadline=9.0)
        self.assertTrue(result)
        wait.assert_called_once()
        census.assert_called_once()
        self.assertEqual(clock.sleeps, [])

    def test_wrong_identity_nonexit_and_wait_error_are_not_retryable(self):
        invalid = [lambda child, clock: self.status(child, pid=child.pid + 1),
                   lambda child, clock: self.status(child, code=-1),
                   OSError(errno.EPERM, 'real wait denial')]
        for observation in invalid:
            with self.subTest(observation=repr(observation)):
                result, clock, _, wait, census, load = self.observe([None, observation])
                self.assertFalse(result)
                self.assertEqual(wait.call_count, 2)
                self.assertEqual(clock.sleeps, [.005])
                census.assert_not_called()
                load.assert_not_called()

    def test_pending_exit_does_not_waive_any_incomplete_or_denied_census(self):
        cases = [dict(members=[]), dict(members=[43211]), dict(members=[0]),
                 dict(members=[43210, 43211]), dict(members=[43210, 43210]),
                 dict(size=-1), dict(size=1), dict(size=3), dict(size=5),
                 dict(size=8), dict(size=12), dict(error=errno.EPERM)]
        for options in cases:
            with self.subTest(options=options):
                result, clock, _, wait, census, _ = self.observe([None, self.exited], **options)
                self.assertFalse(result)
                self.assertEqual(wait.call_count, 2)
                census.assert_called_once()
                self.assertEqual(clock.sleeps, [.005])

    def test_reaped_leader_during_pending_wait_cannot_reuse_identity(self):
        result, clock, _, wait, census, load = self.observe([None, self.exited], reaped_during_sleep=True)
        self.assertFalse(result)
        wait.assert_called_once()
        self.assertEqual(clock.sleeps, [.005])
        census.assert_not_called()
        load.assert_not_called()

    def test_other_platforms_do_not_start_pending_wait(self):
        result, clock, _, wait, census, load = self.observe([None], platform='linux')
        self.assertFalse(result)
        wait.assert_not_called()
        census.assert_not_called()
        load.assert_not_called()
        self.assertEqual(clock.sleeps, [])

    def real_exchange(self, *, extra_member):
        original_classify = owner._darwin_only_exited_leader
        original_waitid, original_clock = os.waitid, owner.time.monotonic
        clock_calls, denied, classified = [], [], []
        def clock():
            now = original_clock()
            clock_calls.append(now)
            return now
        def deny(pid, sig):
            self.assertEqual(sig, signal.SIGKILL)
            denied.append(pid)
            raise PermissionError(errno.EPERM, 'controlled group denial')
        def classify(child, deadline=None):
            self.assertIsNone(child.returncode)
            classified.append((child.pid, deadline))
            count = 0
            def wait(*args):
                nonlocal count
                self.assertIsNone(child.returncode)
                self.assertEqual(args, (os.P_PID, child.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT))
                count += 1
                return None if count == 1 else original_waitid(*args)
            def census(kind, pgid, buffer, capacity):
                self.assertIsNone(child.returncode)
                self.assertEqual((kind, pgid, capacity), (2, child.pid, 8))
                buffer[0] = child.pid
                if extra_member:
                    buffer[1] = child.pid + 1
                return 8 if extra_member else 4
            with mock.patch.object(owner.sys, 'platform', 'darwin'), \
                    mock.patch.object(owner.os, 'waitid', side_effect=wait), \
                    mock.patch.object(ctypes, 'CDLL', return_value=types.SimpleNamespace(proc_listpids=mock.Mock(side_effect=census))):
                return original_classify(child, deadline)
        raised = None
        try:
            with mock.patch.object(owner.time, 'monotonic', side_effect=clock), \
                    mock.patch.object(owner.os, 'killpg', side_effect=deny), \
                    mock.patch.object(owner, '_darwin_only_exited_leader', side_effect=classify):
                with self.assertRaises(PermissionError if extra_member else owner.ProcessFailure) as caught:
                    owner.run_bounded([sys.executable, '-I', '-S', '-c',
                                       'import os;os.write(1,b"x"*5000);os._exit(0)'],
                                      b'', timeout=2, stdout_limit=4096)
                raised = caught.exception
        finally:
            self.assertEqual(len(denied), 1)
            self.assertEqual(classified, [(denied[0], clock_calls[0] + 2)])
            with self.assertRaises(ChildProcessError):
                os.waitpid(denied[0], os.WNOHANG)
        return raised

    def test_real_cap_failure_keeps_prefix_after_proved_pending_cleanup(self):
        failure = self.real_exchange(extra_member=False)
        self.assertEqual(str(failure), 'NATIVE_STDOUT_LIMIT')
        self.assertEqual((failure.returncode, failure.stdout, failure.stderr), (0, b'x' * 4096, b''))
        self.assertTrue(failure.stdout_truncated)

    def test_real_unproved_group_denial_still_raises_after_pending_exit(self):
        failure = self.real_exchange(extra_member=True)
        self.assertEqual(failure.errno, errno.EPERM)


if __name__ == '__main__':
    unittest.main()
