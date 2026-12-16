from unittest import TestCase
from unittest.mock import Mock, patch
from dataclasses import replace
from skytop import calculator as calc
from skytop.desktop import Target


real_target_window = calc.target_window

class CalculatorTests(TestCase):
    def setUp(self):
        self.target = Target(1, 2, (0, 0, 100, 100), 1)
        self.proposal = calc.Proposal(self.target, "4", (1, 4), "0")
        self.button = Mock()
        self.invoke = self.enterContext(patch.object(calc, "invoke"))
        self.resolve = self.enterContext(patch.object(calc, "resolve",
                                     return_value=(self.proposal, self.button)))
        self.enterContext(patch.object(calc, "target_window", return_value=self.target))
        self.stamp = self.enterContext(patch.object(calc.desktop, "last_input", return_value=8))
        self.enterContext(patch.object(calc.time, "sleep"))

    def test_allowlist(self):
        for invalid in ("clear", "4+5", "press MR", "press 11", "press 1\npress 2", "４", ""):
            with self.assertRaises(ValueError):
                calc.parse(invalid)
        self.assertEqual(calc.parse("Press plus"), "+")
        self.assertEqual(calc.parse("7"), "7")

    def test_no_repeat(self):
        self.assertFalse(calc.execute(self.proposal, lambda: False))
        self.invoke.assert_called_once()
        self.assertIs(self.invoke.call_args.args[0], self.button)

    def test_changed_display(self):
        self.resolve.side_effect = [(self.proposal, self.button),
                                    (replace(self.proposal, display="4"), self.button)]
        self.assertTrue(calc.execute(self.proposal, lambda: False))
        self.invoke.assert_called_once()

    def test_replaced_button_or_display(self):
        for changed in (replace(self.proposal, display="5"), replace(self.proposal, expression="3 +"), replace(self.proposal, runtime_id=(3,))):
            with self.assertRaises(InterruptedError):
                calc.execute(changed, lambda: False)
        self.invoke.assert_not_called()

    def test_takeover_and_stop(self):
        self.stamp.side_effect = [8, 9]
        with self.assertRaises(InterruptedError):
            calc.execute(self.proposal, lambda: False)
        with self.assertRaises(InterruptedError):
            calc.execute(self.proposal, lambda: True)
        self.invoke.assert_not_called()

    def test_wrong_package(self):
        with patch.object(calc.inspect_window, "identify", return_value=("Calculator", self.target)), \
             patch.object(calc, "family", return_value="other"), self.assertRaises(RuntimeError):
            real_target_window()

    def test_ambiguous_id(self):
        root = Mock()
        root.FindAll.return_value.Length = 2
        with self.assertRaises(RuntimeError):
            calc.element(root, Mock(), self.target, "num4Button")
        root.FindAll.return_value.GetElement.assert_not_called()

    @patch("skytop.calculator.time.monotonic", side_effect=[0, 6])
    def test_slow_provider_cannot_act(self, clock):
        def delayed(button, permitted):
            if not permitted():
                raise InterruptedError()
            self.fail("Stale invocation")
        self.invoke.side_effect = delayed
        with self.assertRaises(InterruptedError):
            calc.execute(self.proposal, lambda: False)
