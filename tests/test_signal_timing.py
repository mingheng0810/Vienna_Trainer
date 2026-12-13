import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import random
import unittest
from unittest.mock import patch
from games import signal_detection as signal


class SignalTimingTests(unittest.TestCase):
    def test_default_has_ordinary_intervals_and_occasional_long_holds(self):
        rng = random.Random(361)
        with patch.object(signal.random, 'random', rng.random), patch.object(signal.random, 'uniform', rng.uniform):
            intervals = [signal.move_interval({}) for _ in range(2000)]
        self.assertTrue(all(1.5 <= t <= 3.0 or 3.5 <= t <= 5.0 for t in intervals))
        fraction = sum(t >= 3.5 for t in intervals) / len(intervals)
        self.assertTrue(.15 < fraction < .25)
        self.assertGreater(len(set(intervals)), 1900)

    def test_fixed_modes_remain_available(self):
        for mode, seconds in [('steady', 1.5), ('slower', 2.0), ('very_slow', 2.5)]:
            self.assertEqual(signal.move_interval({'move_mode': mode}), seconds)

    def test_setup_defaults_to_irregular_and_preserves_explicit_choice(self):
        with patch.object(signal.session_settings, 'choose', return_value=None) as choose:
            signal.setup_menu(None, None, {'move_mode': 'steady'})
        args = choose.call_args.args
        row = next(row for row in args[2] if row[0] == 'move_mode')
        self.assertEqual(row[2][row[3]][1], signal.DEFAULT_MOVE_MODE)
        self.assertEqual(args[3]['move_mode'], 'steady')


if __name__ == '__main__':
    unittest.main()
