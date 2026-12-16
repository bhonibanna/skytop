"""User-verified continuations. A guide never authorizes a desktop action."""
from dataclasses import dataclass, field, replace
import json
from concurrent.futures import ThreadPoolExecutor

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


class PlanBlocked(Exception):
    """Fixed local reason safe to display in the trusted status bar."""


def checked_plan(guide, capture, propose, review, valid, retry=False, on_retry=lambda: None):
    """Discard outdated decisions. At most one explicitly consented replacement."""
    def snapshot():
        if not valid():
            raise InterruptedError()
        frame = capture()
        if frame.target != guide.target or not valid():
            raise InterruptedError()
        return frame

    frame = snapshot()
    for attempt in range(2):
        reply, action = propose(frame)
        if not valid():
            raise InterruptedError()
        if action is None:
            return reply, None, frame
        if not guide.permits(action):
            raise PlanBlocked("Repeated edit blocked. Verify the document manually.")
        if action.kind == "type" and frame.insertion is None:
            raise PlanBlocked("Clear the selection, place the caret and ask again.")
        if review is None:
            current = snapshot()
        else:
            # The calling COM thread owns Windows capture. Only text review runs
            # concurrently. Its result can veto the entire task, even on drift.
            with ThreadPoolExecutor(max_workers=1) as pool:
                verdict = pool.submit(review, action)
                current = snapshot()
                if verdict.result() is not True:
                    raise PlanBlocked("Review model declined. No edit available.")
            if current == frame:
                current = snapshot()
        if current == frame:
            return reply, action, frame
        if attempt or not retry:
            raise PlanBlocked("Editor changed. Discarded the proposed edit.")
        on_retry()
        if not valid():
            raise InterruptedError()
        frame = current
