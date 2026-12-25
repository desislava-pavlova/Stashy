"""Checks the control window without showing it: it opens light, the
switch changes it, and the choice is remembered.

    .venv\\Scripts\\python.exe installer\\checks\\check_window.py
"""

import contextlib
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "installer"))

import window  # noqa: E402


PICTURE = ROOT / "finance" / "static" / "finance" / "img" / "mascot-face-192.png"


class WindowTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.choice = Path(folder.name) / "window_theme.txt"
        self.opened = []

    def build(self):
        control = window.build(PICTURE, lambda: self.opened.append(True), self.choice)
        control.withdraw()
        self.addCleanup(self.close, control)
        return control

    def close(self, control):
        # Quit may have closed it already.
        with contextlib.suppress(window.tk.TclError):
            control.destroy()

    def buttons(self, widget):
        for child in widget.winfo_children():
            if isinstance(child, window.Button):
                yield child
            yield from self.buttons(child)

    def button(self, control, text):
        for button in self.buttons(control):
            words = [button.itemcget(item, "text") for item in button.find_all()[1:]]
            if any(word.endswith(text) for word in words):
                return button
        self.fail(f"no {text!r} button")

    def test_it_opens_light(self):
        control = self.build()
        self.assertEqual(control.cget("bg"), window.LIGHT["bg"])

    def test_the_switch_goes_to_dark_and_back(self):
        control = self.build()
        control.switch.command()
        self.assertEqual(control.cget("bg"), window.DARK["bg"])
        control.switch.command()
        self.assertEqual(control.cget("bg"), window.LIGHT["bg"])

    def test_the_choice_is_remembered(self):
        first = self.build()
        first.switch.command()
        first.destroy()
        self.assertEqual(self.build().cget("bg"), window.DARK["bg"])

    def test_an_unreadable_choice_means_light(self):
        self.choice.write_text("purple", encoding="utf-8")
        self.assertEqual(self.build().cget("bg"), window.LIGHT["bg"])

    def test_open_stashy_opens_it(self):
        self.button(self.build(), "Open Stashy").command()
        self.assertEqual(self.opened, [True])

    def test_quit_closes_the_window(self):
        control = self.build()
        self.button(control, "Quit").command()
        with self.assertRaises(window.tk.TclError):
            control.winfo_exists()


if __name__ == "__main__":
    unittest.main()
