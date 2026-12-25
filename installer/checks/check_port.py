"""Checks which port the program takes when others are in use.

.venv\\Scripts\\python.exe installer\\checks\\check_port.py
"""

import os
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import launcher


class PortTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.app_data = Path(folder.name)
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("STASHY_PORT", None)

    def take(self, family=socket.AF_INET, address="127.0.0.1"):
        """Another program listening, on a port Windows picks."""
        other = socket.socket(family)
        self.addCleanup(other.close)
        other.bind((address, 0))
        other.listen()
        return other.getsockname()[1]

    def prefer(self, port):
        (self.app_data / "port.txt").write_text(str(port), encoding="utf-8")

    def test_8000_is_the_first_choice(self):
        self.assertEqual(launcher.chosen_port(self.app_data), 8000)

    def test_a_free_port_is_kept(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        self.prefer(port)
        self.assertEqual(launcher.free_port(self.app_data), port)

    def test_a_taken_port_gives_the_next_one_and_is_remembered(self):
        for family, address in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
            with self.subTest(address=address):
                taken = self.take(family, address)
                self.prefer(taken)

                port = launcher.free_port(self.app_data)

                self.assertGreater(port, taken)
                self.assertEqual(launcher.chosen_port(self.app_data), port)


if __name__ == "__main__":
    unittest.main()
