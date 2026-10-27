import ast,inspect,json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from src.annotation.bootstrap import ensure_checkout

ROOT=Path(__file__).resolve().parents[1]


class CheckoutTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'.cache').mkdir(exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.cache');self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'repo'

    def test_private_token_only_appears_in_child_environment(self):
        import os,base64
        token='example-private-token-for-test';before=dict(os.environ)
        with patch('subprocess.run',return_value=SimpleNamespace(returncode=0)) as run:
            ensure_checkout('https://github.com/example/private.git',self.path,token)
        args,kwargs=run.call_args
        self.assertNotIn(token,str(args));self.assertEqual(dict(os.environ),before)
        expected=base64.b64encode(('x-access-token:'+token).encode()).decode()
        self.assertEqual(kwargs['env']['GIT_CONFIG_VALUE_1'],'Authorization: Basic '+expected)
        self.assertFalse((self.path/'.git/config').exists())

    def test_missing_auth_is_actionable_and_redacts_supplied_token(self):
        with patch('subprocess.run',return_value=SimpleNamespace(returncode=128,stderr='fatal: Authentication failed test-token',stdout='')):
            with self.assertRaises(PermissionError) as error:ensure_checkout('https://github.com/example/private.git',self.path,'test-token')
        self.assertIn('GITHUB_TOKEN',str(error.exception));self.assertNotIn('test-token',str(error.exception))

    def test_non_git_folder_is_preserved(self):
        self.path.mkdir();(self.path/'work.txt').write_text('keep')
        with patch('subprocess.run') as run:
            with self.assertRaisesRegex(RuntimeError,'klasör'):ensure_checkout('https://github.com/example/private.git',self.path)
        run.assert_not_called();self.assertEqual((self.path/'work.txt').read_text(),'keep')

    def test_existing_checkout_does_not_request_a_token(self):
        (self.path/'.git').mkdir(parents=True)
        with patch('subprocess.run') as run:ensure_checkout('https://github.com/example/private.git',self.path)
        run.assert_not_called()

    def test_notebook_embeds_the_tested_function_and_has_no_outputs(self):
        notebook=json.loads((ROOT/'notebooks/Label_Studio_Colab.ipynb').read_text(encoding='utf-8'))
        first=''.join(notebook['cells'][1]['source'])
        self.assertIn(inspect.getsource(ensure_checkout),first)
        for cell in notebook['cells']:
            if cell['cell_type']=='code':
                ast.parse(''.join(cell['source']));self.assertEqual(cell['outputs'],[])

    def test_ngrok_retries_do_not_rewrite_existing_auth_config(self):
        notebook=json.loads((ROOT/'notebooks/Label_Studio_Colab.ipynb').read_text(encoding='utf-8'))
        cell=next(''.join(c['source']) for c in notebook['cells'] if c['cell_type']=='code' and 'ngrok_config = ' in ''.join(c['source']))
        from unittest.mock import MagicMock
        ngrok=MagicMock();ngrok.set_auth_token.side_effect=RuntimeError('Authtoken already set in configuration file')
        conf=SimpleNamespace(PyngrokConfig=lambda **kw:SimpleNamespace(**kw))
        scope={'ngrok':ngrok,'conf':conf,'ngrok_token':' test-token ','LS_PORT':8080}
        tree=ast.parse(cell)
        nodes=[n for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in {'ngrok_config','tunnel'} for t in n.targets)]
        for _ in range(2):
            for node in nodes:exec(compile(ast.Module(body=[node],type_ignores=[]),'<tunnel-test>','exec'),scope)
        ngrok.set_auth_token.assert_not_called()
        self.assertEqual(ngrok.connect.call_count,2)
        self.assertEqual(ngrok.connect.call_args.kwargs['pyngrok_config'].auth_token,'test-token')


if __name__=='__main__':unittest.main()
