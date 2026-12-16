import json
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch
from skytop import access
from skytop.transport import Transport


class Access(unittest.TestCase):
    def test_local_commands(self):
        self.assertEqual(access.command("Open Notepad.", "Edge"), ("open", "notepad.exe"))
        self.assertEqual(access.command("scroll down", "Edge"), ("steps", (("Edge", "down"),)))
        self.assertEqual(access.command("press plus", "Calculator"), ("calculator", "+"))
        for text in ["open cmd", "open Notepad & exit", "open file.exe", "click pay"]:
            self.assertIsNone(access.command(text, "Edge"))
        with self.assertRaises(ValueError):
            access.command("press enter", "Calculator")

    def test_no_keys_or_config(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "secret", "SKYTOP_API_KEY": "secret",
                                     "CODEX_HOME": "custom", "OPENAI_BASE_URL": "other"}):
            self.assertFalse(set(access.environment()) & {"OPENAI_API_KEY", "SKYTOP_API_KEY",
                                                          "CODEX_HOME", "OPENAI_BASE_URL"})
        args = access.arguments(access.Plan("codex.exe"))
        for flag in ("read-only", "--ignore-user-config", "--ephemeral", "never", "shell_tool"):
            self.assertIn(flag, args)

    def test_rejects_api_key_login_and_partial_or_tool_output(self):
        with patch.object(access.Plan, "validate"), patch.object(access, "invoke",
                return_value=(0, "Logged in using an API key")):
            with self.assertRaises(access.Unavailable):
                access.check(access.Plan("codex.exe"), ".", lambda: False, 10)
        for raw in ('{"type":"item.completed","item":{"type":"command_execution"}}',
                    '{"type":"item.completed","item":{"type":"agent_message","text":"partial"}}'):
            with self.assertRaises(access.Unavailable):
                access.answer(raw)

    def test_image_route_removed_after_request(self):
        folders = []
        def run(args, folder, data, cancelled, deadline):
            if "login" in args:
                self.assertFalse(Path(folder, "frame.png").exists())
                return 0, "Logged in using ChatGPT\n"
            folders.append(folder)
            self.assertEqual(Path(folder, "frame.png").read_bytes(), b"approved")
            self.assertNotIn("private prompt", str(args))
            self.assertIn(b"private prompt", data)
            text = json.dumps({"reply": "correct", "action": None})
            return 0, json.dumps({"type": "item.completed", "item": {
                "type": "agent_message", "text": text}}) + '\n{"type":"turn.completed"}'
        with tempfile.TemporaryDirectory() as d, patch.object(access, "invoke", run):
            path = Path(d, "codex.exe")
            path.touch()
            frame = SimpleNamespace(png=b"approved", width=4, height=6)
            cfg = (access.BASE, access.MODEL, access.Plan(str(path)), "private prompt")
            with Transport() as t:
                self.assertEqual(t.query(cfg, frame, False, lambda: False), ("correct", None))
                with self.assertRaises(InterruptedError):
                    t.query(cfg, frame, False, lambda: True)
                with self.assertRaises(ValueError):
                    t.query(("https://other", *cfg[1:]), frame, False, lambda: False)
        self.assertEqual(len(folders), 1)
        self.assertFalse(Path(folders[0]).exists())

    def test_provider_limit_is_terminal(self):
        with Transport(limit_reply) as t:
            with self.assertRaises(access.Unavailable):
                t.query(("url", "model", "", "ask"), None, False, lambda: False)


def limit_reply(pipe):
    pipe.recv()
    pipe.send(("limit", None))
