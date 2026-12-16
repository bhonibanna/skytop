"""Pure validation and session state; no desktop or network side effects."""
from dataclasses import dataclass
import json
import threading
import time

@dataclass(frozen=True)
class Action:
    kind: str
    x: int = 0
    y: int = 0
    text: str = ""

def parse_plan(raw, width, height):
    def unique(items):
        if len(dict(items)) != len(items):
            raise ValueError("Duplicate key")
        return dict(items)
    obj = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(obj, dict) or set(obj) != {"reply", "action"}:
        raise ValueError("Invalid plan envelope")
    reply = obj["reply"]
    if not isinstance(reply, str) or len(reply) > 2000:
        raise ValueError("Invalid reply")
    a = obj["action"]
    if a is None:
        return reply, None
    if not isinstance(a, dict):
        raise ValueError("Invalid action")
    if a.get("kind") == "click" and set(a) == {"kind", "x", "y"}:
        x, y = a["x"], a["y"]
        if type(x) is int and type(y) is int and 0 <= x < width and 0 <= y < height:
            return reply, Action("click", x, y)
    if a.get("kind") == "type" and set(a) == {"kind", "text"}:
        t = a["text"]
        if isinstance(t, str) and 0 < len(t) <= 500 and t.isascii() and all(32 <= ord(c) < 127 for c in t):
            return reply, Action("type", text=t)
    raise ValueError("Unsupported or invalid action")

class Session:
    def __init__(self):
        self.lock = threading.Lock()
        self.generation = 0
        self.pending = None

    def stop(self):
        with self.lock:
            self.generation += 1
            self.pending = None
            return self.generation

    def propose(self, generation, action, context):
        with self.lock:
            if generation != self.generation:
                return False
            self.pending = (generation, action, context, time.monotonic() + 30)
            return True

    def consume(self, generation):
        with self.lock:
            p, self.pending = self.pending, None
            if p is None or p[0] != generation or generation != self.generation or time.monotonic() > p[3]:
                return None
            return p[1], p[2]
