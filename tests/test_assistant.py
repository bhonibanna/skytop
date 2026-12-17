import json
import unittest
from unittest.mock import Mock, patch
from skytop import assistant as a, command_voice as v, inspect_window as screen


class AssistantTests(unittest.TestCase):
    def test_hindi(self):
        for phrase, expected in [("क्रोम खोलो।","open chrome"),("Chrome mein YouTube kholo","open youtube in chrome"),
                                 ("क्रोम में यूट्यूब खोल दो","open youtube in chrome"),
                                 ("समय क्या है?","what time is it"),("सुनना बंद करो","stop listening")]:
            self.assertEqual(a.normalize(phrase), expected)
        self.assertNotEqual(a.normalize("क्रोम मत खोलो"),"open chrome")
        self.assertIsNone(a.intent("don't watch chrome"))

    def test_memory(self):
        vault = Mock()
        saved = a.intent("remember my name is bhawani")
        a.memory(saved.kind,saved.value,vault)
        entry = vault.CredWrite.call_args.args[0]
        self.assertEqual(entry["TargetName"],a.PROFILE)
        self.assertIsInstance(entry["CredentialBlob"],str)
        entry["CredentialBlob"] = entry["CredentialBlob"].encode("utf-16-le")
        vault.CredRead.return_value=entry
        self.assertIn("Bhawani",a.memory("recall",vault=vault))
        a.memory("forget",vault=vault)
        vault.CredDelete.assert_called_once()
        self.assertIsNone(a.intent("remember my password is 123"))
        self.assertIsNone(a.intent("remember my name is abc123"))

    def test_routine_approval(self):
        d = v.Dialogue()
        plan = "open chrome then open notepad"
        self.assertIsNone(d.resolve(plan,10,9)[1])
        self.assertIsNone(d.resolve("confirm search",12,11)[1])
        d.resolve(plan,14,13)
        self.assertIsNone(d.resolve("confirm routine",27,26)[1])
        d.resolve(plan,28,27)
        action=d.resolve("confirm routine",30,29)[1]
        self.assertEqual(action,("routine",("open chrome","open notepad")))
        self.assertIsNone(a.routine("open chrome then delete files"))
        self.assertIsNone(a.routine("do not open chrome and notepad"))
        calls=[]
        table={"open chrome":("chrome",None),"open notepad":("system","notepad.exe")}
        with patch.object(v.time,"sleep"):
            v.launch_steps(action[1],table,lambda:bool(calls),calls.append)
            self.assertEqual(calls,[("chrome",None)])
            with self.assertRaises(ValueError):
                v.launch_steps(action[1],{},lambda:False,calls.append)

    def test_read_only_scope(self):
        self.assertEqual(screen.WatchView("Chrome").app,"Chrome")
        with self.assertRaises(ValueError):
            screen.LiveView("Chrome")
        with self.assertRaises(ValueError):
            screen.WatchView("Unknown")
        self.assertEqual(a.intent("watch word").value,"Word")

    @patch("urllib.request.build_opener")
    def test_no_implicit_context(self, build):
        config=("https://example.org/v1","test","secret",False)
        reply=build.return_value.open.return_value.__enter__.return_value
        reply.read.return_value=b'{"choices":[{"message":{"content":"Open Chrome"}}]}'
        self.assertEqual(a.answer(config,"What is Java?",lambda:False),"Open Chrome")
        req=build.return_value.open.call_args.args[0]
        body=json.loads(req.data)
        self.assertEqual(body["messages"][1],{"role":"user","content":"What is Java?"})
        self.assertNotIn("secret",str(body))
        with self.assertRaises(InterruptedError):
            a.answer(config,"Test",lambda:True)
        build.return_value.open.assert_called_once()

    def test_study_only_saves_approved_labels_and_rechecks(self):
        vault = Mock()
        req = a.intent("save study mode, open chrome and notepad")
        self.assertEqual(req.value,"open chrome and notepad")
        a.study(req.kind,req.value,vault)
        record = vault.CredWrite.call_args.args[0]
        self.assertNotEqual(record["TargetName"],a.PROFILE)
        vault.CredRead.return_value = record
        steps = a.study("start",vault=vault)
        self.assertEqual(steps,("open chrome","open notepad"))
        with patch.object(a,"study",return_value=steps):
            d = v.Dialogue()
            self.assertIsNone(d.resolve("start study mode",1,0)[1])
            self.assertEqual(d.resolve("confirm routine",3,2)[1],("routine",steps))
        record["CredentialBlob"] = "open chrome then run powershell"
        self.assertIsNone(a.study("start",vault=vault))
        self.assertIsNone(a.intent("save study mode open chrome then delete files"))
        a.study("forget_study",vault=vault)
        vault.CredDelete.assert_called_once()
