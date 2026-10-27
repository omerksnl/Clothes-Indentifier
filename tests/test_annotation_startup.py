import tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock,patch
from src.annotation.startup import wait_for_server,log_tail

ROOT=Path(__file__).resolve().parents[1]


class StartupTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'.cache').mkdir(exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.cache');self.addCleanup(self.tmp.cleanup)
        self.log=Path(self.tmp.name)/'server.log';self.log.write_text('startup secret-token then blocked',encoding='utf-8')

    def test_health_requires_a_label_studio_response(self):
        process=MagicMock();process.poll.return_value=None
        http=MagicMock();http.get.return_value=SimpleNamespace(status_code=200,json=lambda:{'status':'UP'})
        wait_for_server(process,'http://127.0.0.1:1234',self.log,http=http)
        self.assertEqual(http.get.call_args.args[0],'http://127.0.0.1:1234/health/')
        self.assertFalse(http.get.call_args.kwargs['allow_redirects'])

    def test_crash_reports_redacted_log(self):
        process=MagicMock();process.poll.return_value=1
        with self.assertRaises(RuntimeError) as result:wait_for_server(process,'http://localhost',self.log,secrets=('secret-token',),http=MagicMock())
        self.assertNotIn('secret-token',str(result.exception));self.assertIn('[hidden]',str(result.exception))

    def test_timeout_contains_diagnostics_and_uses_elapsed_time(self):
        process=MagicMock();process.poll.return_value=None
        http=MagicMock();http.get.return_value.status_code=503
        with patch('src.annotation.startup.time.monotonic',side_effect=[0,0,0,4]),patch('src.annotation.startup.time.sleep'):
            with self.assertRaises(TimeoutError) as result:wait_for_server(process,'http://localhost',self.log,secrets=('secret-token',),http=http,timeout=3)
        self.assertIn('503',str(result.exception));self.assertNotIn('secret-token',str(result.exception))

    def test_existing_checkout_refreshes_without_overwriting_edits(self):
        from src.annotation.bootstrap import ensure_checkout
        dest=Path(self.tmp.name)/'repo';(dest/'.git').mkdir(parents=True)
        with patch('subprocess.run',return_value=SimpleNamespace(returncode=0,stdout=' M source.csv',stderr='')) as run:
            with self.assertRaisesRegex(RuntimeError,'yerel'):ensure_checkout('https://github.com/example/private.git',dest,'test-token',update=True)
        self.assertEqual(run.call_count,1)

    def test_clean_checkout_refreshes_with_fast_forward_only(self):
        from src.annotation.bootstrap import ensure_checkout
        dest=Path(self.tmp.name)/'repo';(dest/'.git').mkdir(parents=True)
        with patch('subprocess.run',return_value=SimpleNamespace(returncode=0,stdout='',stderr='')) as run:
            ensure_checkout('https://github.com/example/private.git',dest,'test-token',update=True)
        self.assertEqual(run.call_args.args[0][-2:],['pull','--ff-only'])


if __name__=='__main__':unittest.main()
