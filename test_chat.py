import queue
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

    def test_hide_and_reopen_delivers_once(self):
        app = self.app
        for _ in range(4):
            app.show()
            app.hide()
            self.assertFalse(self.clock.call("after", "info"))
        app.results.put(([], "resposta"))
        app.show()
        app.show()
        self.assertEqual(len(self.clock.call("after", "info")), 1)
        finished = tk.BooleanVar(master=self.clock)
        self.clock.after(200, finished.set, True)
        self.clock.call("vwait", str(finished))
        app.append.assert_called_once_with("Ciel", "resposta")
        self.assertFalse(app.busy)
        self.assertFalse(self.clock.call("after", "info"))

    def test_exit_cancels_pending_callback(self):
        self.app.schedule_poll()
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

    def test_unexpected_exception_releases_chat(self):
        with patch("ciel.ask_openai", side_effect=RuntimeError("falha inesperada")):
            self.app.request_answer("test", [])
        self.app.poll()
        self.assertFalse(self.app.busy)
        self.app.send_button.configure.assert_called_with(state="normal")
        self.app.append.assert_called_once()

    def test_display_failure_still_releases_chat(self):
        self.app.append.side_effect = tk.TclError("janela destruída")
        self.app.results.put(([], "resposta"))
        with self.assertRaises(tk.TclError):
            self.app.poll()
        self.assertFalse(self.app.busy)
        self.app.send_button.configure.assert_called_with(state="normal")

    def test_empty_queue_reschedules_only_while_busy(self):
        self.app.poll()
        self.assertEqual(len(self.clock.call("after", "info")), 1)
        self.app.cancel_poll()
        self.app.busy = False
        self.app.poll()
        self.assertFalse(self.clock.call("after", "info"))


if __name__ == "__main__":
    unittest.main()
