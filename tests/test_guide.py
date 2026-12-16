import unittest
from skytop.core import Action
from skytop.guide import Guide


class GuideTests(unittest.TestCase):
    settings = ("endpoint", "vision", "do it", True, "review")

    def test_never_continue_unchanged(self):
        self.assertIsNone(Guide(1, self.settings).advance(Action("click"), False))

    def test_repeat_and_target_drift(self):
        action = Action("type", text="private")
        guide = Guide(1, self.settings).advance(action, True)
        self.assertFalse(guide.matches(2, self.settings))
        self.assertFalse(guide.matches(1, ("new", *self.settings[1:])))
        self.assertFalse(guide.permits(action))
        self.assertNotIn("private", guide.instruction())
        self.assertNotIn("private", repr(guide))

    def test_limit(self):
        guide = Guide(1, self.settings)
        for i in range(5):
            self.assertIsNotNone(guide)
            guide = guide.advance(Action("click", x=i), True)
        self.assertIsNone(guide)


class ReplanTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import Mock
        from skytop.desktop import Context
        self.first = Context(1, b"a", 20, 20, 1)
        self.second = Context(1, b"a", 20, 20, 2)
        self.propose = Mock(side_effect=lambda frame: ("reply", Action("click", frame.insertion)))
        self.review = Mock(return_value=True)

    def plan(self, frames, retry=True):
        from skytop.guide import checked_plan
        return checked_plan(Guide(1, ()), iter(frames).__next__, self.propose,
                            self.review, lambda: True, retry)

    def test_default_no_resend(self):
        from skytop.guide import PlanBlocked
        with self.assertRaises(PlanBlocked):
            self.plan([self.first, self.second], False)
        self.propose.assert_called_once()
        self.review.assert_called_once()

    def test_recheck_after_review(self):
        a, b = self.first, self.second
        _, action, frame = self.plan([a, a, b, b, b])
        self.assertEqual(frame, b)
        self.assertEqual(action.x, 2)
        self.assertEqual(self.review.call_count, 2)

    def test_no_third_attempt(self):
        from skytop.guide import PlanBlocked
        with self.assertRaises(PlanBlocked):
            self.plan([self.first, self.second, self.first])
        self.assertEqual(self.propose.call_count, 2)

    def test_no_retry_on_veto(self):
        from skytop.guide import PlanBlocked
        self.review.return_value = False
        with self.assertRaises(PlanBlocked):
            self.plan([self.first]*2)
        self.propose.assert_called_once()

    def test_wrong_window_never_sent(self):
        from dataclasses import replace
        with self.assertRaises(InterruptedError):
            self.plan([replace(self.first, target=2)])
        self.propose.assert_not_called()

    def test_review_overlaps_local_check_and_waits_for_final_capture(self):
        from threading import Event
        from skytop.guide import checked_plan
        started, captured = Event(), Event()
        samples = []
        def review(action):
            started.set()
            return captured.wait(2)
        def capture():
            samples.append(True)
            if len(samples) == 2:
                self.assertTrue(started.wait(2))
                captured.set()
            return self.first
        checked_plan(Guide(1, ()), capture, self.propose, review, lambda: True)
        self.assertEqual(len(samples), 3)
