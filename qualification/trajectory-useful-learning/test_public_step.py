import json
from pathlib import Path
from unittest import TestCase

from checkpoint_transport import identity
from public_step import Trial, append


def trial():
    return Trial(*(identity(["local trial", i]) for i in range(4)))


class StateTests(TestCase):
    def test_only_ordered(self):
        t = trial()
        f = t.request(0, identity("first"), identity("a"))
        g = t.request(1, identity("second"), identity("b"))
        p, _, a = append(t, [], f)
        q, _, b = append(t, [(f, p)], g)
        self.assertEqual((p.generation, q.generation), (0, 1))
        self.assertEqual((a["model"], b["model"]), (t.candidate, t.parent))
        self.assertNotEqual(p.head, q.head)
        with self.assertRaises(ValueError):
            append(t, [], g)
        for row in [f, dict(g, terminal=False), dict(g, index=True), dict(g, evidence=f["evidence"]),
                    dict(g, logical=f["logical"]), dict(g, reward=True)]:
            with self.assertRaises(ValueError):
                append(t, [(f, p)], row)

    def test_process_results(self):
        data = json.loads(Path(__file__).with_name("public_step_results.json").read_bytes())
        self.assertTrue(data["synthetic"])
        final = data["status"]["terminal"]
        self.assertEqual(final["model"], trial().parent)
        self.assertEqual(final["steps"], 2)
        for name in ("reward", "activation", "consensus", "disclosure",
                     "independent_benefit", "execution_authenticated"):
            self.assertIs(final[name], False)
        for i in (0, 1):
            for same in (True, False):
                replies = data["races"][str(i)+("-same" if same else "-different")]
                self.assertEqual(replies, [["applied", i+1], ["duplicate", i+1] if same else ["stale", None]])
            for lost in (True, False):
                row = data["exits"][str(i)+("-unacknowledged" if lost else "-before-cas")]
                self.assertEqual(row, dict(initial=i+lost, final=i+1, response="duplicate" if lost else "applied"))
