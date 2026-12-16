from dataclasses import replace
import unittest
from unittest.mock import Mock
from skytop import workflow as flow


class Workflow(unittest.TestCase):
    def setUp(self):
        self.a = flow.Step("Edge", "down", 1, (1,), 20)
        self.b = flow.Step("Excel", "up", 2, (2,), 30)
        self.pattern = Mock()
        self.focus = Mock()
        self.update = Mock()

    def execute(self, samples, stamp=lambda: 1, stopped=lambda: False):
        lookup = Mock(side_effect=[(item, self.pattern) for item in samples])
        flow.execute([self.a, self.b], stopped, self.update, focus=self.focus,
                     lookup=lookup, stamp=stamp, sleep=lambda _: None)

    def test_strict_commands(self):
        self.assertEqual(flow.parse("Edge down, File Explorer up"),
                         (("Edge", "down"), ("File Explorer", "up")))
        for text in ("", "Edge click", "Chrome down, Chrome up", "Word up, send",
                     "Chrome up, Word up, PowerPoint down, Excel down, Edge up"):
            with self.assertRaises(ValueError):
                flow.parse(text)

    def test_two_app_sequence(self):
        self.execute([self.a, replace(self.a, position=35), self.b, replace(self.b, position=10)])
        self.assertEqual([c.args for c in self.pattern.Scroll.call_args_list], [(2, 3), (2, 0)])
        self.assertEqual(self.update.call_count, 2)

    def test_wrong_direction_or_replaced_node(self):
        for change in [dict(position=10), dict(runtime=(4,)), dict(target=3)]:
            with self.assertRaises(InterruptedError):
                self.execute([self.a, replace(self.a, **change)])
        self.update.assert_not_called()

    def test_no_retry(self):
        with self.assertRaises(RuntimeError):
            self.execute([self.a]*11)
        self.pattern.Scroll.assert_called_once()
        self.focus.assert_called_once()

    def test_stale_before_scroll(self):
        with self.assertRaises(InterruptedError):
            self.execute([replace(self.a, position=40)])
        self.pattern.Scroll.assert_not_called()

    def test_takeover(self):
        with self.assertRaises(InterruptedError):
            self.execute([self.a], stamp=iter([1, 1, 2]).__next__)
        self.pattern.Scroll.assert_not_called()

    def test_stop_before_focus(self):
        with self.assertRaises(InterruptedError):
            self.execute([], stopped=lambda: True)
        self.focus.assert_not_called()

    def test_discover_unique_or_refuse(self):
        plan = flow.scroll_plan("Scroll Edge down and then scroll Excel up.")
        self.assertEqual(plan, (("Edge", "down"), ("Excel", "up")))
        targets = flow.unique_targets(plan, [("Excel", 2), ("Edge", 1)])
        self.assertEqual([s.target for s in targets], [1, 2])
        for windows in [[("Edge", 1)], [("Excel", 2), ("Edge", 1), ("Edge", 3)]]:
            with self.assertRaises(ValueError):
                flow.unique_targets(plan, windows)

    def test_automatic_scroll_never_plans_edits(self):
        for text in ("scroll Edge down then submit", "scroll Edge down then Edge up",
                     "scroll Word down then Notepad insert: Hello", "scroll unknown down"):
            with self.assertRaises(ValueError):
                flow.scroll_plan(text)

    def test_prepare_stops_on_user_activity(self):
        bind = Mock()
        with self.assertRaises(InterruptedError):
            flow.prepare((self.a, self.b), lambda: False, stamp=Mock(side_effect=[1, 1, 2]),
                         focus=self.focus, bind_step=bind)
        bind.assert_not_called()
