"""User-verified continuations. A guide never authorizes a desktop action."""
from dataclasses import dataclass, field, replace
import json

MAX_EDITS = 5


@dataclass(frozen=True)
class Guide:
    target: object
    settings: tuple = field(repr=False)
    history: tuple = field(default=(), repr=False)

    def matches(self, target, settings):
        return self.target == target and self.settings == settings and len(self.history) < MAX_EDITS

    def permits(self, action):
        return len(self.history) < MAX_EDITS and action not in self.history

    def advance(self, action, changed):
        if not changed or not self.permits(action) or len(self.history) + 1 >= MAX_EDITS:
            return None
        return replace(self, history=self.history + (action,))

    def instruction(self):
        original = self.settings[2]
        if not self.history:
            return original
        # Only operation kinds are repeated. No previous pixels or text.
        return json.dumps({
            "original_request": original,
            "completed_edit_kinds": [a.kind for a in self.history],
            "next": "Check the current image. Propose one remaining step only if needed. "
                    "Return null action if finished, uncertain or stuck."
        })
