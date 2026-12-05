import queue
import time
import tkinter as tk
import unittest
from unittest.mock import Mock, patch

from ciel import CielApp, extract_answer


class ChatLifecycleTest(unittest.TestCase):
    def setUp(self):
        self.app = CielApp.__new__(CielApp)
        self.clock = tk.Tcl()
        self.app.root = Mock(wraps=self.clock)
        self.app.root.withdraw = Mock()
        self.app.root.deiconify = Mock()
        self.app.root.lift = Mock()
        self.app.root.destroy = Mock()
        self.app.busy = True
        self.app.poll_id = None
        self.app.results = queue.Queue()
        self.app.send_button = Mock()
        self.app.append = Mock()
        self.app.db = Mock()
        self.app.sprite = Mock()
        self.app.frames = {"working": ["working"], "idle": ["idle"]}
        self.app.step = 0
        self.app.last_activity = time.monotonic()
        self.app.animate_after_id = None
        self.addCleanup(self.cancel_timers)

    def cancel_timers(self):
        for timer in self.clock.call("after", "info"):
            self.clock.after_cancel(timer)

    def test_hide_and_reopen_delivers_once(self):
        app = self.app
        app.show()
        app.hide()
        self.assertIsNone(app.poll_id)
        app.results.put(([], "resposta"))
        app.last_activity = time.monotonic() - 11
        finished = tk.BooleanVar(master=self.clock)
        self.clock.after(350, finished.set, True)
        self.clock.call("vwait", str(finished))
        self.assertFalse(app.busy)
        app.sprite.configure.assert_called_with(image="idle")
        self.assertFalse(self.clock.call("after", "info"))
        for _ in range(4):
            app.show()
            app.hide()
        app.show()
        self.assertEqual(len(self.clock.call("after", "info")), 1)
        app.append.assert_called_once_with("Ciel", "resposta")
        self.assertEqual(app.history, [{"role": "assistant", "content": "resposta"}])

    def test_exit_cancels_pending_callback(self):
        self.app.show()
        self.assertEqual(len(self.clock.call('after', 'info')), 2)
        self.app.close()
        self.assertFalse(self.clock.call("after", "info"))
        self.app.root.destroy.assert_called_once()

    def test_invalid_response_releases_chat(self):
        with patch("ciel.ask_openai", side_effect=ValueError("resposta inválida")):
            self.app.request_answer("test", [])
        self.app.poll()
        self.assertFalse(self.app.busy)
        self.app.send_button.configure.assert_called_with(state="normal")
        self.assertIsNone(self.app.poll_id)
        with self.assertRaises(ValueError):
            extract_answer([])
        self.assertEqual(extract_answer({"output": [None, {"type": "message",
            "content": [None, {"type": "output_text", "text": "ok"}]}]}), "ok")


if __name__ == "__main__":
    unittest.main()
