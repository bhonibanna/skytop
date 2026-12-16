from unittest import TestCase
from unittest.mock import Mock, patch
from dataclasses import replace
from skytop import local_actions as local, workflow, desktop


class Actions(TestCase):
    def setUp(self):
        target = desktop.Target(1, 2, (0, 0, 20, 20), 1)
        self.step = local.Binding("Edge", local.Edit("title", "Draft"), target, (1,), "Tab", (7,))
        self.value = Mock(CurrentValue="")
        self.value.SetValue.side_effect = lambda text: setattr(self.value, "CurrentValue", text)

    def test_navigation(self):
        self.assertEqual(local.address("https://example.org/path"), "https://example.org/path")
        for url in ("file:///foo", "https://user@example.org/", "https://example.org/?key=123",
                    "javascript:alert(1)", "https://127.0.0.1", "https://-host.com"):
            with self.assertRaises(ValueError):
                local.address(url)

    def test_mixed(self):
        steps = workflow.parse("Edge fill title: First draft, File Explorer down, Notepad insert: Note")
        self.assertEqual(steps[0][1].text, "First draft")
        self.assertEqual(steps[-1], ("Notepad", local.Edit("insert", "Note")))
        for text in ("Edge fill password: secret", "Edge fill search: x\ny", "Excel fill title: ABC",
                     "Notepad insert: " + "x"*121):
            with self.assertRaises(ValueError):
                workflow.parse(text)

    def run_field(self, first, after):
        lookup = Mock(side_effect=[(first, self.value), (after, self.value)])
        local.apply(self.step, lambda: None, lambda _: self.step.target, lookup)

    def test_single_fill_and_readback(self):
        self.run_field(self.step, self.step)
        self.value.SetValue.assert_called_once_with("Draft")
        with self.assertRaises(RuntimeError):
            self.run_field(self.step, self.step)
        self.value.SetValue.assert_called_once()

    def test_changed_tab(self):
        with self.assertRaises(InterruptedError):
            self.run_field(replace(self.step, title="Different"), self.step)
        self.value.SetValue.assert_not_called()

    def test_document_replaced_after_fill(self):
        with self.assertRaises(RuntimeError):
            self.run_field(self.step, replace(self.step, context=(88,)))
        self.value.SetValue.assert_called_once()

    def test_password_or_toolbar(self):
        target = self.step.target
        field = Mock(CurrentControlType=50004, CurrentName="Title", CurrentIsOffscreen=False,
                     CurrentHasKeyboardFocus=True, CurrentIsPassword=True,
                     CurrentNativeWindowHandle=0, CurrentProcessId=2)
        field.GetRuntimeId.return_value = (77,)
        root = Mock(CurrentNativeWindowHandle=1, CurrentIsPassword=False, CurrentProcessId=2)
        for password in (True, False):
            field.CurrentIsPassword = password
            with self.assertRaises(RuntimeError):
                local.field_info(field, lambda _: root, target, "title")

    def test_mixed_execution(self):
        scroll = workflow.Step("Excel", "down", 3, (2,), 0)
        pattern, update = Mock(), Mock()
        lookup = Mock(side_effect=[(scroll, pattern), (replace(scroll, position=10), pattern)])
        with patch.object(local, "apply") as edit:
            workflow.execute((self.step, scroll), lambda: False, update, focus=Mock(),
                             stamp=lambda: 0, lookup=lookup, sleep=lambda _: None)
            edit.assert_called_once()
        self.assertEqual(update.call_count, 2)
