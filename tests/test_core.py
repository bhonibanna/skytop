import unittest
import json
from skytop.core import parse_plan, Session, Action
from skytop.model import endpoint_url

class CoreTests(unittest.TestCase):
    def plan(self,a):
        return parse_plan(json.dumps({"reply":"ok","action":a}),100,100)
    def test_click(self):
        self.assertEqual(self.plan({"kind":"click","x":99,"y":0})[1],Action("click",99,0))
    def test_invalid(self):
        for a in [{"kind":"shell"},{"kind":"click","x":100,"y":0},{"kind":"click","x":True,"y":0},{"kind":"type","text":"a\n"}]:
            with self.assertRaises(ValueError): self.plan(a)
    def test_no_action(self):
        self.assertIsNone(self.plan(None)[1])
    def test_stop_invalidates(self):
        s=Session(); g=s.generation
        s.propose(g,Action("click"),None); s.stop()
        self.assertIsNone(s.consume(g))
        self.assertFalse(s.propose(g,Action("click"),None))
    def test_single_use(self):
        s=Session(); g=s.generation
        s.propose(g,Action("click"),None)
        self.assertIsNotNone(s.consume(g))
        self.assertIsNone(s.consume(g))
    def test_endpoint(self):
        self.assertEqual(endpoint_url("http://localhost:11434/v1"),"http://localhost:11434/v1/chat/completions")
        for url in ["http://example.com","https://user:pass@example.com","file:///tmp/a"]:
            with self.assertRaises(ValueError): endpoint_url(url)
