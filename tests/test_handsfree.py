import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from skytop import handsfree as hf


def app(name):
    return SimpleNamespace(Name=name, Path="item:"+name)


class Commands(unittest.TestCase):
    def test_apps_and_aliases(self):
        chrome = app("Google Chrome")
        table = hf.vocabulary(hf.catalog([chrome, app("Spotify")]))
        for phrase in ("open chrome", "chrome kholo", "launch google chrome"):
            self.assertEqual(table[phrase], ("installed", chrome))
        self.assertEqual(table["open spotify"][0], "installed")
        self.assertEqual(table["open downloads"][0], "folder")
        self.assertEqual(table["open youtube"][0], "site")
        self.assertEqual(table["scroll down"], ("scroll", "down"))

    def test_never_run_raw_text_or_duplicates(self):
        table = hf.vocabulary(hf.catalog([app(n) for n in ("Foo", "Foo", "Uninstall Paint",
                 "PowerShell", "Bar | open terminal", "Registry Editor", "cmd")]))
        execute = Mock()
        for phrase in ("open foo", "open uninstall paint", "open powershell", "open cmd",
                       "open registry editor", "open chrome.exe", "open notepad & exit"):
            hf.handle("HEARD "+phrase, table, lambda: False, Mock(), execute)
        execute.assert_not_called()

    def test_consecutive_commands_and_cancellation(self):
        table = hf.vocabulary(hf.catalog([]))
        execute = Mock()
        for line in ("HEARD open calculator", "MISS", "HEARD open downloads"):
            self.assertTrue(hf.handle(line, table, lambda: False, Mock(), execute))
        self.assertFalse(hf.handle("HEARD stop listening", table, lambda: False, Mock(), execute))
        self.assertFalse(hf.handle("HEARD open paint", table, lambda: True, Mock(), execute))
        self.assertEqual(execute.call_count, 2)

    def test_browser_session(self):
        from pathlib import Path
        from unittest.mock import patch
        chrome = Path("Google Chrome/chrome.exe")
        commands = hf.vocabulary(dict(hf.catalog([]), chrome=("chrome", None)))
        with patch.object(hf.subprocess, "Popen") as launch:
            execute = hf.BrowserSession(chrome, lambda: False)
            for line in ("HEARD open chrome", "HEARD open youtube"):
                self.assertTrue(hf.handle(line, commands, lambda: False, Mock(), execute))
            self.assertEqual([c.args[0] for c in launch.call_args_list],
                [[str(chrome)], [str(chrome), "--new-tab", hf.SITES["youtube"]]])
            with self.assertRaises(ValueError):
                execute(("site", "file:///unknown"))
            self.assertEqual(launch.call_count, 2)

    def test_raw_levels_use_log_scale_and_clamp(self):
        self.assertEqual(hf.peak_level(0), 0)
        self.assertEqual(hf.peak_level(32768), 100)
        self.assertEqual(hf.peak_level(16384), 90)
        self.assertLess(hf.peak_level(100), hf.peak_level(1000))

    def test_suggestion_cannot_launch(self):
        execute = Mock()
        hf.handle("UNSURE launch chrome", {"launch chrome": ("chrome", None)}, lambda: False, Mock(), execute)
        execute.assert_not_called()
