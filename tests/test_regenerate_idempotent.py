"""One variant per (turn, style): a repeated request must not write a second copy."""
import threading
import time
import unittest

from chatify import server


class RegenerateOnce(unittest.TestCase):
    def setUp(self):
        server._REGENERATE.clear()

    def test_a_second_request_while_writing_waits_and_gets_the_same_variant(self):
        calls = []
        started = threading.Event()
        release = threading.Event()

        def slow():
            calls.append(1)
            started.set()
            release.wait(5)
            return {"answer": "deeper [1]", "id": "turn-2"}

        first = {}
        t1 = threading.Thread(target=lambda: first.update(server._regenerate_once(("u", "t", "deep"), slow)))
        t1.start()
        self.assertTrue(started.wait(5))
        second = {}
        t2 = threading.Thread(target=lambda: second.update(server._regenerate_once(("u", "t", "deep"), slow)))
        t2.start()
        time.sleep(0.2)
        release.set()
        t1.join(5); t2.join(5)
        self.assertEqual(len(calls), 1, "the second request must not build a second variant")
        self.assertEqual(first, second)
        self.assertEqual(first["id"], "turn-2")

    def test_a_repeat_inside_the_window_returns_the_stored_variant(self):
        calls = []
        def build():
            calls.append(1)
            return {"answer": "deeper [1]", "id": "turn-2"}
        a = server._regenerate_once(("u", "t", "deep"), build)
        b = server._regenerate_once(("u", "t", "deep"), build)
        self.assertEqual(a, b)
        self.assertEqual(len(calls), 1)

    def test_a_different_style_or_turn_is_its_own_variant(self):
        calls = []
        def build():
            calls.append(1)
            return {"answer": "x", "id": "turn-%d" % len(calls)}
        server._regenerate_once(("u", "t", "deep"), build)
        server._regenerate_once(("u", "t", "quick"), build)
        server._regenerate_once(("u", "other", "deep"), build)
        self.assertEqual(len(calls), 3)

    def test_an_old_result_does_not_block_a_new_one(self):
        calls = []
        def build():
            calls.append(1)
            return {"answer": "x", "id": "turn-%d" % len(calls)}
        server._regenerate_once(("u", "t", "deep"), build)
        key = ("u", "t", "deep")
        server._REGENERATE[key]["at"] -= server.REGENERATE_WINDOW + 1
        server._regenerate_once(key, build)
        self.assertEqual(len(calls), 2)


if __name__ == '__main__':
    unittest.main()
