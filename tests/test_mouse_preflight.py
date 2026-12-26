"""执行前鼠标活动检测的单元测试。"""
import unittest
from unittest.mock import Mock

from app.core.mouse_preflight import RETRY_SECONDS, wait_for_mouse_idle


class FakeStopEvent:
    def __init__(self, cancel_on_wait=False):
        self.cancel_on_wait = cancel_on_wait
        self.waits = []
        self.stopped = False

    def is_set(self):
        return self.stopped

    def wait(self, seconds):
        self.waits.append(seconds)
        self.stopped = self.cancel_on_wait
        return self.stopped


class MousePreflightTests(unittest.TestCase):
    def test_idle_starts_immediately(self):
        monitor = Mock()
        monitor.is_user_active.return_value = False
        stop = FakeStopEvent()
        self.assertTrue(wait_for_mouse_idle(monitor, 8, stop, Mock()))
        monitor.is_user_active.assert_called_once_with(8)
        self.assertEqual(stop.waits, [])

    def test_starts_after_two_delays(self):
        monitor = Mock()
        monitor.is_user_active.side_effect = [True, True, False]
        stop = FakeStopEvent()
        self.assertTrue(wait_for_mouse_idle(monitor, 8, stop, Mock()))
        self.assertEqual(stop.waits, [RETRY_SECONDS, RETRY_SECONDS])

    def test_skips_after_two_delays(self):
        monitor = Mock()
        monitor.is_user_active.return_value = True
        stop = FakeStopEvent()
        self.assertFalse(wait_for_mouse_idle(monitor, 8, stop, Mock()))
        self.assertEqual(monitor.is_user_active.call_count, 3)
        self.assertEqual(stop.waits, [RETRY_SECONDS, RETRY_SECONDS])

    def test_cancel_during_delay(self):
        monitor = Mock()
        monitor.is_user_active.return_value = True
        stop = FakeStopEvent(cancel_on_wait=True)
        self.assertFalse(wait_for_mouse_idle(monitor, 8, stop, Mock()))
        self.assertEqual(stop.waits, [RETRY_SECONDS])


if __name__ == "__main__":
    unittest.main()
