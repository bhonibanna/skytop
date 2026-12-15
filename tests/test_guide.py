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
