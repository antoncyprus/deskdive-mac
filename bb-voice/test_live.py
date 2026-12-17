import os
import signal
import stat
import unittest
from unittest.mock import patch
from live import launch


class LiveTest(unittest.TestCase):
    def test_interactive_launch(self):
        def fake_open(args, check):
            path = args[args.index('--stdin') + 1]
            self.assertTrue(stat.S_ISFIFO(os.stat(path).st_mode))
            self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
            self.assertIn('-W', args)
            self.assertEqual(args[-2:], ['--args', 'run'])
            self.assertTrue(args[-3].endswith('/Applications/DeskDive.app'))
            with open(path, 'rb', buffering=0) as reader:
                os.set_blocking(reader.fileno(), False)
                self.assertIsNone(reader.read(1))
                self.assertIn('DESKDIVE_CLOSE_VOICE=1', args)
                signal.raise_signal(signal.SIGUSR1)
                self.assertEqual(reader.readline(), b'/resume\n')

        with patch('live.subprocess.run', side_effect=fake_open) as call:
            launch()
        call.assert_called_once()
        self.assertFalse(os.path.exists(call.call_args.args[0][4]))
