import unittest
from skytop.desktop import await_focus


class FocusTests(unittest.TestCase):
    def run_focus(self, probe, cancelled=lambda: False, activity=lambda: 0, expected=None):
        self.now = 0
        def sleep(seconds):
            self.now += seconds
        return await_focus(probe, cancelled, expected, clock=lambda: self.now,
                           sleep=sleep, activity=activity)

    def test_fast_handoff(self):
        self.assertEqual(self.run_focus(lambda: "editor"), "editor")
        self.assertTrue(.30 <= self.now < .36)

    def test_changing_input_resets_settle(self):
        self.run_focus(lambda: "editor", activity=lambda: int(self.now > .2))
        self.assertGreaterEqual(self.now, .50)

    def test_wrong_editor_cannot_consume_approval(self):
        with self.assertRaises(TimeoutError):
            self.run_focus(lambda: 77, expected=99)

    def test_interruption_while_waiting(self):
        with self.assertRaises(InterruptedError):
            self.run_focus(lambda: None, cancelled=lambda: self.now >= .12)
        self.assertLess(self.now, .17)

    def test_transient_window(self):
        def probe():
            if .15 < self.now < .25:
                raise RuntimeError()
            return 1
        self.run_focus(probe)
        self.assertGreater(self.now, .55)


class DockTests(unittest.TestCase):
    def test_negative_origin_and_taskbar(self):
        from skytop.desktop import dock_corner
        self.assertEqual(dock_corner((-1920, 0, 0, 1040), (500, 180), (-1500, 30)),
                         (-514, 846))

    def test_avoid_click_and_editor(self):
        from skytop.desktop import dock_corner
        work = (0, 0, 1200, 900)
        self.assertEqual(dock_corner(work, (400, 120), (900, 840),
                                     (0, 0, 590, 900)), (786, 14))

    def test_small_display(self):
        from skytop.desktop import dock_corner
        self.assertIsNone(dock_corner((0, 0, 150, 120), (400, 100), (0, 0)))
        self.assertEqual(dock_corner((0, 0, 400, 120), (400, 120), (0, 0)), (0, 0))
