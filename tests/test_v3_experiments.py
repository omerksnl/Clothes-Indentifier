import io
import unittest
from unittest.mock import patch


class RunnerV3Tests(unittest.TestCase):
    def test_status_failure_terminates_and_reaps_child(self):
        from src.training.v3_experiments import stream_child
        class Child:
            pid=123
            stdout=iter(['output'])
            def poll(self):return None
            def terminate(self):self.terminated=True
            def wait(self,timeout=None):self.waited=True;return 1
        child=Child()
        def fail(pid):raise RuntimeError('status write failed')
        with patch('src.training.v3_experiments.subprocess.Popen',return_value=child):
            with self.assertRaisesRegex(RuntimeError,'status write failed'):
                stream_child(['test'],'.',{},io.StringIO(),fail)
        self.assertTrue(child.terminated and child.waited)
