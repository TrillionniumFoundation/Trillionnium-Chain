"""Exhaust all small timestamp boxes at both sides of a retarget."""
from itertools import product
from unittest import TestCase, main
from successor_window import Band, LIMIT, TOP, crossing, observe_clock, project


def reference(seconds):
    target = (1 << 255) - 1
    scores = [0]
    for h in range(1, len(seconds)):
        a = sorted(seconds[max(0, h - 11):h])
        if seconds[h] <= a[len(a) // 2]:
            return None
        if h % 16 == 0:
            dt = max(38, min(seconds[h - 1] - seconds[h - 16], 600))
            target = max(1, min((1 << 255) - 1, (target * dt) // 150))
        scores.append(scores[-1] + 2**256 // (1 + target))
    return scores


class TestWindow(TestCase):
    def test_nominal(self):
        prefix = list(range(100, 450, 10))
        rows = project(prefix, [])
        self.assertEqual([r.target for r in rows], [Band(LIMIT, LIMIT)] * 35)
        for h in range(1, 29):
            self.assertEqual(crossing(rows, h), (h + 6, h + 6, 12))
        self.assertEqual(crossing(rows, 29), (None, None, 12))
        self.assertEqual(rows[-1].clock_floor, (320, 320))
        self.assertEqual(observe_clock(rows[-1], 319), "too-early")
        self.assertEqual(observe_clock(rows[-1], 320), "covered")

    def test_exhaustive_enclosures(self):
        count = 0
        for h in (13, 14, 15, 16, 29, 30, 31, 32):
            prefix = [200 + 5 * k for k in range(h + 1)]
            future = [(prefix[-1] + 13 * k, prefix[-1] + 13 * k + 1) for k in range(1, 10)]
            rows = project(prefix, future)
            bound = crossing(rows, h)
            for suffix in product(*future):
                seconds = prefix + list(suffix)
                scores = reference(seconds)
                self.assertIsNotNone(scores)
                actual = None
                for k in range(h + 1, len(seconds)):
                    self.assertLessEqual(rows[k].cumulative.low, scores[k])
                    self.assertGreaterEqual(rows[k].cumulative.high, scores[k])
                    if actual is None and k - h >= 6 and scores[k] - scores[h] >= bound.work_required:
                        actual = k
                if actual is not None:
                    self.assertIsNotNone(bound.earliest_not_excluded)
                    self.assertLessEqual(bound.earliest_not_excluded, actual)
                if bound.sufficient_if_retained is not None:
                    self.assertIsNotNone(actual)
                    self.assertGreaterEqual(bound.sufficient_if_retained, actual)
                count += 1
        self.assertEqual(count, 4096)

    def test_separate_depth_work_and_clock(self):
        prefix = [500 + 5 * i for i in range(17)] + [580 + 15 * i for i in range(1, 15)]
        future = [(766, 850)] + [(900 + 5 * i,) * 2 for i in range(22)]
        rows = project(prefix, future)
        win = crossing(rows, 30)
        self.assertGreater(win.earliest_not_excluded, 36)
        self.assertGreater(win.sufficient_if_retained, win.earliest_not_excluded)
        self.assertEqual(observe_clock(rows[31], 700), "undetermined")

    def test_domain(self):
        for prefix in ([], [1], [0, True], [0, 0], [1, 0], [TOP, TOP], [-1, 3]):
            with self.assertRaises(ValueError):
                project(prefix, [])
        with self.assertRaises(ValueError):
            project([1, 5], [(9, 8)])


if __name__ == "__main__":
    main()
