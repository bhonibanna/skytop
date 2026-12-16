import json
import unittest
from unittest.mock import Mock
from skytop.conversation import Input, run


class Chat(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.source = Input(self.show)
        self.speaker = Mock()
        self.requests = []
        self.now = 0
        self.capture = Mock(return_value="pixels")
        self.questions = iter(["first", "second", "STOP listening."])

    def show(self, state, text):
        self.events.append((state, text))
        if state == "Listening" and self.source.pending is None:
            self.source.final(next(self.questions))

    def query(self, config, frame, native, cancelled, progress):
        self.requests.append(json.loads(config[-1]))
        progress("One. Tw", 1)
        return "One. Two."

    def chat(self, valid=lambda: True):
        def delay(seconds):
            self.now += seconds
        worker = Mock(query=self.query)
        from contextlib import nullcontext
        return run(self.source, lambda: None, self.speaker, self.capture, valid,
                   ("url", "model", "key"), True, self.show,
                   lambda: nullcontext(worker), lambda: self.now, delay)

    def test_context_and_sentence_audio(self):
        self.chat()
        self.assertEqual(self.requests[1]["history"], [["first", "One. Two."]])
        self.assertEqual([c.args for c in self.speaker.Speak.call_args_list],
                         [("One.", 17), ("Two.", 17)] * 2)

    def test_barge_in_during_playback(self):
        def interrupt(_):
            self.source.final("replace")
            return False
        self.speaker.WaitUntilDone.side_effect = interrupt
        self.chat()
        self.assertEqual(len(self.requests), 8)
        self.assertEqual(self.requests[1], {"task": self.requests[0]["task"],
                                           "question": "replace", "history": []})
        self.speaker.Speak.assert_called_with("", 19)

    def test_cut_off_inference(self):
        query = self.query
        def interrupted(*args):
            self.source.final("stop")
            self.assertTrue(args[3]())
            return query(*args)
        self.query = interrupted
        self.chat()
        self.speaker.Speak.assert_called_once_with("", 19)

    def test_staging_never_sends(self):
        self.questions = iter(["Plan edit add a heading"])
        self.assertEqual(self.chat(), "add a heading")
        self.capture.assert_not_called()

    def test_focus_loss_during_capture(self):
        self.chat(lambda: not self.capture.called)
        self.assertFalse(self.requests)

    def test_partial_never_sent(self):
        self.source.show = lambda *_: None
        self.source.partial("unfinished")
        self.show = lambda *_: None
        self.chat()
        self.assertGreaterEqual(self.now, 120)
        self.capture.assert_not_called()

    def test_history_is_bounded(self):
        self.questions = iter(map(str, range(20)))
        self.chat()
        self.assertEqual(len(self.requests), 8)
        self.assertEqual([p[0] for p in self.requests[-1]["history"]], ["4", "5", "6"])

    def test_switch_unwinds_and_preserves_budget(self):
        from contextlib import nullcontext
        from skytop.conversation import Budget, SwitchToText
        budget = Budget(lambda: 0)
        budget.count = 6
        budget.history = [("earlier", "answer")]
        def pump():
            if self.speaker.Speak.called:
                raise SwitchToText()
        def turn(pump):
            run(self.source, pump, self.speaker, self.capture, lambda: True,
                ("url", "name", ""), False, self.show,
                lambda: nullcontext(Mock(query=self.query)), lambda: self.now,
                budget=budget)
        with self.assertRaises(SwitchToText):
            turn(pump)
        self.speaker.Speak.assert_called_with("", 19)
        self.assertEqual(budget.count, 7)
        self.assertEqual(budget.history, [("earlier", "answer")])
        self.source.final("typed correction")
        turn(lambda: None)
        self.assertEqual(budget.count, 8)
        self.assertEqual(self.requests[-1]["question"], "typed correction")
        self.assertEqual(self.requests[-1]["history"], [["earlier", "answer"]])
        self.assertEqual(budget.deadline, 120)

    def test_spoken_scroll_plan_never_reaches_cloud(self):
        self.questions = iter(["Run workflow scroll Edge down then scroll Excel up."])
        self.assertEqual(self.chat(), (("Edge", "down"), ("Excel", "up")))
        self.capture.assert_not_called()

    def test_redirect_keeps_question_but_not_unfinished_reply(self):
        self.questions = iter(["Explain this screen", "stop"])
        def interrupt(_):
            self.source.final("Actually just the title")
            return False
        def wait(_):
            if len(self.requests) == 1:
                return interrupt(_)
            return True
        self.speaker.WaitUntilDone.side_effect = wait
        self.chat()
        self.assertEqual(self.requests[1]["history"], [["Explain this screen", "[interrupted]"]])
        self.speaker.Speak.assert_any_call("", 19)
