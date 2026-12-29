import unittest
from unittest.mock import patch

import atk_battery_indicator as abi


class RetryLimitTest(unittest.TestCase):
    def setUp(self):
        for name in ("Gtk", "AppIndicator", "GLib", "threading"):
            patcher = patch.object(abi, name)
            setattr(self, name, patcher.start())
            self.addCleanup(patcher.stop)
        self.GLib.idle_add.side_effect = lambda function, *args: function(*args)
        self.indicator = abi.BatteryIndicator()

    def read(self, result):
        """Faz uma leitura e devolve o intervalo agendado, ou None se parou."""
        if self.indicator.timer:
            self.indicator._on_timer()
        self.GLib.timeout_add_seconds.reset_mock()
        with patch.object(abi, "get_level", side_effect=[result]):
            self.indicator._read()
        call = self.GLib.timeout_add_seconds.call_args
        return call and call.args[0]

    def fail_reads(self, times):
        return [self.read(abi.BatteryError("sem resposta")) for _ in range(times)]

    def test_stops_after_ten_failures(self):
        self.assertEqual(self.fail_reads(10), [30] * 9 + [None])
        self.assertIsNone(self.indicator.timer)
        self.assertIn("Atualizar agora", self.indicator.status.set_label.call_args.args[0])
        self.indicator.refresh.set_sensitive.assert_called_with(True)

    def test_success_resets_the_count(self):
        self.fail_reads(9)
        self.assertEqual(self.read(80), 300)
        self.assertEqual(self.fail_reads(10), [30] * 9 + [None])

    def test_manual_update_starts_over(self):
        self.fail_reads(10)
        self.threading.Thread.reset_mock()
        self.indicator.on_refresh(None)
        self.threading.Thread.assert_called_once()
        self.assertEqual(self.fail_reads(10), [30] * 9 + [None])


if __name__ == "__main__":
    unittest.main()
