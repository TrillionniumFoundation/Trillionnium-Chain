"""Positive reader-clock examples and exhaustive small integral interval checks."""
from pathlib import Path
import itertools
import json
import runpy
import unittest

api = runpy.run_path(str(Path(__file__).with_name("confirmation_clock.py")))


def examples():
    cases = 0
    placements = 0
    for submit, begin, end, replay in itertools.combinations_with_replacement(range(7), 4):
        for elapsed in range(end-begin, replay-submit+1):
            for wall in range(1, 9):
                bounds = set()
                for origin in range(submit, begin+1):
                    for clock in range(origin, begin+1):
                        if end <= clock+elapsed <= replay <= origin+wall:
                            bounds.add(origin+wall)
                            placements += 1
                if bounds:
                    prediction = api["span_bounds"](submit, wall, min(begin, replay-elapsed), replay)
                    if sorted(bounds) != list(range(prediction[0], prediction[1]+1)):
                        raise ValueError("origin interval")
                    cases += 1
    return cases, placements


class ClockTest(unittest.TestCase):
    def test_exhaustive_placements(self):
        cases, placements = examples()
        self.assertGreater(cases, 1000)
        self.assertGreater(placements, cases)

    def test_seven_pages(self):
        pages = []
        for i in range(7):
            t = 150 + 100*i
            pages.append(dict(history=[t, t+15, 20, 4],
                              replay=[t+30, t+80, 50, 10, True]))
        projection = dict(last_submit=120, pages=pages, final=[840, 850, 10, 7, 855],
                          credited=True, outer_cpu=110, outer_wall=740,
                          window=api["LIMIT"])
        report = api["account"](projection)
        self.assertEqual(report["outer_end_bounds_ns"], [860,890])
        self.assertEqual(report["post_import_to_marker_ns"], [10,10,5])
        self.assertEqual(report["caller_cpu_ns"]["outside"],5)
        self.assertEqual(report["wall_ns"]["outside"],240)
        self.assertEqual(report["inside_window"]["history_inside_ns"], [140,140])

    def test_native_projection(self):
        ids = [str(i)*64 for i in range(8)]
        context = dict(network="lab", parameters="dev", genesis=ids[0])
        packets = [f"{i:02x}" for i in range(7)]
        submits, history, replay = [], [], []
        for i, packet in enumerate(packets):
            t = 150+100*i
            tip = ids[i+1]
            submits.append(dict(height=i+1, packet_index=i, status="ok", returned_after_window=False,
                                ended_ns=60+i*10, response=dict(value=dict(
                                    active=tip, block=tip, generation=i+1))))
            cursor = dict(after=ids[i], tip=ids[-1])
            history.append(dict(request=cursor, status="ok", returned_after_window=False,
                                started_ns=t, ended_ns=t+15, elapsed_wall_ns=20, client_thread_cpu_ns=4,
                                response=dict(value=dict(**context, **cursor, next=tip,
                                                         packets=[packet], complete=i==6))))
            replay.append(dict(history_call_index=i, prior_after=ids[i], next_after=tip,
                               history_request_ended_ns=t+15, replay_started_ns=t+30,
                               replay_ended_ns=t+80, replay_wall_ns=50, replay_thread_cpu_ns=10,
                               replay_accepted=True, native_import_observation=dict(
                                   packets=[dict(packet_id=list(bytes.fromhex(tip)))])))
        phase = dict(requested_window_ns=api["LIMIT"], honest_submissions=submits,
                     honest_history=history, independent_history_page_replay=replay,
                     business_receive_clock=dict(traffic_epoch_in_observer_ns=20,
                                                 independent_confirmation_in_observer_ns=875),
                     client_confirmed_transactions=1, client_confirmed_before_original_window_end=True,
                     confirmation_ended_ns=855, client_confirmation_latency_ns=845, business_started_ns=10,
                     independent_replay_and_confirmation_wall_ns=740,
                     independent_replay_and_confirmation_cpu_ns=110,
                     independent_final_confirmation_stage=dict(observation_returned=True,
                         confirmation_started_ns=840, confirmation_ended_ns=850,
                         confirmation_wall_ns=10, confirmation_thread_cpu_ns=7),
                     independent_client_confirmation=dict(**context, confirmed=True, finalized=False,
                         execution_authority=False, depth=6, observed_tip=ids[-1], included_block=ids[1]))
        data = dict(**context, phases=[phase], signed_honest_packets=packets,
                    schema="public-v3-signed-confirmation-pressure-v1")
        projected = api["project"](json.dumps(data).encode())
        self.assertNotIn("signed_honest_packets", projected)
        measured = api["summarize"](projected)["phases"][0]
        self.assertEqual(measured["imported"],7)
        self.assertEqual(measured["outer_end_bounds_ns"],[860,890])

    def test_missing_cpu_is_unknown(self):
        self.assertIsNone(api["cpu_difference"](100, [4, None, 10]))

    def test_clipping(self):
        for limit in range(7):
            for start in range(7):
                for length in range(7):
                    observed = sum(t < limit for t in range(start, start+length))
                    self.assertEqual(api["clipped"](start, start+length, limit), observed)


if __name__ == "__main__":
    unittest.main()
