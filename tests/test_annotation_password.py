import json,unittest
from pathlib import Path
from unittest.mock import MagicMock
from src.annotation.auth import rotate_shared_password

ROOT=Path(__file__).resolve().parents[1]


class SessionPasswordTests(unittest.TestCase):
    def test_only_shared_account_password_is_changed(self):
        user=MagicMock();user.email='shared@clothing.local'
        self.assertIs(rotate_shared_password(user,'temporary-test-password'),user)
        user.set_password.assert_called_once_with('temporary-test-password')
        user.save.assert_called_once_with(update_fields=['password'])

    def test_invited_account_password_is_preserved(self):
        user=MagicMock();user.email='colleague@example.invalid'
        rotate_shared_password(user,'temporary-test-password')
        user.set_password.assert_not_called();user.save.assert_not_called()

    def test_notebook_never_requests_personal_login_password(self):
        nb=json.loads((ROOT/'notebooks/Label_Studio_Colab.ipynb').read_text(encoding='utf-8'))
        code='\n'.join(''.join(c['source']) for c in nb['cells'] if c['cell_type']=='code')
        self.assertNotIn('password = getpass',code)
        self.assertIn('SESSION.session_password',code)
        for c in nb['cells']:
            if c['cell_type']=='code':self.assertEqual(c['outputs'],[])


if __name__=='__main__':unittest.main()
