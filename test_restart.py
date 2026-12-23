import unittest
from unittest.mock import Mock
from restart_bridge import restart

class RestartTests(unittest.TestCase):
    def test_stop_failed_never_launches(self):
        launch=Mock()
        self.assertEqual(restart(Mock(),stop=lambda:1,launch=launch),1)
        launch.assert_not_called()
    def test_reconnect(self):
        logger=Mock();child=Mock();child.poll.return_value=None
        probe=Mock(side_effect=[OSError(),{"ledger_ready":True,"extension_connected":True,"request_capable":True,"requests_enabled":True}])
        self.assertEqual(restart(logger,stop=lambda:0,launch=lambda:child,probe=probe,sleep=lambda _:None),0)
        self.assertEqual(probe.call_count,2)
    def test_child_exit(self):
        child=Mock();child.poll.return_value=1;child.returncode=1
        self.assertEqual(restart(Mock(),stop=lambda:0,launch=lambda:child),2)
    def test_timeout(self):
        child=Mock();child.poll.return_value=None
        values=iter([0,0,36])
        self.assertEqual(restart(Mock(),stop=lambda:0,launch=lambda:child,probe=lambda:{},sleep=lambda _:None,clock=lambda:next(values)),3)
